from drf_yasg.utils import no_body, swagger_auto_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Notification
from .serializers import NotificationSerializer


class NotificationViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """
    Мои уведомления (новые сверху).
    GET /unread-count/ — число непрочитанных, POST /read-all/, POST /<id>/read/.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Notification.objects.none()
        return Notification.objects.filter(recipient=self.request.user).select_related('actor__profile')

    @action(detail=False, methods=['get'], url_path='unread-count')
    def unread_count(self, request):
        return Response({'count': Notification.objects.filter(recipient=request.user, is_read=False).count()})

    @swagger_auto_schema(request_body=no_body)
    @action(detail=False, methods=['post'], url_path='read-all')
    def read_all(self, request):
        updated = Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        return Response({'updated': updated})

    @swagger_auto_schema(request_body=no_body)
    @action(detail=True, methods=['post'])
    def read(self, request, pk=None):
        Notification.objects.filter(recipient=request.user, pk=pk).update(is_read=True)
        return Response({'ok': True})
