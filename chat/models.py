from django.db import models, transaction, IntegrityError
from django.conf import settings
from django.utils import timezone


MAX_MESSAGE_LENGTH = 5000


def chat_upload_to(instance, filename):
    import os
    import uuid
    ext = os.path.splitext(filename)[1].lower()[:6]
    return f'chat/{instance.conversation_id}/{uuid.uuid4().hex}{ext}'


class Conversation(models.Model):
    participants = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='conversations'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            # Список чатов: последние активные сверху
            models.Index(fields=['-updated_at'], name='conversation_updated_idx'),
        ]

    def __str__(self):
        return f'Conversation {self.id}'

    def mark_read(self, reader):
        """Отмечает прочитанными сообщения собеседника. Возвращает их количество."""
        return self.messages.filter(
            is_read=False
        ).exclude(
            sender=reader
        ).update(is_read=True)


class Message(models.Model):
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name='messages'
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sent_messages'
    )
    TEXT, IMAGE, VOICE = 'text', 'image', 'voice'
    KINDS = [(TEXT, 'Текст'), (IMAGE, 'Фото'), (VOICE, 'Голосовое')]

    text = models.TextField(blank=True)  # у фото — подпись (может быть пустой), у голосового — пусто
    kind = models.CharField(max_length=10, choices=KINDS, default=TEXT)
    # Фото или голосовое: случайное имя файла, чтобы ссылку нельзя было угадать
    attachment = models.FileField(upload_to=chat_upload_to, blank=True)
    duration = models.PositiveSmallIntegerField(null=True, blank=True)  # длина голосового, секунд
    # Предупреждение получателю: просят предоплату, номер карты и т.п. (moderation/fraud.py)
    warning = models.CharField(max_length=300, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    # Необязательный ID, который придумывает клиент (например, UUID).
    # Если одно и то же сообщение придёт дважды (REST + WebSocket или повторная
    # отправка), второе не сохранится.
    client_id = models.CharField(max_length=64, null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['sender', 'client_id'],
                condition=models.Q(client_id__isnull=False),
                name='unique_message_client_id',
            ),
        ]
        indexes = [
            # Сообщения переписки по порядку и последнее сообщение
            models.Index(fields=['conversation', 'created_at'], name='message_conv_created_idx'),
            # Счётчик непрочитанных: индекс только по непрочитанным, он маленький
            models.Index(
                fields=['conversation', 'sender'],
                condition=models.Q(is_read=False),
                name='message_unread_idx',
            ),
        ]

    def __str__(self):
        return f'{self.sender.username}: {self.text[:30]}'

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        if is_new and self.text and not self.warning:
            from moderation.fraud import message_warning
            self.warning = message_warning(self.text)
        super().save(*args, **kwargs)

        # Новое сообщение "поднимает" переписку наверх списка чатов
        if is_new:
            Conversation.objects.filter(id=self.conversation_id).update(
                updated_at=timezone.now()
            )

    @classmethod
    def create_once(cls, conversation_id, sender, text, client_id=None, **extra):
        """
        Создаёт сообщение. Если сообщение с таким client_id от этого
        отправителя уже есть — возвращает его.

        Возвращает (message, created).
        """
        if client_id:
            existing = cls.objects.filter(sender=sender, client_id=client_id).first()
            if existing:
                return existing, False

        try:
            with transaction.atomic():
                message = cls.objects.create(
                    conversation_id=conversation_id,
                    sender=sender,
                    text=text,
                    client_id=client_id or None,
                    **extra,
                )
            return message, True

        except IntegrityError:
            # Такое же сообщение сохранили одновременно с нами (REST + WebSocket)
            if not client_id:
                raise
            return cls.objects.get(sender=sender, client_id=client_id), False

    def preview(self):
        """Короткий текст для списка чатов и уведомлений."""
        if self.kind == self.IMAGE:
            return f'📷 Фото{": " + self.text if self.text else ""}'
        if self.kind == self.VOICE:
            return '🎤 Голосовое сообщение'
        return self.text

    def to_dict(self):
        """Сообщение в том виде, в котором оно уходит по WebSocket."""
        return {
            'type': 'message',
            'id': self.id,
            'client_id': self.client_id,
            'sender_id': self.sender_id,
            'sender': self.sender.username,
            'text': self.text,
            'kind': self.kind,
            # Путь от корня сайта (/media/…): сайт открывает его через тот же адрес
            'attachment': self.attachment.url if self.attachment else None,
            'duration': self.duration,
            'warning': self.warning,
            'conversation': self.conversation_id,
            'is_read': self.is_read,
            'created_at': timezone.localtime(self.created_at).isoformat(),
        }
