from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Profile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile_for_new_user(sender, instance, created, **kwargs):
    """
    У каждого нового пользователя сразу появляется профиль.
    При загрузке данных (loaddata, перенос в PostgreSQL) профиль придёт
    из файла сам — тогда не создаём (raw=True).
    """
    if created and not kwargs.get('raw'):
        Profile.objects.get_or_create(
            user=instance,
            defaults={'full_name': instance.username}
        )
