import logging
from urllib.parse import parse_qs

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser

from channels.db import database_sync_to_async
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

from . import presence


logger = logging.getLogger(__name__)


@database_sync_to_async
def get_user_by_id(user_id):
    User = get_user_model()
    return User.objects.filter(id=user_id, is_active=True).first() or AnonymousUser()


@database_sync_to_async
def get_user_id_from_ticket(ticket):
    return presence.use_ws_ticket(ticket)


def get_user_id_from_token(token):
    try:
        return AccessToken(token)['user_id']
    except (TokenError, KeyError):
        # Сам токен в лог не пишем
        logger.info('WebSocket: недействительный или истёкший access-токен')
        return None


class JWTAuthMiddleware:
    """
    Вход в WebSocket. Два способа (в адресе подключения):

    ?ticket=<билет>  — рекомендуется. Билет одноразовый, живёт 60 секунд,
                       выдаётся по POST /api/chat/ws-ticket/.
    ?token=<access>  — старый способ. Работает, но access-токен виден в адресе.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        query = parse_qs(scope['query_string'].decode())
        ticket = query.get('ticket', [None])[0]
        token = query.get('token', [None])[0]

        user_id = None

        if ticket:
            user_id = await get_user_id_from_ticket(ticket)
        elif token:
            user_id = get_user_id_from_token(token)

        if user_id:
            user = await get_user_by_id(user_id)
        else:
            user = AnonymousUser()

        # Дальше токен и билет никому не нужны — убираем их из scope,
        # чтобы они случайно не попали в логи
        scope = dict(scope, user=user, query_string=b'')

        return await self.app(scope, receive, send)
