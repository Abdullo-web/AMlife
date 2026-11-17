"""«Проверенный продавец»: заявка с документом, проверка администратором, значок."""

import io
import tempfile

from django.contrib.admin.sites import AdminSite
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, override_settings
from rest_framework.test import APITestCase

from notifications.models import Notification
from profiles.admin import VerificationRequestAdmin
from profiles.models import VerificationRequest
from server.test_utils import auth_client, create_user, make_image


def pdf_file(name='doc.pdf'):
    return SimpleUploadedFile(name, b'%PDF-1.4\n% test\n', content_type='application/pdf')


@override_settings(PRIVATE_MEDIA_ROOT=tempfile.mkdtemp())
class VerificationTests(APITestCase):

    def setUp(self):
        self.shop = create_user('shop', account_type='shop')
        self.client_shop = auth_client(self.shop)

    def send(self, client=None, document=None):
        return (client or self.client_shop).post(
            '/api/verification/', {'document': document or make_image('passport.png'), 'note': 'ИП Алиев'}, format='multipart'
        )

    def test_shop_sends_photo_or_pdf(self):
        response = self.send()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['request']['status'], 'pending')
        self.assertNotIn('document', response.data['request'])  # ссылку на документ не отдаём

        VerificationRequest.objects.all().delete()
        self.assertEqual(self.send(document=pdf_file()).status_code, 201)

    def test_status(self):
        self.assertEqual(self.client_shop.get('/api/verification/').data, {'is_verified': False, 'request': None})
        self.send()
        self.assertEqual(self.client_shop.get('/api/verification/').data['request']['status'], 'pending')

    def test_customer_cannot_apply(self):
        response = self.send(auth_client(create_user('buyer')))
        self.assertEqual(response.status_code, 400)

    def test_one_pending_at_a_time(self):
        self.send()
        self.assertEqual(self.send().status_code, 400)

    def test_fake_files_rejected(self):
        fake_pdf = SimpleUploadedFile('doc.pdf', b'hello', content_type='application/pdf')
        fake_png = SimpleUploadedFile('doc.png', b'not an image', content_type='image/png')
        exe = SimpleUploadedFile('doc.exe', b'MZ...', content_type='application/octet-stream')
        for file in (fake_pdf, fake_png, exe):
            self.assertEqual(self.send(document=file).status_code, 400, file.name)

    def test_document_not_in_public_media(self):
        self.send()
        name = VerificationRequest.objects.get().document.name
        self.assertTrue(name.startswith(f'verification/{self.shop.id}/'))
        self.assertEqual(self.client.get(f'/media/{name}').status_code, 404)

    def test_user_cannot_make_himself_verified(self):
        self.client_shop.patch('/api/profiles/me/', {'is_verified': True}, format='json')
        self.shop.profile.refresh_from_db()
        self.assertFalse(self.shop.profile.is_verified)

    def admin_request(self):
        request = RequestFactory().post('/')
        request.user = create_user('boss', is_staff=True)
        request.user.is_superuser = True
        request._messages = type('M', (), {'add': lambda *a, **k: None})()
        return request

    def test_admin_approves(self):
        self.send()
        admin = VerificationRequestAdmin(VerificationRequest, AdminSite())
        admin.approve(self.admin_request(), VerificationRequest.objects.all())

        self.shop.profile.refresh_from_db()
        self.assertTrue(self.shop.profile.is_verified)
        self.assertTrue(self.client.get(f'/api/profiles/{self.shop.profile.id}/').data['is_verified'])
        self.assertTrue(Notification.objects.filter(recipient=self.shop, verb='verification').exists())
        # Уже проверен — повторная заявка не нужна
        self.assertEqual(self.send().status_code, 400)

    def test_admin_rejects(self):
        self.send()
        VerificationRequest.objects.update(admin_comment='Фото нечитаемое')
        admin = VerificationRequestAdmin(VerificationRequest, AdminSite())
        admin.reject(self.admin_request(), VerificationRequest.objects.all())

        self.shop.profile.refresh_from_db()
        self.assertFalse(self.shop.profile.is_verified)
        self.assertIn('нечитаемое', Notification.objects.get(recipient=self.shop).text)
        self.assertEqual(self.send().status_code, 201)  # можно отправить заново

    def test_document_view_only_for_staff(self):
        self.send()
        obj = VerificationRequest.objects.get()
        url = f'/admin/profiles/verificationrequest/{obj.pk}/document/'
        self.client.force_login(self.shop)
        self.assertNotEqual(self.client.get(url).status_code, 200)  # не сотрудник — на вход в админку

        boss = create_user('boss2', is_staff=True)
        boss.is_superuser = True
        boss.save()
        self.client.force_login(boss)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn('no-store', response['Cache-Control'])  # браузер не сохраняет документ
