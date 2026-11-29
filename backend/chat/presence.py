"""
Статус online/offline и одноразовые билеты для WebSocket. Всё хранится в Redis
(база /2, см. PRESENCE_REDIS_URL), поэтому работает и при нескольких процессах сервера.

Как устроен online:
  у каждого пользователя в Redis есть сортированный набор presence:user:<id>,
  в нём все его открытые WebSocket-подключения (вкладки, телефоны) и время
  последней активности. Пользователь online, пока есть хотя бы одно подключение,
  активное за последние ONLINE_TIMEOUT секунд. Клиент держит подключение
  активным, отправляя {"type": "ping"} примерно раз в 25 секунд.

Если сервер упал и не успел удалить подключение, оно само "протухнет"
через ONLINE_TIMEOUT секунд.
"""

import logging
import secrets
import time

import redis
from django.conf import settings


logger = logging.getLogger(__name__)

ONLINE_TIMEOUT = 60      # секунд без ping — подключение считается мёртвым
TICKET_LIFETIME = 60     # секунд живёт билет для подключения к WebSocket

_clients = {}


def get_redis():
    url = settings.PRESENCE_REDIS_URL

    if url not in _clients:
        _clients[url] = redis.Redis.from_url(
            url,
            socket_connect_timeout=2,
            socket_timeout=2,
            decode_responses=True,
        )

    return _clients[url]


def _key(user_id):
    return f'presence:user:{user_id}'


def connect(user_id, connection_id):
    """Добавляет подключение. Возвращает True, если пользователь только что стал online."""
    now = time.time()
    key = _key(user_id)

    try:
        pipe = get_redis().pipeline()
        pipe.zremrangebyscore(key, 0, now - ONLINE_TIMEOUT)
        pipe.zcard(key)
        pipe.zadd(key, {connection_id: now})
        pipe.expire(key, ONLINE_TIMEOUT * 2)
        _, connections_before, _, _ = pipe.execute()
    except redis.RedisError as error:
        logger.warning('Presence: Redis недоступен (%s)', error)
        return False

    return connections_before == 0


def heartbeat(user_id, connection_id):
    """Подключение живо — обновляем время."""
    try:
        pipe = get_redis().pipeline()
        pipe.zadd(_key(user_id), {connection_id: time.time()})
        pipe.expire(_key(user_id), ONLINE_TIMEOUT * 2)
        pipe.execute()
    except redis.RedisError as error:
        logger.warning('Presence: Redis недоступен (%s)', error)


def disconnect(user_id, connection_id):
    """Убирает подключение. Возвращает True, если у пользователя не осталось подключений."""
    now = time.time()
    key = _key(user_id)

    try:
        pipe = get_redis().pipeline()
        pipe.zrem(key, connection_id)
        pipe.zremrangebyscore(key, 0, now - ONLINE_TIMEOUT)
        pipe.zcard(key)
        _, _, connections_left = pipe.execute()
    except redis.RedisError as error:
        logger.warning('Presence: Redis недоступен (%s)', error)
        return True

    return connections_left == 0


def online_user_ids(user_ids):
    """Из списка ID возвращает множество тех, кто сейчас online."""
    user_ids = list(user_ids)

    if not user_ids:
        return set()

    min_score = time.time() - ONLINE_TIMEOUT

    try:
        pipe = get_redis().pipeline()
        for user_id in user_ids:
            pipe.zcount(_key(user_id), min_score, '+inf')
        counts = pipe.execute()
    except redis.RedisError as error:
        logger.warning('Presence: Redis недоступен (%s)', error)
        return set()

    return {user_id for user_id, count in zip(user_ids, counts) if count > 0}


def create_ws_ticket(user_id):
    """Одноразовый билет для подключения к WebSocket (живёт TICKET_LIFETIME секунд)."""
    ticket = secrets.token_urlsafe(32)
    get_redis().set(f'ws_ticket:{ticket}', user_id, ex=TICKET_LIFETIME)
    return ticket


def use_ws_ticket(ticket):
    """Возвращает ID пользователя и сразу удаляет билет. None — билет неверный или истёк."""
    try:
        user_id = get_redis().getdel(f'ws_ticket:{ticket}')
    except redis.RedisError as error:
        logger.warning('WebSocket ticket: Redis недоступен (%s)', error)
        return None

    return int(user_id) if user_id else None
