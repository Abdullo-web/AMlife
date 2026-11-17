from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.http import Http404
from django.urls import path, include
from rest_framework import permissions
from drf_yasg import openapi
from drf_yasg.views import get_schema_view
from catalog.image_search_views import ImageSearchView


API_DESCRIPTION = """
API для услуг, товаров и публикаций.

**Вход:** POST /api/accounts/login/ → получите `access`, нажмите **Authorize** и введите `Bearer <access>`.

**Списки** разбиты на страницы: `?page=2&page_size=20`. Ответ: `{count, next, previous, results}`.

**Чат в реальном времени (WebSocket)** — подробно в docs/CHAT.md:
1. `POST /api/chat/ws-ticket/` → `{ticket}` (одноразовый, 60 секунд)
2. `ws://<host>/ws/chat/<conversation_id>/?ticket=<ticket>`

Клиент отправляет: `{"type": "message", "text": "...", "client_id": "uuid"}`,
`{"type": "typing"}`, `{"type": "typing_stopped"}`, `{"type": "read"}`, `{"type": "ping"}`.

Сервер присылает события с полем `type`: `message`, `read_receipt`, `typing`,
`typing_stopped`, `presence` (online/offline), `pong`, `error`.
"""


schema_view = get_schema_view(
    openapi.Info(
        title='Marketplace API',
        default_version='v1',
        description=API_DESCRIPTION,
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
    authentication_classes=[],
)

def docs_only_for_allowed(view):
    """
    Документация API видна всем только при API_DOCS_PUBLIC=True (локально).
    На сервере — только администратору, вошедшему в /admin/.
    Остальным 404: посторонний не узнает даже, что документация есть.
    """

    def wrapped(request, *args, **kwargs):
        user = request.user
        if not settings.API_DOCS_PUBLIC and not (user.is_authenticated and user.is_staff):
            raise Http404
        return view(request, *args, **kwargs)

    return wrapped


swagger_ui = docs_only_for_allowed(schema_view.with_ui('swagger', cache_timeout=0))
redoc_ui = docs_only_for_allowed(schema_view.with_ui('redoc', cache_timeout=0))

urlpatterns = [
    path('admin/', admin.site.urls),
    # Сам адрес /api/ открывает Swagger. Должен стоять раньше include('...') с 'api/'
    path('api/', swagger_ui, name='api-docs'),
    path('api/accounts/', include('accounts.urls')),
    path('api/', include('profiles.urls')),
    path('api/', include('catalog.urls')),
    path('api/', include('posts.urls')),
    path('api/chat/', include('chat.urls')),
    path('api/', include('moderation.urls')),
    path('api/', include('notifications.urls')),
    path('api/', include('bookings.urls')),
    path('api/', include('stories.urls')),
    path("api/search/image/",ImageSearchView.as_view(),name="image-search"),
    path('swagger/', swagger_ui, name='schema-swagger-ui'),
    path('redoc/', redoc_ui, name='schema-redoc'),
]


if settings.DEBUG:
    # Файлы админки и Swagger для Gunicorn в разработке (на сервере их раздаёт nginx)
    urlpatterns += staticfiles_urlpatterns()
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )