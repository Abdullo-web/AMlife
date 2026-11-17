"""Сброс кеша каталога (server/api_cache.py) при изменении данных."""

from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from server.api_cache import bump_version

from .models import Category, ListingImage, Product, Service

CATALOG = 'catalog'


@receiver([post_save, post_delete], sender=Product)
@receiver([post_save, post_delete], sender=Service)
@receiver([post_save, post_delete], sender=Category)
def catalog_changed(sender, **kwargs):
    bump_version(CATALOG)


@receiver([post_save, post_delete], sender=settings.AUTH_USER_MODEL)
def owner_changed(sender, update_fields=None, **kwargs):
    # В ответах каталога есть имя владельца (owner = username).
    # Вход в систему сохраняет только last_login — кеш из-за этого не сбрасываем.
    if update_fields is None or 'username' in update_fields:
        bump_version(CATALOG)


@receiver([post_save, post_delete], sender=Product)
@receiver([post_save, post_delete], sender=Service)
@receiver([post_save, post_delete], sender='posts.Post')
def vectors_changed(sender, **kwargs):
    # Удалили объект или поменяли фото — поиск по фото перечитает векторы
    from .image_search import bump_vectors
    bump_vectors()


@receiver([post_save, post_delete], sender=ListingImage)
def gallery_changed(sender, instance, **kwargs):
    # Доп. фото в ответе карточки — сбрасываем кеш каталога
    bump_version(CATALOG)
    if kwargs.get('signal') is post_delete and instance.image:
        instance.image.storage.delete(instance.image.name)  # файл с диска тоже


# ----- Сохранённые поиски и снижение цены -----

@receiver(pre_save, sender=Product)
@receiver(pre_save, sender=Service)
def remember_old_price(sender, instance, **kwargs):
    # Запоминаем цену из базы, чтобы после сохранения понять, снизилась ли она
    instance._old_price = (
        sender.objects.filter(pk=instance.pk).values_list('price', flat=True).first() if instance.pk else None
    )


@receiver(post_save, sender=Product)
@receiver(post_save, sender=Service)
def listing_saved(sender, instance, created, **kwargs):
    from django.db import transaction
    from .saved_search import notify_price_drop, schedule_saved_search_check

    if created:
        transaction.on_commit(lambda: schedule_saved_search_check(instance))
        return
    old = getattr(instance, '_old_price', None)
    if old is None or instance.price in (None, '') or getattr(instance, 'is_sold', False):
        return
    # Цену могли присвоить строкой ('2500') — сравниваем как число
    try:
        new = Decimal(str(instance.price))
    except InvalidOperation:
        return
    if new < old:
        transaction.on_commit(lambda: notify_price_drop(instance, old))
