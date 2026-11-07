from rest_framework import serializers
from .models import Post, Like, Comment

from server.validators import validate_image_file


class PostSerializer(serializers.ModelSerializer):
    author = serializers.ReadOnlyField(
        source='author.username'
    )
    author_id = serializers.ReadOnlyField(source='author.id')

    likes_count = serializers.SerializerMethodField()
    comments_count = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = [
            'id',
            'author',
            'author_id',
            'title',
            'description',
            'image',
            'likes_count',
            'comments_count',
            'is_liked',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'author',
            'created_at',
            'updated_at',
        ]

    def validate_title(self, value):
        if len(value) < 2:
            raise serializers.ValidationError(
                'Название должно быть не короче 2 символов.'
            )
        return value

    def validate_image(self, value):
        return validate_image_file(value)

    # likes_total, comments_total и liked_by_me добавляются
    # в PostViewSet.get_queryset() одним запросом (annotate).
    # После создания или изменения поста их нет — считаем отдельно.

    def get_likes_count(self, obj):
        if hasattr(obj, 'likes_total'):
            return obj.likes_total
        return obj.likes_post.count()

    def get_comments_count(self, obj):
        if hasattr(obj, 'comments_total'):
            return obj.comments_total
        return obj.comments_post.count()

    def get_is_liked(self, obj):
        if hasattr(obj, 'liked_by_me'):
            return obj.liked_by_me

        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return False
        return obj.likes_post.filter(user=request.user).exists()


class LikeSerializer(serializers.ModelSerializer):
    user = serializers.ReadOnlyField(source='user.username')

    class Meta:
        model = Like
        fields = ['id', 'user', 'post', 'created_at']
        read_only_fields = ['id', 'user', 'created_at']

    def validate_post(self, value):
        user = self.context['request'].user

        if Like.objects.filter(user=user, post=value).exists():
            raise serializers.ValidationError('Вы уже поставили лайк')

        return value


class CommentSerializer(serializers.ModelSerializer):
    user = serializers.ReadOnlyField(source='user.username')
    user_id = serializers.ReadOnlyField(source='user.id')

    class Meta:
        model = Comment
        fields = [
            'id',
            'user',
            'user_id',
            'post',
            'text',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'user',
            'created_at',
            'updated_at',
        ]

    def validate_post(self, value):
        if self.instance and value != self.instance.post:
            raise serializers.ValidationError(
                'Нельзя перенести комментарий к другому посту'
            )
        return value
