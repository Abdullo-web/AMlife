import re

import redis
from django.conf import settings
from django.core.management.base import BaseCommand


def hide_password(url):
    """redis://:secret@host:6379/0 -> redis://:***@host:6379/0"""
    return re.sub(r'(//[^:/@]*:)[^@]+@', r'\1***@', url)


class Command(BaseCommand):
    help = 'Проверяет Redis (Channels, Celery, online), Celery worker и модель CLIP.'

    def ok(self, text):
        self.stdout.write(self.style.SUCCESS(f'  OK    {text}'))

    def fail(self, text):
        self.stdout.write(self.style.ERROR(f'  ОШИБКА {text}'))

    def handle(self, *args, **options):
        self.stdout.write('Redis:')
        redis_urls = {
            'Channels (чат)': settings.CHANNELS_REDIS_URL,
            'Celery (очередь)': settings.CELERY_BROKER_URL,
            'Online/offline': settings.PRESENCE_REDIS_URL,
        }
        for name, url in redis_urls.items():
            try:
                redis.Redis.from_url(url, socket_connect_timeout=2).ping()
                self.ok(f'{name}: {hide_password(url)}')
            except redis.RedisError as error:
                self.fail(f'{name}: {hide_password(url)} — {error}. Запустите Redis: brew services start redis')

        self.stdout.write('Django Channels:')
        try:
            from asgiref.sync import async_to_sync
            from channels.layers import get_channel_layer

            layer = get_channel_layer()
            channel = async_to_sync(layer.new_channel)()
            async_to_sync(layer.send)(channel, {'type': 'check'})
            message = async_to_sync(layer.receive)(channel)
            if message['type'] == 'check':
                self.ok(f'{layer.__class__.__name__} отправляет и получает сообщения')
        except Exception as error:
            self.fail(f'Channel layer не работает: {error}')

        self.stdout.write('Celery:')
        try:
            from server.celery import app

            replies = app.control.ping(timeout=2)
            if replies:
                self.ok(f'worker-ов запущено: {len(replies)}')
            else:
                self.fail('worker не отвечает. Запустите: celery -A server worker -l info --pool=solo')
        except Exception as error:
            self.fail(f'нет связи с брокером: {error}')

        self.stdout.write('Поиск по фото (CLIP):')
        try:
            from catalog.image_search import get_clip_model, ModelNotLoadedError

            get_clip_model()
            self.ok('модель загружена')
        except ModelNotLoadedError as error:
            self.fail(f'модель не загружена: {error}')
