from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from profiles.models import Follow

from .models import Block, Report
from .serializers import BlockSerializer, ReportSerializer
from .utils import block_relations

User = get_user_model()


class ReportViewSet(viewsets.GenericViewSet):
    """Пожаловаться: POST /api/reports/ {type, id, reason, text}."""

    permission_classes = [IsAuthenticated]
    serializer_class = ReportSerializer
    throttle_scope = 'reports'

    @swagger_auto_schema(request_body=ReportSerializer, responses={201: 'Жалоба отправлена', 200: 'Уже жаловались'})
    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        report, created = Report.objects.get_or_create(
            reporter=request.user,
            content_type=data['content_type'],
            object_id=data['id'],
            defaults={'reason': data['reason'], 'text': data.get('text', '')},
        )
        return Response(
            {'detail': 'Спасибо! Модератор проверит жалобу.' if created else 'Вы уже отправили жалобу на это.'},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class BlockViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """
    Мои блокировки.
    GET /api/blocks/ — список, POST {user} — заблокировать,
    DELETE /api/blocks/<id пользователя>/ — разблокировать,
    GET /api/blocks/status/?user=<id> — {blocked_by_me, blocked_me}.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = BlockSerializer

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Block.objects.none()
        return Block.objects.filter(blocker=self.request.user).select_related('blocked__profile').order_by('-created_at')

    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        blocked_id = serializer.validated_data['blocked_id']
        if blocked_id == request.user.pk:
            return Response({'user': ['Нельзя заблокировать самого себя.']}, status=status.HTTP_400_BAD_REQUEST)
        get_object_or_404(User, pk=blocked_id)

        with transaction.atomic():
            block, created = Block.objects.get_or_create(blocker=request.user, blocked_id=blocked_id)
            # Подписки друг на друга снимаются
            Follow.objects.filter(
                Q(follower=request.user, following_id=blocked_id) | Q(follower_id=blocked_id, following=request.user)
            ).delete()
        return Response(self.get_serializer(block).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    def destroy(self, request, pk=None):
        Block.objects.filter(blocker=request.user, blocked_id=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @swagger_auto_schema(manual_parameters=[openapi.Parameter('user', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, required=True)])
    @action(detail=False, methods=['get'])
    def status(self, request):
        try:
            other = int(request.query_params.get('user', ''))
        except ValueError:
            return Response({'user': ['Укажите id пользователя.']}, status=status.HTTP_400_BAD_REQUEST)
        mine, me = block_relations(request.user)
        return Response({'blocked_by_me': other in mine, 'blocked_me': other in me})
