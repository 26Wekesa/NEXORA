from django.test import TestCase
from django.urls import reverse

from apps.products.models import Product, ProductCategory

from .models import Cart, CartItem


class CartTests(TestCase):
    def test_add_to_cart_creates_session_cart(self):
        product = self.create_product()

        response = self.client.post(
            reverse('cart:add', args=[product.pk]),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(Cart.objects.filter(session_key=self.client.session.session_key).exists())
        self.assertTrue(response.json()['success'])

    def test_external_next_url_falls_back_to_product_details(self):
        product = self.create_product()

        response = self.client.post(
            reverse('cart:add', args=[product.pk]),
            {'next': 'https://evil.example/'},
        )

        self.assertRedirects(
            response,
            reverse('products:product_detail', args=[product.slug]),
            fetch_redirect_response=False,
        )

    def test_viewing_anonymous_cart_does_not_create_database_cart(self):
        response = self.client.get(reverse('cart:cart'))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Cart.objects.exists())

    def test_cart_item_can_be_updated_and_removed(self):
        product = self.create_product()
        self.client.post(reverse('cart:add', args=[product.pk]))
        cart = Cart.objects.get(session_key=self.client.session.session_key)
        item = cart.items.get(product=product)

        response = self.client.post(
            reverse('cart:update', args=[item.pk]),
            {'quantity': '3'},
        )
        item.refresh_from_db()
        self.assertRedirects(response, reverse('cart:cart'))
        self.assertEqual(item.quantity, 3)

        response = self.client.post(reverse('cart:remove', args=[item.pk]))
        self.assertRedirects(response, reverse('cart:cart'))
        self.assertFalse(CartItem.objects.filter(pk=item.pk).exists())

    def test_add_to_cart_caps_product_quantity(self):
        product = self.create_product()
        self.client.post(reverse('cart:add', args=[product.pk]))
        cart = Cart.objects.get(session_key=self.client.session.session_key)
        item = cart.items.get(product=product)
        item.quantity = 99
        item.save(update_fields=['quantity'])

        response = self.client.post(
            reverse('cart:add', args=[product.pk]),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        item.refresh_from_db()
        self.assertFalse(response.json()['success'])
        self.assertEqual(item.quantity, 99)

    @staticmethod
    def create_product():
        category = ProductCategory.objects.create(name='UI Kits', slug='ui-kits')
        return Product.objects.create(
            title='Dashboard Kit',
            slug='dashboard-kit',
            category=category,
            short_description='Reusable interface components',
            description='A dashboard UI kit.',
            price='29.00',
        )
