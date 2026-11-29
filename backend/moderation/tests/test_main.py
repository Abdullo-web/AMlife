"""Жалобы и блокировки."""

from asgiref.sync import async_to_sync
from django.contrib.admin.sites import AdminSite
from django.test import RequestFactory, TransactionTestCase
from rest_framework.test import APITestCase

from catalog.models import Category, Product
from chat.models import Conversation, Message
from chat.tests.test_main import WebSocketTestMixin
from moderation.admin import ReportAdmin
from moderation.models import Block, Report
from posts.models import Post
from profiles.models import Follow
from server.test_utils import auth_client, create_user, in_memory_channels


class ReportTests(APITestCase):

    def setUp(self):
        self.shop = create_user('shop', account_type='shop')
        self.fan = create_user('fan')
        category = Category.objects.create(name='Электроника')
        self.product = Product.objects.create(owner=self.shop, category=category, title='Подделка', description='x', price=10)
        self.post = Post.objects.create(author=self.shop, title='Спам', description='x')

    def report(self, client, **data):
        payload = {'type': 'product', 'id': self.product.id, 'reason': 'fraud', 'text': 'Деньги взял, товар не отдал'}
        payload.update(data)
        return client.post('/api/reports/', payload, format='json')

    def test_report_product(self):
        response = self.report(auth_client(self.fan))
        self.assertEqual(response.status_code, 201)
        report = Report.objects.get()
        self.assertEqual(report.target, self.product)
        self.assertEqual(report.status, Report.STATUS_NEW)

    def test_report_post_and_user(self):
        client = auth_client(self.fan)
        self.assertEqual(self.report(client, type='post', id=self.post.id, reason='spam').status_code, 201)
        self.assertEqual(self.report(client, type='user', id=self.shop.id, reason='offensive').status_code, 201)
        self.assertEqual(Report.objects.count(), 2)

    def test_second_report_not_duplicated(self):
        client = auth_client(self.fan)
        self.report(client)
        response = self.report(client)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Report.objects.count(), 1)

    def test_cannot_report_own(self):
        response = self.report(auth_client(self.shop))
        self.assertEqual(response.status_code, 400)
        response = self.report(auth_client(self.fan), type='user', id=self.fan.id)
        self.assertEqual(response.status_code, 400)

    def test_missing_object_and_bad_reason(self):
        client = auth_client(self.fan)
        self.assertEqual(self.report(client, id=999999).status_code, 400)
        self.assertEqual(self.report(client, reason='whatever').status_code, 400)
        self.assertEqual(self.report(client, type='order').status_code, 400)

    def test_anonymous_cannot_report(self):
        self.assertEqual(self.report(self.client).status_code, 401)

    def test_admin_actions(self):
        self.report(auth_client(self.fan))
        admin = ReportAdmin(Report, AdminSite())
        request = RequestFactory().post('/')
        request.user = create_user('boss', is_staff=True)
        request._messages = type('M', (), {'add': lambda *a, **k: None})()

        admin.deactivate_owners(request, Report.objects.all())
        self.shop.refresh_from_db()
        self.assertFalse(self.shop.is_active)
        self.assertEqual(Report.objects.get().status, Report.STATUS_RESOLVED)

        admin.delete_targets(request, Report.objects.all())
        self.assertFalse(Product.objects.filter(pk=self.product.pk).exists())


class BlockTests(APITestCase):

    def setUp(self):
        self.alice = create_user('alice')
        self.bob = create_user('bob')
        self.alice_client = auth_client(self.alice)
        self.bob_client = auth_client(self.bob)

    def block(self):
        return self.alice_client.post('/api/blocks/', {'user': self.bob.id}, format='json')

    def test_block_and_list(self):
        self.assertEqual(self.block().status_code, 201)
        self.assertEqual(self.block().status_code, 200)  # повторно — без дубля
        data = self.alice_client.get('/api/blocks/').data
        self.assertEqual(data['count'], 1)
        self.assertEqual(data['results'][0]['blocked']['username'], 'bob')

    def test_status(self):
        self.block()
        self.assertEqual(
            self.alice_client.get(f'/api/blocks/status/?user={self.bob.id}').data,
            {'blocked_by_me': True, 'blocked_me': False},
        )
        self.assertEqual(
            self.bob_client.get(f'/api/blocks/status/?user={self.alice.id}').data,
            {'blocked_by_me': False, 'blocked_me': True},
        )

    def test_cannot_block_self(self):
        response = self.alice_client.post('/api/blocks/', {'user': self.alice.id}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_blocked_cannot_start_chat_both_ways(self):
        self.block()
        for client, other in ((self.bob_client, self.alice), (self.alice_client, self.bob)):
            response = client.post('/api/chat/conversations/', {'participants': [other.id]}, format='json')
            self.assertEqual(response.status_code, 403)

    def test_blocked_cannot_send_in_existing_chat(self):
        conversation = Conversation.objects.create()
        conversation.participants.add(self.alice, self.bob)
        self.block()
        response = self.bob_client.post('/api/chat/messages/', {'conversation': conversation.id, 'text': 'Привет'}, format='json')
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Message.objects.exists())

    def test_conversation_shows_blocked(self):
        conversation = Conversation.objects.create()
        conversation.participants.add(self.alice, self.bob)
        self.block()
        mine = self.alice_client.get(f'/api/chat/conversations/{conversation.id}/').data
        theirs = self.bob_client.get(f'/api/chat/conversations/{conversation.id}/').data
        self.assertTrue(mine['blocked'] and mine['blocked_by_me'])
        self.assertTrue(theirs['blocked'])
        self.assertFalse(theirs['blocked_by_me'])

    def test_unblock_restores_chat(self):
        self.block()
        self.assertEqual(self.alice_client.delete(f'/api/blocks/{self.bob.id}/').status_code, 204)
        response = self.bob_client.post('/api/chat/conversations/', {'participants': [self.alice.id]}, format='json')
        self.assertIn(response.status_code, (200, 201))

    def test_block_removes_follows_and_forbids_new(self):
        Follow.objects.create(follower=self.alice, following=self.bob)
        Follow.objects.create(follower=self.bob, following=self.alice)
        self.block()
        self.assertFalse(Follow.objects.exists())
        response = self.bob_client.post('/api/follows/', {'following': self.alice.id}, format='json')
        self.assertEqual(response.status_code, 400)


class BlockWebSocketTests(WebSocketTestMixin, TransactionTestCase):
    channels_settings = in_memory_channels

    def test_blocked_message_rejected_over_websocket(self):
        Block.objects.create(blocker=self.alice, blocked=self.bob)
        async_to_sync(self.run_blocked)()

    async def run_blocked(self):
        bob, connected = await self.connect(self.bob)
        self.assertTrue(connected)
        await self.send(bob, type='message', text='Ты меня заблокировала?', client_id='x1')
        error = await self.receive(bob, 'error')
        self.assertIn('заблокировал', error['message'] if 'message' in error else str(error))
        await bob.disconnect()
        self.assertFalse(await self._has_messages())

    async def _has_messages(self):
        from channels.db import database_sync_to_async
        return await database_sync_to_async(Message.objects.exists)()
