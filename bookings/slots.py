"""Свободное время мастера на конкретный день."""

from datetime import datetime, timedelta

from django.utils import timezone

from .models import Booking, BookingSettings, WorkingHours


def get_settings(master):
    return BookingSettings.objects.filter(master=master).first() or BookingSettings(master=master)


def free_slots(master, day):
    """
    Список начал свободных сеансов (aware datetime) в день day:
    в рабочие часы, не в прошлом, не пересекается с активными записями.
    """
    settings = get_settings(master)
    if not settings.is_enabled:
        return []
    today = timezone.localdate()
    if day < today or day > today + timedelta(days=settings.days_ahead):
        return []

    hours = WorkingHours.objects.filter(master=master, weekday=day.weekday()).first()
    if not hours:
        return []

    tz = timezone.get_current_timezone()
    step = timedelta(minutes=settings.slot_minutes)
    start = timezone.make_aware(datetime.combine(day, hours.start), tz)
    end = timezone.make_aware(datetime.combine(day, hours.end), tz)
    busy = list(
        Booking.objects.filter(master=master, status__in=Booking.ACTIVE, start__lt=end, end__gt=start)
        .values_list('start', 'end')
    )
    now = timezone.now()

    slots = []
    current = start
    while current + step <= end:
        slot_end = current + step
        if current > now and not any(b_start < slot_end and b_end > current for b_start, b_end in busy):
            slots.append(current)
        current = slot_end
    return slots
