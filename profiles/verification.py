"""
«Проверенный продавец».

Продавец (магазин или мастер) отправляет документ — паспорт, патент или
свидетельство ИП. Файл хранится в закрытой папке (PRIVATE_MEDIA_ROOT) и
открывается только администратором в /admin/. После одобрения в профиле значок ✔.

GET  /api/verification/  — мой статус: {is_verified, request: {status, admin_comment, created_at} | null}
POST /api/verification/  — отправить документ (multipart: document, note)
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from PIL import Image
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import VerificationRequest

MAX_DOCUMENT_MB = 10
DOCUMENT_TYPES = {'.jpg', '.jpeg', '.png', '.webp', '.pdf'}


def validate_document(file):
    """Только фото (JPEG/PNG/WEBP) или PDF до 10 МБ — и проверяем, что это они на самом деле."""
    if file.size > MAX_DOCUMENT_MB * 1024 * 1024:
        raise serializers.ValidationError(f'Файл больше {MAX_DOCUMENT_MB} МБ.')

    name = file.name.lower()
    ext = name[name.rfind('.'):] if '.' in name else ''
    if ext not in DOCUMENT_TYPES:
        raise serializers.ValidationError('Подойдёт фото (JPEG, PNG, WEBP) или PDF.')

    head = file.read(5)
    file.seek(0)
    if ext == '.pdf':
        if head != b'%PDF-':
            raise serializers.ValidationError('Файл не похож на PDF.')
    else:
        try:
            Image.open(file).verify()
        except Exception:
            raise serializers.ValidationError('Файл не похож на фото.')
        finally:
            file.seek(0)
    return file


class VerificationRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = VerificationRequest
        fields = ['document', 'note', 'status', 'admin_comment', 'created_at']
        read_only_fields = ['status', 'admin_comment', 'created_at']
        extra_kwargs = {'document': {'write_only': True}}

    def validate_document(self, value):
        return validate_document(value)


class VerificationView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        last = request.user.verification_requests.first()
        return Response({
            'is_verified': request.user.profile.is_verified,
            'request': VerificationRequestSerializer(last).data if last else None,
        })

    def post(self, request):
        profile = request.user.profile
        if profile.account_type == 'customer':
            return Response({'detail': 'Проверка — для магазинов и мастеров.'}, status=status.HTTP_400_BAD_REQUEST)
        if profile.is_verified:
            return Response({'detail': 'Вы уже проверенный продавец.'}, status=status.HTTP_400_BAD_REQUEST)
        if request.user.verification_requests.filter(status=VerificationRequest.PENDING).exists():
            return Response({'detail': 'Заявка уже на проверке — дождитесь ответа.'}, status=status.HTTP_400_BAD_REQUEST)

        serializer = VerificationRequestSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except DjangoValidationError as error:
            return Response({'document': list(error.messages)}, status=status.HTTP_400_BAD_REQUEST)
        serializer.save(user=request.user)
        return Response(
            {'is_verified': False, 'request': serializer.data},
            status=status.HTTP_201_CREATED,
        )
