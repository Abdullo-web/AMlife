from django.conf import settings
from django.db import models


class Notification(models.Model):
    """«Вам написали», «лайкнули», «прокомментировали», «новый отзыв», «подписались»."""

    MESSAGE = 'message'
    POST_LIKE = 'post_like'
    LISTING_LIKE = 'listing_like'
    POST_COMMENT = 'post_comment'
    LISTING_COMMENT = 'listing_comment'
    REVIEW = 'review'
    FOLLOW = 'follow'
    VERIFICATION = 'verification'
    SAVED_SEARCH = 'saved_search'
    PRICE_DROP = 'price_drop'
    BOOKING_NEW = 'booking_new'
    BOOKING_STATUS = 'booking_status'
    VERBS = [
        (MESSAGE, 'Новое сообщение'),
        (POST_LIKE, 'Лайк поста'),
        (LISTING_LIKE, 'Лайк объявления'),
        (POST_COMMENT, 'Комментарий к посту'),
        (LISTING_COMMENT, 'Комментарий к объявлению'),
        (REVIEW, 'Отзыв'),
        (FOLLOW, 'Подписка'),
        (VERIFICATION, 'Проверка продавца'),
        (SAVED_SEARCH, 'Новое по сохранённому поиску'),
        (PRICE_DROP, 'Снижение цены'),
        (BOOKING_NEW, 'Новая запись'),
        (BOOKING_STATUS, 'Изменение записи'),
    ]

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    verb = models.CharField(max_length=20, choices=VERBS)
    # Что-то, к чему относится уведомление: «post:12», «product:5», «conversation:3» — для склейки повторов
    target_key = models.CharField(max_length=40, blank=True)
    text = models.CharField(max_length=200, blank=True)  # короткая цитата: текст комментария, начало сообщения
    url = models.CharField(max_length=200, blank=True)    # куда ведёт на сайте
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        indexes = [
            models.Index(fields=['recipient', '-updated_at'], name='notif_recipient_idx'),
            # счётчик непрочитанных — маленький индекс только по непрочитанным
            models.Index(fields=['recipient'], condition=models.Q(is_read=False), name='notif_unread_idx'),
        ]

    def __str__(self):
        return f'{self.get_verb_display()} для {self.recipient}'
