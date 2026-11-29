"""
Отправка SMS. Способ выбирается настройкой SMS_BACKEND:

    console — SMS не отправляется, текст пишется в лог сервера
              (окно [api] в run_local.sh). Для разработки.

Чтобы отправлять настоящие SMS, подключите сервис (например, OsonSMS в Таджикистане):
добавьте сюда функцию отправки через его API и выберите её в SMS_BACKEND.
Ключи сервиса храните в .env, не в коде.
"""

import logging

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

logger = logging.getLogger(__name__)


def _send_console(phone, text):
    logger.warning('SMS (не отправлено, SMS_BACKEND=console) на %s: %s', phone, text)


BACKENDS = {
    'console': _send_console,
}


def send_sms(phone, text):
    try:
        backend = BACKENDS[settings.SMS_BACKEND]
    except KeyError:
        raise ImproperlyConfigured(
            f'Неизвестный SMS_BACKEND={settings.SMS_BACKEND!r}. Есть: {", ".join(BACKENDS)}'
        )
    backend(phone, text)
