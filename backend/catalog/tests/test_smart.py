"""Подсказка цены, похожие и «Вам может понравиться»."""

from django.contrib.contenttypes.models import ContentType
from rest_framework.test import APITestCase

from catalog.models import Category, Product, RecentView
from catalog.smart import RECENT_LIMIT, remember_view
from server.test_utils import auth_client, create_user


class SmartTests(APITestCase):

    def setUp(self):
        self.shop = create_user('shop', account_type='shop')
        self.phones = Category.objects.create(name='Телефоны')
        self.cars = Category.objects.create(name='Авто')

    def product(self, title, price, category=None, **extra):
        return Product.objects.create(owner=self.shop, category=category or self.phones, title=title,
                                      description='x', price=price, **extra)

    def hint(self, **params):
        query = '&'.join(f'{k}={v}' for k, v in {'kind': 'product', 'category': self.phones.id, **params}.items())
        return self.client.get(f'/api/price-hint/?{query}').data

    def test_price_hint_by_similar_titles(self):
        for price in (2000, 2200, 2500, 2400):
            self.product('iPhone 13', price)
        self.product('Чехол для iPhone', 50)
        self.product('Samsung A10', 900)
        data = self.hint(title='Продам iPhone 13 Pro')
        self.assertEqual(data['scope'], 'similar')
        self.assertEqual(data['count'], 5)  # «iPhone» есть и в чехле
        self.assertLessEqual(data['low'], data['median'])
        self.assertLessEqual(data['median'], data['high'])

    def test_price_hint_falls_back_to_category_and_needs_three(self):
        self.assertIsNone(self.hint(title='что угодно'))
        for price in (100, 200, 300):
            self.product('Разное', price)
        data = self.hint(title='Nokia')
        self.assertEqual(data['scope'], 'category')
        self.assertEqual(data['median'], 200)

    def test_price_hint_ignores_sold_and_self(self):
        items = [self.product('Телефон', p) for p in (100, 200, 300)]
        Product.objects.filter(pk=items[0].pk).update(is_sold=True)
        self.assertIsNone(self.hint(title='Телефон', exclude=items[1].id))

    def test_bad_params(self):
        self.assertEqual(self.client.get('/api/price-hint/?kind=car&category=1').status_code, 400)

    def test_similar_without_vectors_same_category(self):
        item = self.product('iPhone', 1000)
        same = self.product('Samsung', 900)
        self.product('Toyota', 100000, category=self.cars)
        titles = [p['title'] for p in self.client.get(f'/api/products/{item.id}/similar/').data]
        self.assertEqual(titles, [same.title])

    def test_recommendations_popular_for_guest(self):
        self.product('Тихий', 10, views_count=1)
        self.product('Популярный', 10, views_count=99)
        data = self.client.get('/api/recommendations/').data
        self.assertEqual(data['source'], 'popular')
        self.assertEqual(data['results'][0]['title'], 'Популярный')

    def test_recommendations_by_history(self):
        buyer = create_user('buyer')
        api = auth_client(buyer)
        seen = self.product('iPhone 13', 2000)
        self.product('Toyota Camry', 200000, category=self.cars, views_count=500)
        phone = self.product('Samsung S24', 3000)
        api.post(f'/api/products/{seen.id}/view/')

        data = api.get('/api/recommendations/?limit=1').data
        self.assertEqual(data['source'], 'personal')
        self.assertEqual(data['results'][0]['id'], phone.id)  # та же категория, хотя Toyota популярнее
        ids = [p['id'] for p in api.get('/api/recommendations/').data['results']]
        self.assertNotIn(seen.id, ids)  # уже смотрел

    def test_own_and_sold_not_recommended(self):
        mine = self.product('Мой', 10, views_count=100)
        sold = self.product('Проданный', 10, views_count=90, is_sold=True)
        ids = [p['id'] for p in auth_client(self.shop).get('/api/recommendations/').data['results']]
        self.assertNotIn(mine.id, ids)
        self.assertNotIn(sold.id, ids)

    def test_recent_views_limited(self):
        buyer = create_user('buyer')
        items = [self.product(f'Товар {i}', 10) for i in range(RECENT_LIMIT + 5)]
        for item in items:
            remember_view(buyer, item)
        self.assertEqual(RecentView.objects.filter(user=buyer).count(), RECENT_LIMIT)
        kept = set(RecentView.objects.filter(user=buyer).values_list('object_id', flat=True))
        self.assertIn(items[-1].id, kept)
        self.assertNotIn(items[0].id, kept)

    def test_owner_view_not_remembered(self):
        item = self.product('Свой', 10)
        auth_client(self.shop).post(f'/api/products/{item.id}/view/')
        self.assertFalse(RecentView.objects.filter(
            content_type=ContentType.objects.get_for_model(Product), object_id=item.id).exists())
