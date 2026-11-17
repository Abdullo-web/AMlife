"""
Django settings for server project.

Секретные и зависящие от компьютера настройки читаются из файла .env
(пример — в файле .env.example). Если .env нет, используются значения
для локальной разработки.
"""

import os
import sys
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / '.env')


def env_list(name, default):
    """Читает из .env список через запятую: a,b,c"""
    value = os.getenv(name, default)
    return [item.strip() for item in value.split(',') if item.strip()]


# SECURITY WARNING: keep the secret key used in production secret!
# Старый ключ оставлен как значение по умолчанию, чтобы уже выданные токены не сломались.
SECRET_KEY = os.getenv(
    'SECRET_KEY',
    'django-insecure-#ik73sm=u$8srh&gl=(+ye@fixde&fm+hot5us!^$kbs39**x$'
)

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DEBUG', 'True') == 'True'

ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', 'localhost,127.0.0.1')

# Откуда принимать POST-формы с CSRF (админка Django на домене API).
# На сервере: CSRF_TRUSTED_ORIGINS=https://api.example.com
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS', '')


# Application definition

INSTALLED_APPS = [
    'daphne',

    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'corsheaders',
    "rest_framework",
    "rest_framework_simplejwt",
    'rest_framework_simplejwt.token_blacklist',
    'drf_yasg',
    "accounts",
    "profiles",
    "catalog",
    "posts",
    'chat',
    'moderation',
    'notifications',
    'bookings',
    'stories',
    'channels',
    'server',  # только для команды manage.py check_services
]

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
    'DEFAULT_PAGINATION_CLASS': 'server.pagination.StandardPagination',
}

# ----- Защита от ботов и перебора паролей (throttling) -----
# Лимиты на один IP (гость) или одного пользователя. Счётчики — в кеше Redis.
# Мобильные операторы часто выпускают многих людей с одного IP,
# поэтому лимит для гостей щедрый. Строже — только вход/регистрация и поиск по фото.
# THROTTLE_ENABLED=False — выключить (например, для нагрузочного теста с одного адреса).
THROTTLE_ENABLED = os.getenv('THROTTLE_ENABLED', 'True') == 'True'
if THROTTLE_ENABLED:
    REST_FRAMEWORK['DEFAULT_THROTTLE_CLASSES'] = [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
        'rest_framework.throttling.ScopedRateThrottle',
    ]
REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'] = {
    'anon': os.getenv('THROTTLE_ANON', '300/min'),
    'user': os.getenv('THROTTLE_USER', '600/min'),
    # вход, регистрация, обновление токена — на IP
    'auth': os.getenv('THROTTLE_AUTH', '10/min'),
    # поиск по фото: тяжёлый запрос (нейросеть)
    'image_search': os.getenv('THROTTLE_IMAGE_SEARCH', '20/min'),
    # «засчитать просмотр» при открытии карточки
    'views': os.getenv('THROTTLE_VIEWS', '120/min'),
    # жалобы — на пользователя
    'reports': os.getenv('THROTTLE_REPORTS', '30/hour'),
    # восстановление пароля: запрос SMS и ввод кода — на IP
    'password_reset': os.getenv('THROTTLE_PASSWORD_RESET', '5/min'),
    'password_reset_confirm': os.getenv('THROTTLE_PASSWORD_RESET_CONFIRM', '10/min'),
}

# ----- Восстановление пароля по SMS (accounts/password_reset.py) -----
PASSWORD_RESET_CODE_MINUTES = int(os.getenv('PASSWORD_RESET_CODE_MINUTES', '10'))
PASSWORD_RESET_MAX_ATTEMPTS = int(os.getenv('PASSWORD_RESET_MAX_ATTEMPTS', '5'))
PASSWORD_RESET_RESEND_SECONDS = int(os.getenv('PASSWORD_RESET_RESEND_SECONDS', '60'))
PASSWORD_RESET_MAX_PER_HOUR = int(os.getenv('PASSWORD_RESET_MAX_PER_HOUR', '5'))

# Как отправлять SMS (server/sms.py). console — код пишется в лог сервера (для разработки)
SMS_BACKEND = os.getenv('SMS_BACKEND', 'console')
# Сколько прокси (nginx) стоит перед Django: IP посетителя берётся из X-Forwarded-For
REST_FRAMEWORK['NUM_PROXIES'] = int(os.getenv('NUM_PROXIES', '0' if DEBUG else '1'))

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=30),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'AUTH_HEADER_TYPES': ('Bearer',),
}

AUTH_USER_MODEL = 'accounts.User'

ASGI_APPLICATION = 'server.asgi.application'

# Redis используется для трёх задач. У каждой своя база (номер в конце адреса),
# чтобы данные не смешивались:
#   /0 — Django Channels (рассылка сообщений чата)
#   /1 — Celery (очередь фоновых задач)
#   /2 — статус online/offline и одноразовые билеты для WebSocket
REDIS_URL = os.getenv('REDIS_URL', 'redis://127.0.0.1:6379').rstrip('/')

CHANNELS_REDIS_URL = os.getenv('CHANNELS_REDIS_URL', f'{REDIS_URL}/0')
CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', f'{REDIS_URL}/1')
PRESENCE_REDIS_URL = os.getenv('PRESENCE_REDIS_URL', f'{REDIS_URL}/2')

# /3 — кеш Django: готовые ответы каталога, категории, счётчики защиты от ботов
CACHE_REDIS_URL = os.getenv('CACHE_REDIS_URL', f'{REDIS_URL}/3')

CACHES = {
    'default': {
        # Как обычный RedisCache, но без Redis сайт не падает (server/cache_backend.py)
        'BACKEND': 'server.cache_backend.SafeRedisCache',
        'LOCATION': CACHE_REDIS_URL,
        'KEY_PREFIX': 'amlife',
        'TIMEOUT': 300,
        'OPTIONS': {
            # Redis не отвечает — не ждём дольше полсекунды
            'socket_connect_timeout': 0.5,
            'socket_timeout': 0.5,
        },
    }
}

# Сколько секунд хранить готовые ответы каталога (товары, услуги, категории).
# При любом изменении товара/услуги/категории кеш сбрасывается сразу, это — запасной срок.
API_CACHE_SECONDS = int(os.getenv('API_CACHE_SECONDS', '60'))

# Поиск по фото держит векторы в памяти процесса и перечитывает их при изменениях.
# Это запасной срок (секунды), после которого векторы читаются заново в любом случае.
IMAGE_SEARCH_CACHE_SECONDS = int(os.getenv('IMAGE_SEARCH_CACHE_SECONDS', '600'))

# В тестах кеш выключен: каждый тест начинается с чистого листа.
# Тесты кеша и защиты от ботов включают его сами (override_settings).
TESTING = len(sys.argv) > 1 and sys.argv[1] == 'test'
if TESTING:
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.dummy.DummyCache'}}
    IMAGE_SEARCH_CACHE_SECONDS = 0

CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels_redis.core.RedisChannelLayer',
        'CONFIG': {
            'hosts': [CHANNELS_REDIS_URL],
        },
    },
}

# Celery: результаты задач не храним (они пишут результат прямо в базу Django)
CELERY_TASK_IGNORE_RESULT = True
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
# Если Redis недоступен, .delay() не должен зависать надолго
CELERY_BROKER_TRANSPORT_OPTIONS = {
    'socket_connect_timeout': 2,
    'max_retries': 1,
}
CELERY_TIMEZONE = 'Asia/Dushanbe'

# Документация API (/api/, /swagger/, /redoc/).
# True — открыта всем (локально, по умолчанию при DEBUG=True).
# False — только администратору, вошедшему в /admin/; остальным 404 (на сервере).
API_DOCS_PUBLIC = os.getenv('API_DOCS_PUBLIC', str(DEBUG)) == 'True'

SWAGGER_SETTINGS = {
    'SECURITY_DEFINITIONS': {
        'Bearer': {
            'type': 'apiKey',
            'name': 'Authorization',
            'in': 'header',
            'description': 'Введите: Bearer <access_token>',
        }
    },
    'USE_SESSION_AUTH': False,
    'DEFAULT_AUTO_SCHEMA_CLASS': 'server.swagger.CustomAutoSchema',
}

# refresh-токен сайта хранится в HttpOnly cookie (см. accounts/views.py)
REFRESH_COOKIE_NAME = 'refresh_token'
REFRESH_COOKIE_PATH = '/api/accounts/'
# В продакшене (DEBUG=False) cookie передаётся только по HTTPS
REFRESH_COOKIE_SECURE = os.getenv('REFRESH_COOKIE_SECURE', str(not DEBUG)) == 'True'
# Lax — браузер не отправит cookie с чужого сайта (защита от CSRF).
# None — только если сайт и API на разных доменах (и обязательно HTTPS).
REFRESH_COOKIE_SAMESITE = os.getenv('REFRESH_COOKIE_SAMESITE', 'Lax')

# Адреса фронтенда (React), которым разрешено обращаться к API из браузера.
# Только конкретные адреса — не "*".
CORS_ALLOWED_ORIGINS = env_list(
    'CORS_ALLOWED_ORIGINS',
    'http://localhost:5173,http://127.0.0.1:5173'
)
# Разрешаем cookie (refresh-токен) для этих адресов
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    'accept',
    'authorization',
    'content-type',
    'x-refresh-cookie',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'server.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'server.wsgi.application'


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

# Только PostgreSQL. Значения берутся из .env (пример — .env.example).
# Локально: brew services start postgresql@17, база amlife (см. docs/DEVELOPMENT.md).
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('DB_NAME', 'amlife'),
        'USER': os.getenv('DB_USER', 'amlife'),
        'PASSWORD': os.getenv('DB_PASSWORD', ''),
        'HOST': os.getenv('DB_HOST', '127.0.0.1'),
        'PORT': os.getenv('DB_PORT', '5432'),
        # Соединения переиспользует пул (ниже), поэтому CONN_MAX_AGE = 0.
        # Под Daphne (ASGI) CONN_MAX_AGE > 0 копит соединения, пока Postgres
        # не ответит «too many clients» — проверено нагрузочным тестом.
        'CONN_MAX_AGE': 0,
        'OPTIONS': {
            # require — если база на другом сервере (соединение только по TLS)
            'sslmode': os.getenv('DB_SSLMODE', 'prefer'),
            # Если база не отвечает, запрос падает через 5 секунд, а не висит
            'connect_timeout': int(os.getenv('DB_CONNECT_TIMEOUT', '5')),
        },
    }
}

DB_PGBOUNCER = os.getenv('DB_PGBOUNCER', 'False') == 'True'
if DB_PGBOUNCER:
    # Соединения держит PgBouncer (transaction mode), свой пул не нужен
    DATABASES['default']['DISABLE_SERVER_SIDE_CURSORS'] = True
else:
    # Пул соединений psycopg: в каждом процессе (Gunicorn, Daphne, Celery)
    # не больше DB_POOL_MAX_SIZE соединений. Всего: процессы × max_size,
    # это должно быть меньше max_connections в Postgres (по умолчанию 100).
    DATABASES['default']['OPTIONS']['pool'] = {
        'min_size': int(os.getenv('DB_POOL_MIN_SIZE', '1')),
        'max_size': int(os.getenv('DB_POOL_MAX_SIZE', '8')),
        # Все соединения заняты — ждём свободное не дольше 10 секунд
        'timeout': int(os.getenv('DB_POOL_TIMEOUT', '10')),
    }


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = 'ru'

TIME_ZONE = 'Asia/Dushanbe'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/
# На сервере папки лежат отдельно от кода (их раздаёт nginx):
#   STATIC_ROOT=/srv/amlife/static  — файлы админки и Swagger (collectstatic)
#   MEDIA_ROOT=/srv/amlife/media    — фото пользователей
STATIC_URL = '/static/'
STATIC_ROOT = Path(os.getenv('STATIC_ROOT', BASE_DIR / 'staticfiles'))

MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.getenv('MEDIA_ROOT', BASE_DIR / "media"))

# Закрытые файлы (документы для «Проверенного продавца»): НЕ раздаются по ссылке,
# их открывает только администратор через /admin/. На сервере: /srv/amlife/private
PRIVATE_MEDIA_ROOT = Path(os.getenv('PRIVATE_MEDIA_ROOT', BASE_DIR / 'private_media'))

# Загруженные файлы: обычные права, без права на выполнение
FILE_UPLOAD_PERMISSIONS = 0o644
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o755

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# ----- HTTPS на сервере (только когда DEBUG=False) -----
if not DEBUG:
    # nginx принимает HTTPS и передаёт Django обычный HTTP с этим заголовком
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = os.getenv('SECURE_SSL_REDIRECT', 'True') == 'True'
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # HSTS: браузер будет открывать сайт только по HTTPS.
    # Начните с небольшого значения (1 час) и увеличьте, когда убедитесь, что HTTPS работает.
    SECURE_HSTS_SECONDS = int(os.getenv('SECURE_HSTS_SECONDS', '3600'))


# Логи в консоль. На сервере их собирает systemd: journalctl -u amlife-daphne
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'simple': {'format': '{asctime} {levelname} {name}: {message}', 'style': '{'},
    },
    'handlers': {
        'console': {'class': 'logging.StreamHandler', 'formatter': 'simple'},
    },
    'root': {
        'handlers': ['console'],
        'level': LOG_LEVEL,
    },
    'loggers': {
        # У Django свой вывод в консоль — не дублируем его через root
        'django': {
            'handlers': ['console'],
            'level': LOG_LEVEL,
            'propagate': False,
        },
    },
}
