"""Просмотры: не чаще раза в час на посетителя, свои не считаются, сортировка «Популярные»."""

from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase

from catalog.models import Category, Product
from server.test_utils import auth_client, create_user

LOCMEM = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}


@override_settings(CACHES=LOCMEM)
class ViewsCountTests(APITestCase):

    def setUp(self):
        cache.clear()
        self.shop = create_user('shop', account_type='shop')
        category = Category.objects.create(name='Электроника')
        self.product = Product.objects.create(owner=self.shop, category=category, title='Телефон', description='x', price=10)
        self.other = Product.objects.create(owner=self.shop, category=category, title='Чехол', description='x', price=5)
        self.url = f'/api/products/{self.product.id}/view/'

    def test_view_is_counted(self):
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['views_count'], 1)

    def test_same_visitor_counted_once_per_hour(self):
        for _ in range(5):
            self.client.post(self.url)
        self.product.refresh_from_db()
        self.assertEqual(self.product.views_count, 1)

    def test_different_users_counted(self):
        auth_client(create_user('a')).post(self.url)
        auth_client(create_user('b')).post(self.url)
        self.product.refresh_from_db()
        self.assertEqual(self.product.views_count, 2)

    def test_owner_views_not_counted(self):
        auth_client(self.shop).post(self.url)
        self.product.refresh_from_db()
        self.assertEqual(self.product.views_count, 0)

    def test_views_not_writable(self):
        auth_client(self.shop).patch(f'/api/products/{self.product.id}/', {'views_count': 999}, format='json')
        self.product.refresh_from_db()
        self.assertEqual(self.product.views_count, 0)

    def test_popular_ordering(self):
        Product.objects.filter(pk=self.other.pk).update(views_count=50)
        Product.objects.filter(pk=self.product.pk).update(views_count=10)
        titles = [p['title'] for p in self.client.get('/api/products/?ordering=-views_count').data['results']]
        self.assertEqual(titles, ['Чехол', 'Телефон'])
