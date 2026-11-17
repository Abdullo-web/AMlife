from django.contrib.contenttypes.models import ContentType
from django.db import IntegrityError
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, F, ProtectedError, Q, prefetch_related_objects
from rest_framework import filters, mixins, serializers, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle
from drf_yasg import openapi
from drf_yasg.utils import no_body, swagger_auto_schema

from server.api_cache import CachedReadMixin
from server.permissions import IsOwnerOrReadOnly, IsAdminOrReadOnly
from server.swagger import MultipartMixin
from server.validators import get_int_param, get_price_param, validate_image_file
from .models import (
    MAX_EXTRA_IMAGES, MAX_SAVED_SEARCHES, Category, ListingComment, ListingDailyView, ListingImage, ListingLike,
    SavedSearch, Service, Product,
)
from .serializers import (
    CategorySerializer, ListingCommentSerializer, ProductSerializer, SavedSearchSerializer, ServiceSerializer,
)
from .smart import price_hint, recommendations, remember_view, similar_items
from .filters import (
    category_param,
    city_param,
    owner_param,
    price_min_param,
    price_max_param,
)


def count_daily_view(item):
    """+1 к просмотрам объявления за сегодня (для графика в статистике продавца)."""
    from django.utils import timezone
    key = {
        'content_type': ContentType.objects.get_for_model(item),
        'object_id': item.pk,
        'date': timezone.localdate(),
    }
    if not ListingDailyView.objects.filter(**key).update(views=F('views') + 1):
        try:
            ListingDailyView.objects.create(owner_id=item.owner_id, views=1, **key)
        except IntegrityError:  # первый просмотр дня пришёл одновременно из двух запросов
            ListingDailyView.objects.filter(**key).update(views=F('views') + 1)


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
        # gallery — доп. фото одним запросом на всю страницу списка
        queryset = self.model.objects.select_related('owner', 'category').prefetch_related('gallery')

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

    # ----- Дополнительные фото (только владелец) -----

    @swagger_auto_schema(
        manual_parameters=[openapi.Parameter('images', openapi.IN_FORM, type=openapi.TYPE_FILE, description='Одно или несколько фото')],
        responses={201: 'Список всех доп. фото'},
    )
    @action(detail=True, methods=['post'], url_path='images', parser_classes=[MultiPartParser, FormParser])
    def add_images(self, request, pk=None):
        """Добавить фото в галерею (поле images, можно несколько). Всего доп. фото — до 9."""
        item = self.get_object()  # IsOwnerOrReadOnly: чужое — 403
        files = request.FILES.getlist('images')
        if not files:
            return Response({'images': ['Выберите хотя бы одно фото.']}, status=status.HTTP_400_BAD_REQUEST)

        content_type = ContentType.objects.get_for_model(item)
        existing = ListingImage.objects.filter(content_type=content_type, object_id=item.pk)
        if existing.count() + len(files) > MAX_EXTRA_IMAGES:
            return Response(
                {'images': [f'Не больше {MAX_EXTRA_IMAGES} дополнительных фото (уже {existing.count()}).']},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            # ImageField открывает файл через Pillow (не картинка — ошибка), затем размер и формат
            files = [validate_image_file(serializers.ImageField().run_validation(file)) for file in files]
        except serializers.ValidationError as error:
            return Response({'images': error.detail}, status=status.HTTP_400_BAD_REQUEST)
        except DjangoValidationError as error:  # Pillow не открыл файл — это не картинка
            return Response({'images': list(error.messages)}, status=status.HTTP_400_BAD_REQUEST)

        start = (existing.order_by('-position').values_list('position', flat=True).first() or 0) + 1
        for offset, file in enumerate(files):
            ListingImage.objects.create(content_type=content_type, object_id=item.pk, image=file, position=start + offset)

        item = self.get_queryset().get(pk=item.pk)
        return Response(self.get_serializer(item).data['images'], status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['delete'], url_path=r'images/(?P<image_id>\d+)')
    def delete_image(self, request, pk=None, image_id=None):
        """Удалить одно доп. фото."""
        item = self.get_object()
        deleted, _ = ListingImage.objects.filter(
            pk=image_id, content_type=ContentType.objects.get_for_model(item), object_id=item.pk
        ).delete()
        if not deleted:
            return Response({'detail': 'Фото не найдено.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)

    # ----- Похожие по фото -----

    @action(detail=True, methods=['get'])
    def similar(self, request, pk=None):
        """Похожие объявления: по фото (CLIP) в той же категории, иначе — новые в категории."""
        items = similar_items(self.get_object(), limit=min(int(request.query_params.get('limit', 8) or 8), 20))
        prefetch_related_objects(items, 'gallery')
        return Response(self.get_serializer(items, many=True).data)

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
            count_daily_view(item)
        if request.user.is_authenticated and request.user.pk != item.owner_id:
            remember_view(request.user, item)  # для «Вам может понравиться»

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


class SavedSearchViewSet(
    mixins.ListModelMixin, mixins.CreateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    """Мои сохранённые поиски (до 20). Новое подходящее объявление — уведомление."""

    permission_classes = [IsAuthenticated]
    serializer_class = SavedSearchSerializer

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return SavedSearch.objects.none()
        return SavedSearch.objects.filter(user=self.request.user).select_related('category')

    def perform_create(self, serializer):
        if SavedSearch.objects.filter(user=self.request.user).count() >= MAX_SAVED_SEARCHES:
            raise serializers.ValidationError(f'Можно сохранить не больше {MAX_SAVED_SEARCHES} поисков. Удалите старые.')
        serializer.save(user=self.request.user)


@swagger_auto_schema(method='get', manual_parameters=[
    openapi.Parameter('kind', openapi.IN_QUERY, type=openapi.TYPE_STRING, enum=['product', 'service']),
    openapi.Parameter('category', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, required=True),
    openapi.Parameter('title', openapi.IN_QUERY, type=openapi.TYPE_STRING),
    openapi.Parameter('exclude', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, description='id редактируемого объявления'),
])
@api_view(['GET'])
@permission_classes([AllowAny])
def price_hint_view(request):
    """Подсказка цены: за сколько продаются похожие объявления. Нет данных — null."""
    kind = request.query_params.get('kind', 'product')
    category = get_int_param(request, 'category')
    if kind not in ('product', 'service') or not category:
        return Response({'detail': 'Нужны kind и category.'}, status=status.HTTP_400_BAD_REQUEST)
    return Response(price_hint(kind, category, request.query_params.get('title', ''), get_int_param(request, 'exclude')))


@api_view(['GET'])
@permission_classes([AllowAny])
def recommendations_view(request):
    """«Вам может понравиться»: по истории просмотров, без неё — популярные."""
    items, source = recommendations(request.user, limit=min(get_int_param(request, 'limit') or 8, 20))
    prefetch_related_objects(items, 'gallery')
    return Response({
        'source': source,  # personal | popular
        'results': ProductSerializer(items, many=True, context={'request': request}).data,
    })
