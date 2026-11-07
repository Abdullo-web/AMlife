from rest_framework import serializers
from .models import Category, ListingComment, Service, Product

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
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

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
