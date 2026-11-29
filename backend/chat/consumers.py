import json
import logging
import time

from asgiref.sync import sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone

from . import presence
from moderation.utils import BLOCKED_MESSAGE, is_blocked

from .models import Conversation, Message, MAX_MESSAGE_LENGTH
from .utils import group_name


logger = logging.getLogger(__name__)

# typing отправляется собеседнику не чаще одного раза в 2 секунды
TYPING_MIN_INTERVAL = 2


class ChatConsumer(AsyncWebsocketConsumer):
    """
    WebSocket одной переписки: ws://<host>/ws/chat/<conversation_id>/?ticket=...

    От клиента:
        {"type": "message", "text": "...", "client_id": "..."}   — отправить сообщение
        {"type": "typing"} / {"type": "typing_stopped"}           — печатает / перестал
        {"type": "read"}                                         — прочитал сообщения
        {"type": "ping"}                                         — я на связи (раз в ~25 сек)
    Старый формат {"text": "..."} без type тоже работает как "message".
    """

    async def connect(self):
        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        self.user = self.scope['user']
        self.is_typing = False
        self.last_typing_sent = 0

        if not self.user.is_authenticated:
            await self.close(code=4001)
            return

        if not await self.check_user():
            await self.close(code=4003)
            return

        self.room_group_name = group_name(self.conversation_id)

        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        await self.accept()

        became_online = await sync_to_async(presence.connect)(self.user.id, self.channel_name)

        if became_online:
            await self.broadcast_presence(is_online=True, last_seen=None)

        # Сразу сообщаем, кто из собеседников сейчас в сети
        for status in await self.get_participants_presence():
            await self.send_json({'type': 'presence', **status})

    async def disconnect(self, close_code):
        if not hasattr(self, 'room_group_name'):
            return

        if self.is_typing:
            await self.send_typing(False)

        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

        became_offline = await sync_to_async(presence.disconnect)(self.user.id, self.channel_name)

        if became_offline:
            last_seen = await self.save_last_seen()
            await self.broadcast_presence(is_online=False, last_seen=last_seen)

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data or '')
        except json.JSONDecodeError:
            await self.send_error('Неверный формат JSON')
            return

        if not isinstance(data, dict):
            await self.send_error('Ожидается JSON-объект')
            return

        # Любое событие от клиента значит, что подключение живо
        await sync_to_async(presence.heartbeat)(self.user.id, self.channel_name)

        event_type = data.get('type', 'message')

        if event_type == 'message':
            await self.handle_message(data)
        elif event_type == 'typing':
            await self.handle_typing()
        elif event_type == 'typing_stopped':
            await self.handle_typing_stopped()
        elif event_type == 'read':
            await self.handle_read()
        elif event_type == 'ping':
            await self.send_json({'type': 'pong'})
        else:
            await self.send_error('Неизвестный тип события')

    # ----- события от клиента -----

    async def handle_message(self, data):
        text = str(data.get('text', '')).strip()
        client_id = data.get('client_id')

        if not text:
            await self.send_error('Сообщение не может быть пустым')
            return

        if len(text) > MAX_MESSAGE_LENGTH:
            await self.send_error(f'Сообщение длиннее {MAX_MESSAGE_LENGTH} символов')
            return

        if client_id is not None and (not isinstance(client_id, str) or len(client_id) > 64):
            await self.send_error('client_id должен быть строкой до 64 символов')
            return

        if await self.is_blocked_with_others():
            await self.send_error(BLOCKED_MESSAGE)
            return

        message, created = await self.save_message(text, client_id)

        if created:
            await self.channel_layer.group_send(
                self.room_group_name,
                {'type': 'chat_message', 'message': message}
            )
        else:
            # Дубликат: сообщение уже было разослано, напоминаем только отправителю
            await self.send_json(message)

        if self.is_typing:
            await self.send_typing(False)

    async def handle_typing(self):
        now = time.monotonic()

        # Защита от слишком частых событий
        if now - self.last_typing_sent < TYPING_MIN_INTERVAL:
            return

        self.last_typing_sent = now
        await self.send_typing(True)

    async def handle_typing_stopped(self):
        if self.is_typing:
            await self.send_typing(False)

    async def handle_read(self):
        await self.mark_read()

        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'read_receipt',
                'reader_id': self.user.id,
                'conversation': self.conversation_id,
            }
        )

    # ----- события из группы (от других подключений) -----

    async def chat_message(self, event):
        await self.send_json(event['message'])

    async def read_receipt(self, event):
        await self.send_json({
            'type': 'read_receipt',
            'reader_id': event['reader_id'],
            'conversation': event.get('conversation', self.conversation_id),
        })

    async def typing_event(self, event):
        # Себе typing не показываем
        if event['user_id'] == self.user.id:
            return

        await self.send_json({
            'type': 'typing' if event['is_typing'] else 'typing_stopped',
            'user_id': event['user_id'],
            'username': event['username'],
            'conversation': self.conversation_id,
        })

    async def presence_event(self, event):
        if event['user_id'] == self.user.id:
            return

        await self.send_json({
            'type': 'presence',
            'user_id': event['user_id'],
            'is_online': event['is_online'],
            'last_seen': event['last_seen'],
        })

    # ----- помощники -----

    async def send_json(self, data):
        await self.send(text_data=json.dumps(data, ensure_ascii=False))

    async def send_error(self, text):
        await self.send_json({'type': 'error', 'error': text})

    async def send_typing(self, is_typing):
        self.is_typing = is_typing
        if not is_typing:
            self.last_typing_sent = 0

        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'typing_event',
                'user_id': self.user.id,
                'username': self.user.username,
                'is_typing': is_typing,
            }
        )

    async def broadcast_presence(self, is_online, last_seen):
        """Сообщает о статусе во все переписки пользователя (только их участникам)."""
        for conversation_id in await self.get_my_conversation_ids():
            await self.channel_layer.group_send(
                group_name(conversation_id),
                {
                    'type': 'presence_event',
                    'user_id': self.user.id,
                    'is_online': is_online,
                    'last_seen': last_seen,
                }
            )

    # ----- работа с базой -----

    @database_sync_to_async
    def check_user(self):
        return Conversation.objects.filter(
            id=self.conversation_id,
            participants=self.user
        ).exists()

    @database_sync_to_async
    def is_blocked_with_others(self):
        others = Conversation.objects.get(id=self.conversation_id).participants.exclude(id=self.user.id)
        return any(is_blocked(self.user, other) for other in others)

    @database_sync_to_async
    def save_message(self, text, client_id):
        message, created = Message.create_once(
            conversation_id=self.conversation_id,
            sender=self.user,
            text=text,
            client_id=client_id,
        )
        return message.to_dict(), created

    @database_sync_to_async
    def mark_read(self):
        Conversation.objects.get(id=self.conversation_id).mark_read(self.user)

    @database_sync_to_async
    def get_my_conversation_ids(self):
        return list(
            Conversation.objects.filter(participants=self.user).values_list('id', flat=True)
        )

    @database_sync_to_async
    def save_last_seen(self):
        now = timezone.now()
        type(self.user).objects.filter(id=self.user.id).update(last_seen=now)
        return timezone.localtime(now).isoformat()

    @database_sync_to_async
    def get_participants_presence(self):
        others = list(
            Conversation.objects.get(id=self.conversation_id)
            .participants.exclude(id=self.user.id)
        )
        online = presence.online_user_ids([user.id for user in others])

        return [
            {
                'user_id': user.id,
                'is_online': user.id in online,
                'last_seen': (
                    timezone.localtime(user.last_seen).isoformat() if user.last_seen else None
                ),
            }
            for user in others
        ]
