"""Сохранённые поиски и уведомления о снижении цены."""

from decimal import Decimal
from unittest import mock

from django.contrib.contenttypes.models import ContentType
from rest_framework.test import APITestCase

from catalog import saved_search
from catalog.models import Category, Product, SavedSearch, Service
from notifications.models import Notification
from profiles.models import Favorite
from server.test_utils import auth_client, create_user


def run_now(model_label, object_id):
    return saved_search.notify_saved_searches(model_label, object_id)


@mock.patch.object(saved_search.check_saved_searches, 'delay', side_effect=run_now)
class SavedSearchTests(APITestCase):

    def setUp(self):
        self.shop = create_user('shop', account_type='shop')
        self.buyer = create_user('buyer')
        self.phones = Category.objects.create(name='Телефоны')
        self.cars = Category.objects.create(name='Авто')
        self.client_buyer = auth_client(self.buyer)

    def save_search(self, **data):
        return self.client_buyer.post('/api/saved-searches/', {'kind': 'product', **data}, format='json')

    def publish(self, title='iPhone 15 Pro', price=4500, category=None, city='Dushanbe', model=Product, owner=None):
        with self.captureOnCommitCallbacks(execute=True):
            return model.objects.create(
                owner=owner or self.shop, category=category or self.phones, title=title,
                description='Новый, гарантия', price=price, city=city,
            )

    def found(self):
        return Notification.objects.filter(recipient=self.buyer, verb='saved_search')

    def test_match_by_words_and_price(self, _):
        response = self.save_search(query='iphone', price_max=5000)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['label'], 'iphone · до 5 000 сом.')

        item = self.publish()
        self.assertEqual(self.found().count(), 1)
        notification = self.found().get()
        self.assertEqual(notification.url, f'/products/{item.id}')
        self.assertIn('iPhone 15 Pro', notification.text)

    def test_no_match(self, _):
        self.save_search(query='iphone', price_max=5000)
        self.publish(price=9000)                 # дороже
        self.publish(title='Samsung Galaxy')     # не те слова
        self.assertEqual(self.found().count(), 0)

    def test_category_and_city(self, _):
        self.save_search(category=self.phones.id, city='khujand')
        self.publish(city='Dushanbe')
        self.publish(category=self.cars, city='Khujand')
        self.assertEqual(self.found().count(), 0)
        self.publish(city='Khujand')
        self.assertEqual(self.found().count(), 1)

    def test_services_kind(self, _):
        self.save_search(kind='service', query='ремонт')
        self.publish(title='Ремонт телефонов', model=Service, owner=create_user('master', account_type='master'))
        self.publish(title='Ремонт не тот — это товар')
        self.assertEqual(self.found().count(), 1)

    def test_own_listing_not_notified(self, _):
        self.client_shop = auth_client(self.shop)
        self.client_shop.post('/api/saved-searches/', {'kind': 'product', 'query': 'iphone'}, format='json')
        self.publish()
        self.assertFalse(Notification.objects.filter(recipient=self.shop, verb='saved_search').exists())

    def test_two_matching_searches_one_notification(self, _):
        self.save_search(query='iphone')
        self.save_search(query='pro')
        self.publish()
        self.assertEqual(self.found().count(), 1)

    def test_celery_down_still_notifies(self, delay):
        delay.side_effect = ConnectionError('нет Redis')
        self.save_search(query='iphone')
        self.publish()
        self.assertEqual(self.found().count(), 1)

    def test_validation_and_limit(self, _):
        self.assertEqual(self.save_search().status_code, 400)  # пустой поиск
        self.assertEqual(self.save_search(query='x', price_min=100, price_max=10).status_code, 400)
        for i in range(20):
            self.save_search(query=f'слово{i}')
        self.assertEqual(self.save_search(query='лишний').status_code, 400)

    def test_list_and_delete_only_mine(self, _):
        search_id = self.save_search(query='iphone').data['id']
        self.assertEqual(self.client_buyer.get('/api/saved-searches/').data['count'], 1)
        self.assertEqual(auth_client(self.shop).delete(f'/api/saved-searches/{search_id}/').status_code, 404)
        self.assertEqual(self.client_buyer.delete(f'/api/saved-searches/{search_id}/').status_code, 204)
        self.assertFalse(SavedSearch.objects.exists())


class PriceDropTests(APITestCase):

    def setUp(self):
        self.shop = create_user('shop', account_type='shop')
        self.fan = create_user('fan')
        self.product = Product.objects.create(
            owner=self.shop, category=Category.objects.create(name='Телефоны'),
            title='iPhone', description='x', price=Decimal('3000.00'),
        )
        Favorite.objects.create(user=self.fan, content_type=ContentType.objects.get_for_model(Product), object_id=self.product.id)

    def change_price(self, price):
        with self.captureOnCommitCallbacks(execute=True):
            response = auth_client(self.shop).patch(f'/api/products/{self.product.id}/', {'price': price}, format='json')
        self.assertEqual(response.status_code, 200)

    def drops(self):
        return Notification.objects.filter(recipient=self.fan, verb='price_drop')

    def test_price_drop_notifies_favorites(self):
        self.change_price('2500')
        self.assertEqual(self.drops().count(), 1)
        self.assertEqual(self.drops().get().text, 'iPhone: было 3 000, стало 2 500 сом.')

    def test_price_up_or_same_no_notification(self):
        self.change_price('3500')
        self.change_price('3500')
        self.assertEqual(self.drops().count(), 0)

    def test_each_new_drop_notifies(self):
        self.change_price('2500')
        self.change_price('2000')
        self.assertEqual(self.drops().count(), 2)

    def test_sold_product_no_notification(self):
        Product.objects.filter(pk=self.product.pk).update(is_sold=True)
        self.change_price('100')
        self.assertEqual(self.drops().count(), 0)
