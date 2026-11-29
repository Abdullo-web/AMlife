import re
from datetime import timedelta
from unittest import mock

from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import PasswordResetCode, User

REQUEST_URL = '/api/accounts/password-reset/'
CONFIRM_URL = '/api/accounts/password-reset/confirm/'
PHONE = '+992900123456'


class PasswordResetTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(username='ali', password='OldPass12345', phone_number=PHONE)
        patcher = mock.patch('accounts.password_reset.send_sms')
        self.send_sms = patcher.start()
        self.addCleanup(patcher.stop)

    def request_code(self, phone='900 12 34 56'):
        return self.client.post(REQUEST_URL, {'phone': phone}, format='json')

    def sent_code(self):
        text = self.send_sms.call_args.args[1]
        return re.search(r'\b(\d{6})\b', text).group(1)

    def confirm(self, code, password='NewPass12345', phone=PHONE):
        return self.client.post(CONFIRM_URL, {'phone': phone, 'code': code, 'new_password': password}, format='json')

    def login(self, password):
        return self.client.post('/api/accounts/login/', {'username': 'ali', 'password': password}, format='json')

    # ----- шаг 1: запрос кода -----

    def test_code_is_sent_to_phone(self):
        response = self.request_code()
        self.assertEqual(response.status_code, 200)
        self.send_sms.assert_called_once()
        self.assertEqual(self.send_sms.call_args.args[0], PHONE)
        self.assertRegex(self.sent_code(), r'^\d{6}$')

    def test_code_is_not_stored_in_plain_text(self):
        self.request_code()
        record = PasswordResetCode.objects.get(user=self.user)
        self.assertNotIn(self.sent_code(), record.code_hash)

    def test_unknown_phone_gets_same_answer_and_no_sms(self):
        known = self.request_code().json()
        self.send_sms.reset_mock()
        unknown = self.request_code('900 00 00 00').json()

        self.send_sms.assert_not_called()
        self.assertEqual(known['detail'], unknown['detail'])
        self.assertEqual(known['resend_in'], unknown['resend_in'])

    def test_bad_phone_format(self):
        response = self.request_code('12345')
        self.assertEqual(response.status_code, 400)
        self.assertIn('phone', response.json())

    def test_resend_only_after_cooldown(self):
        self.request_code()
        second = self.request_code()
        self.assertEqual(self.send_sms.call_count, 1)
        self.assertGreater(second.json()['resend_in'], 0)

    @override_settings(PASSWORD_RESET_RESEND_SECONDS=0, PASSWORD_RESET_MAX_PER_HOUR=3)
    def test_hourly_limit(self):
        for _ in range(5):
            self.request_code()
        self.assertEqual(self.send_sms.call_count, 3)

    @override_settings(PASSWORD_RESET_RESEND_SECONDS=0)
    def test_new_code_replaces_old(self):
        self.request_code()
        old = self.sent_code()
        self.request_code()
        new = self.sent_code()
        if old != new:
            self.assertEqual(self.confirm(old).status_code, 400)
        self.assertEqual(self.confirm(new).status_code, 200)

    # ----- шаг 2: код и новый пароль -----

    def test_reset_changes_password(self):
        self.request_code()
        response = self.confirm(self.sent_code())

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.login('NewPass12345').status_code, 200)
        self.assertEqual(self.login('OldPass12345').status_code, 401)

    def test_reset_logs_out_everywhere(self):
        refresh = self.login('OldPass12345').json()['refresh']
        self.request_code()
        self.confirm(self.sent_code())

        response = self.client.post('/api/accounts/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(response.status_code, 401)

    def test_code_works_once(self):
        self.request_code()
        code = self.sent_code()
        self.assertEqual(self.confirm(code).status_code, 200)
        self.assertEqual(self.confirm(code, password='Another12345').status_code, 400)

    def test_wrong_code_counts_attempts(self):
        self.request_code()
        code = self.sent_code()
        wrong = '000000' if code != '000000' else '111111'

        response = self.confirm(wrong)
        self.assertEqual(response.status_code, 400)
        self.assertIn('Осталось попыток: 4', response.json()['code'][0])

    def test_code_blocked_after_max_attempts(self):
        self.request_code()
        code = self.sent_code()
        wrong = '000000' if code != '000000' else '111111'
        for _ in range(5):
            self.confirm(wrong)

        # Даже верный код больше не принимается
        self.assertEqual(self.confirm(code).status_code, 400)
        self.assertEqual(self.login('OldPass12345').status_code, 200)

    def test_expired_code(self):
        self.request_code()
        PasswordResetCode.objects.update(created_at=timezone.now() - timedelta(minutes=11))
        self.assertEqual(self.confirm(self.sent_code()).status_code, 400)

    def test_weak_password_rejected_and_code_still_works(self):
        self.request_code()
        code = self.sent_code()

        response = self.confirm(code, password='12345678')
        self.assertEqual(response.status_code, 400)
        self.assertIn('new_password', response.json())

        self.assertEqual(self.confirm(code).status_code, 200)

    def test_phone_in_any_format_on_confirm(self):
        self.request_code()
        self.assertEqual(self.confirm(self.sent_code(), phone='900 12 34 56').status_code, 200)

    def test_code_for_other_user_does_not_work(self):
        User.objects.create_user(username='other', password='OtherPass123', phone_number='+992900000009')
        self.request_code()
        self.assertEqual(self.confirm(self.sent_code(), phone='+992900000009').status_code, 400)
