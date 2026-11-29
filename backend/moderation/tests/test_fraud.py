"""Защита от мошенников: предупреждения в чате и подозрительные объявления."""

from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from catalog.models import Category, Product
from chat.models import Conversation, Message
from moderation.fraud import check_text, message_warning
from moderation.models import FraudFlag
from server.test_utils import auth_client, create_user


class FraudRulesTests(APITestCase):

    def test_rules(self):
        self.assertEqual(check_text('Добрый день, товар в наличии'), [])
        self.assertIn('prepay', check_text('Нужна предоплата 50%'))
        self.assertIn('prepay', check_text('Переведите на карту, потом отправлю'))
        self.assertIn('card', check_text('Моя карта 8600 1234 5678 9012'))
        self.assertIn('link', check_text('Смотри тут https://example.com'))
        self.assertIn('off_platform', check_text('Пишите мне в телеграм'))
        self.assertNotIn('card', check_text('Телефон +992 900 12 34 56'))  # телефон — не карта

    def test_warning_text(self):
        self.assertEqual(message_warning('Привет'), '')
        self.assertIn('предоплату', message_warning('Только по предоплате'))


class FraudFlowTests(APITestCase):

    def setUp(self):
        self.shop = create_user('shop', account_type='shop')
        self.buyer = create_user('buyer')
        self.category = Category.objects.create(name='Телефоны')

    def make(self, title='Телефон', description='Хорошее состояние', price=1000, owner=None):
        with self.captureOnCommitCallbacks(execute=True):
            return Product.objects.create(owner=owner or self.shop, category=self.category, title=title,
                                          description=description, price=price)

    def test_message_gets_warning_for_recipient(self):
        conversation = Conversation.objects.create()
        conversation.participants.add(self.shop, self.buyer)
        response = auth_client(self.shop).post('/api/chat/messages/', {
            'conversation': conversation.id, 'text': 'Сначала предоплата на карту, потом отправлю',
        }, format='json')
        self.assertIn('Осторожно', response.data['warning'])

    def test_sender_cannot_set_warning(self):
        conversation = Conversation.objects.create()
        conversation.participants.add(self.shop, self.buyer)
        response = auth_client(self.shop).post('/api/chat/messages/', {
            'conversation': conversation.id, 'text': 'Привет', 'warning': 'фальшивое',
        }, format='json')
        self.assertEqual(response.data['warning'], '')

    def test_new_account_prepay_message_flagged(self):
        conversation = Conversation.objects.create()
        conversation.participants.add(self.shop, self.buyer)
        with self.captureOnCommitCallbacks(execute=True):
            Message.objects.create(conversation=conversation, sender=self.shop, text='Предоплата 100% на карту')
        self.assertEqual(FraudFlag.objects.count(), 1)

    def test_old_account_message_not_flagged(self):
        type(self.shop).objects.filter(pk=self.shop.pk).update(date_joined=timezone.now() - timedelta(days=60))
        self.shop.refresh_from_db()
        conversation = Conversation.objects.create()
        conversation.participants.add(self.shop, self.buyer)
        with self.captureOnCommitCallbacks(execute=True):
            Message.objects.create(conversation=conversation, sender=self.shop, text='Предоплата 100%')
        self.assertFalse(FraudFlag.objects.exists())

    def test_suspicious_listing_text(self):
        item = self.make(description='Только предоплата, пишите в телеграм')
        flag = FraudFlag.objects.get()
        self.assertEqual(flag.target, item)
        self.assertIn('prepay', flag.reasons)
        self.assertGreaterEqual(flag.score, 60)

    def test_too_cheap_listing(self):
        for price in (5000, 5200, 5500, 5800, 6000):
            self.make(title='iPhone 15', price=price)
        self.assertFalse(FraudFlag.objects.exists())
        self.make(title='iPhone 15', price=300)
        self.assertEqual(FraudFlag.objects.get().reasons, ['too_cheap'])

    def test_normal_listing_not_flagged(self):
        self.make()
        self.assertFalse(FraudFlag.objects.exists())

    def test_repeat_updates_one_open_flag(self):
        item = self.make(description='предоплата')
        with self.captureOnCommitCallbacks(execute=True):
            item.description = 'предоплата, https://scam.example'
            item.save()
        self.assertEqual(FraudFlag.objects.count(), 1)
        self.assertIn('link', FraudFlag.objects.get().reasons)
