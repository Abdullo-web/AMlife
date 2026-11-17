"""Проверка новых и изменённых объявлений и сообщений на признаки мошенничества."""

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from catalog.models import Product, Service
from chat.models import Message

from .fraud import check_listing, check_message


@receiver(post_save, sender=Product)
@receiver(post_save, sender=Service)
def listing_saved(sender, instance, update_fields=None, **kwargs):
    # Служебные сохранения (вектор фото, просмотры) не проверяем
    if update_fields and not {'title', 'description', 'price'} & set(update_fields):
        return
    transaction.on_commit(lambda: check_listing(instance))


@receiver(post_save, sender=Message)
def message_saved(sender, instance, created, **kwargs):
    if created and instance.text:
        transaction.on_commit(lambda: check_message(instance))
