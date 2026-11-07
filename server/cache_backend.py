"""
Кеш Django в Redis, который не роняет сайт, если Redis недоступен.

Обычный django.core.cache.backends.redis.RedisCache при недоступном Redis
бросает ошибку на каждый запрос (кеш нужен и защите от ботов). Здесь ошибка
соединения превращается в «промах кеша»: сайт работает, только медленнее.
"""

import logging
import time

from django.core.cache.backends.redis import RedisCache
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import TimeoutError as RedisTimeoutError

logger = logging.getLogger(__name__)

REDIS_ERRORS = (RedisConnectionError, RedisTimeoutError, OSError)
_last_warning = 0.0


def _warn(error):
    # Не засоряем лог: одно предупреждение в минуту
    global _last_warning
    now = time.monotonic()
    if now - _last_warning > 60:
        _last_warning = now
        logger.warning('Кеш: Redis недоступен, работаем без кеша (%s)', error)


def _safe(method_name, default=None):
    def method(self, *args, **kwargs):
        try:
            return getattr(super(SafeRedisCache, self), method_name)(*args, **kwargs)
        except REDIS_ERRORS as error:
            _warn(error)
            return default() if callable(default) else default
    method.__name__ = method_name
    return method


class SafeRedisCache(RedisCache):

    def get(self, key, default=None, version=None):
        try:
            return super().get(key, default, version)
        except REDIS_ERRORS as error:
            _warn(error)
            return default

    set = _safe('set')
    add = _safe('add', False)
    delete = _safe('delete', False)
    touch = _safe('touch', False)
    has_key = _safe('has_key', False)
    get_many = _safe('get_many', dict)
    set_many = _safe('set_many', list)
    delete_many = _safe('delete_many')
    incr = _safe('incr', 0)
    clear = _safe('clear', False)
