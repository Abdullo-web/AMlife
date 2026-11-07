from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from server.test_utils import create_user, auth_client


User = get_user_model()


class RegisterTests(APITestCase):

    def register(self, **data):
        payload = {
            'username': 'alice',
            'phone_number': '+992900000001',
            'password': 'StrongPass123',
        }
        payload.update(data)
        return self.client.post('/api/accounts/register/', payload, format='json')

    def test_register_creates_user_and_profile(self):
        response = self.register(full_name='Алиса', account_type='shop')

        self.assertEqual(response.status_code, 201)
        self.assertNotIn('password', response.data)

        user = User.objects.get(username='alice')
        self.assertEqual(user.profile.full_name, 'Алиса')
        self.assertEqual(user.profile.account_type, 'shop')

    def test_register_default_profile(self):
        self.register()
        user = User.objects.get(username='alice')
        self.assertEqual(user.profile.full_name, 'alice')
        self.assertEqual(user.profile.account_type, 'customer')

    def test_empty_full_name_uses_username(self):
        response = self.register(full_name='')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.get(username='alice').profile.full_name, 'alice')

    def test_phone_is_normalized(self):
        response = self.register(phone_number='992 900 000 001')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['phone_number'], '+992900000001')

    def test_same_phone_in_other_format_is_rejected(self):
        self.register()
        response = self.register(username='bob', phone_number='992900000001')
        self.assertEqual(response.status_code, 400)
        self.assertIn('phone_number', response.data)

    def test_bad_phone_is_rejected(self):
        response = self.register(phone_number='abc')
        self.assertEqual(response.status_code, 400)
        self.assertIn('phone_number', response.data)

    def test_weak_password_is_rejected(self):
        response = self.register(password='12345678')
        self.assertEqual(response.status_code, 400)
        self.assertIn('password', response.data)

    def test_duplicate_username_is_rejected(self):
        self.register()
        response = self.register(phone_number='+992900000002')
        self.assertEqual(response.status_code, 400)
        self.assertIn('username', response.data)


class TokenTests(APITestCase):

    def setUp(self):
        self.user = create_user('alice')

    def login(self, password='StrongPass123'):
        return self.client.post(
            '/api/accounts/login/',
            {'username': 'alice', 'password': password},
            format='json'
        )

    def test_login_returns_tokens(self):
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_login_wrong_password(self):
        response = self.login(password='wrong-password')
        self.assertEqual(response.status_code, 401)

    def test_refresh_and_verify(self):
        tokens = self.login().data

        response = self.client.post(
            '/api/accounts/refresh/', {'refresh': tokens['refresh']}, format='json'
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('access', response.data)

        response = self.client.post(
            '/api/accounts/verify/', {'token': tokens['access']}, format='json'
        )
        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            '/api/accounts/verify/', {'token': 'garbage'}, format='json'
        )
        self.assertEqual(response.status_code, 401)

    def test_access_token_works_for_protected_api(self):
        tokens = self.login().data
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        response = self.client.get('/api/accounts/me/')
        self.assertEqual(response.status_code, 200)

    def test_logout_blacklists_refresh(self):
        tokens = self.login().data
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

        response = self.client.post(
            '/api/accounts/logout/', {'refresh': tokens['refresh']}, format='json'
        )
        self.assertEqual(response.status_code, 205)

        # После выхода refresh-токен больше не работает
        response = self.client.post(
            '/api/accounts/refresh/', {'refresh': tokens['refresh']}, format='json'
        )
        self.assertEqual(response.status_code, 401)

    def test_logout_with_bad_token(self):
        client = auth_client(self.user)
        response = client.post('/api/accounts/logout/', {'refresh': 'garbage'}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_logout_without_access_token(self):
        # Access истёк — выйти всё равно можно, достаточно refresh
        tokens = self.login().data
        response = self.client.post('/api/accounts/logout/', {'refresh': tokens['refresh']}, format='json')
        self.assertEqual(response.status_code, 205)


class RefreshCookieTests(APITestCase):
    """Режим сайта: refresh-токен в HttpOnly cookie, а не в JSON."""

    COOKIE = 'refresh_token'

    def setUp(self):
        self.user = create_user('alice')

    def login(self):
        return self.client.post(
            '/api/accounts/login/',
            {'username': 'alice', 'password': 'StrongPass123'},
            format='json',
            HTTP_X_REFRESH_COOKIE='1',
        )

    def refresh(self):
        return self.client.post('/api/accounts/refresh/', {}, format='json', HTTP_X_REFRESH_COOKIE='1')

    def test_login_sets_httponly_cookie(self):
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertIn('access', response.data)
        self.assertNotIn('refresh', response.data)  # в JSON refresh нет

        cookie = response.cookies[self.COOKIE]
        self.assertTrue(cookie['httponly'])
        self.assertEqual(cookie['samesite'], 'Lax')
        self.assertEqual(cookie['path'], '/api/accounts/')

    def test_refresh_from_cookie(self):
        self.login()
        response = self.refresh()  # тело пустое — refresh берётся из cookie
        self.assertEqual(response.status_code, 200)
        self.assertIn('access', response.data)
        self.assertNotIn('refresh', response.data)

    def test_without_cookie_refresh_is_401(self):
        response = self.refresh()
        self.assertEqual(response.status_code, 401)

    def test_logout_blacklists_cookie_and_deletes_it(self):
        self.login()
        response = self.client.post('/api/accounts/logout/', {}, format='json', HTTP_X_REFRESH_COOKIE='1')
        self.assertEqual(response.status_code, 205)
        self.assertEqual(response.cookies[self.COOKIE].value, '')

        # Даже если вернуть старую cookie — она отозвана
        self.assertEqual(self.refresh().status_code, 401)

    def test_bad_cookie_is_removed(self):
        self.client.cookies[self.COOKIE] = 'garbage'
        response = self.refresh()
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.cookies[self.COOKIE].value, '')

    def test_body_mode_still_works(self):
        # Без заголовка — как раньше (Swagger, мобильные приложения)
        response = self.client.post(
            '/api/accounts/login/', {'username': 'alice', 'password': 'StrongPass123'}, format='json'
        )
        self.assertIn('refresh', response.data)
        self.assertNotIn(self.COOKIE, response.cookies)


class CorsTests(APITestCase):

    def preflight(self, origin):
        return self.client.options(
            '/api/accounts/refresh/',
            HTTP_ORIGIN=origin,
            HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST',
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS='content-type, x-refresh-cookie',
        )

    def test_frontend_origin_allowed_with_credentials(self):
        response = self.preflight('http://localhost:5173')
        self.assertEqual(response['Access-Control-Allow-Origin'], 'http://localhost:5173')
        self.assertEqual(response['Access-Control-Allow-Credentials'], 'true')
        self.assertIn('x-refresh-cookie', response['Access-Control-Allow-Headers'])

    def test_other_origin_not_allowed(self):
        response = self.preflight('https://evil.example.com')
        self.assertNotIn('Access-Control-Allow-Origin', response)


class MeTests(APITestCase):

    def setUp(self):
        self.user = create_user('alice', account_type='shop')

    def test_me_requires_login(self):
        response = self.client.get('/api/accounts/me/')
        self.assertEqual(response.status_code, 401)

    def test_me_returns_user_and_profile(self):
        response = auth_client(self.user).get('/api/accounts/me/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['username'], 'alice')
        self.assertEqual(response.data['profile']['account_type'], 'shop')
        self.assertEqual(response.data['profile']['phone_number'], self.user.phone_number)

    def test_me_update_email(self):
        response = auth_client(self.user).patch(
            '/api/accounts/me/', {'email': 'alice@example.com'}, format='json'
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'alice@example.com')

    def test_me_cannot_make_himself_admin(self):
        auth_client(self.user).patch('/api/accounts/me/', {'is_staff': True}, format='json')
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_staff)


class AdminTests(APITestCase):

    def test_admin_can_add_user(self):
        admin = User.objects.create_superuser(
            username='admin', phone_number='+992000000000', password='x'
        )
        self.client.force_login(admin)

        response = self.client.post('/admin/accounts/user/add/', {
            'username': 'newuser',
            'phone_number': '+992555555555',
            'password1': 'StrongPass123!',
            'password2': 'StrongPass123!',
            'usable_password': 'true',
        })

        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username='newuser')
        self.assertTrue(hasattr(user, 'profile'))


class CreateSuperuserTests(APITestCase):

    def test_createsuperuser_asks_for_phone(self):
        from io import StringIO
        from django.core.management import call_command

        for number, name in enumerate(['admin1', 'admin2'], start=1):
            call_command(
                'createsuperuser', interactive=False, username=name,
                phone_number=f'+99290000000{number}', stdout=StringIO(),
            )

        admins = User.objects.filter(is_superuser=True)
        self.assertEqual(admins.count(), 2)
        self.assertTrue(all(admin.phone_number for admin in admins))



class PhoneFormatTests(APITestCase):
    """Телефон: +992 и ровно 9 цифр. Можно ввести только 9 цифр — +992 добавится сам."""

    def register(self, phone, username='alice'):
        return self.client.post('/api/accounts/register/', {
            'username': username, 'phone_number': phone, 'password': 'StrongPass123',
        }, format='json')

    def test_nine_digits_get_prefix(self):
        response = self.register('900 12 34 56')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['phone_number'], '+992900123456')

    def test_formatted_number_is_accepted(self):
        response = self.register('+992 (900) 12-34-56')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['phone_number'], '+992900123456')

    def test_wrong_digit_count_is_rejected(self):
        for phone in ['90012345', '9001234567', '+99290012345', '+9929001234567']:
            response = self.register(phone)
            self.assertEqual(response.status_code, 400, phone)
            self.assertIn('phone_number', response.data)

    def test_other_country_is_rejected(self):
        response = self.register('+79001234567')
        self.assertEqual(response.status_code, 400)
        self.assertIn('phone_number', response.data)


class LoginByPhoneTests(APITestCase):
    """Войти можно по имени пользователя или по номеру телефона."""

    def setUp(self):
        User.objects.create_user(username='ali', password='StrongPass123', phone_number='+992900123456')

    def login(self, login, password='StrongPass123'):
        return self.client.post('/api/accounts/login/', {'username': login, 'password': password}, format='json')

    def test_login_by_username(self):
        self.assertEqual(self.login('ali').status_code, 200)

    def test_login_by_phone_in_any_format(self):
        for phone in ['+992900123456', '+992 900 12 34 56', '992900123456', '900123456', '900 12 34 56']:
            response = self.login(phone)
            self.assertEqual(response.status_code, 200, phone)
            self.assertIn('access', response.data)

    def test_phone_with_wrong_password(self):
        response = self.login('900123456', password='wrong-pass')
        self.assertEqual(response.status_code, 401)

    def test_unknown_phone(self):
        self.assertEqual(self.login('900000000').status_code, 401)

    def test_numeric_username_wins_over_phone(self):
        # Имя пользователя из цифр — входим как этот пользователь, а не по телефону
        User.objects.create_user(username='900123456', password='OtherPass123', phone_number='+992900000009')
        self.assertEqual(self.login('900123456', password='OtherPass123').status_code, 200)
        self.assertEqual(self.login('900123456').status_code, 401)


class NumericUsernameTests(APITestCase):

    def test_digits_only_username_is_rejected(self):
        for username in ['900123456', '+992900123456']:
            response = self.client.post('/api/accounts/register/', {
                'username': username, 'phone_number': '+992900123456', 'password': 'StrongPass123',
            }, format='json')
            self.assertEqual(response.status_code, 400, username)
            self.assertIn('username', response.data)

    def test_username_with_letter_and_digits_is_ok(self):
        response = self.client.post('/api/accounts/register/', {
            'username': 'user919', 'phone_number': '+992900123456', 'password': 'StrongPass123',
        }, format='json')
        self.assertEqual(response.status_code, 201)


class LowercaseUsernameTests(APITestCase):
    """Как в Instagram: имя хранится маленькими буквами, User и user — одно и то же."""

    def register(self, username, phone='+992900123456'):
        return self.client.post('/api/accounts/register/', {
            'username': username, 'phone_number': phone, 'password': 'StrongPass123',
        }, format='json')

    def login(self, username, password='StrongPass123'):
        return self.client.post('/api/accounts/login/', {'username': username, 'password': password}, format='json')

    def test_username_saved_in_lowercase(self):
        response = self.register('AlI')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['username'], 'ali')
        self.assertTrue(User.objects.filter(username='ali').exists())

    def test_same_name_in_other_case_is_taken(self):
        self.register('user')
        for name in ['User', 'USER', 'uSer']:
            response = self.register(name, phone='+992900000009')
            self.assertEqual(response.status_code, 400, name)
            self.assertIn('username', response.data)
        self.assertEqual(User.objects.count(), 1)

    def test_login_in_any_case(self):
        self.register('AliShop')
        for name in ['alishop', 'AliShop', 'ALISHOP', ' alishop ']:
            self.assertEqual(self.login(name).status_code, 200, name)

    def test_allowed_names(self):
        for i, name in enumerate(['ali', 'ali.shop', 'ali_99', 'a', '_ali_', 'user919', 'a' * 30]):
            response = self.register(name, phone=f'+99290000000{i}')
            self.assertEqual(response.status_code, 201, (name, response.data))

    def test_forbidden_names(self):
        bad = [
            'ali@mail', 'ali-shop', 'ali shop', 'али', 'ali+1',
            '.ali', 'ali.', 'al..i', '900123456', '___', 'a' * 31,
        ]
        for name in bad:
            response = self.register(name)
            self.assertEqual(response.status_code, 400, name)
            self.assertIn('username', response.data, name)

    def test_create_user_and_admin_login_ignore_case(self):
        from django.contrib.auth import authenticate
        User.objects.create_user(username='Admin.Main', password='StrongPass123', phone_number='+992900000001')
        self.assertTrue(User.objects.filter(username='admin.main').exists())
        self.assertIsNotNone(authenticate(username='ADMIN.MAIN', password='StrongPass123'))

    def test_database_rejects_uppercase(self):
        from django.db import IntegrityError, transaction
        user = User.objects.create_user(username='ali', password='StrongPass123', phone_number='+992900000001')
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.filter(pk=user.pk).update(username='Ali')

    def test_me_update_username_lowercase(self):
        from server.test_utils import auth_client
        user = User.objects.create_user(username='ali', password='StrongPass123', phone_number='+992900000001')
        User.objects.create_user(username='taken', password='StrongPass123', phone_number='+992900000002')
        client = auth_client(user)

        self.assertEqual(client.patch('/api/accounts/me/', {'username': 'TAKEN'}, format='json').status_code, 400)
        response = client.patch('/api/accounts/me/', {'username': 'New.Name'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['username'], 'new.name')
