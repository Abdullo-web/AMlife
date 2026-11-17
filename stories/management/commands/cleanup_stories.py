"""Удаляет истёкшие сторис вместе с файлами. На сервере — в службе amlife-cleanup."""

from django.core.management.base import BaseCommand
from django.utils import timezone

from stories.models import Story


class Command(BaseCommand):
    help = 'Удаляет сторис старше 24 часов и их фото'

    def handle(self, *args, **options):
        expired = Story.objects.filter(expires_at__lte=timezone.now())
        count = 0
        for story in expired.iterator():
            story.image.delete(save=False)
            story.delete()
            count += 1
        self.stdout.write(f'Удалено сторис: {count}')
