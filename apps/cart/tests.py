from django.test import TestCase
from django.urls import reverse

from apps.products.models import Product, ProductCategory

from .models import Cart


class CartTests(TestCase):
    def test_add_to_cart_creates_session_cart(self):
        category = ProductCategory.objects.create(name='UI Kits', slug='ui-kits')
        product = Product.objects.create(
            title='Dashboard Kit',
            slug='dashboard-kit',
            category=category,
            short_description='Reusable interface components',
            description='A dashboard UI kit.',
            price='29.00',
        )

        response = self.client.post(
            reverse('cart:add', args=[product.pk]),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(Cart.objects.filter(session_key=self.client.session.session_key).exists())
