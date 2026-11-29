"""
Кеш готовых ответов API в Redis.

Подходит только для ответов, которые одинаковы для всех посетителей
(каталог: товары, услуги, категории). Ответы с полями «лайкнул ли я»,
«мой телефон» и т.п. кешировать так нельзя.

Сброс кеша — через «версию» группы: любое изменение данных увеличивает
версию на 1, и старые ключи больше не читаются (Redis сам удалит их по сроку).
Это проще и надёжнее, чем искать и удалять каждый ключ.
"""

import hashlib

from django.conf import settings
from django.core.cache import cache
from rest_framework.response import Response


def _version_key(group):
    return f'api-version:{group}'


def get_version(group):
    version = cache.get(_version_key(group))
    if version is None:
        # Ключа нет (первый запуск или Redis очищен) — начинаем с 1
        cache.add(_version_key(group), 1, timeout=None)
        version = cache.get(_version_key(group)) or 1
    return version


def bump_version(group):
    """Сбросить кеш группы: вызывается при изменении данных."""
    try:
        cache.incr(_version_key(group))
    except ValueError:
        # Ключа ещё нет — значит, и закешированных ответов нет
        cache.add(_version_key(group), 1, timeout=None)


def _response_key(group, request):
    # Хост входит в ключ: в ответе полные ссылки на фото (http://хост/media/...)
    raw = f'{request.get_host()}|{request.get_full_path()}|{request.accepted_renderer.format}'
    digest = hashlib.md5(raw.encode()).hexdigest()
    return f'api:{group}:v{get_version(group)}:{digest}'


class CachedReadMixin:
    """
    Для ViewSet: list и retrieve отдаются из кеша.
    В наследнике: cache_group = 'catalog'. Заголовок X-Cache: HIT / MISS.
    """

    cache_group = None

    def _cached(self, request, build):
        if not self.cache_group or settings.API_CACHE_SECONDS <= 0:
            return build()

        key = _response_key(self.cache_group, request)
        data = cache.get(key)
        if data is not None:
            response = Response(data)
            response['X-Cache'] = 'HIT'
            return response

        response = build()
        if response.status_code == 200:
            cache.set(key, response.data, timeout=settings.API_CACHE_SECONDS)
        response['X-Cache'] = 'MISS'
        return response

    def list(self, request, *args, **kwargs):
        return self._cached(request, lambda: super(CachedReadMixin, self).list(request, *args, **kwargs))

    def retrieve(self, request, *args, **kwargs):
        return self._cached(request, lambda: super(CachedReadMixin, self).retrieve(request, *args, **kwargs))
