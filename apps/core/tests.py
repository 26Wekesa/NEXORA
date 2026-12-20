from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.orders.models import Order
from apps.payments.models import Payment
from apps.portfolio.models import PortfolioProject
from apps.projects.models import ProjectRequest


class HomePageTests(TestCase):
    def test_homepage_is_available(self):
        response = self.client.get(reverse('core:home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Technology that')
        self.assertContains(response, 'NEXORA')


class PublicPageTests(TestCase):
    def test_about_page_is_available(self):
        response = self.client.get(reverse('core:about'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'About NEXORA')

    def test_about_page_includes_sections_process_and_valid_actions(self):
        response = self.client.get(reverse('core:about'))

        self.assertContains(response, 'Our story')
        self.assertContains(response, 'Innovation')
        self.assertContains(response, 'Delivery &amp; support')
        self.assertContains(response, 'data-process-step')
        self.assertContains(response, reverse('core:services'))
        self.assertContains(response, reverse('projects:request_project'))
        self.assertContains(response, 'aria-current="page"')

    def test_services_page_is_available(self):
        response = self.client.get(reverse('core:services'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Complete digital capability')

    def test_portfolio_page_is_available(self):
        response = self.client.get(reverse('core:portfolio'))
        self.assertEqual(response.status_code, 200)

    def test_contact_page_is_available(self):
        response = self.client.get(reverse('core:contact'))
        self.assertEqual(response.status_code, 200)

    def test_legal_page_is_available(self):
        response = self.client.get(reverse('core:legal', args=['privacy-policy']))
        self.assertEqual(response.status_code, 200)

    def test_unknown_legal_page_returns_not_found(self):
        response = self.client.get(reverse('core:legal', args=['unknown']))
        self.assertEqual(response.status_code, 404)

    def test_portfolio_uses_database_project_records(self):
        project = PortfolioProject.objects.create(
            title='Customer Portal',
            slug='customer-portal',
            category='Applications',
            short_description='A custom customer portal.',
            overview='A project overview.',
        )

        response = self.client.get(reverse('core:portfolio'))
        detail_response = self.client.get(
            reverse('core:portfolio_detail', args=[project.slug]),
        )

        self.assertContains(response, project.title)
        self.assertContains(detail_response, project.overview)

    def test_staff_dashboard_requires_staff_access(self):
        response = self.client.get(reverse('core:staff_dashboard'))

        self.assertRedirects(
            response,
            f'{reverse("accounts:login")}?next={reverse("core:staff_dashboard")}',
        )

    def test_staff_dashboard_shows_live_operational_counts(self):
        staff_user = User.objects.create_superuser(
            username='staff',
            email='staff@example.com',
            password='test-password',
        )
        project = ProjectRequest.objects.create(
            customer_name='Dashboard Customer',
            email='dashboard@example.com',
            phone='+254700000000',
            project_type='Corporate website',
            description='Build a customer website.',
            budget_estimate='KES 100,000',
            preferred_timeline='8 weeks',
        )
        order = Order.objects.create(
            user=staff_user,
            subtotal='50.00',
            total='50.00',
            customer_email=staff_user.email,
        )
        Payment.objects.create(
            order=order,
            method=Payment.Method.MPESA,
            amount='50.00',
        )
        self.client.force_login(staff_user)

        response = self.client.get(reverse('core:staff_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-dashboard-theme="light"')
        self.assertContains(response, 'data-dashboard-theme-toggle')
        self.assertEqual(response.context['project_count'], 1)
        self.assertEqual(response.context['active_project_count'], 1)
        self.assertEqual(response.context['order_count'], 1)
        self.assertEqual(response.context['pending_order_count'], 1)
        self.assertEqual(response.context['pending_payment_count'], 1)
        self.assertEqual(response.context['filtered_order_count'], 1)
        self.assertEqual(response.context['filtered_project_count'], 1)
        self.assertEqual(len(response.context['chart_points']), 7)
        self.assertEqual(response.context['chart_points'][-1]['orders'], 1)
        self.assertEqual(response.context['chart_points'][-1]['projects'], 1)
        self.assertContains(response, project.reference_number)
        self.assertContains(response, order.order_number)

        year_to_date_response = self.client.get(
            reverse('core:staff_dashboard'),
            {'period': 'ytd'},
        )
        self.assertEqual(year_to_date_response.status_code, 200)
        self.assertEqual(
            len(year_to_date_response.context['chart_points']),
            timezone.localdate().month,
        )

    def test_staff_dashboard_denies_staff_without_dashboard_permissions(self):
        staff_user = User.objects.create_user(
            username='limited-staff',
            password='test-password',
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.get(reverse('core:staff_dashboard'))

        self.assertEqual(response.status_code, 403)

    def test_staff_pages_deny_customers_and_unprivileged_staff(self):
        staff_user = User.objects.create_user(
            username='limited-staff',
            password='test-password',
            is_staff=True,
        )
        self.client.force_login(staff_user)

        for route_name in (
            'core:staff_customers',
            'core:staff_products',
            'core:staff_portfolio',
            'core:staff_categories',
            'core:staff_team',
        ):
            with self.subTest(route_name=route_name):
                response = self.client.get(reverse(route_name))
                self.assertEqual(response.status_code, 403)

    def test_staff_order_status_uses_validated_transition_and_audit(self):
        staff_user = User.objects.create_user(
            username='orders-staff',
            password='test-password',
            is_staff=True,
        )
        permission = Permission.objects.get(
            content_type__app_label='orders',
            codename='change_order',
        )
        staff_user.user_permissions.add(permission)
        order = Order.objects.create(
            user=staff_user,
            subtotal='50.00',
            total='50.00',
            customer_email=staff_user.email or 'staff@example.com',
        )
        self.client.force_login(staff_user)

        response = self.client.post(
            reverse('core:staff_order_detail', args=[order.order_number]),
            {'status': Order.Status.PAID},
        )

        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertIsNotNone(order.paid_at)
        history = order.status_history.get()
        self.assertEqual(history.actor, staff_user)

        self.client.post(
            reverse('core:staff_order_detail', args=[order.order_number]),
            {'status': Order.Status.CANCELLED},
        )
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertEqual(order.status_history.count(), 1)

    def test_staff_with_dashboard_permissions_can_open_staff_workspace(self):
        staff_user = User.objects.create_user(
            username='operations-staff',
            password='test-password',
            is_staff=True,
        )
        permissions = Permission.objects.filter(
            content_type__app_label__in=('projects', 'orders', 'payments'),
            codename__in=(
                'change_projectrequest',
                'change_order',
                'view_payment',
            ),
        )
        staff_user.user_permissions.add(*permissions)
        self.client.force_login(staff_user)

        response = self.client.get(reverse('core:staff_dashboard'))

        self.assertEqual(response.status_code, 200)
