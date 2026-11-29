"""Статистика продавца и баннер."""

from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase

from catalog.models import Category, ListingComment, ListingDailyView, ListingLike, Product
from profiles.models import Favorite, Follow
from server.test_utils import auth_client, create_user, make_image, temp_media

LOCMEM = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}


@temp_media
@override_settings(CACHES=LOCMEM)
class SellerStatsTests(APITestCase):

    def setUp(self):
        cache.clear()
        self.shop = create_user('shop', account_type='shop')
        self.fan = create_user('fan')
        category = Category.objects.create(name='Электроника')
        self.product = Product.objects.create(owner=self.shop, category=category, title='Телефон', description='x', price=10)
        self.client_shop = auth_client(self.shop)

    def test_view_counts_per_day(self):
        self.client.post(f'/api/products/{self.product.id}/view/')
        auth_client(self.fan).post(f'/api/products/{self.product.id}/view/')
        day = ListingDailyView.objects.get()
        self.assertEqual(day.views, 2)
        self.assertEqual(day.owner, self.shop)

    def test_stats_totals_and_daily(self):
        self.client.post(f'/api/products/{self.product.id}/view/')
        product_type = ContentType.objects.get_for_model(Product)
        ListingLike.objects.create(user=self.fan, content_type=product_type, object_id=self.product.id)
        Favorite.objects.create(user=self.fan, content_type=product_type, object_id=self.product.id)
        ListingComment.objects.create(user=self.fan, content_type=product_type, object_id=self.product.id, text='?')
        ListingComment.objects.create(user=self.shop, content_type=product_type, object_id=self.product.id, text='свой')
        Follow.objects.create(follower=self.fan, following=self.shop)

        data = self.client_shop.get('/api/profiles/me/stats/?days=7').data
        self.assertEqual(data['days'], 7)
        self.assertEqual(len(data['daily']), 7)
        totals = data['totals']
        self.assertEqual(
            (totals['views'], totals['likes'], totals['favorites'], totals['comments'], totals['new_followers']),
            (1, 1, 1, 1, 1),  # свой комментарий не считается
        )
        self.assertEqual(data['daily'][-1]['views'], 1)
        self.assertEqual(data['top'][0]['title'], 'Телефон')

    def test_stats_only_mine_and_login_required(self):
        self.client.post(f'/api/products/{self.product.id}/view/')
        self.assertEqual(auth_client(self.fan).get('/api/profiles/me/stats/').data['totals']['views'], 0)
        self.assertEqual(self.client.get('/api/profiles/me/stats/').status_code, 401)

    def test_days_limited(self):
        self.assertEqual(len(self.client_shop.get('/api/profiles/me/stats/?days=1000').data['daily']), 90)

    def test_banner_upload(self):
        response = self.client_shop.patch('/api/profiles/me/', {'banner': make_image('banner.png', size=(300, 100))}, format='multipart')
        self.assertEqual(response.status_code, 200)
        self.assertIn('/media/banners/', response.data['banner'])
