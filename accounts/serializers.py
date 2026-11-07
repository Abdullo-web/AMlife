import re

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from profiles.models import Profile
from profiles.serializers import ProfileSerializer

User = get_user_model()


PHONE_PREFIX = '+992'


def normalize_phone(phone):
    """
    Приводит номер к виду +992XXXXXXXXX:
        '900 12 34 56'      -> '+992900123456'  (только 9 цифр — добавляем +992)
        '992 900 12 34 56'  -> '+992900123456'
        '+992 (900) 12-34-56' -> '+992900123456'
    Если цифр не столько, сколько нужно, возвращает как есть (без пробелов) —
    тогда валидатор модели покажет понятную ошибку.
    """
    digits = ''.join(ch for ch in phone if ch.isdigit())

    if len(digits) == 9:
        return PHONE_PREFIX + digits
    if len(digits) == 12 and digits.startswith('992'):
        return '+' + digits

    cleaned = ''.join(ch for ch in phone if ch.isdigit() or ch == '+')
    if cleaned and not cleaned.startswith('+'):
        cleaned = '+' + cleaned
    return cleaned


def looks_like_phone(value):
    """Похоже ли на номер телефона: только цифры, пробелы, +, -, скобки и 9 или 12 цифр."""
    if not value or any(not (ch.isdigit() or ch in '+-() ') for ch in value):
        return False
    digits = sum(ch.isdigit() for ch in value)
    return digits in (9, 12)


class PhoneNumberMixin:
    """
    Приводит телефон и имя пользователя к одному виду до всех проверок:
    992... и +992... — один номер, User и user — одно имя.
    Иначе проверка «уже занято» сравнила бы 'User' с 'user' как разные.
    """

    def to_internal_value(self, data):
        if hasattr(data, 'copy'):
            data = data.copy()

        if isinstance(data.get('phone_number'), str):
            data['phone_number'] = normalize_phone(data['phone_number'])

        if isinstance(data.get('username'), str):
            data['username'] = User.normalize_username(data['username'])

        return super().to_internal_value(data)


class RegisterSerializer(PhoneNumberMixin, serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        min_length=8
    )
    full_name = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,  # пусто — возьмём username
        max_length=150
    )
    account_type = serializers.ChoiceField(
        choices=Profile.ACCOUNT_TYPES,
        write_only=True,
        required=False
    )

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'phone_number',
            'password',
            'full_name',
            'account_type',
        ]

    def validate(self, attrs):
        user = User(
            username=attrs.get('username'),
            phone_number=attrs.get('phone_number'),
        )

        try:
            validate_password(attrs['password'], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({'password': list(error.messages)})

        return attrs

    def create(self, validated_data):
        full_name = validated_data.pop('full_name', '')
        account_type = validated_data.pop('account_type', 'customer')

        user = User.objects.create_user(**validated_data)

        # Профиль уже создан сигналом (profiles/signals.py), дополняем его
        profile = user.profile
        profile.full_name = full_name or user.username
        profile.account_type = account_type
        profile.save()

        return user


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):

    default_error_messages = {
        'no_active_account': 'Неверное имя пользователя, телефон или пароль.',
    }

    def validate(self, attrs):
        # Имя — без учёта регистра: User, USER и user — один пользователь
        login = User.normalize_username(attrs.get(self.username_field) or '')

        # Сначала — как имя пользователя (у старых аккаунтов имя могло быть из цифр).
        # Нет такого имени, а похоже на телефон — ищем по номеру.
        if not User.objects.filter(username=login).exists() and looks_like_phone(login):
            user = User.objects.filter(phone_number=normalize_phone(login)).first()
            if user:
                login = user.username

        attrs[self.username_field] = login
        return super().validate(attrs)


class LogoutSerializer(serializers.Serializer):
    # Необязательно: сайт хранит refresh в cookie
    refresh = serializers.CharField(required=False)


class MeSerializer(PhoneNumberMixin, serializers.ModelSerializer):
    profile = ProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'phone_number',
            'email',
            'is_staff',
            'date_joined',
            'profile',
        ]
        read_only_fields = ['id', 'is_staff', 'date_joined', 'profile']


PHONE_ERROR = 'Номер телефона: +992 и 9 цифр.'


class PhoneField(serializers.CharField):
    """Телефон в любом виде ('900 12 34 56', '+992900123456') -> '+992900123456'."""

    def to_internal_value(self, data):
        phone = normalize_phone(super().to_internal_value(data))
        if not re.fullmatch(r'\+992\d{9}', phone):
            raise serializers.ValidationError(PHONE_ERROR)
        return phone


class PasswordResetRequestSerializer(serializers.Serializer):
    phone = PhoneField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    phone = PhoneField()
    code = serializers.RegexField(r'^\d{6}$', error_messages={'invalid': 'Код — 6 цифр из SMS.'})
    new_password = serializers.CharField(write_only=True, min_length=8)
