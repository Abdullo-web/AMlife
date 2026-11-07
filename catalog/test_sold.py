"""Статус «Продано»: товар скрыт из каталога и поиска, но не удалён."""

from rest_framework.test import APITestCase

from catalog.models import Category, Product
from server.test_utils import auth_client, create_user


class SoldTests(APITestCase):

    def setUp(self):
        self.shop = create_user('shop', account_type='shop')
        self.category = Category.objects.create(name='Электроника')
        self.product = Product.objects.create(owner=self.shop, category=self.category, title='Телефон', description='x', price=10)
        Product.objects.create(owner=self.shop, category=self.category, title='Чехол', description='x', price=5)

    def titles(self, url):
        return [p['title'] for p in self.client.get(url).data['results']]

    def test_owner_marks_sold(self):
        response = auth_client(self.shop).patch(f'/api/products/{self.product.id}/', {'is_sold': True}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['is_sold'])
        self.assertIsNotNone(response.data['sold_at'])

    def test_sold_hidden_from_lists_and_search(self):
        auth_client(self.shop).patch(f'/api/products/{self.product.id}/', {'is_sold': True}, format='json')
        self.assertEqual(self.titles('/api/products/'), ['Чехол'])
        self.assertEqual(self.titles('/api/products/?search=Телефон'), [])
        self.assertEqual(self.titles(f'/api/products/?owner={self.shop.id}'), ['Чехол'])

    def test_owner_sees_sold_with_include_sold(self):
        auth_client(self.shop).patch(f'/api/products/{self.product.id}/', {'is_sold': True}, format='json')
        self.assertEqual(
            sorted(self.titles(f'/api/products/?owner={self.shop.id}&include_sold=1')), ['Телефон', 'Чехол']
        )

    def test_sold_product_opens_by_link(self):
        auth_client(self.shop).patch(f'/api/products/{self.product.id}/', {'is_sold': True}, format='json')
        response = self.client.get(f'/api/products/{self.product.id}/')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['is_sold'])

    def test_back_on_sale(self):
        client = auth_client(self.shop)
        client.patch(f'/api/products/{self.product.id}/', {'is_sold': True}, format='json')
        response = client.patch(f'/api/products/{self.product.id}/', {'is_sold': False}, format='json')
        self.assertIsNone(response.data['sold_at'])
        self.assertIn('Телефон', self.titles('/api/products/'))

    def test_other_user_cannot_mark_sold(self):
        other = create_user('other', account_type='shop')
        response = auth_client(other).patch(f'/api/products/{self.product.id}/', {'is_sold': True}, format='json')
        self.assertEqual(response.status_code, 403)

    def test_category_count_ignores_sold(self):
        auth_client(self.shop).patch(f'/api/products/{self.product.id}/', {'is_sold': True}, format='json')
        self.assertEqual(self.client.get('/api/categories/').data[0]['products_count'], 1)
