from django.contrib import messages
import logging
import smtplib

from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.conf import settings
from django.core.mail import send_mail
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.cart.models import MAX_CART_QUANTITY, Cart, CartItem
from apps.orders.models import Order
from apps.projects.models import ProjectRequest

from .forms import ProfileForm, RegistrationForm

User = get_user_model()
logger = logging.getLogger(__name__)


def _send_verification_email(user):
    signer = TimestampSigner(salt='nexora.email-verification')
    token = signer.sign_object({'user_id': user.pk, 'email': user.email})
    activation_url = f'{settings.SITE_URL}{reverse("accounts:activate", args=[token])}'
    try:
        sent_count = send_mail(
            'Verify your NEXORA account',
            f'Welcome to NEXORA.\n\nVerify your email address: {activation_url}\n',
            None,
            [user.email],
            fail_silently=False,
        )
    except (OSError, smtplib.SMTPException):
        logger.exception('Could not send an email verification message to user %s.', user.pk)
        return False
    if sent_count != 1:
        logger.error('Email backend did not send a verification message to user %s.', user.pk)
        return False
    return True


def _merge_session_cart(user, session_cart):
    if not session_cart:
        return
    with transaction.atomic():
        user_cart, _ = Cart.objects.get_or_create(user=user)
        for item in CartItem.objects.filter(cart=session_cart).select_for_update():
            user_item, created = CartItem.objects.get_or_create(
                cart=user_cart,
                product=item.product,
                defaults={'quantity': min(MAX_CART_QUANTITY, item.quantity)},
            )
            if not created:
                user_item.quantity = min(
                    MAX_CART_QUANTITY,
                    user_item.quantity + item.quantity,
                )
                user_item.save(update_fields=['quantity'])
        session_cart.delete()


def _session_cart(request):
    session_key = request.session.session_key
    if not session_key:
        return None
    return Cart.objects.filter(
        session_key=session_key,
        user__isnull=True,
    ).first()


class AccountLoginView(LoginView):
    def form_valid(self, form):
        session_cart = _session_cart(self.request)
        response = super().form_valid(form)
        _merge_session_cart(self.request.user, session_cart)
        return response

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
            session_cart = _session_cart(request)
            user = form.save(commit=False)
            user.first_name = form.cleaned_data['first_name'].strip()
            user.last_name = form.cleaned_data['last_name'].strip()
            user.email = form.cleaned_data['email']
            user.save()

            email_sent = _send_verification_email(user)
            login(request, user)
            _merge_session_cart(user, session_cart)
            messages.success(
                request,
                (
                    'Account created. Check your email to verify your address.'
                    if email_sent else
                    'Account created, but the verification email could not be sent. Please try again later.'
                ),
            )
            return redirect('projects:my_projects')
    else:
        form = RegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


def activate(request, token):
    signer = TimestampSigner(salt='nexora.email-verification')
    try:
        payload = signer.unsign_object(token, max_age=60 * 60 * 48)
        user = User.objects.get(pk=payload['user_id'], email__iexact=payload['email'])
    except (BadSignature, SignatureExpired, User.DoesNotExist):
        messages.error(request, 'This verification link is invalid or has expired.')
        return redirect('accounts:dashboard' if request.user.is_authenticated else 'accounts:login')
    except (KeyError, TypeError):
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
            email_changed = request.user.email.lower() != form.cleaned_data['email'].lower()
            if email_changed:
                request.user.email = form.cleaned_data['email'].lower()
                customer_profile.email_verified = False
                customer_profile.save(update_fields=['email_verified'])
            request.user.save(update_fields=['first_name', 'last_name', 'email'])
            if email_changed and not _send_verification_email(request.user):
                messages.warning(
                    request,
                    'Your email was updated, but we could not send a verification link. Please try again later.',
                )
                return redirect('accounts:profile')
            messages.success(request, 'Your account details were updated.')
            return redirect('accounts:profile')
    else:
        form = ProfileForm(instance=customer_profile, user=request.user)

    return render(request, 'accounts/profile.html', {'form': form})
