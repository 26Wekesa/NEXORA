from tempfile import TemporaryDirectory

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.test import TestCase
from django.urls import reverse

from apps.cart.models import Cart
from apps.orders.models import DownloadAccess, OrderStatusHistory
from apps.payments.models import Payment
from apps.products.models import Product, ProductCategory

from .models import Order


class CommerceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='buyer',
            email='buyer@example.com',
            password='Strong-Buyer-Password-482!',
        )
        category = ProductCategory.objects.create(name='Packages', slug='packages')
        self.product = Product.objects.create(
            title='Django Package',
            slug='django-package',
            category=category,
            short_description='Django source package',
            description='Reusable Django source package.',
            price='75.00',
        )

    def test_checkout_requires_login(self):
        response = self.client.get(reverse('orders:checkout'))
        self.assertEqual(response.status_code, 302)

    def test_checkout_creates_order_and_snapshots_price(self):
        cart = Cart.objects.create(user=self.user)
        cart.items.create(product=self.product, quantity=2)
        self.client.force_login(self.user)
        checkout_page = self.client.get(reverse('orders:checkout'))

        response = self.client.post(reverse('orders:checkout'), {
            'phone': '+254725371365',
            'payment_method': 'mpesa',
            'checkout_token': checkout_page.context['checkout_token'],
        })

        self.assertEqual(response.status_code, 302)
        order = Order.objects.get(user=self.user)
        self.assertEqual(order.total, 150)
        self.assertEqual(order.items.get().unit_price, 75)
        self.assertEqual(order.items.get().quantity, 2)
        self.assertFalse(cart.items.exists())

    def test_checkout_rejects_products_deactivated_after_adding_to_cart(self):
        cart = Cart.objects.create(user=self.user)
        cart.items.create(product=self.product, quantity=1)
        self.client.force_login(self.user)
        checkout_page = self.client.get(reverse('orders:checkout'))
        self.product.is_active = False
        self.product.save(update_fields=['is_active'])

        response = self.client.post(reverse('orders:checkout'), {
            'checkout_token': checkout_page.context['checkout_token'],
        })

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Order.objects.exists())
        self.assertTrue(cart.items.exists())

    def test_checkout_submission_is_idempotent(self):
        cart = Cart.objects.create(user=self.user)
        cart.items.create(product=self.product, quantity=1)
        self.client.force_login(self.user)
        checkout_page = self.client.get(reverse('orders:checkout'))
        data = {'checkout_token': checkout_page.context['checkout_token']}

        first_response = self.client.post(reverse('orders:checkout'), data)
        second_response = self.client.post(reverse('orders:checkout'), data)

        self.assertEqual(Order.objects.filter(user=self.user).count(), 1)
        self.assertRedirects(second_response, first_response.url)

    def test_order_status_transitions_set_paid_time_and_audit_history(self):
        order = Order.objects.create(
            user=self.user,
            subtotal='75.00',
            total='75.00',
            customer_email=self.user.email,
        )

        self.assertTrue(order.transition_to(Order.Status.PAID, actor=self.user))
        order.refresh_from_db()
        self.assertIsNotNone(order.paid_at)
        history = OrderStatusHistory.objects.get(order=order)
        self.assertEqual(history.previous_status, Order.Status.PENDING)
        self.assertEqual(history.new_status, Order.Status.PAID)
        self.assertEqual(history.actor, self.user)

        with self.assertRaises(ValidationError):
            order.transition_to(Order.Status.CANCELLED, actor=self.user)

    def test_successful_payment_grants_download_access_and_rejects_cancelled_order(self):
        order = Order.objects.create(
            user=self.user,
            subtotal='75.00',
            total='75.00',
            customer_email=self.user.email,
        )
        order.items.create(
            product=self.product,
            product_title=self.product.title,
            unit_price=self.product.price,
            quantity=1,
        )
        payment = Payment.objects.create(
            order=order,
            method=Payment.Method.MPESA,
            amount=order.total,
        )

        self.assertTrue(payment.mark_successful())
        self.assertFalse(payment.mark_successful())
        self.assertEqual(
            DownloadAccess.objects.get(order=order, product=self.product).user,
            self.user,
        )

        cancelled_order = Order.objects.create(
            user=self.user,
            subtotal='75.00',
            total='75.00',
            customer_email=self.user.email,
        )
        cancelled_order.transition_to(Order.Status.CANCELLED)
        cancelled_payment = Payment.objects.create(
            order=cancelled_order,
            method=Payment.Method.MPESA,
            amount=cancelled_order.total,
        )
        with self.assertRaises(ValidationError):
            cancelled_payment.mark_successful()

    def test_product_download_requires_paid_access_and_increments_count(self):
        order = Order.objects.create(
            user=self.user,
            subtotal='75.00',
            total='75.00',
            customer_email=self.user.email,
        )
        order.items.create(
            product=self.product,
            product_title=self.product.title,
            unit_price=self.product.price,
            quantity=1,
        )
        payment = Payment.objects.create(
            order=order,
            method=Payment.Method.MPESA,
            amount=order.total,
        )
        payment.mark_successful()

        self.client.force_login(self.user)
        storage = Product._meta.get_field('download_file').storage
        previous_location = storage._location
        previous_cached_location = storage.__dict__.pop('location', None)
        with TemporaryDirectory() as media_root:
            storage._location = media_root
            try:
                self.product.download_file.save('package.zip', ContentFile(b'package data'))
                response = self.client.get(
                    reverse('products:download', args=[self.product.pk]),
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(b''.join(response.streaming_content), b'package data')
                response.close()
                access = DownloadAccess.objects.get(order=order, product=self.product)
                self.assertEqual(access.download_count, 1)
            finally:
                storage._location = previous_location
                storage.__dict__.pop('location', None)
                if previous_cached_location is not None:
                    storage.__dict__['location'] = previous_cached_location
