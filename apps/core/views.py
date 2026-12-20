from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Prefetch, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from datetime import date, datetime, time, timedelta
from django.db.models.functions import TruncDate, TruncMonth
from django.core.exceptions import ValidationError

from apps.orders.models import Order, OrderItem
from apps.payments.models import Payment
from apps.portfolio.models import PortfolioProject
from apps.products.models import Product
from apps.projects.models import ProjectRequest, ProjectUpdate
from apps.projects.forms import StaffProjectProgressForm

User = get_user_model()


def home(request):
    return render(request, 'public/home.html')


def about(request):
    return render(request, 'public/about.html')


def services(request):
    return render(request, 'public/services.html')


def portfolio(request):
    projects = PortfolioProject.objects.prefetch_related('technologies')
    categories = projects.order_by().values_list('category', flat=True).distinct()
    return render(request, 'public/portfolio.html', {
        'projects': projects,
        'categories': categories,
    })


def portfolio_detail(request, slug):
    project = get_object_or_404(
        PortfolioProject.objects.prefetch_related('technologies', 'images'),
        slug=slug,
    )
    return render(request, 'public/portfolio_detail.html', {'project': project})


def contact(request):
    return render(request, 'public/contact.html')


def faq(request):
    return render(request, 'public/faq.html')


def legal(request, page):
    allowed_pages = {'licensing', 'privacy-policy', 'refund-policy', 'terms'}
    if page not in allowed_pages:
        raise Http404
    return render(request, f'public/legal/{page}.html')


@staff_member_required(login_url='accounts:login')
def staff_dashboard(request):
    dashboard_permissions = (
        'projects.change_projectrequest',
        'orders.change_order',
        'payments.view_payment',
    )
    if not request.user.is_superuser and not request.user.has_perms(dashboard_permissions):
        raise PermissionDenied

    terminal_project_statuses = (
        ProjectRequest.Status.COMPLETED,
        ProjectRequest.Status.DECLINED,
    )
    paid_order_statuses = (Order.Status.PAID, Order.Status.FULFILLED)

    today = timezone.localdate()
    period = request.GET.get('period', '7d')
    period_days = {'today': 1, '7d': 7, '30d': 30}
    if period == 'ytd':
        start_date = date(today.year, 1, 1)
    elif period == 'mtd':
        start_date = date(today.year, today.month, 1)
    else:
        start_date = today - timedelta(days=period_days.get(period, 7) - 1)
        if period not in (*period_days, 'mtd'):
            period = '7d'

    start_datetime = timezone.make_aware(datetime.combine(start_date, time.min))
    end_datetime = timezone.make_aware(datetime.combine(today + timedelta(days=1), time.min))
    thirty_days_ago = timezone.now() - timedelta(days=30)
    successful_payments = Payment.objects.filter(status=Payment.Status.SUCCESSFUL)
    filtered_orders = Order.objects.filter(
        created_at__gte=start_datetime,
        created_at__lt=end_datetime,
    )
    filtered_projects = ProjectRequest.objects.filter(
        created_at__gte=start_datetime,
        created_at__lt=end_datetime,
    )
    if period == 'ytd':
        order_counts = {
            row['period'].date(): row['count']
            for row in filtered_orders.annotate(period=TruncMonth('created_at')).values('period').annotate(count=Count('pk'))
        }
        project_counts = {
            row['period'].date(): row['count']
            for row in filtered_projects.annotate(period=TruncMonth('created_at')).values('period').annotate(count=Count('pk'))
        }
        chart_periods = [date(today.year, month, 1) for month in range(1, today.month + 1)]
        chart_format = '%b'
    else:
        order_counts = {
            row['period']: row['count']
            for row in filtered_orders.annotate(period=TruncDate('created_at')).values('period').annotate(count=Count('pk'))
        }
        project_counts = {
            row['period']: row['count']
            for row in filtered_projects.annotate(period=TruncDate('created_at')).values('period').annotate(count=Count('pk'))
        }
        day_count = (today - start_date).days + 1
        chart_periods = [start_date + timedelta(days=index) for index in range(day_count)]
        chart_format = '%d %b'
    max_activity = max(
        [order_counts.get(day, 0) for day in chart_periods]
        + [project_counts.get(day, 0) for day in chart_periods]
        + [1],
    )
    chart_points = [{
        'label': day.strftime(chart_format),
        'orders': order_counts.get(day, 0),
        'projects': project_counts.get(day, 0),
        'orders_height': round(order_counts.get(day, 0) / max_activity * 100),
        'projects_height': round(project_counts.get(day, 0) / max_activity * 100),
    } for day in chart_periods]
    pipeline_counts = dict(
        ProjectRequest.objects.values_list('status').annotate(count=Count('pk')),
    )
    pipeline_total = sum(pipeline_counts.values())
    project_pipeline = []
    for value, label in ProjectRequest.Status.choices:
        count = pipeline_counts.get(value, 0)
        project_pipeline.append({
            'value': value,
            'label': label,
            'count': count,
            'share': round(count / pipeline_total * 100) if pipeline_total else 0,
        })
    top_products = list(OrderItem.objects.values('product_title').annotate(
        units=Sum('quantity'),
    ).order_by('-units')[:5])
    max_product_units = max((product['units'] for product in top_products), default=0)
    for product in top_products:
        product['share'] = round(product['units'] / max_product_units * 100) if max_product_units else 0
    payment_methods = [{
        'value': value,
        'label': label,
        'count': Payment.objects.filter(method=value).count(),
        'successful_count': Payment.objects.filter(
            method=value,
            status=Payment.Status.SUCCESSFUL,
        ).count(),
    } for value, label in Payment.Method.choices]

    return render(request, 'staff/dashboard.html', {
        'customer_count': User.objects.filter(is_staff=False).count(),
        'new_customer_count': User.objects.filter(is_staff=False, date_joined__gte=thirty_days_ago).count(),
        'project_count': ProjectRequest.objects.count(),
        'active_project_count': ProjectRequest.objects.exclude(
            status__in=terminal_project_statuses,
        ).count(),
        'reviewing_project_count': ProjectRequest.objects.filter(
            status=ProjectRequest.Status.REVIEWING,
        ).count(),
        'completed_project_count': ProjectRequest.objects.filter(
            status=ProjectRequest.Status.COMPLETED,
        ).count(),
        'order_count': Order.objects.count(),
        'pending_order_count': Order.objects.filter(status=Order.Status.PENDING).count(),
        'paid_order_count': Order.objects.filter(status__in=paid_order_statuses).count(),
        'successful_payment_count': successful_payments.count(),
        'successful_payment_totals': successful_payments.values(
            'currency',
        ).annotate(total=Sum('amount')).order_by('currency'),
        'filtered_order_count': filtered_orders.count(),
        'filtered_project_count': filtered_projects.count(),
        'period': period,
        'chart_points': chart_points,
        'project_pipeline': project_pipeline,
        'top_products': top_products,
        'payment_methods': payment_methods,
        'recent_payments': Payment.objects.select_related('order').order_by('-initiated_at')[:5],
        'pending_payment_count': Payment.objects.filter(
            status=Payment.Status.PENDING,
        ).count(),
        'paid_totals': Order.objects.filter(
            status__in=paid_order_statuses,
        ).values('currency').annotate(total=Sum('total')).order_by('currency'),
        'recent_projects': ProjectRequest.objects.select_related('user').order_by(
            '-updated_at',
        )[:6],
        'recent_orders': Order.objects.select_related('user').order_by(
            '-created_at',
        )[:8],
    })


def _staff_allowed(request, permissions=()):
    if not request.user.is_superuser and not request.user.has_perms(permissions):
        raise PermissionDenied


@staff_member_required(login_url='accounts:login')
def staff_customers(request):
    _staff_allowed(request, ('auth.view_user',))
    query = request.GET.get('q', '').strip()
    customers = User.objects.filter(is_staff=False).select_related('customer_profile')
    if query:
        customers = customers.filter(
            Q(username__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
        )
    return render(request, 'staff/module.html', {
        'module_title': 'Customers',
        'module_kicker': 'Customer directory',
        'module_description': 'Registered accounts and customer activity.',
        'active_module': 'customers',
        'records': customers.order_by('-date_joined')[:100],
        'record_type': 'customer',
    })


@staff_member_required(login_url='accounts:login')
def staff_projects(request):
    _staff_allowed(request, ('projects.change_projectrequest',))
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    projects = ProjectRequest.objects.all()
    if query:
        projects = projects.filter(
            Q(reference_number__icontains=query)
            | Q(title__icontains=query)
            | Q(customer_name__icontains=query)
            | Q(email__icontains=query)
            | Q(project_type__icontains=query)
        )
    if status:
        projects = projects.filter(status=status)
    return render(request, 'staff/module.html', {
        'module_title': 'Project requests',
        'module_kicker': 'Sales pipeline',
        'module_description': 'Review submissions, requirements and project status.',
        'active_module': 'projects',
        'records': projects.select_related('user').order_by('-updated_at')[:100],
        'record_type': 'project',
        'statuses': ProjectRequest.Status.choices,
        'selected_status': status,
    })


@staff_member_required(login_url='accounts:login')
def staff_project_detail(request, reference_number):
    _staff_allowed(request, ('projects.change_projectrequest',))
    project = get_object_or_404(
        ProjectRequest.objects.select_related('user').prefetch_related(
            'milestones',
            Prefetch(
                'updates',
                queryset=ProjectUpdate.objects.select_related('author'),
            ),
        ),
        reference_number=reference_number,
    )
    if request.method == 'POST':
        form = StaffProjectProgressForm(request.POST, request.FILES, instance=project)
        if form.is_valid():
            previous_status = project.status
            previous_stage = project.stage
            with transaction.atomic():
                project = form.save()
                changes = []
                if previous_status != project.status:
                    changes.append(
                        f'Status changed from {ProjectRequest.Status(previous_status).label} '
                        f'to {project.get_status_display()}.'
                    )
                if previous_stage != project.stage:
                    changes.append(
                        f'Project stage changed from {ProjectRequest.Stage(previous_stage).label} '
                        f'to {project.get_stage_display()}.'
                    )
                if changes:
                    ProjectUpdate.objects.create(
                        project=project,
                        kind=ProjectUpdate.Kind.STATUS,
                        message=' '.join(changes),
                        author=request.user,
                    )
                update_message = form.cleaned_data['update_message'].strip()
                if update_message:
                    ProjectUpdate.objects.create(
                        project=project,
                        kind=ProjectUpdate.Kind.UPDATE,
                        message=update_message,
                        author=request.user,
                        image=form.cleaned_data.get('image'),
                    )
            messages.success(request, 'Project progress was saved.')
            return redirect('core:staff_project_detail', reference_number=reference_number)
    else:
        form = StaffProjectProgressForm(instance=project)
    return render(request, 'staff/project_detail.html', {
        'project': project,
        'form': form,
        'active_module': 'projects',
    })


@staff_member_required(login_url='accounts:login')
def staff_orders(request):
    _staff_allowed(request, ('orders.change_order',))
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    orders = Order.objects.all()
    if query:
        orders = orders.filter(
            Q(order_number__icontains=query)
            | Q(customer_email__icontains=query)
            | Q(user__username__icontains=query)
        )
    if status:
        orders = orders.filter(status=status)
    return render(request, 'staff/module.html', {
        'module_title': 'Orders',
        'module_kicker': 'Digital store',
        'module_description': 'Search fulfilment, payment and refund activity.',
        'active_module': 'orders',
        'records': orders.select_related('user').order_by('-created_at')[:100],
        'record_type': 'order',
        'statuses': Order.Status.choices,
        'selected_status': status,
    })


@staff_member_required(login_url='accounts:login')
def staff_order_detail(request, order_number):
    _staff_allowed(request, ('orders.change_order',))
    order = get_object_or_404(Order.objects.select_related('user').prefetch_related('items__product', 'payments'), order_number=order_number)
    if request.method == 'POST':
        status = request.POST.get('status')
        try:
            order.transition_to(status, actor=request.user)
        except ValidationError as error:
            messages.error(request, ' '.join(error.messages))
        else:
            messages.success(request, 'Order status updated.')
        order.refresh_from_db()
    return render(request, 'staff/order_detail.html', {
        'order': order,
        'statuses': Order.Status.choices,
        'active_module': 'orders',
    })


@staff_member_required(login_url='accounts:login')
def staff_payments(request):
    _staff_allowed(request, ('payments.view_payment',))
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    payments = Payment.objects.select_related('order', 'order__user')
    if query:
        payments = payments.filter(
            Q(provider_reference__icontains=query)
            | Q(order__order_number__icontains=query)
            | Q(order__customer_email__icontains=query)
        )
    if status:
        payments = payments.filter(status=status)
    return render(request, 'staff/module.html', {
        'module_title': 'Payments',
        'module_kicker': 'Transactions',
        'module_description': 'Reconcile verified payment activity.',
        'active_module': 'payments',
        'records': payments.order_by('-initiated_at')[:100],
        'record_type': 'payment',
        'statuses': Payment.Status.choices,
        'selected_status': status,
    })


@staff_member_required(login_url='accounts:login')
def staff_products(request):
    _staff_allowed(request, ('products.view_product',))
    query = request.GET.get('q', '').strip()
    products = Product.objects.select_related('category')
    if query:
        products = products.filter(Q(title__icontains=query) | Q(category__name__icontains=query))
    return render(request, 'staff/module.html', {
        'module_title': 'Digital products',
        'module_kicker': 'Catalogue',
        'module_description': 'Product availability, pricing and downloads.',
        'active_module': 'products',
        'records': products.order_by('-created_at')[:100],
        'record_type': 'product',
    })


@staff_member_required(login_url='accounts:login')
def staff_portfolio(request):
    _staff_allowed(request, ('portfolio.view_portfolioproject',))
    query = request.GET.get('q', '').strip()
    projects = PortfolioProject.objects.all()
    if query:
        projects = projects.filter(Q(title__icontains=query) | Q(category__icontains=query))
    return render(request, 'staff/module.html', {
        'module_title': 'Portfolio',
        'module_kicker': 'Website content',
        'module_description': 'Published work and featured case studies.',
        'active_module': 'portfolio',
        'records': projects.order_by('-created_at')[:100],
        'record_type': 'portfolio',
    })


@staff_member_required(login_url='accounts:login')
def staff_workspace(request, module_title, active_module):
    permissions_by_module = {
        'active-projects': ('projects.view_projectrequest',),
        'categories': ('products.view_product',),
        'content': ('portfolio.view_portfolioproject',),
        'downloads': ('products.view_product',),
        'notifications': ('projects.view_projectrequest',),
        'quotations': ('projects.view_projectrequest',),
        'reports': (
            'projects.change_projectrequest',
            'orders.change_order',
            'payments.view_payment',
        ),
        'services': ('portfolio.view_portfolioproject',),
        'settings': ('auth.change_user',),
        'support': ('projects.view_projectrequest',),
        'team': ('auth.view_user',),
    }
    permissions = permissions_by_module.get(active_module)
    if permissions is None:
        raise PermissionDenied
    _staff_allowed(request, permissions)
    return render(request, 'staff/module.html', {
        'module_title': module_title,
        'module_kicker': 'Administration',
        'module_description': f'Manage {module_title.lower()} from one internal workspace.',
        'active_module': active_module,
        'records': [],
        'record_type': 'empty',
    })
