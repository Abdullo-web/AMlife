from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import ConversationViewSet, MessageViewSet, WebSocketTicketView

router = DefaultRouter()

router.register(
    'conversations',
    ConversationViewSet,
    basename='conversations'
)

router.register(
    'messages',
    MessageViewSet,
    basename='messages'
)

urlpatterns = [
    path('ws-ticket/', WebSocketTicketView.as_view(), name='ws-ticket'),
] + router.urls