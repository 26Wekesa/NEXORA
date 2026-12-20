import smtplib
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.signing import TimestampSigner
from django.test import TestCase
from django.urls import reverse

from apps.cart.models import Cart
from apps.products.models import Product, ProductCategory
from apps.orders.models import Order
from apps.projects.models import ProjectRequest


class AccountTests(TestCase):
    def test_registration_creates_profile_and_logs_in(self):
        response = self.client.post(reverse('accounts:register'), {
            'first_name': 'Test',
            'last_name': 'Customer',
            'username': 'testcustomer',
            'email': 'testcustomer@example.com',
            'password1': 'Strong-Customer-Password-482!',
            'password2': 'Strong-Customer-Password-482!',
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('projects:my_projects'))
        user = User.objects.get(username='testcustomer')
        self.assertTrue(hasattr(user, 'customer_profile'))
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

        response = self.client.post(reverse('projects:request_project'), {
            'title': 'Customer portal',
            'customer_name': 'Test Customer',
            'email': 'testcustomer@example.com',
            'phone': '+254700000000',
            'project_type': 'Custom web application',
            'description': 'Build a customer portal.',
            'budget_estimate': 'KES 100,000',
            'preferred_timeline': '8 weeks',
        })

        project = ProjectRequest.objects.get()
        self.assertEqual(project.user, user)
        self.assertEqual(project.title, 'Customer portal')
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            reverse('projects:project_detail', args=[project.reference_number]),
        )

    @patch('apps.accounts.views.send_mail', side_effect=smtplib.SMTPException('mail unavailable'))
    def test_registration_succeeds_when_verification_email_fails(self, send_mail_mock):
        with self.assertLogs('apps.accounts.views', level='ERROR'):
            response = self.client.post(reverse('accounts:register'), {
                'first_name': 'Test',
                'last_name': 'Customer',
                'username': 'mailfailure',
                'email': 'mailfailure@example.com',
                'password1': 'Strong-Customer-Password-482!',
                'password2': 'Strong-Customer-Password-482!',
            })

        self.assertRedirects(response, reverse('projects:my_projects'))
        self.assertTrue(User.objects.filter(username='mailfailure').exists())
        self.assertEqual(
            int(self.client.session['_auth_user_id']),
            User.objects.get(username='mailfailure').pk,
        )
        send_mail_mock.assert_called_once()

    def test_profile_requires_login(self):
        response = self.client.get(reverse('accounts:profile'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/account/login/', response.url)

    def test_client_login_opens_project_workspace(self):
        User.objects.create_user(username='customer', password='test-password')

        response = self.client.post(reverse('accounts:login'), {
            'username': 'customer',
            'password': 'test-password',
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('projects:my_projects'))

    def test_login_merges_anonymous_cart_into_customer_cart(self):
        user = User.objects.create_user(
            username='customer',
            email='customer@example.com',
            password='test-password',
        )
        category = ProductCategory.objects.create(name='Packages', slug='packages')
        product = Product.objects.create(
            title='Package',
            slug='package',
            category=category,
            short_description='A package',
            description='A downloadable package.',
            price='25.00',
        )
        self.client.post(reverse('cart:add', args=[product.pk]))
        session_key = self.client.session.session_key
        self.assertTrue(Cart.objects.filter(session_key=session_key).exists())

        response = self.client.post(reverse('accounts:login'), {
            'username': 'customer',
            'password': 'test-password',
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(user.cart.items.get(product=product).quantity, 1)
        self.assertFalse(Cart.objects.filter(session_key=session_key).exists())

    def test_login_preserves_requested_destination(self):
        User.objects.create_user(username='customer', password='test-password')

        response = self.client.post(
            reverse('accounts:login'),
            {
                'username': 'customer',
                'password': 'test-password',
                'next': reverse('accounts:profile'),
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('accounts:profile'))

    def test_staff_login_keeps_existing_default_destination(self):
        User.objects.create_user(
            username='staff',
            password='test-password',
            is_staff=True,
        )

        response = self.client.post(reverse('accounts:login'), {
            'username': 'staff',
            'password': 'test-password',
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('accounts:dashboard'))

    def test_customer_dashboard_requires_login(self):
        response = self.client.get(reverse('accounts:dashboard'))

        self.assertRedirects(
            response,
            f'{reverse("accounts:login")}?next={reverse("accounts:dashboard")}',
        )

    def test_customer_dashboard_uses_only_the_signed_in_users_records(self):
        customer = User.objects.create_user(username='customer', password='test-password')
        other_customer = User.objects.create_user(username='other', password='test-password')
        project = ProjectRequest.objects.create(
            user=customer,
            customer_name='Customer',
            email='customer@example.com',
            phone='+254700000000',
            project_type='Corporate website',
            description='Build a customer website.',
            budget_estimate='KES 100,000',
            preferred_timeline='8 weeks',
        )
        other_project = ProjectRequest.objects.create(
            user=other_customer,
            customer_name='Other',
            email='other@example.com',
            phone='+254711111111',
            project_type='Custom web application',
            description='Build another customer website.',
            budget_estimate='KES 150,000',
            preferred_timeline='10 weeks',
        )
        Order.objects.create(
            user=customer,
            subtotal='250.00',
            total='250.00',
            customer_email='customer@example.com',
        )
        other_order = Order.objects.create(
            user=other_customer,
            subtotal='900.00',
            total='900.00',
            customer_email='other@example.com',
        )
        self.client.force_login(customer)

        response = self.client.get(reverse('accounts:dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['project_count'], 1)
        self.assertEqual(response.context['active_project_count'], 1)
        self.assertEqual(response.context['order_count'], 1)
        self.assertEqual(response.context['pending_order_count'], 1)
        self.assertContains(response, project.reference_number)
        self.assertNotContains(response, other_project.reference_number)
        self.assertNotContains(response, other_order.order_number)

    def test_profile_rejects_an_email_used_by_another_user(self):
        user = User.objects.create_user(
            username='customer',
            email='customer@example.com',
            password='test-password',
        )
        User.objects.create_user(
            username='other',
            email='other@example.com',
            password='test-password',
        )
        self.client.force_login(user)

        response = self.client.post(reverse('accounts:profile'), {
            'first_name': 'Customer',
            'last_name': 'User',
            'email': 'OTHER@example.com',
            'phone': '',
            'organization': '',
        })

        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.email, 'customer@example.com')

    def test_old_email_verification_token_does_not_verify_new_address(self):
        user = User.objects.create_user(
            username='customer',
            email='old@example.com',
            password='test-password',
        )
        token = TimestampSigner(salt='nexora.email-verification').sign_object({
            'user_id': user.pk,
            'email': user.email,
        })
        user.email = 'new@example.com'
        user.save(update_fields=['email'])

        response = self.client.get(reverse('accounts:activate', args=[token]))

        self.assertEqual(response.status_code, 302)
        self.assertFalse(user.customer_profile.email_verified)
