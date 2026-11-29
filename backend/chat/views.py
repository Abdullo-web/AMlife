import logging

import redis
from django.db.models import Count, Prefetch, Q

from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema, no_body

from server.validators import get_int_param
from . import presence
from moderation.utils import BLOCKED_MESSAGE, block_relations, is_blocked

from .models import Conversation, Message
from .serializers import ConversationSerializer, MessageSerializer
from .utils import send_to_conversation


logger = logging.getLogger(__name__)


class ConversationViewSet(viewsets.ModelViewSet):
    """
    Переписки текущего пользователя (новые сверху).

    Сообщения в реальном времени: WebSocket
    ws://<host>/ws/chat/<conversation_id>/?ticket=<билет из /api/chat/ws-ticket/>
    """

    serializer_class = ConversationSerializer
    permission_classes = [IsAuthenticated]

    http_method_names = ['get', 'post', 'head', 'options']

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request.user.is_authenticated:
            context['blocks'] = block_relations(self.request.user)
        return context

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Conversation.objects.none()

        user = self.request.user

        return Conversation.objects.filter(
            participants=user
        ).annotate(
            unread_total=Count(
                'messages',
                filter=Q(messages__is_read=False) & ~Q(messages__sender=user),
                distinct=True
            )
        ).prefetch_related(
            'participants__profile',
            # Только последнее сообщение каждой переписки — одним запросом на все
            Prefetch(
                'messages',
                queryset=Message.objects.select_related('sender').order_by('-created_at')[:1],
                to_attr='latest_messages',
            ),
        ).order_by('-updated_at')

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        second_user = serializer.validated_data['participants'][0]

        # Заблокировали друг друга — переписку не открываем
        if is_blocked(request.user, second_user):
            raise PermissionDenied(BLOCKED_MESSAGE)

        conversation = Conversation.objects.annotate(
            participants_count=Count('participants')
        ).filter(
            participants=request.user
        ).filter(
            participants=second_user
        ).filter(
            participants_count=2
        ).first()

        if conversation:
            return Response(
                self.get_serializer(conversation).data,
                status=status.HTTP_200_OK
            )

        conversation = Conversation.objects.create()
        conversation.participants.add(request.user, second_user)

        return Response(
            self.get_serializer(conversation).data,
            status=status.HTTP_201_CREATED
        )

    @swagger_auto_schema(
        request_body=no_body,
        responses={200: 'Сообщения отмечены как прочитанные'},
    )
    @action(detail=True, methods=['post'])
    def read(self, request, pk=None):
        # get_object() ищет только среди моих переписок: чужая → 404
        conversation = self.get_object()
        conversation.mark_read(request.user)

        send_to_conversation(conversation.id, {
            'type': 'read_receipt',
            'reader_id': request.user.id,
            'conversation': conversation.id,
        })

        return Response({
            'message': 'Сообщения отмечены как прочитанные.'
        })


conversation_param = openapi.Parameter(
    'conversation',
    openapi.IN_QUERY,
    description='ID переписки',
    type=openapi.TYPE_INTEGER,
)


class MessageViewSet(viewsets.ModelViewSet):
    serializer_class = MessageSerializer
    permission_classes = [IsAuthenticated]

    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Message.objects.none()

        queryset = Message.objects.filter(
            conversation__participants=self.request.user
        ).select_related(
            'sender',
            'conversation'
        )

        conversation_id = get_int_param(self.request, 'conversation')

        if conversation_id:
            queryset = queryset.filter(
                conversation_id=conversation_id
            )

        return queryset.order_by('created_at')

    @swagger_auto_schema(manual_parameters=[conversation_param])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        conversation = serializer.validated_data['conversation']

        if not conversation.participants.filter(
            id=request.user.id
        ).exists():
            raise PermissionDenied(
                'Вы не являетесь участником переписки.'
            )

        others = conversation.participants.exclude(id=request.user.id).values_list('id', flat=True)
        if any(is_blocked(request.user, other) for other in others):
            raise PermissionDenied(BLOCKED_MESSAGE)

        message, created = Message.create_once(
            conversation_id=conversation.id,
            sender=request.user,
            text=serializer.validated_data['text'],
            client_id=serializer.validated_data.get('client_id'),
        )

        if created:
            # Чтобы собеседник сразу увидел сообщение в открытом чате
            send_to_conversation(message.conversation_id, {
                'type': 'chat_message',
                'message': message.to_dict(),
            })

        # 201 — новое сообщение, 200 — такое сообщение (client_id) уже было
        return Response(
            self.get_serializer(message).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


class WebSocketTicketView(APIView):
    """
    Одноразовый билет для подключения к WebSocket.

    Access-токен в адресе WebSocket может попасть в логи серверов и прокси,
    поэтому лучше подключаться так:
        1) POST /api/chat/ws-ticket/  (с заголовком Authorization)
        2) ws://<host>/ws/chat/<id>/?ticket=<ticket>  в течение 60 секунд
    """

    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        request_body=no_body,
        responses={
            200: openapi.Response('Билет', openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'ticket': openapi.Schema(type=openapi.TYPE_STRING),
                    'expires_in': openapi.Schema(type=openapi.TYPE_INTEGER, description='секунд'),
                },
            )),
            503: 'Redis недоступен',
        }
    )
    def post(self, request):
        try:
            ticket = presence.create_ws_ticket(request.user.id)
        except redis.RedisError:
            logger.exception('Не удалось создать билет для WebSocket')
            return Response(
                {'detail': 'Чат временно недоступен (Redis не отвечает).'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        return Response({
            'ticket': ticket,
            'expires_in': presence.TICKET_LIFETIME,
        })
