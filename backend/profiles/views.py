from django.db.models import Avg, Count
from rest_framework import viewsets, filters
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticatedOrReadOnly, IsAuthenticated
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema

from server.permissions import IsOwnerOrReadOnly
from server.swagger import MultipartMixin
from server.validators import get_int_param
from catalog.filters import city_param
from .filters import (
    account_type_param,
    follower_param,
    following_param,
    profile_param,
    type_param,
    user_param,
)
from .models import Profile, Follow, Favorite, Review
from .serializers import (
    ProfileSerializer,
    FollowSerializer,
    FavoriteSerializer,
    ReviewSerializer,
    FAVORITE_MODELS,
)


class ProfileViewSet(MultipartMixin, viewsets.ModelViewSet):
    """
    Профили создаются автоматически при регистрации,
    поэтому здесь только просмотр и редактирование.
    """

    serializer_class = ProfileSerializer
    permission_classes = [
        IsAuthenticatedOrReadOnly,
        IsOwnerOrReadOnly,
    ]
    owner_field = 'user'
    http_method_names = ['get', 'put', 'patch', 'head', 'options']

    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['full_name', 'user__username', 'bio']
    ordering_fields = ['created_at', 'full_name']
    ordering = ['id']

    def get_queryset(self):
        queryset = Profile.objects.select_related('user').annotate(
            rating_avg=Avg('received_reviews__rating'),
            reviews_total=Count('received_reviews', distinct=True),
            followers_total=Count('user__followers_users', distinct=True),
        )

        account_type = self.request.query_params.get('account_type')
        city = self.request.query_params.get('city')
        user = get_int_param(self.request, 'user')

        if account_type:
            queryset = queryset.filter(account_type=account_type)

        if city:
            queryset = queryset.filter(city__icontains=city)

        if user:
            queryset = queryset.filter(user_id=user)

        return queryset

    @swagger_auto_schema(manual_parameters=[account_type_param, city_param, user_param])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @action(detail=False, methods=['get'], url_path='me/stats', permission_classes=[IsAuthenticated])
    def stats(self, request):
        """Статистика моих объявлений: ?days=7 | 30 | 90."""
        from .stats import seller_stats
        try:
            days = int(request.query_params.get('days', 30))
        except ValueError:
            days = 30
        return Response(seller_stats(request.user, max(1, min(days, 90))))

    @action(
        detail=False,
        methods=['get', 'patch'],
        permission_classes=[IsAuthenticated],
    )
    def me(self, request):
        """Мой профиль: посмотреть (GET) или изменить (PATCH, можно с аватаром)."""
        profile = request.user.profile

        if request.method == 'PATCH':
            serializer = self.get_serializer(
                profile,
                data=request.data,
                partial=True
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)

        return Response(self.get_serializer(profile).data)


class FollowViewSet(viewsets.ModelViewSet):
    serializer_class = FollowSerializer

    permission_classes = [
        IsAuthenticatedOrReadOnly,
        IsOwnerOrReadOnly,
    ]
    owner_field = 'follower'

    http_method_names = ['get', 'post', 'delete', 'head', 'options']

    def get_queryset(self):
        queryset = Follow.objects.select_related(
            'follower',
            'following'
        ).order_by('-created_at')

        follower = get_int_param(self.request, 'follower')
        following = get_int_param(self.request, 'following')

        if follower:
            queryset = queryset.filter(follower_id=follower)

        if following:
            queryset = queryset.filter(following_id=following)

        return queryset

    @swagger_auto_schema(manual_parameters=[follower_param, following_param])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(follower=self.request.user)


class FavoriteViewSet(viewsets.ModelViewSet):
    serializer_class = FavoriteSerializer

    permission_classes = [IsAuthenticated, IsOwnerOrReadOnly]
    owner_field = 'user'

    http_method_names = ['get', 'post', 'delete', 'head', 'options']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Favorite.objects.none()

        queryset = Favorite.objects.filter(
            user=self.request.user
        ).select_related('content_type', 'user').prefetch_related(
            'content_object'
        ).order_by('-created_at')

        object_type = self.request.query_params.get('type')

        if object_type in FAVORITE_MODELS:
            queryset = queryset.filter(content_type__model=object_type)

        return queryset

    @swagger_auto_schema(manual_parameters=[type_param])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [
        IsAuthenticatedOrReadOnly,
        IsOwnerOrReadOnly,
    ]
    owner_field = 'author'

    def get_queryset(self):
        queryset = Review.objects.select_related(
            'author', 'profile'
        ).order_by('-created_at')

        profile = get_int_param(self.request, 'profile')

        if profile:
            queryset = queryset.filter(profile_id=profile)

        return queryset

    @swagger_auto_schema(manual_parameters=[profile_param])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)
