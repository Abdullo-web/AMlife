import logging

from celery import shared_task
from django.apps import apps

from .image_search import update_object_embedding, ModelNotLoadedError


logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def compute_image_embedding(self, model_label, object_id):
    """
    Считает вектор картинки одного объекта (Product, Service или Post).
    model_label — например 'catalog.product'.
    """
    model = apps.get_model(model_label)
    obj = model.objects.filter(pk=object_id).first()

    if obj is None:
        logger.info('%s ID=%s уже удалён, вектор не нужен', model_label, object_id)
        return

    try:
        update_object_embedding(obj)
    except ModelNotLoadedError as error:
        # Модель CLIP не загрузилась — попробуем позже. Объект остаётся 'pending'.
        logger.error('CLIP не загружен, повтор через минуту: %s', error)
        raise self.retry(exc=error)


def schedule_embedding(obj):
    """
    Ставит задачу в очередь Celery.
    Если Redis/Celery недоступен, объект остаётся 'pending' — его можно
    обработать позже командой: python manage.py compute_embeddings
    """
    try:
        compute_image_embedding.delay(obj._meta.label_lower, obj.pk)
    except Exception as error:
        logger.warning(
            'Не удалось поставить задачу для %s ID=%s: %s. '
            'Запустите Redis и Celery или выполните manage.py compute_embeddings',
            obj._meta.label_lower, obj.pk, error
        )

# Задача сохранённых поисков живёт в saved_search.py — импорт, чтобы Celery её нашёл
from .saved_search import check_saved_searches  # noqa: E402,F401
