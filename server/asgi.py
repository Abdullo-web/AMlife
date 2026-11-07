import os

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'server.settings')

from django.core.asgi import get_asgi_application
from django.contrib.staticfiles.handlers import ASGIStaticFilesHandler

django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter

from chat.routing import websocket_urlpatterns
from chat.middleware import JWTAuthMiddleware


application = ProtocolTypeRouter({
    'http': ASGIStaticFilesHandler(django_asgi_app),

    'websocket': JWTAuthMiddleware(
        URLRouter(websocket_urlpatterns)
    ),
})