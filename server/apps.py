import atexit

from django.apps import AppConfig
from django.conf import settings
from django.core.checks import Tags, Warning, register


def sms_backend_check(app_configs, **kwargs):
    """check --deploy: на сервере коды восстановления пароля должны уходить по SMS."""
    if not settings.DEBUG and settings.SMS_BACKEND == 'console':
        return [Warning(
            'SMS_BACKEND=console: коды восстановления пароля не отправляются, а пишутся в лог.',
            hint='Подключите SMS-сервис в server/sms.py и задайте SMS_BACKEND в .env.',
            id='amlife.W001',
        )]
    return []


def close_db_pools():
    """
    Закрывает пул соединений Postgres при выходе из процесса.
    Без этого каждая команда manage.py после работы ждёт ~20 секунд,
    пока потоки пула остановятся сами.
    """
    from django.db import connections

    for connection in connections.all(initialized_only=True):
        close_pool = getattr(connection, 'close_pool', None)
        if close_pool:
            close_pool()


class ServerConfig(AppConfig):
    name = 'server'

    def ready(self):
        atexit.register(close_db_pools)
        register(sms_backend_check, Tags.security, deploy=True)
