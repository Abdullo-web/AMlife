from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.utils import timezone

from . import presence
from .models import Conversation, Message, MAX_MESSAGE_LENGTH

User = get_user_model()


class ConversationSerializer(serializers.ModelSerializer):
    participants = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=User.objects.all(),
        write_only=True
    )

    participants_names = serializers.SerializerMethodField()
    participants_info = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()
    # Блокировка с собеседником: blocked — писать нельзя, blocked_by_me — это я заблокировал
    blocked = serializers.SerializerMethodField()
    blocked_by_me = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            'id',
            'participants',
            'participants_names',
            'participants_info',
            'last_message',
            'unread_count',
            'blocked',
            'blocked_by_me',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'participants_names',
            'participants_info',
            'last_message',
            'unread_count',
            'created_at',
            'updated_at',
        ]

    # participants загружены через prefetch_related в ConversationViewSet,
    # поэтому .all() здесь не делает новых запросов к базе

    def _block_sets(self):
        # ConversationViewSet кладёт блокировки в context одним запросом на весь список
        if 'blocks' not in self.context:
            from moderation.utils import block_relations
            self.context['blocks'] = block_relations(self.context['request'].user)
        return self.context['blocks']

    def _others(self, obj):
        me = self.context['request'].user.pk
        return [user.pk for user in obj.participants.all() if user.pk != me]

    def get_blocked(self, obj):
        mine, me = self._block_sets()
        return any(other in mine or other in me for other in self._others(obj))

    def get_blocked_by_me(self, obj):
        mine, _ = self._block_sets()
        return any(other in mine for other in self._others(obj))

    def get_participants_names(self, obj):
        return [user.username for user in obj.participants.all()]

    def get_participants_info(self, obj):
        request = self.context.get('request')
        users = list(obj.participants.all())
        online = presence.online_user_ids([user.id for user in users])
        result = []

        for user in users:
            profile = getattr(user, 'profile', None)
            avatar = None

            if profile and profile.avatar:
                avatar = profile.avatar.url
                if request:
                    avatar = request.build_absolute_uri(avatar)

            result.append({
                'id': user.id,
                'username': user.username,
                'full_name': profile.full_name if profile else '',
                'avatar': avatar,
                'is_online': user.id in online,
                'last_seen': timezone.localtime(user.last_seen) if user.last_seen else None,
            })

        return result

    def get_last_message(self, obj):
        # latest_messages загружены в ConversationViewSet (Prefetch); иначе — отдельный запрос
        if hasattr(obj, 'latest_messages'):
            message = obj.latest_messages[0] if obj.latest_messages else None
        else:
            message = obj.messages.select_related('sender').order_by('-created_at').first()

        if not message:
            return None

        return {
            'id': message.id,
            'sender': message.sender.username,
            'sender_id': message.sender_id,
            'text': message.preview(),
            'kind': message.kind,
            'is_read': message.is_read,
            'created_at': message.created_at,
        }

    def get_unread_count(self, obj):
        # unread_total считается в ConversationViewSet.get_queryset()
        if hasattr(obj, 'unread_total'):
            return obj.unread_total

        request = self.context.get('request')

        if not request or not request.user.is_authenticated:
            return 0

        return obj.messages.filter(
            is_read=False
        ).exclude(
            sender=request.user
        ).count()

    def validate_participants(self, value):
        request = self.context.get('request')

        if len(value) != 1:
            raise serializers.ValidationError(
                'Укажите одного второго участника.'
            )

        if request.user in value:
            raise serializers.ValidationError(
                'Нельзя создать переписку с самим собой.'
            )

        return value


class MessageSerializer(serializers.ModelSerializer):
    sender = serializers.ReadOnlyField(source='sender.username')
    sender_id = serializers.ReadOnlyField(source='sender.id')
    text = serializers.CharField(max_length=MAX_MESSAGE_LENGTH)
    client_id = serializers.CharField(
        max_length=64,
        required=False,
        allow_null=True,
        help_text='Необязательно. Уникальный ID сообщения от клиента (например, UUID) — защита от дублей'
    )

    class Meta:
        model = Message
        fields = [
            'id',
            'conversation',
            'sender',
            'sender_id',
            'text',
            'kind',
            'attachment',
            'duration',
            'warning',
            'client_id',
            'is_read',
            'created_at',
        ]
        read_only_fields = [
            'kind',
            'attachment',
            'duration',
            'warning',  # ставит сервер (moderation/fraud.py), не отправитель
            'id',
            'sender',
            'is_read',
            'created_at',
        ]
