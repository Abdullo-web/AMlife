from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.db import models


class Report(models.Model):
    """Жалоба на товар, услугу, пост, комментарий или пользователя. Разбирает администратор."""

    REASONS = [
        ('spam', 'Спам или реклама'),
        ('fraud', 'Мошенничество'),
        ('offensive', 'Оскорбления'),
        ('prohibited', 'Запрещённый товар или услуга'),
        ('fake', 'Недостоверная информация'),
        ('other', 'Другое'),
    ]
    STATUS_NEW, STATUS_RESOLVED, STATUS_REJECTED = 'new', 'resolved', 'rejected'
    STATUSES = [
        (STATUS_NEW, 'Новая'),
        (STATUS_RESOLVED, 'Приняты меры'),
        (STATUS_REJECTED, 'Отклонена'),
    ]

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reports_sent', verbose_name='кто жалуется'
    )
    content_type = models.ForeignKey('contenttypes.ContentType', on_delete=models.CASCADE, verbose_name='тип')
    object_id = models.PositiveBigIntegerField('id объекта')
    target = GenericForeignKey('content_type', 'object_id')
    reason = models.CharField('причина', max_length=20, choices=REASONS)
    text = models.TextField('подробности', max_length=1000, blank=True)
    status = models.CharField('статус', max_length=10, choices=STATUSES, default=STATUS_NEW, db_index=True)
    created_at = models.DateTimeField('создана', auto_now_add=True)
    resolved_at = models.DateTimeField('рассмотрена', null=True, blank=True)

    class Meta:
        verbose_name = 'жалоба'
        verbose_name_plural = 'жалобы'
        ordering = ['-created_at']
        constraints = [
            # Один человек — одна жалоба на один объект
            models.UniqueConstraint(fields=['reporter', 'content_type', 'object_id'], name='unique_report'),
        ]
        indexes = [
            models.Index(fields=['content_type', 'object_id'], name='report_object_idx'),
        ]

    def __str__(self):
        return f'{self.get_reason_display()} — {self.content_type.model} #{self.object_id}'


class Block(models.Model):
    """Блокировка: blocked не может писать blocker и подписываться на него (и наоборот)."""

    blocker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='blocks_made')
    blocked = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='blocks_received')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'блокировка'
        verbose_name_plural = 'блокировки'
        constraints = [
            models.UniqueConstraint(fields=['blocker', 'blocked'], name='unique_block'),
            models.CheckConstraint(condition=~models.Q(blocker=models.F('blocked')), name='block_not_self'),
        ]

    def __str__(self):
        return f'{self.blocker} заблокировал {self.blocked}'


class FraudFlag(models.Model):
    """Подозрительное объявление или сообщение (moderation/fraud.py) — проверяет администратор."""

    NEW, OK, REMOVED = 'new', 'ok', 'removed'
    STATUSES = [(NEW, 'На проверке'), (OK, 'Нарушения нет'), (REMOVED, 'Приняты меры')]

    content_type = models.ForeignKey('contenttypes.ContentType', on_delete=models.CASCADE, verbose_name='тип')
    object_id = models.PositiveBigIntegerField('id объекта')
    target = GenericForeignKey('content_type', 'object_id')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+', verbose_name='автор')
    reasons = models.JSONField('признаки', default=list)
    score = models.PositiveSmallIntegerField('подозрительность, 0–100', default=0)
    status = models.CharField('статус', max_length=10, choices=STATUSES, default=NEW, db_index=True)
    created_at = models.DateTimeField('найдено', auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'подозрительное'
        verbose_name_plural = 'подозрительное (защита от мошенников)'
        ordering = ['-score', '-created_at']
        indexes = [models.Index(fields=['content_type', 'object_id'], name='fraud_object_idx')]
