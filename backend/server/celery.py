"""
Celery — фоновые задачи (сейчас: вектор картинки для поиска по фото).

Запуск worker-а (в отдельном терминале, из папки проекта):
    celery -A server worker -l info --pool=solo
"""

import os

from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'server.settings')

app = Celery('server')

# Все настройки берутся из settings.py: те, что начинаются с CELERY_
app.config_from_object('django.conf:settings', namespace='CELERY')

# Ищет файлы tasks.py во всех приложениях
app.autodiscover_tasks()
