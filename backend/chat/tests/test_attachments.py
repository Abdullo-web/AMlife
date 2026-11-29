"""Фото и голосовые сообщения в чате."""

from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from chat.models import Conversation, Message
from moderation.models import Block
from notifications.models import Notification
from server.test_utils import auth_client, create_user, make_image, temp_media

WEBM = b'\x1a\x45\xdf\xa3' + b'\x00' * 200
OGG = b'OggS' + b'\x00' * 200
M4A = b'\x00\x00\x00\x20ftypM4A ' + b'\x00' * 200


def voice(data=WEBM, name='voice.webm'):
    return SimpleUploadedFile(name, data, content_type='audio/webm')


@temp_media
class ChatAttachmentTests(APITestCase):

    def setUp(self):
        self.alice = create_user('alice')
        self.bob = create_user('bob')
        self.conversation = Conversation.objects.create()
        self.conversation.participants.add(self.alice, self.bob)
        self.api = auth_client(self.alice)

    def upload(self, kind, file, api=None, **extra):
        return (api or self.api).post('/api/chat/messages/upload/', {
            'conversation': self.conversation.id, 'kind': kind, 'file': file, **extra,
        }, format='multipart')

    def test_send_photo_with_caption(self):
        response = self.upload('image', make_image('photo.png'), text='Вот так выглядит')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['kind'], 'image')
        self.assertIn('/media/chat/', response.data['attachment'])
        self.assertEqual(response.data['text'], 'Вот так выглядит')

    def test_send_voice_formats(self):
        for data, name in ((WEBM, 'a.webm'), (OGG, 'a.ogg'), (M4A, 'a.m4a')):
            response = self.upload('voice', voice(data, name), duration=7)
            self.assertEqual(response.status_code, 201, name)
            self.assertEqual(response.data['duration'], 7)
            self.assertEqual(response.data['text'], '')

    def test_fake_files_rejected(self):
        self.assertEqual(self.upload('voice', voice(b'just text, not audio')).status_code, 400)
        fake = SimpleUploadedFile('x.png', b'not an image', content_type='image/png')
        self.assertEqual(self.upload('image', fake).status_code, 400)
        self.assertFalse(Message.objects.exists())

    def test_voice_too_long(self):
        self.assertEqual(self.upload('voice', voice(), duration=301).status_code, 400)

    def test_not_participant(self):
        stranger = auth_client(create_user('stranger'))
        self.assertEqual(self.upload('image', make_image(), api=stranger).status_code, 403)

    def test_blocked(self):
        Block.objects.create(blocker=self.bob, blocked=self.alice)
        self.assertEqual(self.upload('image', make_image()).status_code, 403)

    def test_preview_in_list_and_notification(self):
        self.upload('voice', voice(), duration=3)
        conversation = auth_client(self.bob).get(f'/api/chat/conversations/{self.conversation.id}/').data
        self.assertEqual(conversation['last_message']['text'], '🎤 Голосовое сообщение')
        self.assertEqual(Notification.objects.get(recipient=self.bob).text, '🎤 Голосовое сообщение')

    def test_client_id_dedupe(self):
        self.upload('image', make_image(), client_id='p1')
        response = self.upload('image', make_image(), client_id='p1')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Message.objects.count(), 1)

    def test_text_messages_still_work(self):
        response = self.api.post('/api/chat/messages/', {'conversation': self.conversation.id, 'text': 'Привет'}, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['kind'], 'text')
        self.assertIsNone(response.data['attachment'])
