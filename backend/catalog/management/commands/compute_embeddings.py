from django.core.management.base import BaseCommand

from catalog.image_search import SEARCH_MODELS, update_object_embedding, ModelNotLoadedError
from catalog.models import ImageEmbeddingModel


class Command(BaseCommand):
    help = (
        'Считает векторы фото для поиска по фото (без Celery, прямо здесь). '
        'Нужно для старых фото или если Celery не был запущен.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--retry-failed',
            action='store_true',
            help='Также повторить фото со статусом failed',
        )

    def handle(self, *args, **options):
        statuses = [ImageEmbeddingModel.EMBEDDING_PENDING]
        if options['retry_failed']:
            statuses.append(ImageEmbeddingModel.EMBEDDING_FAILED)

        total = 0

        for object_type, model_class in SEARCH_MODELS.items():
            objects = model_class.objects.filter(embedding_status__in=statuses).exclude(image='')

            for obj in objects:
                try:
                    update_object_embedding(obj)
                except ModelNotLoadedError as error:
                    self.stderr.write(self.style.ERROR(f'Модель CLIP не загружена: {error}'))
                    return

                obj.refresh_from_db(fields=['embedding_status'])
                self.stdout.write(f'{object_type} #{obj.pk}: {obj.embedding_status}')
                total += 1

        self.stdout.write(self.style.SUCCESS(f'Готово. Обработано фото: {total}'))
