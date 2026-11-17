"""
Сторис.

GET    /api/stories/              — активные сторис, сгруппированы по авторам
POST   /api/stories/              — опубликовать (multipart: image, caption?) — магазины и мастера
DELETE /api/stories/<id>/         — удалить свою
POST   /api/stories/<id>/view/    — отметить просмотренной
GET    /api/stories/<id>/viewers/ — кто смотрел (только автор)
"""

from django.db import IntegrityError
from django.db.models import Exists, OuterRef
from django.utils import timezone
from drf_yasg.utils import no_body, swagger_auto_schema
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from moderation.utils import block_relations
from profiles.models import Follow
from server.validators import validate_image_file

from .models import MAX_ACTIVE_STORIES, Story, StoryView


def person(user, request):
    profile = getattr(user, 'profile', None)
    avatar = profile.avatar.url if profile and profile.avatar else None
    return {
        'id': user.id,
        'username': user.username,
        'full_name': profile.full_name if profile else '',
        'avatar': request.build_absolute_uri(avatar) if avatar else None,
        'profile_id': profile.id if profile else None,
        'is_verified': bool(profile and profile.is_verified),
    }


class StoryCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Story
        fields = ['image', 'caption']

    def validate_image(self, value):
        return validate_image_file(value)


class StoryViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticatedOrReadOnly]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    serializer_class = StoryCreateSerializer

    def get_queryset(self):
        return Story.objects.filter(expires_at__gt=timezone.now(), author__is_active=True)

    def list(self, request):
        user = request.user
        stories = self.get_queryset().select_related('author__profile')
        following, hidden = set(), set()
        if user.is_authenticated:
            stories = stories.annotate(seen=Exists(StoryView.objects.filter(story=OuterRef('pk'), viewer=user)))
            following = set(Follow.objects.filter(follower=user).values_list('following_id', flat=True))
            mine, me = block_relations(user)
            hidden = mine | me

        groups = {}
        for story in stories:
            if story.author_id in hidden:
                continue
            group = groups.setdefault(story.author_id, {'author': person(story.author, request), 'stories': []})
            group['stories'].append({
                'id': story.id,
                'image': request.build_absolute_uri(story.image.url),
                'caption': story.caption,
                'created_at': story.created_at,
                'seen': bool(getattr(story, 'seen', False)),
            })

        result = []
        for author_id, group in groups.items():
            group['has_unseen'] = any(not s['seen'] for s in group['stories'])
            group['is_mine'] = author_id == user.pk
            group['latest'] = group['stories'][-1]['created_at']
            result.append(group)
        # Свои — первыми, потом подписки, непросмотренные, свежие
        result.sort(key=lambda g: (not g['is_mine'], g['author']['id'] not in following, not g['has_unseen'], -g['latest'].timestamp()))
        for group in result:
            group.pop('latest')
        return Response(result[:50])

    @swagger_auto_schema(request_body=StoryCreateSerializer)
    def create(self, request):
        if request.user.profile.account_type == 'customer':
            raise PermissionDenied('Сторис публикуют магазины и мастера.')
        if self.get_queryset().filter(author=request.user).count() >= MAX_ACTIVE_STORIES:
            return Response({'detail': f'Не больше {MAX_ACTIVE_STORIES} сторис за сутки.'}, status=status.HTTP_400_BAD_REQUEST)
        serializer = StoryCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        story = serializer.save(author=request.user)
        return Response({'id': story.id, 'image': request.build_absolute_uri(story.image.url), 'caption': story.caption},
                        status=status.HTTP_201_CREATED)

    def destroy(self, request, pk=None):
        story = Story.objects.filter(pk=pk, author=request.user).first()
        if story is None:
            return Response({'detail': 'Не найдено.'}, status=status.HTTP_404_NOT_FOUND)
        story.image.delete(save=False)
        story.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @swagger_auto_schema(request_body=no_body)
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def view(self, request, pk=None):
        story = self.get_queryset().filter(pk=pk).first()
        if story is None:
            return Response({'detail': 'Сторис уже исчезла.'}, status=status.HTTP_404_NOT_FOUND)
        if story.author_id != request.user.pk:
            try:
                StoryView.objects.get_or_create(story=story, viewer=request.user)
            except IntegrityError:
                pass
        return Response({'ok': True})

    @action(detail=True, methods=['get'], permission_classes=[IsAuthenticated])
    def viewers(self, request, pk=None):
        story = Story.objects.filter(pk=pk, author=request.user).first()
        if story is None:
            raise PermissionDenied('Зрителей видит только автор.')
        views = story.views.select_related('viewer__profile').order_by('-created_at')
        return Response({'count': views.count(), 'results': [person(v.viewer, request) for v in views[:200]]})
