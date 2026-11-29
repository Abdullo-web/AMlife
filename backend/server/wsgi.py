"""
WSGI config for server project.

Используется только обычными WSGI-серверами (например, gunicorn).
WebSocket-чат через WSGI не работает — для него нужен ASGI (daphne, см. asgi.py).
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'server.settings')

application = get_wsgi_application()
