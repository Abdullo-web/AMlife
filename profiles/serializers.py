from rest_framework import serializers
from .models import Profile, Follow, Favorite, Review
from django.contrib.contenttypes.models import ContentType

from server.validators import validate_image_file


class ProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    phone_number = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()
    reviews_count = serializers.SerializerMethodField()
    followers_count = serializers.SerializerMethodField()

    class Meta:
        model = Profile
        fields = [
            'id',
            'user',
            'username',
            'phone_number',
            'full_name',
            'avatar',
            'banner',
            'bio',
            'city',
            'address',
            'account_type',
            'rating',
            'reviews_count',
            'followers_count',
            'is_verified',
            'created_at',
        ]
        # is_verified ставит только администратор
        read_only_fields = ['id', 'user', 'is_verified', 'created_at']

    def validate_avatar(self, value):
        return validate_image_file(value)

    def validate_banner(self, value):
        return validate_image_file(value)

    def get_phone_number(self, obj):
        # Телефон видит только сам владелец профиля
        request = self.context.get('request')

        if request and request.user == obj.user:
            return obj.user.phone_number

        return None

    # Значения rating_avg, reviews_total, followers_total добавляются
    # в ProfileViewSet.get_queryset() одним запросом (annotate).
    # Если их нет (например, в /api/accounts/me/), считаем отдельно.

    def get_rating(self, obj):
        if hasattr(obj, 'rating_avg'):
            rating = obj.rating_avg
        else:
            rating = obj.average_rating()

        return round(rating, 1) if rating is not None else None

    def get_reviews_count(self, obj):
        if hasattr(obj, 'reviews_total'):
            return obj.reviews_total

        return obj.received_reviews.count()

    def get_followers_count(self, obj):
        if hasattr(obj, 'followers_total'):
            return obj.followers_total

        return obj.user.followers_users.count()


class FollowSerializer(serializers.ModelSerializer):
    follower = serializers.ReadOnlyField(source='follower.username')
    follower_id = serializers.ReadOnlyField(source='follower.id')
    following_username = serializers.ReadOnlyField(source='following.username')

    class Meta:
        model = Follow
        fields = [
            'id',
            'follower',
            'follower_id',
            'following',
            'following_username',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'follower',
            'following_username',
            'created_at',
        ]

    def validate(self, attrs):
        user = self.context['request'].user
        following = attrs.get('following')

        if following == user:
            raise serializers.ValidationError(
                'Нельзя подписаться на самого себя'
            )

        if Follow.objects.filter(follower=user, following=following).exists():
            raise serializers.ValidationError(
                'Вы уже подписаны на этого пользователя'
            )

        from moderation.utils import is_blocked
        if is_blocked(user, following):
            raise serializers.ValidationError('Нельзя подписаться: один из вас заблокировал другого.')

        return attrs


# Что можно добавить в избранное: название модели -> приложение
FAVORITE_MODELS = {
    'product': 'catalog',
    'service': 'catalog',
    'post': 'posts',
}


class FavoriteSerializer(serializers.ModelSerializer):
    user = serializers.ReadOnlyField(source='user.username')

    content_type = serializers.SlugRelatedField(
        slug_field='model',
        queryset=ContentType.objects.filter(
            model__in=FAVORITE_MODELS.keys(),
            app_label__in=FAVORITE_MODELS.values(),
        ),
        help_text='product, service или post'
    )
    item = serializers.SerializerMethodField()

    class Meta:
        model = Favorite
        fields = [
            'id',
            'user',
            'content_type',
            'object_id',
            'item',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'user',
            'created_at',
        ]

    def validate(self, attrs):
        content_type = attrs.get('content_type')
        object_id = attrs.get('object_id')
        user = self.context['request'].user

        model = content_type.model_class()

        if not model.objects.filter(id=object_id).exists():
            raise serializers.ValidationError(
                'Такого объекта не существует'
            )

        if Favorite.objects.filter(
            user=user,
            content_type=content_type,
            object_id=object_id
        ).exists():
            raise serializers.ValidationError(
                'Уже в избранном'
            )

        return attrs

    def get_item(self, obj):
        """Краткая информация о товаре, услуге или посте для карточки."""
        item = obj.content_object

        if item is None:
            return None

        image = None
        if item.image:
            image = item.image.url
            request = self.context.get('request')
            if request:
                image = request.build_absolute_uri(image)

        price = getattr(item, 'price', None)

        return {
            'id': item.id,
            'title': item.title,
            'price': str(price) if price is not None else None,
            'city': getattr(item, 'city', None),
            'image': image,
        }


class ReviewSerializer(serializers.ModelSerializer):
    author = serializers.ReadOnlyField(source='author.username')
    author_id = serializers.ReadOnlyField(source='author.id')
    profile_name = serializers.ReadOnlyField(source='profile.full_name')

    class Meta:
        model = Review
        fields = [
            'id',
            'author',
            'author_id',
            'profile',
            'profile_name',
            'rating',
            'text',
            'created_at',
            'updated_at'
        ]
        read_only_fields = [
            'id',
            'author',
            'profile_name',
            'created_at',
            'updated_at'
        ]

    def validate_rating(self, value):
        if value < 1 or value > 5:
            raise serializers.ValidationError(
                'Оценка должна быть от 1 до 5'
            )
        return value

    def validate_profile(self, value):
        request = self.context.get('request')

        if self.instance and value != self.instance.profile:
            raise serializers.ValidationError(
                'Нельзя перенести отзыв на другой профиль'
            )

        if request and value.user == request.user:
            raise serializers.ValidationError(
                'Нельзя оставить отзыв самому себе'
            )

        if (
            self.instance is None
            and Review.objects.filter(author=request.user, profile=value).exists()
        ):
            raise serializers.ValidationError(
                'Вы уже оставили отзыв этому профилю'
            )

        return value
