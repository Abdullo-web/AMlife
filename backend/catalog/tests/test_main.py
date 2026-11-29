from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from server.test_utils import create_user, auth_client, make_image, temp_media
from catalog.models import Category, Product, Service


class CategoryTests(APITestCase):

    def setUp(self):
        self.admin = create_user('admin', is_staff=True)
        self.user = create_user('alice', account_type='shop')
        self.category = Category.objects.create(name='Ремонт')

    def test_categories_are_public(self):
        response = self.client.get('/api/categories/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]['name'], 'Ремонт')
        self.assertEqual(response.data[0]['products_count'], 0)

    def test_only_admin_can_create(self):
        data = {'name': 'Электрика'}
        self.assertEqual(self.client.post('/api/categories/', data).status_code, 401)
        self.assertEqual(auth_client(self.user).post('/api/categories/', data).status_code, 403)
        self.assertEqual(auth_client(self.admin).post('/api/categories/', data).status_code, 201)

    def test_only_admin_can_edit_and_delete(self):
        url = f'/api/categories/{self.category.id}/'
        self.assertEqual(auth_client(self.user).patch(url, {'name': 'X1'}).status_code, 403)
        self.assertEqual(auth_client(self.user).delete(url).status_code, 403)
        self.assertEqual(auth_client(self.admin).patch(url, {'name': 'Ремонт дома'}).status_code, 200)

    def test_cannot_delete_category_with_products(self):
        Product.objects.create(
            owner=self.user, category=self.category, title='Кран', description='d', price=10
        )
        response = auth_client(self.admin).delete(f'/api/categories/{self.category.id}/')
        self.assertEqual(response.status_code, 400)
        self.assertTrue(Category.objects.filter(id=self.category.id).exists())

    def test_admin_deletes_empty_category(self):
        response = auth_client(self.admin).delete(f'/api/categories/{self.category.id}/')
        self.assertEqual(response.status_code, 204)


@temp_media
class ProductTests(APITestCase):

    def setUp(self):
        self.shop = create_user('shop', account_type='shop')
        self.other_shop = create_user('shop2', account_type='shop')
        self.customer = create_user('alice')
        self.admin = create_user('admin', is_staff=True)
        self.category = Category.objects.create(name='Сантехника')

    def product_data(self, **data):
        payload = {
            'category': self.category.id,
            'title': 'Кран',
            'description': 'Хороший кран',
            'price': '50.00',
            'city': 'Dushanbe',
        }
        payload.update(data)
        return payload

    def create_product(self, user=None, **data):
        return Product.objects.create(
            owner=user or self.shop,
            category=self.category,
            title=data.get('title', 'Кран'),
            description='d',
            price=data.get('price', 50),
            city=data.get('city', 'Dushanbe'),
        )

    def test_create_product_with_image(self):
        data = self.product_data(image=make_image())
        response = auth_client(self.shop).post('/api/products/', data, format='multipart')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['owner'], 'shop')
        self.assertEqual(response.data['category_name'], 'Сантехника')
        self.assertIn('/media/products/', response.data['image'])
        self.assertIn('created_at', response.data)

    def test_create_product_with_json(self):
        response = auth_client(self.shop).post('/api/products/', self.product_data(), format='json')
        self.assertEqual(response.status_code, 201)

    def test_owner_cannot_be_faked(self):
        data = self.product_data(owner=self.other_shop.id)
        response = auth_client(self.shop).post('/api/products/', data, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Product.objects.get(id=response.data['id']).owner, self.shop)

    def test_only_shop_can_create(self):
        data = self.product_data()
        self.assertEqual(self.client.post('/api/products/', data).status_code, 401)
        self.assertEqual(auth_client(self.customer).post('/api/products/', data).status_code, 403)

    def test_validation(self):
        client = auth_client(self.shop)
        self.assertEqual(client.post('/api/products/', self.product_data(price='-5')).status_code, 400)
        self.assertEqual(client.post('/api/products/', self.product_data(title='   ')).status_code, 400)
        self.assertEqual(client.post('/api/products/', self.product_data(category=999)).status_code, 400)

        not_image = SimpleUploadedFile('a.txt', b'hello', 'text/plain')
        response = client.post(
            '/api/products/', self.product_data(image=not_image), format='multipart'
        )
        self.assertEqual(response.status_code, 400)

    def test_image_too_big(self):
        with patch('server.validators.MAX_IMAGE_SIZE_MB', 0):
            response = auth_client(self.shop).post(
                '/api/products/', self.product_data(image=make_image()), format='multipart'
            )
        self.assertEqual(response.status_code, 400)
        self.assertIn('image', response.data)

    def test_gif_is_rejected(self):
        response = auth_client(self.shop).post(
            '/api/products/',
            self.product_data(image=make_image('a.gif', image_format='GIF')),
            format='multipart'
        )
        self.assertEqual(response.status_code, 400)

    def test_public_list_and_detail(self):
        product = self.create_product()
        self.assertEqual(self.client.get('/api/products/').status_code, 200)

        response = self.client.get(f'/api/products/{product.id}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['title'], 'Кран')

    def test_cannot_edit_or_delete_other_product(self):
        product = self.create_product()
        client = auth_client(self.other_shop)
        url = f'/api/products/{product.id}/'

        self.assertEqual(client.patch(url, {'title': 'Взлом'}, format='json').status_code, 403)
        self.assertEqual(client.delete(url).status_code, 403)
        product.refresh_from_db()
        self.assertEqual(product.title, 'Кран')

    def test_owner_edits_and_deletes(self):
        product = self.create_product()
        client = auth_client(self.shop)
        url = f'/api/products/{product.id}/'

        response = client.patch(url, {'price': '99.90'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['price'], '99.90')

        self.assertEqual(client.delete(url).status_code, 204)
        self.assertFalse(Product.objects.filter(id=product.id).exists())

    def test_admin_can_manage_any_product(self):
        product = self.create_product()
        url = f'/api/products/{product.id}/'
        client = auth_client(self.admin)

        self.assertEqual(client.patch(url, {'title': 'Модерация'}, format='json').status_code, 200)
        self.assertEqual(client.delete(url).status_code, 204)

    def test_new_image_resets_embedding(self):
        product = self.create_product()
        product.image_embedding = [0.1, 0.2]
        product.save()

        auth_client(self.shop).patch(
            f'/api/products/{product.id}/', {'image': make_image()}, format='multipart'
        )
        product.refresh_from_db()
        self.assertIsNone(product.image_embedding)

    def test_filters(self):
        self.create_product(title='Дешёвый', price=10, city='Dushanbe')
        self.create_product(title='Дорогой', price=500, city='Khujand')
        self.create_product(user=self.other_shop, title='Средний', price=100)

        def titles(query):
            response = self.client.get('/api/products/' + query)
            self.assertEqual(response.status_code, 200)
            return sorted(item['title'] for item in response.data['results'])

        self.assertEqual(titles('?price_min=50'), ['Дорогой', 'Средний'])
        self.assertEqual(titles('?price_max=100'), ['Дешёвый', 'Средний'])
        self.assertEqual(titles('?city=khuj'), ['Дорогой'])
        self.assertEqual(titles(f'?owner={self.other_shop.id}'), ['Средний'])
        self.assertEqual(titles(f'?category={self.category.id}'), ['Дешёвый', 'Дорогой', 'Средний'])
        self.assertEqual(titles('?search=Дорог'), ['Дорогой'])

        response = self.client.get('/api/products/?ordering=price')
        prices = [item['price'] for item in response.data['results']]
        self.assertEqual(prices, ['10.00', '100.00', '500.00'])

    def test_bad_filters_return_400(self):
        for query in ['?price_min=abc', '?price_max=nan', '?category=abc', '?owner=x', '?price_min=-1']:
            response = self.client.get('/api/products/' + query)
            self.assertEqual(response.status_code, 400, query)

    def test_pagination(self):
        for number in range(25):
            self.create_product(title=f'Товар {number}')

        response = self.client.get('/api/products/')
        self.assertEqual(response.data['count'], 25)
        self.assertEqual(len(response.data['results']), 20)
        self.assertIsNotNone(response.data['next'])

        response = self.client.get('/api/products/?page=2')
        self.assertEqual(len(response.data['results']), 5)

        response = self.client.get('/api/products/?page_size=5')
        self.assertEqual(len(response.data['results']), 5)


@temp_media
class ServiceTests(APITestCase):

    def setUp(self):
        self.master = create_user('master', account_type='master')
        self.other_master = create_user('master2', account_type='master')
        self.shop = create_user('shop', account_type='shop')
        self.category = Category.objects.create(name='Ремонт')

    def service_data(self, **data):
        payload = {
            'category': self.category.id,
            'title': 'Сантехник',
            'description': 'Чиню краны',
            'city': 'Dushanbe',
        }
        payload.update(data)
        return payload

    def test_master_creates_service_without_price(self):
        response = auth_client(self.master).post(
            '/api/services/', self.service_data(image=make_image()), format='multipart'
        )
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(response.data['price'])
        self.assertEqual(response.data['owner_id'], self.master.id)

    def test_only_master_can_create(self):
        response = auth_client(self.shop).post('/api/services/', self.service_data(), format='json')
        self.assertEqual(response.status_code, 403)

    def test_negative_price(self):
        response = auth_client(self.master).post(
            '/api/services/', self.service_data(price='-1'), format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_cannot_edit_other_service(self):
        service = Service.objects.create(
            owner=self.master, category=self.category, title='Сантехник', description='d'
        )
        url = f'/api/services/{service.id}/'
        client = auth_client(self.other_master)
        self.assertEqual(client.patch(url, {'title': 'Взлом'}, format='json').status_code, 403)
        self.assertEqual(client.delete(url).status_code, 403)
        self.assertEqual(auth_client(self.master).delete(url).status_code, 204)

    def test_filters(self):
        Service.objects.create(
            owner=self.master, category=self.category, title='Дешёвый', description='d', price=10
        )
        Service.objects.create(
            owner=self.other_master, category=self.category, title='Дорогой', description='d', price=900
        )
        response = self.client.get('/api/services/?price_min=100')
        self.assertEqual([s['title'] for s in response.data['results']], ['Дорогой'])

        response = self.client.get(f'/api/services/?owner={self.master.id}')
        self.assertEqual([s['title'] for s in response.data['results']], ['Дешёвый'])
