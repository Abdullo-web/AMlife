"""
Gunicorn: обычный API (HTTP) в нескольких процессах.

    gunicorn -c server/gunicorn.conf.py server.wsgi:application

WebSocket-чат идёт в Daphne (отдельный процесс, см. deploy/systemd/daphne.service):
Gunicorn с WSGI его не обслуживает.

Почему не один Daphne на всё: под ASGI обычные view Django выполняются
по одному за раз в одном потоке. Здесь их одновременно
GUNICORN_WORKERS × GUNICORN_THREADS (по умолчанию: ядра × 4).
"""

import multiprocessing
import os

bind = os.getenv('GUNICORN_BIND', '127.0.0.1:8000')

# Процессы: по числу ядер, но не больше 8, чтобы хватило соединений Postgres
# (процессы × DB_POOL_MAX_SIZE < max_connections) и памяти (CLIP ~150 МБ на процесс,
# загружается только при первом поиске по фото).
workers = int(os.getenv('GUNICORN_WORKERS', min(multiprocessing.cpu_count(), 8)))

# Потоки в процессе: пока один ждёт базу, другой работает
worker_class = 'gthread'
threads = int(os.getenv('GUNICORN_THREADS', '4'))

# Запрос дольше 30 секунд — процесс перезапускается (зависший запрос не держит процесс)
timeout = int(os.getenv('GUNICORN_TIMEOUT', '30'))
graceful_timeout = 20
keepalive = 5

# Процесс перезапускается после ~2000 запросов: защита от утечек памяти
max_requests = 2000
max_requests_jitter = 200

# Логи в консоль (на сервере их собирает systemd: journalctl -u amlife-gunicorn)
accesslog = os.getenv('GUNICORN_ACCESS_LOG', None)
errorlog = '-'
loglevel = os.getenv('LOG_LEVEL', 'info').lower()

# Без управляющего сокета (~/.gunicorn/gunicorn.ctl): не создаём файлов вне проекта.
# Перезапуск — сигналом HUP (systemctl reload amlife-gunicorn).
control_socket_disable = True

# nginx стоит перед Gunicorn на этом же сервере
forwarded_allow_ips = os.getenv('FORWARDED_ALLOW_IPS', '127.0.0.1')
