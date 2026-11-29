"""Запись к мастеру."""

from datetime import datetime, time, timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from bookings.models import Booking
from catalog.models import Category, Service
from moderation.models import Block
from notifications.models import Notification
from server.test_utils import auth_client, create_user


class BookingTests(APITestCase):

    def setUp(self):
        self.master = create_user('master', account_type='master')
        self.client_user = create_user('client')
        self.master_api = auth_client(self.master)
        self.client_api = auth_client(self.client_user)
        self.day = timezone.localdate() + timedelta(days=1)
        self.service = Service.objects.create(
            owner=self.master, category=Category.objects.create(name='Красота'), title='Маникюр', description='x', price=100,
        )
        response = self.master_api.put('/api/booking/settings/', {
            'is_enabled': True, 'slot_minutes': 60, 'days_ahead': 14,
            'hours': [{'weekday': self.day.weekday(), 'start': '09:00', 'end': '12:00'}],
        }, format='json')
        self.assertEqual(response.status_code, 200)

    def at(self, hour):
        return timezone.make_aware(datetime.combine(self.day, time(hour)))

    def slots(self):
        response = self.client.get(f'/api/masters/{self.master.id}/slots/?date={self.day}')
        return [slot['time'] for slot in response.data['slots']]

    def book(self, hour=10, api=None, **extra):
        return (api or self.client_api).post('/api/bookings/', {
            'master': self.master.id, 'start': self.at(hour).isoformat(), 'service': self.service.id, **extra,
        }, format='json')

    def test_settings_and_info(self):
        data = self.master_api.get('/api/booking/settings/').data
        self.assertEqual(data['hours'], [{'weekday': self.day.weekday(), 'start': '09:00', 'end': '12:00'}])
        info = self.client.get(f'/api/masters/{self.master.id}/booking/').data
        self.assertTrue(info['enabled'])
        self.assertEqual(info['weekdays'], [self.day.weekday()])

    def test_only_master_sets_schedule(self):
        self.assertEqual(self.client_api.get('/api/booking/settings/').status_code, 403)

    def test_bad_schedule(self):
        bad = {'is_enabled': True, 'slot_minutes': 60, 'days_ahead': 14,
               'hours': [{'weekday': 0, 'start': '18:00', 'end': '09:00'}]}
        self.assertEqual(self.master_api.put('/api/booking/settings/', bad, format='json').status_code, 400)

    def test_free_slots(self):
        self.assertEqual(self.slots(), ['09:00', '10:00', '11:00'])
        # День без рабочих часов и прошлое — пусто
        other = self.day + timedelta(days=1)
        self.assertEqual(self.client.get(f'/api/masters/{self.master.id}/slots/?date={other}').data['slots'], [])
        past = timezone.localdate() - timedelta(days=7)
        self.assertEqual(self.client.get(f'/api/masters/{self.master.id}/slots/?date={past}').data['slots'], [])

    def test_book_takes_slot_and_notifies_master(self):
        response = self.book(10, comment='Буду в 10')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['status'], 'pending')
        self.assertEqual(response.data['service']['title'], 'Маникюр')
        self.assertEqual(self.slots(), ['09:00', '11:00'])
        self.assertTrue(Notification.objects.filter(recipient=self.master, verb='booking_new').exists())

    def test_double_booking_rejected(self):
        self.book(10)
        response = self.book(10, api=auth_client(create_user('second')))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Booking.objects.count(), 1)

    def test_outside_hours_or_odd_time_rejected(self):
        self.assertEqual(self.book(13).status_code, 400)
        odd = self.at(10) + timedelta(minutes=15)
        response = self.client_api.post('/api/bookings/', {'master': self.master.id, 'start': odd.isoformat()}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_cannot_book_self_or_when_blocked(self):
        self.assertEqual(self.book(10, api=self.master_api).status_code, 400)
        Block.objects.create(blocker=self.master, blocked=self.client_user)
        self.assertEqual(self.book(10).status_code, 403)

    def test_service_of_other_master_rejected(self):
        other = create_user('other', account_type='master')
        foreign = Service.objects.create(owner=other, category=self.service.category, title='x', description='x', price=1)
        self.assertEqual(self.book(10, service=foreign.id).status_code, 400)

    def test_confirm_cancel_flow(self):
        booking_id = self.book(10).data['id']
        # Подтверждает только мастер
        self.assertEqual(self.client_api.post(f'/api/bookings/{booking_id}/confirm/').status_code, 403)
        response = self.master_api.post(f'/api/bookings/{booking_id}/confirm/')
        self.assertEqual(response.data['status'], 'confirmed')
        self.assertTrue(Notification.objects.filter(recipient=self.client_user, verb='booking_status').exists())

        # Клиент отменяет — время снова свободно
        self.assertEqual(self.client_api.post(f'/api/bookings/{booking_id}/cancel/').data['status'], 'cancelled')
        self.assertIn('10:00', self.slots())
        self.assertEqual(self.client_api.post(f'/api/bookings/{booking_id}/cancel/').status_code, 400)

    def test_lists_by_role(self):
        self.book(10)
        self.assertEqual(self.client_api.get('/api/bookings/?role=client').data['count'], 1)
        self.assertEqual(self.client_api.get('/api/bookings/?role=master').data['count'], 0)
        self.assertEqual(self.master_api.get('/api/bookings/?role=master').data['count'], 1)
        stranger = auth_client(create_user('stranger'))
        self.assertEqual(stranger.get('/api/bookings/').data['count'], 0)

    def test_closed_booking(self):
        self.master_api.put('/api/booking/settings/', {
            'is_enabled': False, 'slot_minutes': 60, 'days_ahead': 14,
            'hours': [{'weekday': self.day.weekday(), 'start': '09:00', 'end': '12:00'}],
        }, format='json')
        self.assertEqual(self.slots(), [])
        self.assertEqual(self.book(10).status_code, 400)
