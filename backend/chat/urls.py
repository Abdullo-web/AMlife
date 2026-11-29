from django.urls import path

from .attachments import MessageUploadView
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
    # Раньше router: иначе «upload» приняли бы за id сообщения
    path('messages/upload/', MessageUploadView.as_view(), name='message-upload'),
] + router.urls