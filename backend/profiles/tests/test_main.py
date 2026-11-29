from rest_framework.test import APITestCase

from catalog.models import Category, Product, Service
from posts.models import Post
from server.test_utils import create_user, auth_client, make_image, temp_media
from profiles.models import Favorite


@temp_media
class ProfileTests(APITestCase):

    def setUp(self):
        self.alice = create_user('alice', account_type='master')
        self.bob = create_user('bob')

    def test_profiles_are_public(self):
        response = self.client.get('/api/profiles/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 2)

    def test_phone_hidden_from_other_users(self):
        url = f'/api/profiles/{self.alice.profile.id}/'

        self.assertIsNone(self.client.get(url).data['phone_number'])
        self.assertIsNone(auth_client(self.bob).get(url).data['phone_number'])
        self.assertEqual(
            auth_client(self.alice).get(url).data['phone_number'],
            self.alice.phone_number
        )

    def test_my_profile(self):
        response = auth_client(self.alice).get('/api/profiles/me/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['username'], 'alice')

        self.assertEqual(self.client.get('/api/profiles/me/').status_code, 401)

    def test_edit_my_profile_with_avatar(self):
        response = auth_client(self.alice).patch(
            '/api/profiles/me/',
            {'bio': 'Сантехник', 'avatar': make_image()},
            format='multipart'
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['bio'], 'Сантехник')
        self.assertTrue(response.data['avatar'].startswith('http://testserver/media/avatars/'))

    def test_avatar_must_be_image(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        response = auth_client(self.alice).patch(
            '/api/profiles/me/',
            {'avatar': SimpleUploadedFile('a.txt', b'hello', 'text/plain')},
            format='multipart'
        )
        self.assertEqual(response.status_code, 400)

    def test_cannot_edit_other_profile(self):
        response = auth_client(self.bob).patch(
            f'/api/profiles/{self.alice.profile.id}/', {'bio': 'взлом'}, format='json'
        )
        self.assertEqual(response.status_code, 403)

    def test_cannot_create_or_delete_profile(self):
        client = auth_client(self.alice)
        self.assertEqual(client.post('/api/profiles/', {'full_name': 'x'}).status_code, 405)
        self.assertEqual(
            client.delete(f'/api/profiles/{self.alice.profile.id}/').status_code, 405
        )

    def test_filter_by_user(self):
        response = self.client.get(f'/api/profiles/?user={self.bob.id}')
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['username'], 'bob')
        self.assertEqual(self.client.get('/api/profiles/?user=abc').status_code, 400)

    def test_filter_by_account_type(self):
        response = self.client.get('/api/profiles/?account_type=master')
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['username'], 'alice')


class FollowTests(APITestCase):

    def setUp(self):
        self.alice = create_user('alice')
        self.bob = create_user('bob')
        self.carl = create_user('carl')

    def test_follow_and_unfollow(self):
        client = auth_client(self.bob)

        response = client.post('/api/follows/', {'following': self.alice.id}, format='json')
        self.assertEqual(response.status_code, 201)
        follow_id = response.data['id']

        # Подписчики профиля
        profile = self.client.get(f'/api/profiles/{self.alice.profile.id}/').data
        self.assertEqual(profile['followers_count'], 1)

        response = self.client.get(f'/api/follows/?following={self.alice.id}')
        self.assertEqual(response.data['count'], 1)

        # Чужую подписку удалить нельзя
        self.assertEqual(auth_client(self.carl).delete(f'/api/follows/{follow_id}/').status_code, 403)

        self.assertEqual(client.delete(f'/api/follows/{follow_id}/').status_code, 204)

    def test_follow_twice(self):
        client = auth_client(self.bob)
        client.post('/api/follows/', {'following': self.alice.id}, format='json')
        response = client.post('/api/follows/', {'following': self.alice.id}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_follow_myself(self):
        response = auth_client(self.bob).post(
            '/api/follows/', {'following': self.bob.id}, format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_follower_cannot_be_faked(self):
        auth_client(self.bob).post(
            '/api/follows/', {'following': self.alice.id, 'follower': self.carl.id}, format='json'
        )
        response = self.client.get(f'/api/follows/?follower={self.carl.id}')
        self.assertEqual(response.data['count'], 0)


@temp_media
class FavoriteTests(APITestCase):

    def setUp(self):
        self.shop = create_user('shop', account_type='shop')
        self.master = create_user('master', account_type='master')
        self.alice = create_user('alice')
        self.bob = create_user('bob')

        category = Category.objects.create(name='Ремонт')
        self.product = Product.objects.create(
            owner=self.shop, category=category, title='Кран', description='d', price=50
        )
        self.service = Service.objects.create(
            owner=self.master, category=category, title='Сантехник', description='d'
        )
        self.post = Post.objects.create(author=self.shop, title='Пост', description='d')

    def add(self, client, content_type, object_id):
        return client.post(
            '/api/favorites/',
            {'content_type': content_type, 'object_id': object_id},
            format='json'
        )

    def test_add_product_service_post(self):
        client = auth_client(self.alice)

        self.assertEqual(self.add(client, 'product', self.product.id).status_code, 201)
        self.assertEqual(self.add(client, 'service', self.service.id).status_code, 201)
        self.assertEqual(self.add(client, 'post', self.post.id).status_code, 201)

        response = client.get('/api/favorites/')
        self.assertEqual(response.data['count'], 3)

        response = client.get('/api/favorites/?type=product')
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['item']['title'], 'Кран')

    def test_add_twice(self):
        client = auth_client(self.alice)
        self.add(client, 'product', self.product.id)
        self.assertEqual(self.add(client, 'product', self.product.id).status_code, 400)

    def test_add_wrong_type_or_missing_object(self):
        client = auth_client(self.alice)
        self.assertEqual(self.add(client, 'user', self.bob.id).status_code, 400)
        self.assertEqual(self.add(client, 'product', 99999).status_code, 400)

    def test_favorites_are_private(self):
        response = self.add(auth_client(self.alice), 'product', self.product.id)
        favorite_id = response.data['id']

        bob = auth_client(self.bob)
        self.assertEqual(bob.get('/api/favorites/').data['count'], 0)
        self.assertEqual(bob.delete(f'/api/favorites/{favorite_id}/').status_code, 404)
        self.assertEqual(self.client.get('/api/favorites/').status_code, 401)

    def test_remove_from_favorites(self):
        client = auth_client(self.alice)
        favorite_id = self.add(client, 'product', self.product.id).data['id']
        self.assertEqual(client.delete(f'/api/favorites/{favorite_id}/').status_code, 204)

    def test_deleted_product_disappears_from_favorites(self):
        self.add(auth_client(self.alice), 'product', self.product.id)
        self.product.delete()
        self.assertEqual(Favorite.objects.count(), 0)


class ReviewTests(APITestCase):

    def setUp(self):
        self.master = create_user('master', account_type='master')
        self.alice = create_user('alice')
        self.bob = create_user('bob')
        self.profile_id = self.master.profile.id

    def review(self, client, rating=5, **data):
        payload = {'profile': self.profile_id, 'rating': rating, 'text': 'Хорошо'}
        payload.update(data)
        return client.post('/api/reviews/', payload, format='json')

    def test_review_and_rating(self):
        self.assertEqual(self.review(auth_client(self.alice), rating=5).status_code, 201)
        self.assertEqual(self.review(auth_client(self.bob), rating=4).status_code, 201)

        profile = self.client.get(f'/api/profiles/{self.profile_id}/').data
        self.assertEqual(profile['rating'], 4.5)
        self.assertEqual(profile['reviews_count'], 2)

        response = self.client.get(f'/api/reviews/?profile={self.profile_id}')
        self.assertEqual(response.data['count'], 2)

    def test_review_twice(self):
        client = auth_client(self.alice)
        self.review(client)
        self.assertEqual(self.review(client).status_code, 400)

    def test_review_myself(self):
        self.assertEqual(self.review(auth_client(self.master)).status_code, 400)

    def test_rating_out_of_range(self):
        self.assertEqual(self.review(auth_client(self.alice), rating=9).status_code, 400)
        self.assertEqual(self.review(auth_client(self.alice), rating=0).status_code, 400)

    def test_cannot_edit_other_review(self):
        review_id = self.review(auth_client(self.alice)).data['id']
        response = auth_client(self.bob).patch(
            f'/api/reviews/{review_id}/', {'text': 'взлом'}, format='json'
        )
        self.assertEqual(response.status_code, 403)

    def test_author_can_edit_own_review(self):
        client = auth_client(self.alice)
        review_id = self.review(client).data['id']
        response = client.patch(f'/api/reviews/{review_id}/', {'rating': 3}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['rating'], 3)


class FixtureLoadTests(APITestCase):
    """Перенос данных (dumpdata → loaddata) не должен ломаться из-за автосоздания профиля."""

    def test_loaddata_with_profiles(self):
        import io
        import json
        from django.core.management import call_command
        from accounts.models import User
        from profiles.models import Profile

        create_user('alice', account_type='shop')
        out = io.StringIO()
        call_command('dumpdata', 'accounts.User', 'profiles.Profile', '--natural-foreign', stdout=out)
        data = out.getvalue()

        Profile.objects.all().delete()
        User.objects.all().delete()

        path = self.tmp_fixture(data)
        call_command('loaddata', path, verbosity=0)

        user = User.objects.get(username='alice')
        self.assertEqual(user.profile.account_type, 'shop')
        self.assertEqual(Profile.objects.count(), 1)
        self.assertTrue(json.loads(data))

    def tmp_fixture(self, data):
        import tempfile
        file = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
        file.write(data)
        file.close()
        return file.name

