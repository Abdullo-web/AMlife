import os
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

STORY_HOURS = 24
MAX_ACTIVE_STORIES = 10


def story_upload_to(instance, filename):
    ext = os.path.splitext(filename)[1].lower()[:5]
    return f'stories/{uuid.uuid4().hex}{ext}'


def default_expires():
    return timezone.now() + timedelta(hours=STORY_HOURS)


class Story(models.Model):
    """Фото с подписью от магазина или мастера, живёт 24 часа."""

    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='stories')
    image = models.ImageField(upload_to=story_upload_to)
    caption = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(default=default_expires, db_index=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = 'сторис'
        verbose_name_plural = 'сторис'
        indexes = [models.Index(fields=['author', 'expires_at'], name='story_author_expires_idx')]

    def __str__(self):
        return f'{self.author} {self.created_at:%d.%m %H:%M}'


class StoryView(models.Model):
    """Кто посмотрел сторис (для кружка «просмотрено» и списка зрителей у автора)."""

    story = models.ForeignKey(Story, on_delete=models.CASCADE, related_name='views')
    viewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['story', 'viewer'], name='unique_story_view')]
