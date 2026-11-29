from django.conf import settings
from django.db import models


class BookingSettings(models.Model):
    """Настройки записи мастера: длина сеанса и включена ли запись."""

    master = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='booking_settings')
    is_enabled = models.BooleanField('запись открыта', default=True)
    slot_minutes = models.PositiveSmallIntegerField('длина сеанса, мин', default=60)
    days_ahead = models.PositiveSmallIntegerField('на сколько дней вперёд можно записаться', default=14)

    class Meta:
        verbose_name = 'настройки записи'
        verbose_name_plural = 'настройки записи'


class WorkingHours(models.Model):
    """Рабочие часы мастера в один день недели (0 — понедельник)."""

    WEEKDAYS = [(0, 'Пн'), (1, 'Вт'), (2, 'Ср'), (3, 'Чт'), (4, 'Пт'), (5, 'Сб'), (6, 'Вс')]

    master = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='working_hours')
    weekday = models.PositiveSmallIntegerField(choices=WEEKDAYS)
    start = models.TimeField()
    end = models.TimeField()

    class Meta:
        ordering = ['weekday']
        constraints = [
            models.UniqueConstraint(fields=['master', 'weekday'], name='unique_working_day'),
            models.CheckConstraint(condition=models.Q(start__lt=models.F('end')), name='working_hours_start_before_end'),
        ]


class Booking(models.Model):
    """Запись клиента к мастеру на время."""

    PENDING, CONFIRMED, CANCELLED, DONE = 'pending', 'confirmed', 'cancelled', 'done'
    STATUSES = [
        (PENDING, 'Ждёт подтверждения'),
        (CONFIRMED, 'Подтверждена'),
        (CANCELLED, 'Отменена'),
        (DONE, 'Состоялась'),
    ]
    ACTIVE = (PENDING, CONFIRMED)  # занимают время

    master = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bookings_as_master')
    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bookings_as_client')
    service = models.ForeignKey('catalog.Service', on_delete=models.SET_NULL, null=True, blank=True, related_name='bookings')
    start = models.DateTimeField()
    end = models.DateTimeField()
    status = models.CharField(max_length=10, choices=STATUSES, default=PENDING)
    comment = models.CharField(max_length=500, blank=True)
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['start']
        verbose_name = 'запись'
        verbose_name_plural = 'записи к мастерам'
        indexes = [
            models.Index(fields=['master', 'start'], name='booking_master_start_idx'),
            models.Index(fields=['client', 'start'], name='booking_client_start_idx'),
        ]

    def __str__(self):
        return f'{self.client} → {self.master} {self.start:%d.%m %H:%M}'
