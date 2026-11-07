"""
Тесты того, что держит нагрузку: кеш ответов, защита от ботов,
работа без Redis, векторы поиска по фото в памяти.
"""

from unittest import mock

import numpy as np
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle

from accounts.models import User
from catalog import image_search
from catalog.models import Category, ImageEmbeddingModel, Product

LOCMEM = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}


def make_shop(username='shop', phone='+992900000010'):
    user = User.objects.create_user(username=username, password='pass12345', phone_number=phone)
    user.profile.account_type = 'shop'
    user.profile.save()
    return user


@override_settings(CACHES=LOCMEM, API_CACHE_SECONDS=60)
class ApiCacheTests(TestCase):

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.owner = make_shop()
        self.category = Category.objects.create(name='Электроника')

    def test_second_request_comes_from_cache(self):
        Product.objects.create(owner=self.owner, category=self.category, title='Телефон', description='x', price=10)

        first = self.client.get('/api/products/')
        second = self.client.get('/api/products/')

        self.assertEqual(first['X-Cache'], 'MISS')
        self.assertEqual(second['X-Cache'], 'HIT')
        self.assertEqual(first.json(), second.json())

    def test_cache_does_not_hit_database(self):
        Product.objects.create(owner=self.owner, category=self.category, title='Телефон', description='x', price=10)
        self.client.get('/api/products/')

        with self.assertNumQueries(0):
            response = self.client.get('/api/products/')
        self.assertEqual(response['X-Cache'], 'HIT')

    def test_new_product_resets_cache(self):
        self.assertEqual(self.client.get('/api/products/').json()['count'], 0)

        Product.objects.create(owner=self.owner, category=self.category, title='Новый', description='x', price=10)

        response = self.client.get('/api/products/')
        self.assertEqual(response['X-Cache'], 'MISS')
        self.assertEqual(response.json()['count'], 1)

    def test_changed_and_deleted_product_resets_cache(self):
        product = Product.objects.create(owner=self.owner, category=self.category, title='Старое', description='x', price=10)
        self.client.get(f'/api/products/{product.id}/')

        product.title = 'Новое'
        product.save()
        self.assertEqual(self.client.get(f'/api/products/{product.id}/').json()['title'], 'Новое')

        product.delete()
        self.assertEqual(self.client.get(f'/api/products/{product.id}/').status_code, 404)

    def test_category_counts_update(self):
        self.assertEqual(self.client.get('/api/categories/').json()[0]['products_count'], 0)
        Product.objects.create(owner=self.owner, category=self.category, title='Телефон', description='x', price=10)
        self.assertEqual(self.client.get('/api/categories/').json()[0]['products_count'], 1)

    def test_renamed_owner_resets_cache(self):
        product = Product.objects.create(owner=self.owner, category=self.category, title='Телефон', description='x', price=10)
        self.client.get(f'/api/products/{product.id}/')

        self.owner.username = 'newname'
        self.owner.save()

        self.assertEqual(self.client.get(f'/api/products/{product.id}/').json()['owner'], 'newname')

    def test_login_does_not_reset_cache(self):
        self.client.get('/api/products/')
        self.client.post('/api/accounts/login/', {'username': 'shop', 'password': 'pass12345'}, format='json')
        self.assertEqual(self.client.get('/api/products/')['X-Cache'], 'HIT')

    def test_different_filters_are_cached_separately(self):
        other = Category.objects.create(name='Одежда')
        Product.objects.create(owner=self.owner, category=self.category, title='Телефон', description='x', price=10)
        Product.objects.create(owner=self.owner, category=other, title='Куртка', description='x', price=10)

        self.client.get(f'/api/products/?category={self.category.id}')
        response = self.client.get(f'/api/products/?category={other.id}')

        self.assertEqual(response['X-Cache'], 'MISS')
        self.assertEqual([p['title'] for p in response.json()['results']], ['Куртка'])

    def test_errors_are_not_cached(self):
        self.assertEqual(self.client.get('/api/products/999999/').status_code, 404)
        response = self.client.get('/api/products/999999/')
        self.assertEqual(response.status_code, 404)
        self.assertNotEqual(response.get('X-Cache'), 'HIT')


@override_settings(CACHES=LOCMEM)
class ThrottleTests(TestCase):

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_login_is_limited(self):
        rates = dict(SimpleRateThrottle.THROTTLE_RATES, auth='3/min')
        with mock.patch.object(SimpleRateThrottle, 'THROTTLE_RATES', rates):
            codes = [
                self.client.post('/api/accounts/login/', {'username': 'x', 'password': 'y'}, format='json').status_code
                for _ in range(4)
            ]
        self.assertEqual(codes[:3], [401, 401, 401])
        self.assertEqual(codes[3], 429)

    def test_anonymous_flood_is_limited(self):
        rates = dict(SimpleRateThrottle.THROTTLE_RATES, anon='5/min')
        with mock.patch.object(SimpleRateThrottle, 'THROTTLE_RATES', rates):
            codes = [self.client.get('/api/categories/').status_code for _ in range(6)]
        self.assertEqual(codes[:5], [200] * 5)
        self.assertEqual(codes[5], 429)


@override_settings(CACHES={'default': {
    'BACKEND': 'server.cache_backend.SafeRedisCache',
    # Порт, на котором Redis точно нет
    'LOCATION': 'redis://127.0.0.1:1/0',
    'OPTIONS': {'socket_connect_timeout': 0.2, 'socket_timeout': 0.2},
}})
class WithoutRedisTests(TestCase):

    def test_site_works_without_redis(self):
        client = APIClient()
        self.assertEqual(client.get('/api/categories/').status_code, 200)
        self.assertEqual(client.get('/api/products/').status_code, 200)

    def test_cache_methods_do_not_raise(self):
        self.assertIsNone(cache.get('x'))
        self.assertEqual(cache.get('x', 'default'), 'default')
        cache.set('x', 1)
        self.assertFalse(cache.add('x', 1))
        self.assertEqual(cache.get_many(['x']), {})


@override_settings(CACHES=LOCMEM, IMAGE_SEARCH_CACHE_SECONDS=600)
class ImageVectorsTests(TestCase):

    def setUp(self):
        cache.clear()
        image_search._vectors.clear()
        owner = make_shop()
        category = Category.objects.create(name='Электроника')
        self.products = []
        for i, vector in enumerate([[1.0, 0.0], [0.0, 1.0], [0.6, 0.8]]):
            product = Product.objects.create(owner=owner, category=category, title=f'P{i}', description='x', price=1)
            Product.objects.filter(pk=product.pk).update(
                image_embedding=vector + [0.0] * 510,
                embedding_status=ImageEmbeddingModel.EMBEDDING_READY,
            )
            self.products.append(product)
        image_search.bump_vectors()

    def search(self, vector, limit=20):
        query = np.array(vector + [0.0] * 510, dtype=np.float32)
        with mock.patch.object(image_search, 'get_image_embedding', return_value=query):
            return image_search.search_similar_images(None, limit=limit, object_type='product')

    def test_best_match_first(self):
        results = self.search([1.0, 0.0])['results']
        self.assertEqual([r['title'] for r in results], ['P0', 'P2', 'P1'])
        self.assertEqual(results[0]['similarity'], 1.0)

    def test_limit(self):
        self.assertEqual(len(self.search([1.0, 0.0], limit=1)['results']), 1)

    def test_vectors_are_reused(self):
        self.search([1.0, 0.0])
        # Векторы уже в памяти: из базы — только счётчики и найденные объекты
        with self.assertNumQueries(2):
            self.search([1.0, 0.0])

    def test_deleted_product_disappears(self):
        self.search([1.0, 0.0])
        self.products[0].delete()
        titles = [r['title'] for r in self.search([1.0, 0.0])['results']]
        self.assertNotIn('P0', titles)

    def test_new_vector_is_found(self):
        self.search([1.0, 0.0])
        new = self.products[1]
        Product.objects.filter(pk=new.pk).update(image_embedding=[1.0] + [0.0] * 511)
        image_search.bump_vectors()
        self.assertEqual(self.search([1.0, 0.0])['results'][0]['similarity'], 1.0)
        self.assertIn(self.search([1.0, 0.0])['results'][0]['title'], ['P0', 'P1'])
