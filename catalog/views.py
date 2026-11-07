from django.contrib.contenttypes.models import ContentType
from django.db import IntegrityError
from django.core.cache import cache
from django.db.models import Count, F, ProtectedError, Q
from rest_framework import mixins, viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle
from drf_yasg.utils import no_body, swagger_auto_schema

from server.api_cache import CachedReadMixin
from server.permissions import IsOwnerOrReadOnly, IsAdminOrReadOnly
from server.swagger import MultipartMixin
from server.validators import get_int_param, get_price_param
from .models import Category, ListingComment, ListingLike, Service, Product
from .serializers import CategorySerializer, ListingCommentSerializer, ServiceSerializer, ProductSerializer
from .filters import (
    category_param,
    city_param,
    owner_param,
    price_min_param,
    price_max_param,
)


class CategoryViewSet(CachedReadMixin, viewsets.ModelViewSet):
    """Смотреть могут все. Создавать, менять и удалять — только администратор."""

    serializer_class = CategorySerializer
    permission_classes = [IsAdminOrReadOnly]
    pagination_class = None  # категорий немного, отдаём все сразу
    cache_group = 'catalog'  # ответ одинаков для всех — из кеша Redis

    def get_queryset(self):
        return Category.objects.annotate(
            # проданные не считаем
            products_total=Count('products', filter=Q(products__is_sold=False), distinct=True),
            services_total=Count('services', distinct=True),
        ).order_by('name')

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {'detail': 'Нельзя удалить категорию, в которой есть товары или услуги.'},
                status=status.HTTP_400_BAD_REQUEST
            )


class CatalogItemViewSet(CachedReadMixin, MultipartMixin, viewsets.ModelViewSet):
    """
    Общая логика для товаров и услуг.
    В наследнике нужно указать model, serializer_class и required_account_type.
    """

    model = None
    required_account_type = None
    create_error_message = ''

    permission_classes = [
        IsAuthenticatedOrReadOnly,
        IsOwnerOrReadOnly,
    ]
    owner_field = 'owner'
    cache_group = 'catalog'  # списки и карточки — из кеша Redis (server/api_cache.py)
    throttle_scope = None  # у отдельных действий свой лимит (например, «просмотр»)

    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['title', 'description', 'city', 'category__name']
    # ?ordering=-views_count — «Популярные»
    ordering_fields = ['created_at', 'price', 'title', 'views_count']
    ordering = ['-created_at']

    def get_queryset(self):
        queryset = self.model.objects.select_related('owner', 'category')

        category = get_int_param(self.request, 'category')
        owner = get_int_param(self.request, 'owner')
        price_min = get_price_param(self.request, 'price_min')
        price_max = get_price_param(self.request, 'price_max')
        city = self.request.query_params.get('city')

        if category:
            queryset = queryset.filter(category_id=category)

        if owner:
            queryset = queryset.filter(owner_id=owner)

        if city:
            queryset = queryset.filter(city__icontains=city)

        if price_min is not None:
            queryset = queryset.filter(price__gte=price_min)

        if price_max is not None:
            queryset = queryset.filter(price__lte=price_max)

        # Проданные товары в списках не показываем. Владельцу в «Моих объявлениях»
        # сайт передаёт ?include_sold=1 (отдельный адрес — отдельный кеш).
        # Карточка проданного товара по прямой ссылке открывается.
        if (
            hasattr(self.model, 'is_sold')
            and self.action == 'list'
            and self.request.query_params.get('include_sold') not in ('1', 'true')
        ):
            queryset = queryset.filter(is_sold=False)

        return queryset

    @swagger_auto_schema(
        manual_parameters=[
            category_param,
            city_param,
            owner_param,
            price_min_param,
            price_max_param,
        ]
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def perform_create(self, serializer):
        user = self.request.user

        if not user.is_staff and user.profile.account_type != self.required_account_type:
            raise PermissionDenied(self.create_error_message)

        serializer.save(owner=user)

    # ----- Просмотры -----

    @swagger_auto_schema(request_body=no_body, responses={200: 'views_count'})
    @action(detail=True, methods=['post'], permission_classes=[AllowAny], throttle_scope='views')
    def view(self, request, pk=None):
        """
        Засчитать просмотр. Сайт вызывает при открытии карточки.
        Один посетитель (пользователь или IP) — не чаще раза в час; свои не считаются.
        Кеш каталога не сбрасывается: число обновится в списках в течение минуты.
        """
        item = self.get_object()
        model = type(item)
        # Посетитель: пользователь или IP (с учётом nginx — NUM_PROXIES)
        visitor = f'u{request.user.pk}' if request.user.is_authenticated else f'ip{BaseThrottle().get_ident(request)}'

        if request.user.pk != item.owner_id and cache.add(f'view:{model._meta.model_name}:{item.pk}:{visitor}', 1, 3600):
            model.objects.filter(pk=item.pk).update(views_count=F('views_count') + 1)

        views = model.objects.filter(pk=item.pk).values_list('views_count', flat=True).first()
        return Response({'views_count': views})

    # ----- Лайки и комментарии (не кешируются: «мой лайк» у каждого свой) -----

    def _likes(self, item, user):
        likes = ListingLike.objects.filter(
            content_type=ContentType.objects.get_for_model(item), object_id=item.pk
        )
        return {
            'likes_count': likes.count(),
            'is_liked': user.is_authenticated and likes.filter(user=user).exists(),
            'comments_count': ListingComment.objects.filter(
                content_type=ContentType.objects.get_for_model(item), object_id=item.pk
            ).count(),
        }

    @swagger_auto_schema(method='get', responses={200: 'likes_count, is_liked, comments_count'})
    @swagger_auto_schema(method='post', request_body=no_body, responses={200: 'Лайк поставлен'})
    @swagger_auto_schema(method='delete', responses={200: 'Лайк убран'})
    @action(detail=True, methods=['get', 'post', 'delete'], permission_classes=[IsAuthenticatedOrReadOnly])
    def like(self, request, pk=None):
        """GET — сколько лайков и мой ли; POST — поставить; DELETE — убрать."""
        item = self.get_object()
        content_type = ContentType.objects.get_for_model(item)

        if request.method == 'POST':
            try:
                ListingLike.objects.get_or_create(user=request.user, content_type=content_type, object_id=item.pk)
            except IntegrityError:
                pass  # тот же лайк одновременно из двух вкладок
        elif request.method == 'DELETE':
            ListingLike.objects.filter(user=request.user, content_type=content_type, object_id=item.pk).delete()

        return Response(self._likes(item, request.user))

    @swagger_auto_schema(method='get', responses={200: ListingCommentSerializer(many=True)})
    @swagger_auto_schema(method='post', request_body=ListingCommentSerializer, responses={201: ListingCommentSerializer})
    @action(detail=True, methods=['get', 'post'], permission_classes=[IsAuthenticatedOrReadOnly])
    def comments(self, request, pk=None):
        """GET — комментарии (сначала старые), POST — добавить."""
        item = self.get_object()
        content_type = ContentType.objects.get_for_model(item)

        if request.method == 'POST':
            serializer = ListingCommentSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save(user=request.user, content_type=content_type, object_id=item.pk)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        queryset = ListingComment.objects.filter(
            content_type=content_type, object_id=item.pk
        ).select_related('user').order_by('created_at')
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(ListingCommentSerializer(page, many=True).data)


class ServiceViewSet(CatalogItemViewSet):
    model = Service
    serializer_class = ServiceSerializer
    required_account_type = 'master'
    create_error_message = 'Создавать услуги могут только мастера (account_type = master).'


class ProductViewSet(CatalogItemViewSet):
    model = Product
    serializer_class = ProductSerializer
    required_account_type = 'shop'
    create_error_message = 'Создавать товары могут только магазины (account_type = shop).'


class ListingCommentViewSet(mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """
    Удалить комментарий к товару или услуге:
    автор комментария, владелец объявления или администратор.
    """

    permission_classes = [IsAuthenticated]
    queryset = ListingComment.objects.select_related('content_type')

    def perform_destroy(self, comment):
        user = self.request.user
        listing = comment.content_type.get_object_for_this_type(pk=comment.object_id)
        if comment.user_id != user.id and listing.owner_id != user.id and not user.is_staff:
            raise PermissionDenied('Удалить можно только свой комментарий или комментарий к своему объявлению.')
        comment.delete()
