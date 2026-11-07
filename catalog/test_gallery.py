"""Несколько фото у объявления: до 9 доп. фото, только владелец, файлы удаляются."""

import os

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from catalog.models import Category, ListingImage, Product, Service
from server.test_utils import auth_client, create_user, make_image, temp_media

LOCMEM = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}


@temp_media
class GalleryTests(APITestCase):

    def setUp(self):
        self.shop = create_user('shop', account_type='shop')
        self.master = create_user('master', account_type='master')
        category = Category.objects.create(name='Электроника')
        self.product = Product.objects.create(owner=self.shop, category=category, title='Телефон', description='x', price=10)
        self.service = Service.objects.create(owner=self.master, category=category, title='Ремонт', description='x', price=10)
        self.client_shop = auth_client(self.shop)

    def upload(self, client, url, count=1):
        files = [make_image(f'p{i}.png', color=('red', 'green', 'blue')[i % 3]) for i in range(count)]
        return client.post(url, {'images': files}, format='multipart')

    def test_owner_uploads_several(self):
        response = self.upload(self.client_shop, f'/api/products/{self.product.id}/images/', count=3)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.data), 3)

        detail = self.client.get(f'/api/products/{self.product.id}/').data
        self.assertEqual(len(detail['images']), 3)
        self.assertTrue(detail['images'][0]['image'].startswith('http://testserver/media/gallery/'))

    def test_list_includes_images(self):
        self.upload(self.client_shop, f'/api/products/{self.product.id}/images/', count=2)
        item = self.client.get('/api/products/').data['results'][0]
        self.assertEqual(len(item['images']), 2)

    def test_services_too(self):
        response = self.upload(auth_client(self.master), f'/api/services/{self.service.id}/images/', count=2)
        self.assertEqual(response.status_code, 201)

    def test_other_user_cannot_upload(self):
        other = create_user('other', account_type='shop')
        response = self.upload(auth_client(other), f'/api/products/{self.product.id}/images/')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.upload(self.client, f'/api/products/{self.product.id}/images/').status_code, 401)

    def test_limit_nine(self):
        self.upload(self.client_shop, f'/api/products/{self.product.id}/images/', count=8)
        response = self.upload(self.client_shop, f'/api/products/{self.product.id}/images/', count=2)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(ListingImage.objects.count(), 8)

    def test_not_an_image_rejected(self):
        fake = SimpleUploadedFile('virus.png', b'not an image', content_type='image/png')
        response = self.client_shop.post(f'/api/products/{self.product.id}/images/', {'images': [fake]}, format='multipart')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(ListingImage.objects.count(), 0)

    def test_no_files(self):
        response = self.client_shop.post(f'/api/products/{self.product.id}/images/', {}, format='multipart')
        self.assertEqual(response.status_code, 400)

    def test_delete_removes_file(self):
        images = self.upload(self.client_shop, f'/api/products/{self.product.id}/images/', count=2).data
        photo = ListingImage.objects.get(pk=images[0]['id'])
        path = photo.image.path
        self.assertTrue(os.path.exists(path))

        response = self.client_shop.delete(f'/api/products/{self.product.id}/images/{photo.id}/')
        self.assertEqual(response.status_code, 204)
        self.assertFalse(os.path.exists(path))
        self.assertEqual(ListingImage.objects.count(), 1)

    def test_other_user_cannot_delete(self):
        images = self.upload(self.client_shop, f'/api/products/{self.product.id}/images/').data
        other = create_user('other', account_type='shop')
        response = auth_client(other).delete(f'/api/products/{self.product.id}/images/{images[0]["id"]}/')
        self.assertEqual(response.status_code, 403)

    def test_photo_of_other_listing_cannot_be_deleted_via_mine(self):
        other = create_user('other', account_type='shop')
        theirs = Product.objects.create(owner=other, category=self.product.category, title='x', description='x', price=1)
        images = self.upload(auth_client(other), f'/api/products/{theirs.id}/images/').data
        response = self.client_shop.delete(f'/api/products/{self.product.id}/images/{images[0]["id"]}/')
        self.assertEqual(response.status_code, 404)

    def test_deleting_listing_deletes_gallery(self):
        self.upload(self.client_shop, f'/api/products/{self.product.id}/images/', count=2)
        self.product.delete()
        self.assertFalse(ListingImage.objects.exists())

    @override_settings(CACHES=LOCMEM, API_CACHE_SECONDS=60)
    def test_cached_detail_shows_new_photos(self):
        cache.clear()
        url = f'/api/products/{self.product.id}/'
        self.assertEqual(self.client.get(url).data['images'], [])
        self.upload(self.client_shop, f'/api/products/{self.product.id}/images/')
        self.assertEqual(len(self.client.get(url).data['images']), 1)
