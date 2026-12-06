from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView
from django.core.mail import send_mail
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.orders.models import Order
from apps.projects.models import ProjectRequest

from .forms import ProfileForm, RegistrationForm


class AccountLoginView(LoginView):
    def get_default_redirect_url(self):
        if self.request.user.is_staff or self.request.user.is_superuser:
            return super().get_default_redirect_url()
        return reverse('projects:my_projects')


def register(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.first_name = form.cleaned_data['first_name'].strip()
            user.last_name = form.cleaned_data['last_name'].strip()
            user.email = form.cleaned_data['email']
            user.save()

            signer = TimestampSigner(salt='nexora.email-verification')
            token = signer.sign(str(user.pk))
            activation_url = request.build_absolute_uri(
                reverse('accounts:activate', args=[token])
            )
            send_mail(
                'Verify your NEXORA account',
                f'Welcome to NEXORA.\n\nVerify your email address: {activation_url}\n',
                None,
                [user.email],
                fail_silently=False,
            )
            login(request, user)
            messages.success(
                request,
                'Account created. Check your email to verify your address.',
            )
            return redirect('projects:my_projects')
    else:
        form = RegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


def activate(request, token):
    signer = TimestampSigner(salt='nexora.email-verification')
    try:
        user_id = signer.unsign(token, max_age=60 * 60 * 48)
        user = User.objects.get(pk=user_id)
    except (BadSignature, SignatureExpired, User.DoesNotExist):
        messages.error(request, 'This verification link is invalid or has expired.')
        return redirect('accounts:dashboard' if request.user.is_authenticated else 'accounts:login')

    profile = user.customer_profile
    profile.email_verified = True
    profile.save(update_fields=['email_verified'])
    messages.success(request, 'Your email address has been verified.')
    return redirect('accounts:dashboard')


@login_required
def dashboard(request):
    projects = request.user.project_requests.all()
    orders = request.user.orders.all()
    terminal_project_statuses = (
        ProjectRequest.Status.COMPLETED,
        ProjectRequest.Status.DECLINED,
    )

    return render(request, 'accounts/dashboard.html', {
        'project_count': projects.count(),
        'active_project_count': projects.exclude(status__in=terminal_project_statuses).count(),
        'order_count': orders.count(),
        'pending_order_count': orders.filter(status=Order.Status.PENDING).count(),
        'recent_projects': projects.order_by('-updated_at')[:5],
        'recent_orders': orders.order_by('-created_at')[:5],
    })


@login_required
def profile(request):
    customer_profile = request.user.customer_profile
    if request.method == 'POST':
        form = ProfileForm(
            request.POST,
            request.FILES,
            instance=customer_profile,
            user=request.user,
        )
        if form.is_valid():
            customer_profile = form.save()
            request.user.first_name = form.cleaned_data['first_name'].strip()
            request.user.last_name = form.cleaned_data['last_name'].strip()
            if request.user.email.lower() != form.cleaned_data['email'].lower():
                request.user.email = form.cleaned_data['email'].lower()
                customer_profile.email_verified = False
                customer_profile.save(update_fields=['email_verified'])
            request.user.save(update_fields=['first_name', 'last_name', 'email'])
            messages.success(request, 'Your account details were updated.')
            return redirect('accounts:profile')
    else:
        form = ProfileForm(instance=customer_profile, user=request.user)

    return render(request, 'accounts/profile.html', {'form': form})
