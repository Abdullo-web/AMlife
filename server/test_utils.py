"""Общие помощники для тестов всех приложений."""

import io
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken


User = get_user_model()

# Картинки из тестов сохраняются во временную папку, а не в media/ проекта
temp_media = override_settings(MEDIA_ROOT=tempfile.mkdtemp())

# Тестовые базы Redis — не те, что использует настоящий сервер (/0, /1, /2)
TEST_PRESENCE_REDIS_URL = 'redis://127.0.0.1:6379/15'
TEST_CHANNELS_REDIS_URL = 'redis://127.0.0.1:6379/14'

# Чат в тестах: рассылка сообщений в памяти, online/offline — в Redis /15
in_memory_channels = override_settings(
    CHANNEL_LAYERS={'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}},
    PRESENCE_REDIS_URL=TEST_PRESENCE_REDIS_URL,
)

# Чат через настоящий Redis (channels_redis), база /14
redis_channels = override_settings(
    CHANNEL_LAYERS={
        'default': {
            'BACKEND': 'channels_redis.core.RedisChannelLayer',
            'CONFIG': {'hosts': [TEST_CHANNELS_REDIS_URL]},
        }
    },
    PRESENCE_REDIS_URL=TEST_PRESENCE_REDIS_URL,
)


def flush_test_redis():
    """Очищает тестовые базы Redis (/14 и /15)."""
    import redis

    for url in (TEST_PRESENCE_REDIS_URL, TEST_CHANNELS_REDIS_URL):
        redis.Redis.from_url(url).flushdb()


class EagerCeleryMixin:
    """В тестах Celery-задачи выполняются сразу, без worker-а и Redis."""

    def setUp(self):
        super().setUp()
        from server.celery import app

        self._celery_eager = app.conf.task_always_eager
        app.conf.task_always_eager = True
        app.conf.task_eager_propagates = True

    def tearDown(self):
        from server.celery import app

        app.conf.task_always_eager = self._celery_eager
        super().tearDown()

_phone_counter = 100000000


def create_user(username, account_type='customer', is_staff=False, password='StrongPass123'):
    """Создаёт пользователя (профиль создаётся сигналом) и задаёт тип аккаунта."""
    global _phone_counter
    _phone_counter += 1

    user = User.objects.create_user(
        username=username,
        phone_number=f'+992{_phone_counter}',
        password=password,
        is_staff=is_staff,
    )
    user.profile.account_type = account_type
    user.profile.save()
    return user


def auth_client(user=None):
    """APIClient с JWT-токеном пользователя (или анонимный, если user=None)."""
    client = APIClient()

    if user is not None:
        token = AccessToken.for_user(user)
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

    return client


def make_image(name='photo.png', color='red', image_format='PNG', size=(64, 64)):
    """Маленькая настоящая картинка для загрузки."""
    buffer = io.BytesIO()
    Image.new('RGB', size, color).save(buffer, image_format)
    content_type = f'image/{image_format.lower()}'
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=content_type)
