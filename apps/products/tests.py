from django.test import TestCase
from django.urls import reverse

from .models import Product, ProductCategory


class StoreTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = ProductCategory.objects.create(name='Templates', slug='templates')
        cls.product = Product.objects.create(
            title='Business Template',
            slug='business-template',
            category=category,
            short_description='A responsive business template',
            description='Professional template source package.',
            price='49.00',
            is_featured=True,
        )

    def test_store_lists_active_product(self):
        response = self.client.get(reverse('products:store'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Business Template')

    def test_store_search_filters_product(self):
        response = self.client.get(reverse('products:store'), {'q': 'Business'})
        self.assertContains(response, 'Business Template')

    def test_product_detail_is_available(self):
        response = self.client.get(reverse(
            'products:product_detail',
            args=[self.product.slug],
        ))
        self.assertEqual(response.status_code, 200)

    def test_store_pagination_keeps_selected_sort(self):
        category = self.product.category
        for index in range(10):
            Product.objects.create(
                title=f'Other Product {index}',
                slug=f'other-product-{index}',
                category=category,
                short_description='A product',
                description='A product description.',
                price=str(index + 1),
            )

        response = self.client.get(
            reverse('products:store'),
            {'page': 2, 'sort': 'price-high'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '?page=1&amp;sort=price-high')
