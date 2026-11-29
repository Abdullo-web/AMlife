"""
Восстановление пароля по номеру телефона.

1. POST /api/accounts/password-reset/          {phone}
   Если номер зарегистрирован — на него уходит SMS с кодом из 6 цифр.
   Ответ одинаковый для любого номера: по нему нельзя узнать, кто зарегистрирован.
2. POST /api/accounts/password-reset/confirm/  {phone, code, new_password}
   Код верный — пароль меняется, все входы на других устройствах закрываются.

Защита: код живёт PASSWORD_RESET_CODE_MINUTES минут, на него не больше
PASSWORD_RESET_MAX_ATTEMPTS попыток, новый код — не чаще раза в
PASSWORD_RESET_RESEND_SECONDS секунд и не больше PASSWORD_RESET_MAX_PER_HOUR в час.
В базе хранится только HMAC кода.
"""

import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from server.sms import send_sms

from .models import PasswordResetCode, User


def hash_code(user, code):
    # Ключ — SECRET_KEY и id пользователя: одинаковые коды у разных людей дают разный хеш
    key = f'{settings.SECRET_KEY}:password-reset:{user.pk}'.encode()
    return hmac.new(key, code.encode(), hashlib.sha256).hexdigest()


def active_code(user):
    """Последний неиспользованный код, который ещё не истёк."""
    since = timezone.now() - timedelta(minutes=settings.PASSWORD_RESET_CODE_MINUTES)
    return (
        PasswordResetCode.objects
        .filter(user=user, is_used=False, created_at__gte=since)
        .order_by('-created_at')
        .first()
    )


def resend_in(user):
    """Через сколько секунд можно отправить новый код (0 — можно сейчас)."""
    last = PasswordResetCode.objects.filter(user=user).order_by('-created_at').first()
    if not last:
        return 0
    passed = (timezone.now() - last.created_at).total_seconds()
    return max(0, int(settings.PASSWORD_RESET_RESEND_SECONDS - passed))


def request_code(phone):
    """
    Отправляет код, если номер зарегистрирован и лимиты не превышены.
    Возвращает, через сколько секунд можно запросить снова.
    """
    user = User.objects.filter(phone_number=phone, is_active=True).first()
    if not user:
        return settings.PASSWORD_RESET_RESEND_SECONDS

    wait = resend_in(user)
    if wait:
        return wait

    hour_ago = timezone.now() - timedelta(hours=1)
    if PasswordResetCode.objects.filter(user=user, created_at__gte=hour_ago).count() >= settings.PASSWORD_RESET_MAX_PER_HOUR:
        return settings.PASSWORD_RESET_RESEND_SECONDS

    code = f'{secrets.randbelow(1_000_000):06d}'
    with transaction.atomic():
        # Старые коды больше не действуют — работает только последний
        PasswordResetCode.objects.filter(user=user, is_used=False).update(is_used=True)
        PasswordResetCode.objects.create(user=user, code_hash=hash_code(user, code))

    send_sms(
        phone,
        f'AMlife: код для восстановления пароля {code}. '
        f'Действует {settings.PASSWORD_RESET_CODE_MINUTES} минут. Никому его не сообщайте.',
    )
    return settings.PASSWORD_RESET_RESEND_SECONDS


class CodeError(Exception):
    """Код неверный, истёк или попытки кончились. В args[0] — текст для пользователя."""


def check_code(phone, code):
    """Возвращает (user, запись кода) или бросает CodeError."""
    generic = 'Неверный или устаревший код. Запросите новый.'

    user = User.objects.filter(phone_number=phone, is_active=True).first()
    record = active_code(user) if user else None
    if not record or record.attempts >= settings.PASSWORD_RESET_MAX_ATTEMPTS:
        raise CodeError(generic)

    if not hmac.compare_digest(record.code_hash, hash_code(user, code)):
        record.attempts += 1
        record.save(update_fields=['attempts'])
        left = settings.PASSWORD_RESET_MAX_ATTEMPTS - record.attempts
        if left <= 0:
            raise CodeError('Слишком много неверных попыток. Запросите новый код.')
        raise CodeError(f'Неверный код. Осталось попыток: {left}.')

    return user, record


def set_new_password(user, record, new_password):
    with transaction.atomic():
        user.set_password(new_password)
        user.save(update_fields=['password'])
        record.is_used = True
        record.save(update_fields=['is_used'])

        # Выход на всех устройствах: все выданные refresh-токены больше не работают
        for token in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=token)
