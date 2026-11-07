from django.db.models import Count, Exists, OuterRef, Value
from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticatedOrReadOnly, IsAuthenticated
from rest_framework.response import Response
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema, no_body

from server.permissions import IsOwnerOrReadOnly
from server.swagger import MultipartMixin
from server.validators import get_int_param
from .models import Post, Like, Comment
from .serializers import PostSerializer, LikeSerializer, CommentSerializer


author_param = openapi.Parameter(
    'author',
    openapi.IN_QUERY,
    description='ID автора (пользователя). Например, свои посты: ?author=<мой id>',
    type=openapi.TYPE_INTEGER,
)

post_param = openapi.Parameter(
    'post',
    openapi.IN_QUERY,
    description='ID поста',
    type=openapi.TYPE_INTEGER,
)


class PostViewSet(MultipartMixin, viewsets.ModelViewSet):
    serializer_class = PostSerializer

    permission_classes = [
        IsAuthenticatedOrReadOnly,
        IsOwnerOrReadOnly,
    ]
    owner_field = 'author'

    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['title', 'description']
    ordering_fields = ['created_at']
    ordering = ['-created_at']

    def get_queryset(self):
        queryset = Post.objects.select_related('author').annotate(
            likes_total=Count('likes_post', distinct=True),
            comments_total=Count('comments_post', distinct=True),
        )

        user = self.request.user

        if user.is_authenticated:
            queryset = queryset.annotate(
                liked_by_me=Exists(
                    Like.objects.filter(post=OuterRef('pk'), user=user)
                )
            )
        else:
            queryset = queryset.annotate(liked_by_me=Value(False))

        author = get_int_param(self.request, 'author')

        if author:
            queryset = queryset.filter(author_id=author)

        return queryset

    @swagger_auto_schema(manual_parameters=[author_param])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    @swagger_auto_schema(
        method='post',
        request_body=no_body,
        responses={201: 'Лайк поставлен', 200: 'Лайк уже был'},
    )
    @swagger_auto_schema(
        method='delete',
        responses={204: 'Лайк убран', 404: 'Лайка не было'},
    )
    @action(
        detail=True,
        methods=['post', 'delete'],
        permission_classes=[IsAuthenticated],
    )
    def like(self, request, pk=None):
        """POST — поставить лайк, DELETE — убрать лайк."""
        post = self.get_object()

        if request.method == 'POST':
            like, created = Like.objects.get_or_create(user=request.user, post=post)
            return Response(
                {'liked': True, 'likes_count': post.likes_post.count()},
                status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
            )

        deleted, _ = Like.objects.filter(user=request.user, post=post).delete()

        if not deleted:
            return Response(
                {'detail': 'Вы не ставили лайк этому посту.'},
                status=status.HTTP_404_NOT_FOUND
            )

        return Response(status=status.HTTP_204_NO_CONTENT)


class LikeViewSet(viewsets.ModelViewSet):
    serializer_class = LikeSerializer

    permission_classes = [
        IsAuthenticatedOrReadOnly,
        IsOwnerOrReadOnly,
    ]
    owner_field = 'user'

    # Лайк нельзя "изменить" — только поставить или удалить
    http_method_names = ['get', 'post', 'delete', 'head', 'options']

    def get_queryset(self):
        queryset = Like.objects.select_related('user', 'post').order_by('-created_at')

        post = get_int_param(self.request, 'post')

        if post:
            queryset = queryset.filter(post_id=post)

        return queryset

    @swagger_auto_schema(manual_parameters=[post_param])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class CommentViewSet(viewsets.ModelViewSet):
    serializer_class = CommentSerializer

    permission_classes = [
        IsAuthenticatedOrReadOnly,
        IsOwnerOrReadOnly,
    ]
    owner_field = 'user'

    def get_queryset(self):
        queryset = Comment.objects.select_related('user', 'post').order_by('created_at')

        post = get_int_param(self.request, 'post')

        if post:
            queryset = queryset.filter(post_id=post)

        return queryset

    @swagger_auto_schema(manual_parameters=[post_param])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
