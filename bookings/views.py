"""
Запись к мастеру.

GET/PUT /api/booking/settings/                 — мои рабочие часы (мастер)
GET     /api/masters/<user_id>/booking/        — открыта ли запись, рабочие дни, длина сеанса
GET     /api/masters/<user_id>/slots/?date=…   — свободное время в этот день
GET     /api/bookings/?role=client|master      — мои записи
POST    /api/bookings/                         — записаться {master, start, service?, comment?}
POST    /api/bookings/<id>/confirm|cancel|done/
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from drf_yasg.utils import no_body, swagger_auto_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import Service
from moderation.utils import is_blocked
from notifications.models import Notification
from notifications.services import notify

from .models import Booking, BookingSettings, WorkingHours
from .serializers import BookingCreateSerializer, BookingSerializer, BookingSettingsSerializer
from .slots import free_slots, get_settings

User = get_user_model()

time_format = lambda dt: timezone.localtime(dt).strftime('%d.%m в %H:%M')  # noqa: E731


def _require_master(user):
    if user.profile.account_type != 'master':
        raise PermissionDenied('Запись настраивают только мастера.')


class BookingSettingsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        _require_master(request.user)
        settings = get_settings(request.user)
        return Response({
            'is_enabled': settings.is_enabled,
            'slot_minutes': settings.slot_minutes,
            'days_ahead': settings.days_ahead,
            'hours': [
                {'weekday': h.weekday, 'start': h.start.strftime('%H:%M'), 'end': h.end.strftime('%H:%M')}
                for h in WorkingHours.objects.filter(master=request.user)
            ],
        })

    @swagger_auto_schema(request_body=BookingSettingsSerializer)
    def put(self, request):
        _require_master(request.user)
        serializer = BookingSettingsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            BookingSettings.objects.update_or_create(
                master=request.user,
                defaults={k: data[k] for k in ('is_enabled', 'slot_minutes', 'days_ahead')},
            )
            WorkingHours.objects.filter(master=request.user).delete()
            WorkingHours.objects.bulk_create([WorkingHours(master=request.user, **item) for item in data['hours']])
        return self.get(request)


class MasterBookingInfoView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, user_id):
        master = get_object_or_404(User, pk=user_id, profile__account_type='master', is_active=True)
        settings = get_settings(master)
        weekdays = list(WorkingHours.objects.filter(master=master).values_list('weekday', flat=True))
        return Response({
            'enabled': settings.is_enabled and bool(weekdays),
            'slot_minutes': settings.slot_minutes,
            'days_ahead': settings.days_ahead,
            'weekdays': weekdays,
        })


class MasterSlotsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, user_id):
        master = get_object_or_404(User, pk=user_id, profile__account_type='master', is_active=True)
        day = parse_date(request.query_params.get('date', '') or '')
        if day is None:
            return Response({'date': ['Укажите дату: ?date=ГГГГ-ММ-ДД']}, status=status.HTTP_400_BAD_REQUEST)
        slots = free_slots(master, day)
        return Response({
            'date': day.isoformat(),
            'slots': [{'start': s.isoformat(), 'time': timezone.localtime(s).strftime('%H:%M')} for s in slots],
        })


class BookingViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = BookingSerializer

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Booking.objects.none()
        user = self.request.user
        role = self.request.query_params.get('role')
        queryset = Booking.objects.select_related('master__profile', 'client__profile', 'service')
        if role == 'master':
            queryset = queryset.filter(master=user)
        elif role == 'client':
            queryset = queryset.filter(client=user)
        else:
            queryset = queryset.filter(master=user) | queryset.filter(client=user)
        if self.request.query_params.get('upcoming') == '1':
            queryset = queryset.filter(end__gte=timezone.now(), status__in=Booking.ACTIVE)
        return queryset.order_by('start')

    @swagger_auto_schema(request_body=BookingCreateSerializer, responses={201: BookingSerializer})
    def create(self, request):
        serializer = BookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        master = get_object_or_404(User, pk=data['master'], profile__account_type='master', is_active=True)
        if master == request.user:
            raise ValidationError({'master': 'Нельзя записаться к самому себе.'})
        if is_blocked(master, request.user):
            raise PermissionDenied('Запись недоступна.')

        service = None
        if data.get('service'):
            service = Service.objects.filter(pk=data['service'], owner=master).first()
            if service is None:
                raise ValidationError({'service': 'Это не услуга этого мастера.'})

        start = data['start']
        with transaction.atomic():
            # Блокируем настройки мастера: две записи на одно время одновременно не пройдут
            settings, _ = BookingSettings.objects.select_for_update().get_or_create(master=master)
            if start not in free_slots(master, timezone.localtime(start).date()):
                raise ValidationError({'start': 'Это время уже занято или недоступно. Выберите другое.'})
            booking = Booking.objects.create(
                master=master, client=request.user, service=service, start=start,
                end=start + timedelta(minutes=settings.slot_minutes), comment=data.get('comment', ''),
            )

        notify(master, request.user, Notification.BOOKING_NEW, f'booking:{booking.pk}',
               f'{time_format(start)}' + (f' · {service.title}' if service else ''), '/bookings?role=master')
        return Response(self.get_serializer(booking).data, status=status.HTTP_201_CREATED)

    def _change(self, request, pk, allowed_from, new_status, who):
        booking = get_object_or_404(self.get_queryset(), pk=pk)
        if who == 'master' and booking.master_id != request.user.pk:
            raise PermissionDenied('Это может только мастер.')
        if booking.status not in allowed_from:
            raise ValidationError({'status': f'Запись уже: {booking.get_status_display().lower()}.'})
        booking.status = new_status
        if new_status == Booking.CANCELLED:
            booking.cancelled_by = request.user
        booking.save(update_fields=['status', 'cancelled_by'])

        other = booking.client if request.user.pk == booking.master_id else booking.master
        texts = {
            Booking.CONFIRMED: 'подтвердил(а) запись',
            Booking.CANCELLED: 'отменил(а) запись',
            Booking.DONE: 'отметил(а) запись как состоявшуюся',
        }
        notify(other, request.user, Notification.BOOKING_STATUS, f'booking:{booking.pk}:{new_status}',
               f'{texts[new_status]} на {time_format(booking.start)}',
               '/bookings?role=client' if other == booking.client else '/bookings?role=master')
        return Response(self.get_serializer(booking).data)

    @swagger_auto_schema(request_body=no_body)
    @action(detail=True, methods=['post'])
    def confirm(self, request, pk=None):
        return self._change(request, pk, [Booking.PENDING], Booking.CONFIRMED, 'master')

    @swagger_auto_schema(request_body=no_body)
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Отменить может мастер или клиент — пока запись не прошла."""
        booking = get_object_or_404(self.get_queryset(), pk=pk)
        if booking.end < timezone.now():
            raise ValidationError({'status': 'Прошедшую запись отменить нельзя.'})
        return self._change(request, pk, Booking.ACTIVE, Booking.CANCELLED, 'any')

    @swagger_auto_schema(request_body=no_body)
    @action(detail=True, methods=['post'])
    def done(self, request, pk=None):
        return self._change(request, pk, [Booking.CONFIRMED], Booking.DONE, 'master')
