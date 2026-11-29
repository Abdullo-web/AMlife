"""Создание уведомлений. Повторы склеиваются, свои действия и блокировки — без уведомлений."""

from django.utils import timezone

from .models import Notification

# Эти уведомления не множатся: лайк сняли и поставили снова — то же уведомление
SINGLE = {Notification.POST_LIKE, Notification.LISTING_LIKE, Notification.FOLLOW}


def notify(recipient, actor, verb, target_key='', text='', url=''):
    if recipient is None or actor is None or recipient.pk == actor.pk:
        return None

    from moderation.utils import is_blocked
    if is_blocked(recipient, actor):
        return None

    text = (text or '')[:200]

    # Новые сообщения в одной переписке — одно непрочитанное уведомление (обновляется)
    if verb == Notification.MESSAGE:
        existing = Notification.objects.filter(
            recipient=recipient, actor=actor, verb=verb, target_key=target_key, is_read=False
        ).first()
        if existing:
            existing.text = text
            existing.save(update_fields=['text', 'updated_at'])
            return existing

    if verb in SINGLE:
        notification, created = Notification.objects.get_or_create(
            recipient=recipient, actor=actor, verb=verb, target_key=target_key,
            defaults={'text': text, 'url': url},
        )
        if not created and notification.is_read:
            return notification  # уже видел — не поднимаем заново
        return notification

    return Notification.objects.create(
        recipient=recipient, actor=actor, verb=verb, target_key=target_key, text=text, url=url,
    )
