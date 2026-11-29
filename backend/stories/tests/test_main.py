"""Сторис: публикация, лента по авторам, просмотры, 24 часа, удаление."""

from datetime import timedelta

from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from moderation.models import Block
from profiles.models import Follow
from server.test_utils import auth_client, create_user, make_image, temp_media
from stories.models import Story


@temp_media
class StoryTests(APITestCase):

    def setUp(self):
        self.shop = create_user('shop', account_type='shop')
        self.master = create_user('master', account_type='master')
        self.viewer = create_user('viewer')
        self.shop_api = auth_client(self.shop)
        self.viewer_api = auth_client(self.viewer)

    def publish(self, api=None, caption='Новинки!'):
        return (api or self.shop_api).post('/api/stories/', {'image': make_image('s.png'), 'caption': caption}, format='multipart')

    def test_seller_publishes(self):
        response = self.publish()
        self.assertEqual(response.status_code, 201)
        self.assertIn('/media/stories/', response.data['image'])

    def test_customer_cannot_publish(self):
        self.assertEqual(self.publish(self.viewer_api).status_code, 403)
        self.assertEqual(self.publish(self.client).status_code, 401)

    def test_feed_grouped_by_author(self):
        self.publish()
        self.publish(caption='Ещё')
        self.publish(auth_client(self.master))
        feed = self.client.get('/api/stories/').data
        self.assertEqual(len(feed), 2)
        shop_group = next(g for g in feed if g['author']['username'] == 'shop')
        self.assertEqual([s['caption'] for s in shop_group['stories']], ['Новинки!', 'Ещё'])

    def test_seen_and_order(self):
        shop_story = self.publish().data['id']
        self.publish(auth_client(self.master))
        Follow.objects.create(follower=self.viewer, following=self.master)

        feed = self.viewer_api.get('/api/stories/').data
        self.assertEqual(feed[0]['author']['username'], 'master')  # подписка — первой

        self.viewer_api.post(f'/api/stories/{shop_story}/view/')
        shop_group = next(g for g in self.viewer_api.get('/api/stories/').data if g['author']['username'] == 'shop')
        self.assertFalse(shop_group['has_unseen'])

    def test_viewers_only_for_author(self):
        story = self.publish().data['id']
        self.viewer_api.post(f'/api/stories/{story}/view/')
        self.shop_api.post(f'/api/stories/{story}/view/')  # свой просмотр не считается
        data = self.shop_api.get(f'/api/stories/{story}/viewers/').data
        self.assertEqual(data['count'], 1)
        self.assertEqual(data['results'][0]['username'], 'viewer')
        self.assertEqual(self.viewer_api.get(f'/api/stories/{story}/viewers/').status_code, 403)

    def test_expired_hidden_and_cleaned(self):
        story_id = self.publish().data['id']
        Story.objects.filter(pk=story_id).update(expires_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.client.get('/api/stories/').data, [])
        call_command('cleanup_stories', stdout=open('/dev/null', 'w'))
        self.assertFalse(Story.objects.exists())

    def test_delete_own_only(self):
        story = self.publish().data['id']
        self.assertEqual(self.viewer_api.delete(f'/api/stories/{story}/').status_code, 404)
        self.assertEqual(self.shop_api.delete(f'/api/stories/{story}/').status_code, 204)

    def test_blocked_author_hidden(self):
        self.publish()
        Block.objects.create(blocker=self.viewer, blocked=self.shop)
        self.assertEqual(self.viewer_api.get('/api/stories/').data, [])

    def test_limit(self):
        for _ in range(10):
            self.publish()
        self.assertEqual(self.publish().status_code, 400)
