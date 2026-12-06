from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from apps.cart.models import Cart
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

        response = self.client.post(reverse('orders:checkout'), {
            'phone': '+254725371365',
            'payment_method': 'mpesa',
        })

        self.assertEqual(response.status_code, 302)
        order = Order.objects.get(user=self.user)
        self.assertEqual(order.total, 150)
        self.assertEqual(order.items.get().unit_price, 75)
        self.assertEqual(order.items.get().quantity, 2)
