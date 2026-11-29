"""Лайки и комментарии у товаров и услуг."""

from rest_framework.test import APITestCase

from catalog.models import Category, ListingComment, ListingLike, Product, Service
from server.test_utils import auth_client, create_user


class ListingSocialTests(APITestCase):

    def setUp(self):
        self.shop = create_user('shop', account_type='shop')
        self.master = create_user('master', account_type='master')
        self.fan = create_user('fan')
        self.other = create_user('other')
        category = Category.objects.create(name='Электроника')
        self.product = Product.objects.create(owner=self.shop, category=category, title='Телефон', description='x', price=10)
        self.service = Service.objects.create(owner=self.master, category=category, title='Ремонт', description='x', price=10)

    def url(self, item, action):
        kind = 'products' if isinstance(item, Product) else 'services'
        return f'/api/{kind}/{item.id}/{action}/'

    # ----- лайки -----

    def test_anonymous_sees_count(self):
        response = self.client.get(self.url(self.product, 'like'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {'likes_count': 0, 'is_liked': False, 'comments_count': 0})

    def test_anonymous_cannot_like(self):
        self.assertEqual(self.client.post(self.url(self.product, 'like')).status_code, 401)

    def test_like_and_unlike_product_and_service(self):
        client = auth_client(self.fan)
        for item in (self.product, self.service):
            response = client.post(self.url(item, 'like'))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data['likes_count'], 1)
            self.assertTrue(response.data['is_liked'])

            # Второй лайк не добавляется
            self.assertEqual(client.post(self.url(item, 'like')).data['likes_count'], 1)

            response = client.delete(self.url(item, 'like'))
            self.assertEqual(response.data['likes_count'], 0)
            self.assertFalse(response.data['is_liked'])

    def test_any_user_can_like_not_only_owner(self):
        # Права «только владелец» на объявлении не мешают ставить лайки другим
        auth_client(self.fan).post(self.url(self.product, 'like'))
        auth_client(self.other).post(self.url(self.product, 'like'))
        response = auth_client(self.fan).get(self.url(self.product, 'like'))
        self.assertEqual(response.data['likes_count'], 2)
        self.assertTrue(response.data['is_liked'])
        self.assertFalse(auth_client(self.shop).get(self.url(self.product, 'like')).data['is_liked'])

    def test_likes_of_product_and_service_do_not_mix(self):
        # Товар и услуга могут иметь одинаковый id
        auth_client(self.fan).post(self.url(self.product, 'like'))
        self.assertEqual(self.client.get(self.url(self.service, 'like')).data['likes_count'], 0)

    # ----- комментарии -----

    def test_comment_and_list(self):
        client = auth_client(self.fan)
        response = client.post(self.url(self.product, 'comments'), {'text': 'Есть доставка?'}, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['user'], 'fan')

        auth_client(self.shop).post(self.url(self.product, 'comments'), {'text': 'Да, бесплатно'}, format='json')

        response = self.client.get(self.url(self.product, 'comments'))
        self.assertEqual(response.data['count'], 2)
        self.assertEqual([c['text'] for c in response.data['results']], ['Есть доставка?', 'Да, бесплатно'])
        self.assertEqual(self.client.get(self.url(self.product, 'like')).data['comments_count'], 2)

    def test_empty_comment_rejected(self):
        response = auth_client(self.fan).post(self.url(self.product, 'comments'), {'text': '   '}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_anonymous_cannot_comment(self):
        response = self.client.post(self.url(self.product, 'comments'), {'text': 'x'}, format='json')
        self.assertEqual(response.status_code, 401)

    def test_who_can_delete_comment(self):
        comment = ListingComment.objects.create(
            user=self.fan, content_type_id=self._product_type(), object_id=self.product.id, text='x'
        )
        url = f'/api/listing-comments/{comment.id}/'

        self.assertEqual(auth_client(self.other).delete(url).status_code, 403)
        self.assertEqual(auth_client(self.shop).delete(url).status_code, 204)  # владелец объявления

        comment = ListingComment.objects.create(
            user=self.fan, content_type_id=self._product_type(), object_id=self.product.id, text='y'
        )
        self.assertEqual(auth_client(self.fan).delete(f'/api/listing-comments/{comment.id}/').status_code, 204)

    def test_deleting_product_deletes_likes_and_comments(self):
        auth_client(self.fan).post(self.url(self.product, 'like'))
        auth_client(self.fan).post(self.url(self.product, 'comments'), {'text': 'x'}, format='json')
        self.product.delete()
        self.assertFalse(ListingLike.objects.exists())
        self.assertFalse(ListingComment.objects.exists())

    def _product_type(self):
        from django.contrib.contenttypes.models import ContentType
        return ContentType.objects.get_for_model(Product).id
