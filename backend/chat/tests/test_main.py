import json
from unittest.mock import patch

from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.test import TransactionTestCase
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from server.test_utils import (
    create_user, auth_client, in_memory_channels, redis_channels, flush_test_redis,
)
from chat import presence
from chat.models import Conversation, Message


def start_conversation(user, other):
    return auth_client(user).post(
        '/api/chat/conversations/', {'participants': [other.id]}, format='json'
    )


# ---------------------------------------------------------------------------
# REST API
# ---------------------------------------------------------------------------

@in_memory_channels
class ConversationTests(APITestCase):

    def setUp(self):
        flush_test_redis()
        self.alice = create_user('alice')
        self.bob = create_user('bob')
        self.carl = create_user('carl')

    def test_start_conversation_once(self):
        response = start_conversation(self.alice, self.bob)
        self.assertEqual(response.status_code, 201)

        # Повторно (в любую сторону) возвращается та же переписка
        response_again = start_conversation(self.bob, self.alice)
        self.assertEqual(response_again.status_code, 200)
        self.assertEqual(response_again.data['id'], response.data['id'])

        ids = [p['id'] for p in response.data['participants_info']]
        self.assertEqual(sorted(ids), sorted([self.alice.id, self.bob.id]))

    def test_cannot_chat_with_myself(self):
        self.assertEqual(start_conversation(self.alice, self.alice).status_code, 400)

    def test_chat_requires_login(self):
        self.assertEqual(self.client.get('/api/chat/conversations/').status_code, 401)
        self.assertEqual(self.client.get('/api/chat/messages/').status_code, 401)
        self.assertEqual(self.client.post('/api/chat/ws-ticket/').status_code, 401)

    def test_stranger_cannot_read_write_or_mark_read(self):
        conversation_id = start_conversation(self.alice, self.bob).data['id']
        auth_client(self.alice).post(
            '/api/chat/messages/', {'conversation': conversation_id, 'text': 'Привет'}
        )

        carl = auth_client(self.carl)
        self.assertEqual(carl.get('/api/chat/conversations/').data['count'], 0)
        self.assertEqual(carl.get(f'/api/chat/messages/?conversation={conversation_id}').data['count'], 0)
        self.assertEqual(carl.get(f'/api/chat/conversations/{conversation_id}/').status_code, 404)
        self.assertEqual(carl.post(f'/api/chat/conversations/{conversation_id}/read/').status_code, 404)

        response = carl.post(
            '/api/chat/messages/', {'conversation': conversation_id, 'text': 'Я чужой'}
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Message.objects.get().is_read)

    def test_messages_with_date_and_read_status(self):
        conversation_id = start_conversation(self.alice, self.bob).data['id']
        response = auth_client(self.alice).post(
            '/api/chat/messages/', {'conversation': conversation_id, 'text': 'Привет'}
        )
        self.assertEqual(response.status_code, 201)
        self.assertIn('+05:00', response.data['created_at'])
        self.assertFalse(response.data['is_read'])

        bob = auth_client(self.bob)
        conversation = bob.get('/api/chat/conversations/').data['results'][0]
        self.assertEqual(conversation['unread_count'], 1)
        self.assertEqual(conversation['last_message']['text'], 'Привет')

        self.assertEqual(bob.post(f'/api/chat/conversations/{conversation_id}/read/').status_code, 200)
        conversation = bob.get('/api/chat/conversations/').data['results'][0]
        self.assertEqual(conversation['unread_count'], 0)

        message = bob.get(f'/api/chat/messages/?conversation={conversation_id}').data['results'][0]
        self.assertTrue(message['is_read'])

    def test_own_messages_are_not_marked_by_me(self):
        conversation_id = start_conversation(self.alice, self.bob).data['id']
        auth_client(self.alice).post('/api/chat/messages/', {'conversation': conversation_id, 'text': 'Привет'})

        auth_client(self.alice).post(f'/api/chat/conversations/{conversation_id}/read/')
        self.assertFalse(Message.objects.get().is_read)

    def test_new_message_moves_conversation_up(self):
        first_id = start_conversation(self.alice, self.bob).data['id']
        second_id = start_conversation(self.alice, self.carl).data['id']

        client = auth_client(self.alice)
        ids = [c['id'] for c in client.get('/api/chat/conversations/').data['results']]
        self.assertEqual(ids, [second_id, first_id])

        client.post('/api/chat/messages/', {'conversation': first_id, 'text': 'Привет'})
        ids = [c['id'] for c in client.get('/api/chat/conversations/').data['results']]
        self.assertEqual(ids, [first_id, second_id])

    def test_same_client_id_is_saved_once(self):
        conversation_id = start_conversation(self.alice, self.bob).data['id']
        client = auth_client(self.alice)
        data = {'conversation': conversation_id, 'text': 'Привет', 'client_id': 'abc-1'}

        with patch('chat.views.send_to_conversation') as mock_send:
            first = client.post('/api/chat/messages/', data)
            second = client.post('/api/chat/messages/', data)

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.data['id'], second.data['id'])
        self.assertEqual(Message.objects.count(), 1)
        self.assertEqual(mock_send.call_count, 1)  # разослано один раз

    def test_too_long_message(self):
        conversation_id = start_conversation(self.alice, self.bob).data['id']
        response = auth_client(self.alice).post(
            '/api/chat/messages/', {'conversation': conversation_id, 'text': 'а' * 5001}
        )
        self.assertEqual(response.status_code, 400)

    def test_rest_message_is_sent_to_websocket_group(self):
        conversation_id = start_conversation(self.alice, self.bob).data['id']

        with patch('chat.views.send_to_conversation') as mock_send:
            auth_client(self.alice).post(
                '/api/chat/messages/', {'conversation': conversation_id, 'text': 'Привет'}
            )

        conversation_arg, event = mock_send.call_args.args
        self.assertEqual(conversation_arg, conversation_id)
        self.assertEqual(event['type'], 'chat_message')
        self.assertEqual(event['message']['text'], 'Привет')

    def test_rest_works_when_redis_is_down(self):
        conversation_id = start_conversation(self.alice, self.bob).data['id']

        with patch('chat.utils.get_channel_layer', side_effect=ConnectionError('нет Redis')):
            response = auth_client(self.alice).post(
                '/api/chat/messages/', {'conversation': conversation_id, 'text': 'Привет'}
            )

        self.assertEqual(response.status_code, 201)

    def test_ws_ticket(self):
        response = auth_client(self.alice).post('/api/chat/ws-ticket/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['expires_in'], 60)

        # Билет одноразовый
        self.assertEqual(presence.use_ws_ticket(response.data['ticket']), self.alice.id)
        self.assertIsNone(presence.use_ws_ticket(response.data['ticket']))
        self.assertIsNone(presence.use_ws_ticket('выдуманный'))

    def test_online_status_in_conversation_list(self):
        start_conversation(self.alice, self.bob)
        presence.connect(self.bob.id, 'tab-1')

        info = auth_client(self.alice).get('/api/chat/conversations/').data['results'][0]['participants_info']
        status = {item['username']: item['is_online'] for item in info}
        self.assertEqual(status, {'alice': False, 'bob': True})


class PresenceTests(TransactionTestCase):
    """Online/offline в Redis: несколько вкладок и "протухшие" подключения."""

    def setUp(self):
        self.override = in_memory_channels
        self.override.enable()
        flush_test_redis()

    def tearDown(self):
        self.override.disable()

    def test_several_tabs(self):
        self.assertTrue(presence.connect(1, 'tab-1'))   # стал online
        self.assertFalse(presence.connect(1, 'tab-2'))  # уже был online
        self.assertEqual(presence.online_user_ids([1, 2]), {1})

        self.assertFalse(presence.disconnect(1, 'tab-1'))  # вторая вкладка ещё открыта
        self.assertEqual(presence.online_user_ids([1]), {1})

        self.assertTrue(presence.disconnect(1, 'tab-2'))   # закрыл последнюю
        self.assertEqual(presence.online_user_ids([1]), set())

    def test_dead_connection_expires(self):
        presence.connect(1, 'tab-1')

        with patch('chat.presence.time.time', return_value=presence.time.time() + 61):
            self.assertEqual(presence.online_user_ids([1]), set())
            # Новое подключение после "мёртвого" снова считается входом в сеть
            self.assertTrue(presence.connect(1, 'tab-2'))

    def test_redis_down_does_not_crash(self):
        with patch.object(presence.redis.Redis, 'pipeline', side_effect=presence.redis.ConnectionError('нет')):
            self.assertFalse(presence.connect(1, 'tab-1'))
            self.assertEqual(presence.online_user_ids([1]), set())


# ---------------------------------------------------------------------------
# WebSocket
# ---------------------------------------------------------------------------

class WebSocketTestMixin:
    """Помощники для настоящих WebSocket-подключений в тестах."""

    def setUp(self):
        self.override = self.channels_settings
        self.override.enable()
        flush_test_redis()

        self.alice = create_user('alice')
        self.bob = create_user('bob')
        self.carl = create_user('carl')
        self.conversation = Conversation.objects.create()
        self.conversation.participants.add(self.alice, self.bob)

    def tearDown(self):
        self.override.disable()
        flush_test_redis()

    def url(self, user=None, conversation=None, ticket=None):
        conversation_id = conversation.id if conversation else self.conversation.id
        url = f'/ws/chat/{conversation_id}/'
        if ticket:
            url += f'?ticket={ticket}'
        elif user:
            url += f'?token={AccessToken.for_user(user)}'
        return url

    async def connect(self, user=None, **kwargs):
        from server.asgi import application

        communicator = WebsocketCommunicator(application, self.url(user, **kwargs))
        connected, _ = await communicator.connect()
        return communicator, connected

    async def receive(self, communicator, event_type, timeout=3):
        """Ждёт событие нужного типа, остальные (например, presence) пропускает."""
        while True:
            data = json.loads(await communicator.receive_from(timeout=timeout))
            if data.get('type') == event_type:
                return data

    async def nothing_of_type(self, communicator, event_type, timeout=0.5):
        """True, если за timeout не пришло событие этого типа."""
        while not await communicator.receive_nothing(timeout=timeout):
            data = json.loads(await communicator.receive_from())
            if data.get('type') == event_type:
                return False
        return True

    async def send(self, communicator, **data):
        await communicator.send_to(text_data=json.dumps(data))


class WebSocketChatTests(WebSocketTestMixin, TransactionTestCase):
    channels_settings = in_memory_channels

    # 1, 3, 4. Два пользователя, сообщение через WebSocket, второй получает

    def test_two_users_chat_via_websocket(self):
        async_to_sync(self.run_two_users_chat)()

    async def run_two_users_chat(self):
        alice, _ = await self.connect(self.alice)
        bob, _ = await self.connect(self.bob)

        await self.send(alice, type='message', text='Привет, Боб', client_id='m1')

        message = await self.receive(bob, 'message')
        self.assertEqual(message['text'], 'Привет, Боб')
        self.assertEqual(message['sender_id'], self.alice.id)
        self.assertEqual(message['client_id'], 'm1')
        self.assertFalse(message['is_read'])
        self.assertIn('+05:00', message['created_at'])

        # Отправитель тоже получает своё сообщение (с id из базы)
        own = await self.receive(alice, 'message')
        self.assertEqual(own['id'], message['id'])

        # Старый формат без type тоже работает
        await self.send(bob, text='Привет, Алиса')
        self.assertEqual((await self.receive(alice, 'message'))['text'], 'Привет, Алиса')

        await alice.disconnect()
        await bob.disconnect()

        self.assertEqual(await Message.objects.filter(conversation=self.conversation).acount(), 2)

    # 2. Сообщение через REST приходит по WebSocket

    def test_rest_message_reaches_websocket(self):
        async_to_sync(self.run_rest_message)()

    async def run_rest_message(self):
        bob, _ = await self.connect(self.bob)

        @database_sync_to_async
        def post_message():
            return auth_client(self.alice).post(
                '/api/chat/messages/',
                {'conversation': self.conversation.id, 'text': 'Из REST'}
            ).status_code

        self.assertEqual(await post_message(), 201)
        message = await self.receive(bob, 'message')
        self.assertEqual(message['text'], 'Из REST')
        self.assertEqual(message['sender'], 'alice')

        await bob.disconnect()

    # Одно сообщение через WebSocket и REST с одним client_id — без дубля

    def test_no_duplicate_between_websocket_and_rest(self):
        async_to_sync(self.run_no_duplicate)()

    async def run_no_duplicate(self):
        alice, _ = await self.connect(self.alice)
        bob, _ = await self.connect(self.bob)

        await self.send(alice, type='message', text='Один раз', client_id='same-id')
        first = await self.receive(bob, 'message')

        @database_sync_to_async
        def post_same():
            return auth_client(self.alice).post('/api/chat/messages/', {
                'conversation': self.conversation.id, 'text': 'Один раз', 'client_id': 'same-id'
            })

        response = await post_same()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['id'], first['id'])

        # Повтор через WebSocket тоже не создаёт сообщение
        await self.send(alice, type='message', text='Один раз', client_id='same-id')

        self.assertTrue(await self.nothing_of_type(bob, 'message'))
        self.assertEqual(await Message.objects.acount(), 1)

        await alice.disconnect()
        await bob.disconnect()

    # 5. Read receipt

    def test_read_receipt(self):
        async_to_sync(self.run_read_receipt)()

    async def run_read_receipt(self):
        alice, _ = await self.connect(self.alice)
        bob, _ = await self.connect(self.bob)

        await self.send(alice, type='message', text='Прочитай меня')
        await self.receive(bob, 'message')

        await self.send(bob, type='read')
        receipt = await self.receive(alice, 'read_receipt')
        self.assertEqual(receipt['reader_id'], self.bob.id)
        self.assertEqual(receipt['conversation'], self.conversation.id)

        self.assertTrue((await Message.objects.aget()).is_read)

        # Отметка через REST тоже приходит по WebSocket
        @database_sync_to_async
        def read_via_rest():
            return auth_client(self.bob).post(
                f'/api/chat/conversations/{self.conversation.id}/read/'
            ).status_code

        self.assertEqual(await read_via_rest(), 200)
        self.assertEqual((await self.receive(alice, 'read_receipt'))['reader_id'], self.bob.id)

        await alice.disconnect()
        await bob.disconnect()

    # 6. Typing

    def test_typing(self):
        async_to_sync(self.run_typing)()

    async def run_typing(self):
        alice, _ = await self.connect(self.alice)
        bob, _ = await self.connect(self.bob)

        await self.send(bob, type='typing')
        typing = await self.receive(alice, 'typing')
        self.assertEqual(typing['user_id'], self.bob.id)
        self.assertEqual(typing['username'], 'bob')

        # Себе typing не приходит
        self.assertTrue(await self.nothing_of_type(bob, 'typing'))

        # Защита от частых событий: повтор в течение 2 секунд не рассылается
        await self.send(bob, type='typing')
        self.assertTrue(await self.nothing_of_type(alice, 'typing'))

        await self.send(bob, type='typing_stopped')
        stopped = await self.receive(alice, 'typing_stopped')
        self.assertEqual(stopped['user_id'], self.bob.id)

        # Отправка сообщения сама останавливает typing
        await self.send(bob, type='typing')
        await self.receive(alice, 'typing')
        await self.send(bob, type='message', text='Готово')
        await self.receive(alice, 'typing_stopped')

        # Typing не сохраняется в базу
        self.assertEqual(await Message.objects.acount(), 1)

        await alice.disconnect()
        await bob.disconnect()

    # 7. Online / offline

    def test_online_offline_with_two_tabs(self):
        async_to_sync(self.run_online_offline)()

    async def run_online_offline(self):
        bob, _ = await self.connect(self.bob)

        # При подключении Боб узнаёт статус Алисы
        status = await self.receive(bob, 'presence')
        self.assertEqual((status['user_id'], status['is_online']), (self.alice.id, False))

        alice_tab1, _ = await self.connect(self.alice)
        status = await self.receive(bob, 'presence')
        self.assertEqual((status['user_id'], status['is_online']), (self.alice.id, True))

        # Алиса видит, что Боб online
        status = await self.receive(alice_tab1, 'presence')
        self.assertEqual((status['user_id'], status['is_online']), (self.bob.id, True))

        # Вторая вкладка — повторного "online" нет
        alice_tab2, _ = await self.connect(self.alice)
        self.assertTrue(await self.nothing_of_type(bob, 'presence'))

        # Закрыла одну вкладку — всё ещё online
        await alice_tab1.disconnect()
        self.assertTrue(await self.nothing_of_type(bob, 'presence'))

        # Закрыла последнюю — offline и last_seen
        await alice_tab2.disconnect()
        status = await self.receive(bob, 'presence')
        self.assertEqual((status['user_id'], status['is_online']), (self.alice.id, False))
        self.assertIsNotNone(status['last_seen'])

        await self.alice.arefresh_from_db()
        self.assertIsNotNone(self.alice.last_seen)

        await bob.disconnect()

    def test_ping(self):
        async_to_sync(self.run_ping)()

    async def run_ping(self):
        alice, _ = await self.connect(self.alice)
        await self.send(alice, type='ping')
        self.assertEqual((await self.receive(alice, 'pong'))['type'], 'pong')
        await alice.disconnect()

    def test_bad_events(self):
        async_to_sync(self.run_bad_events)()

    async def run_bad_events(self):
        alice, _ = await self.connect(self.alice)

        await alice.send_to(text_data='не json')
        self.assertIn('error', await self.receive(alice, 'error'))

        for data in ({'type': 'message', 'text': '   '},
                     {'type': 'message', 'text': 'а' * 5001},
                     {'type': 'message', 'text': 'x', 'client_id': 123},
                     {'type': 'unknown'}):
            await self.send(alice, **data)
            await self.receive(alice, 'error')

        await alice.send_to(text_data='[1, 2]')
        await self.receive(alice, 'error')

        await alice.disconnect()
        self.assertEqual(await Message.objects.acount(), 0)

    # 8. Чужая переписка и неверные токены

    def test_access_control(self):
        async_to_sync(self.run_access_control)()

    async def run_access_control(self):
        # Без токена
        _, connected = await self.connect(None)
        self.assertFalse(connected)

        # Чужой пользователь подставляет conversation_id
        _, connected = await self.connect(self.carl)
        self.assertFalse(connected)

        # Неверный токен
        from server.asgi import application
        communicator = WebsocketCommunicator(application, f'/ws/chat/{self.conversation.id}/?token=garbage')
        connected, _ = await communicator.connect()
        self.assertFalse(connected)

        # Несуществующая переписка
        communicator = WebsocketCommunicator(application, f'/ws/chat/999999/?token={AccessToken.for_user(self.alice)}')
        connected, _ = await communicator.connect()
        self.assertFalse(connected)

        # Посторонний в своей переписке не получает чужих сообщений
        @database_sync_to_async
        def carl_conversation():
            conversation = Conversation.objects.create()
            conversation.participants.add(self.carl, self.alice)
            return conversation

        other = await carl_conversation()
        carl, connected = await self.connect(self.carl, conversation=other)
        self.assertTrue(connected)

        alice, _ = await self.connect(self.alice)
        bob, _ = await self.connect(self.bob)
        await self.send(alice, type='message', text='Секрет для Боба')
        await self.send(alice, type='typing')
        await self.receive(bob, 'message')

        self.assertTrue(await self.nothing_of_type(carl, 'message'))
        self.assertTrue(await self.nothing_of_type(carl, 'typing'))

        for communicator in (carl, alice, bob):
            await communicator.disconnect()

    def test_ticket_login(self):
        async_to_sync(self.run_ticket_login)()

    async def run_ticket_login(self):
        ticket = await database_sync_to_async(presence.create_ws_ticket)(self.alice.id)

        alice, connected = await self.connect(ticket=ticket)
        self.assertTrue(connected)
        await alice.disconnect()

        # Повторно тот же билет не работает
        _, connected = await self.connect(ticket=ticket)
        self.assertFalse(connected)

        # Чужой человек с билетом не попадёт в чужую переписку
        carl_ticket = await database_sync_to_async(presence.create_ws_ticket)(self.carl.id)
        _, connected = await self.connect(ticket=carl_ticket)
        self.assertFalse(connected)

    def test_token_is_not_logged(self):
        async_to_sync(self.run_token_not_logged)()

    async def run_token_not_logged(self):
        from server.asgi import application

        secret = 'eyJ.secret-token-value.xyz'
        with self.assertLogs('chat', level='INFO') as logs:
            communicator = WebsocketCommunicator(application, f'/ws/chat/{self.conversation.id}/?token={secret}')
            await communicator.connect()

        self.assertNotIn(secret, '\n'.join(logs.output))

    def test_disconnect_cleans_group(self):
        async_to_sync(self.run_disconnect_cleanup)()

    async def run_disconnect_cleanup(self):
        from channels.layers import get_channel_layer

        alice, _ = await self.connect(self.alice)
        layer = get_channel_layer()
        group = f'chat_{self.conversation.id}'
        self.assertEqual(len(layer.groups.get(group, {})), 1)

        await alice.disconnect()
        self.assertEqual(len(layer.groups.get(group, {})), 0)
        self.assertEqual(await database_sync_to_async(presence.online_user_ids)([self.alice.id]), set())


class RedisWebSocketTests(WebSocketTestMixin, TransactionTestCase):
    """Тот же чат, но через настоящий Redis (channels_redis), а не память."""

    channels_settings = redis_channels

    def test_message_and_typing_via_redis(self):
        async_to_sync(self.run_via_redis)()

    async def run_via_redis(self):
        from channels.layers import get_channel_layer
        self.assertEqual(get_channel_layer().__class__.__name__, 'RedisChannelLayer')

        alice, _ = await self.connect(self.alice)
        bob, _ = await self.connect(self.bob)

        await self.send(alice, type='typing')
        await self.receive(bob, 'typing')

        await self.send(alice, type='message', text='Через Redis')
        self.assertEqual((await self.receive(bob, 'message'))['text'], 'Через Redis')

        await self.send(bob, type='read')
        await self.receive(alice, 'read_receipt')

        await alice.disconnect()
        status = await self.receive(bob, 'presence')
        self.assertFalse(status['is_online'])

        await bob.disconnect()
