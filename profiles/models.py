from django.db import models
from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType

class Profile(models.Model):
    ACCOUNT_TYPES = (
        ('customer', 'Customer'),
        ('master', 'Master'),
        ('shop', 'Shop'),
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile'
    )

    full_name = models.CharField(max_length=150)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    bio = models.TextField(blank=True)
    city = models.CharField(max_length=100, default='Dushanbe')
    address = models.CharField(max_length=255, blank=True)
    account_type = models.CharField(
        max_length=20,
        choices=ACCOUNT_TYPES,
        default='customer'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.full_name

    def average_rating(self):
        return self.received_reviews.aggregate(
            avg=models.Avg('rating')
        )['avg']

    
    
    
class Follow(models.Model):
    follower = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='following_users'
    )

    following = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='followers_users'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('follower', 'following')
        indexes = [
            models.Index(fields=['following', '-created_at'], name='follow_following_created_idx'),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.follower == self.following:
            raise ValidationError("Нельзя подписаться на самого себя")

    def __str__(self):
        return f'{self.follower.username} follows {self.following.username}'




class Favorite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='favorites'
    )

    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE
    )

    # Большое целое, как ID у товаров, услуг и постов (BigAutoField)
    object_id = models.PositiveBigIntegerField()

    content_object = GenericForeignKey(
        'content_type',
        'object_id'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'content_type', 'object_id')
        indexes = [
            models.Index(fields=['user', '-created_at'], name='favorite_user_created_idx'),
            # «Сколько раз добавили в избранное этот товар»
            models.Index(fields=['content_type', 'object_id'], name='favorite_object_idx'),
        ]

    def __str__(self):
        return f'{self.user.username} - {self.content_object}'
    
    
    

class Review(models.Model):
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reviews'
    )
    profile = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        related_name='received_reviews'
    )
    rating = models.PositiveSmallIntegerField()
    text = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('author', 'profile')
        indexes = [
            models.Index(fields=['profile', '-created_at'], name='review_profile_created_idx'),
        ]

    def __str__(self):
        return f'{self.author.username} -> {self.profile.full_name}: {self.rating}'