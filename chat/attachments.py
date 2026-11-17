"""
Фото и голосовые в чате: POST /api/chat/messages/upload/

multipart: conversation, kind (image | voice), file, text? (подпись к фото),
duration? (секунд, для голосового), client_id?
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from moderation.utils import BLOCKED_MESSAGE, is_blocked
from server.validators import validate_image_file

from .models import MAX_MESSAGE_LENGTH, Conversation, Message
from .serializers import MessageSerializer
from .utils import send_to_conversation

MAX_VOICE_MB = 5
MAX_VOICE_SECONDS = 300


def validate_voice(file):
    """Голосовое: webm, ogg, mp4/m4a или mp3 до 5 МБ — по первым байтам, а не по имени."""
    if file.size > MAX_VOICE_MB * 1024 * 1024:
        raise serializers.ValidationError(f'Голосовое больше {MAX_VOICE_MB} МБ.')
    head = file.read(12)
    file.seek(0)
    known = (
        head.startswith(b'\x1a\x45\xdf\xa3')      # webm (Chrome, Firefox)
        or head.startswith(b'OggS')                # ogg
        or head[4:8] == b'ftyp'                    # mp4 / m4a (Safari)
        or head.startswith(b'ID3') or head[:2] in (b'\xff\xfb', b'\xff\xf3', b'\xff\xf2')  # mp3
    )
    if not known:
        raise serializers.ValidationError('Это не похоже на аудиозапись.')
    return file


class UploadSerializer(serializers.Serializer):
    conversation = serializers.IntegerField(min_value=1)
    kind = serializers.ChoiceField(choices=[Message.IMAGE, Message.VOICE])
    file = serializers.FileField()
    text = serializers.CharField(max_length=MAX_MESSAGE_LENGTH, required=False, allow_blank=True)
    duration = serializers.IntegerField(min_value=0, max_value=MAX_VOICE_SECONDS, required=False)
    client_id = serializers.CharField(max_length=64, required=False, allow_blank=True)

    def validate(self, attrs):
        file = attrs['file']
        try:
            if attrs['kind'] == Message.IMAGE:
                attrs['file'] = validate_image_file(serializers.ImageField().run_validation(file))
            else:
                attrs['file'] = validate_voice(file)
        except DjangoValidationError as error:
            raise serializers.ValidationError({'file': list(error.messages)})
        return attrs


class MessageUploadView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = UploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        conversation = Conversation.objects.filter(pk=data['conversation'], participants=request.user).first()
        if conversation is None:
            raise PermissionDenied('Вы не являетесь участником переписки.')
        others = conversation.participants.exclude(id=request.user.id).values_list('id', flat=True)
        if any(is_blocked(request.user, other) for other in others):
            raise PermissionDenied(BLOCKED_MESSAGE)

        message, created = Message.create_once(
            conversation_id=conversation.id,
            sender=request.user,
            text=data.get('text', '').strip() if data['kind'] == Message.IMAGE else '',
            client_id=data.get('client_id') or None,
            kind=data['kind'],
            attachment=data['file'],
            duration=data.get('duration') if data['kind'] == Message.VOICE else None,
        )
        if created:
            send_to_conversation(conversation.id, {'type': 'chat_message', 'message': message.to_dict()})
        return Response(
            MessageSerializer(message, context={'request': request}).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )
