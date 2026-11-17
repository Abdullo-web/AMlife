from django.utils import timezone
from rest_framework import serializers
from .models import Category, ListingComment, SavedSearch, Service, Product

from server.validators import validate_image_file


class CategorySerializer(serializers.ModelSerializer):
    products_count = serializers.SerializerMethodField()
    services_count = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'products_count', 'services_count', 'created_at']

    # products_total и services_total добавляются в CategoryViewSet (annotate)
    def get_products_count(self, obj):
        if hasattr(obj, 'products_total'):
            return obj.products_total
        return obj.products.count()

    def get_services_count(self, obj):
        if hasattr(obj, 'services_total'):
            return obj.services_total
        return obj.services.count()

    def validate_name(self, value):
        if len(value) < 2:
            raise serializers.ValidationError(
                'Название должно быть не короче 2 символов.'
            )
        return value


class CatalogItemSerializer(serializers.ModelSerializer):
    """Общие поля и проверки для товаров и услуг."""

    owner = serializers.ReadOnlyField(source='owner.username')
    owner_id = serializers.ReadOnlyField(source='owner.id')
    category_name = serializers.ReadOnlyField(source='category.name')
    # Дополнительные фото: [{id, image}] (главное — в поле image)
    images = serializers.SerializerMethodField()

    def get_images(self, obj):
        request = self.context.get('request')
        return [
            {'id': photo.id, 'image': request.build_absolute_uri(photo.image.url) if request else photo.image.url}
            for photo in obj.gallery.all()
        ]

    class Meta:
        fields = [
            'id',
            'owner',
            'owner_id',
            'category',
            'category_name',
            'title',
            'description',
            'price',
            'city',
            'image',
            'images',
            'views_count',
            'created_at',
        ]
        read_only_fields = ['id', 'views_count', 'created_at']

    def validate_title(self, value):
        if len(value) < 2:
            raise serializers.ValidationError(
                'Название должно быть не короче 2 символов.'
            )
        return value

    def validate_image(self, value):
        return validate_image_file(value)


class ServiceSerializer(CatalogItemSerializer):
    class Meta(CatalogItemSerializer.Meta):
        model = Service


class ProductSerializer(CatalogItemSerializer):
    class Meta(CatalogItemSerializer.Meta):
        model = Product
        fields = CatalogItemSerializer.Meta.fields + ['is_sold', 'sold_at']
        read_only_fields = CatalogItemSerializer.Meta.read_only_fields + ['sold_at']

    def update(self, instance, validated_data):
        # Отметили «продано» — запоминаем когда; вернули в продажу — дату убираем
        if 'is_sold' in validated_data and validated_data['is_sold'] != instance.is_sold:
            instance.sold_at = timezone.now() if validated_data['is_sold'] else None
        return super().update(instance, validated_data)


class ListingCommentSerializer(serializers.ModelSerializer):
    user = serializers.ReadOnlyField(source='user.username')
    user_id = serializers.ReadOnlyField(source='user.id')
    text = serializers.CharField(max_length=1000, trim_whitespace=True)

    class Meta:
        model = ListingComment
        fields = ['id', 'user', 'user_id', 'text', 'created_at']
        read_only_fields = ['id', 'created_at']

    def validate_text(self, value):
        if not value.strip():
            raise serializers.ValidationError('Напишите комментарий.')
        return value


class SavedSearchSerializer(serializers.ModelSerializer):
    label = serializers.SerializerMethodField()
    category_name = serializers.ReadOnlyField(source='category.name')

    class Meta:
        model = SavedSearch
        fields = ['id', 'kind', 'query', 'category', 'category_name', 'city', 'price_min', 'price_max', 'label', 'created_at']
        read_only_fields = ['id', 'label', 'category_name', 'created_at']

    def get_label(self, obj):
        return obj.label()

    def validate_query(self, value):
        return ' '.join(value.split())

    def validate(self, attrs):
        price_min, price_max = attrs.get('price_min'), attrs.get('price_max')
        if price_min is not None and price_max is not None and price_min > price_max:
            raise serializers.ValidationError({'price_max': 'Цена «до» меньше цены «от».'})
        if not any([attrs.get('query'), attrs.get('category'), attrs.get('city'), price_min is not None, price_max is not None]):
            raise serializers.ValidationError('Укажите хотя бы слово, категорию, город или цену.')
        return attrs
