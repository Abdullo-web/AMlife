# Выкладка на сервер

Пример для Ubuntu 22.04+ с доменом `amlife.example.com`. Всё на одном сервере: nginx отдаёт сайт и картинки и проксирует `/api` и `/ws` в Daphne.

```
Браузер ──HTTPS──► nginx ─┬─ /            → frontend/dist (статичные файлы React)
                          ├─ /media/      → папка media/ (фото)
                          ├─ /static/     → staticfiles/ (админка, Swagger)
                          ├─ /api/, /admin/, /swagger/, /redoc/ → Gunicorn :8000 (несколько процессов)
                          └─ /ws/         → Daphne :8001 (WebSocket)
Daphne ── Redis (только 127.0.0.1)
Celery worker ── Redis /1
```

Сайт и API на **одном домене**, поэтому cookie с refresh-токеном работает без CORS и `SameSite=None`.

## 1. Что перед выкладкой обязательно

- [ ] `DEBUG=False`
- [ ] Свой длинный `SECRET_KEY` (`python -c "import secrets; print(secrets.token_urlsafe(50))"`)
- [ ] `ALLOWED_HOSTS=amlife.example.com`
- [ ] HTTPS (Let's Encrypt)
- [ ] Redis слушает только `127.0.0.1` и закрыт паролем
- [ ] PostgreSQL создан, `DB_*` заданы в `.env` (другой базы проект не поддерживает)
- [ ] Swagger и ReDoc скрыты: при `DEBUG=False` их видит только администратор, вошедший в `/admin/`, остальным 404. Не ставьте `API_DOCS_PUBLIC=True` на сервере
- [ ] SMS для «Забыли пароль?»: подключён SMS-сервис в `server/sms.py`, в `.env` задан `SMS_BACKEND`. С `console` коды только пишутся в лог (`check --deploy` предупредит: `amlife.W001`)
- [ ] `python manage.py check --deploy` — без ошибок (см. ниже, какие предупреждения допустимы)

## 2. Пакеты

```bash
sudo apt update
sudo apt install -y python3-venv python3-dev nginx redis-server postgresql certbot python3-certbot-nginx
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash - && sudo apt install -y nodejs
```

## 3. Код и окружение

```bash
sudo mkdir -p /srv/amlife && sudo chown $USER /srv/amlife
cd /srv/amlife
git clone <репозиторий> .            # или скопируйте проект
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
```

`/srv/amlife/backend/.env`:
```ini
SECRET_KEY=<длинная случайная строка>
DEBUG=False
ALLOWED_HOSTS=amlife.example.com
CORS_ALLOWED_ORIGINS=https://amlife.example.com
REDIS_URL=redis://:<пароль-redis>@127.0.0.1:6379
SECURE_HSTS_SECONDS=3600
DB_NAME=amlife
DB_USER=amlife
DB_PASSWORD=<пароль-базы>
DB_HOST=127.0.0.1
DB_PORT=5432
```

```bash
cd /srv/amlife/backend
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
python manage.py check --deploy
python manage.py check_services      # скачает CLIP, проверит Redis
```

`check --deploy` при этих настройках выдаёт **два** предупреждения. Они оставлены сознательно:
- `security.W005` (`SECURE_HSTS_INCLUDE_SUBDOMAINS`) — включайте, только если **все** поддомены работают по HTTPS;
- `security.W021` (`SECURE_HSTS_PRELOAD`) — это заявка в список браузеров, отменить её трудно.

Начните с `SECURE_HSTS_SECONDS=3600` и увеличьте до `31536000`, когда убедитесь, что HTTPS работает стабильно.

## 4. Redis: только локально и с паролем

`/etc/redis/redis.conf`:
```
bind 127.0.0.1 ::1
protected-mode yes
requirepass <пароль-redis>
```
```bash
sudo systemctl restart redis-server
```
Порт 6379 **не открывайте** в файрволе.

## 5. Frontend

```bash
cd /srv/amlife/frontend
npm ci
npm run build        # результат в frontend/dist
```
`VITE_API_BASE_URL` не задавайте: по умолчанию `/api`, тот же домен.

## 6. Службы systemd

`/etc/systemd/system/amlife-daphne.service`:
```ini
[Unit]
Description=AMlife Daphne (HTTP + WebSocket)
After=network.target redis-server.service

[Service]
User=www-data
WorkingDirectory=/srv/amlife/backend
EnvironmentFile=/srv/amlife/backend/.env
ExecStart=/srv/amlife/.venv/bin/daphne -b 127.0.0.1 -p 8001 --proxy-headers server.asgi:application
Restart=always

[Install]
WantedBy=multi-user.target
```

`/etc/systemd/system/amlife-celery.service`:
```ini
[Unit]
Description=AMlife Celery worker (фото для поиска)
After=network.target redis-server.service

[Service]
User=www-data
WorkingDirectory=/srv/amlife/backend
EnvironmentFile=/srv/amlife/backend/.env
ExecStart=/srv/amlife/.venv/bin/celery -A server worker -l info --concurrency=1
Restart=always

[Install]
WantedBy=multi-user.target
```

На Linux можно обычный prefork (`--concurrency=1` или `2`). Модель CLIP (ONNX) занимает около 150 МБ памяти на процесс.

```bash
sudo chown -R www-data /srv/amlife/media
sudo systemctl daemon-reload
sudo cp deploy/systemd/gunicorn.service /etc/systemd/system/amlife-gunicorn.service   # API
sudo systemctl daemon-reload
sudo systemctl enable --now amlife-gunicorn amlife-daphne amlife-celery
```

## 7. nginx

`/etc/nginx/sites-available/amlife`:
```nginx
server {
    server_name amlife.example.com;
    client_max_body_size 12M;          # фото до 10 MB + запас

    root /srv/amlife/frontend/dist;

    location /media/  { alias /srv/amlife/media/; }
    location /static/ { alias /srv/amlife/staticfiles/; }

    location ~ ^/(api|admin|swagger|redoc)/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location /ws/ {
        proxy_pass http://127.0.0.1:8001;     # Daphne (WebSocket-чат)
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 3600s;
        access_log off;                 # адреса WebSocket содержат одноразовый билет
    }

    # React Router: любые другие адреса → index.html
    location / {
        try_files $uri /index.html;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/amlife /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d amlife.example.com     # HTTPS, wss:// заработает сам
```

## 8. PostgreSQL

Проект работает только с PostgreSQL. Создать базу (до `migrate`):

```bash
sudo -u postgres createuser amlife -P
sudo -u postgres createdb amlife -O amlife
```

Миграции сами создают индексы под списки (новые сверху, по категории, автору, переписке)
и включают расширение `pg_trgm` для быстрого поиска `?search=` и `?city=`.
Если `pg_trgm` включить нельзя, миграция пишет предупреждение и продолжает — поиск работает, но медленнее.

### Когда пользователей станет много

| Шаг | Что даёт | Как |
|---|---|---|
| Настройки памяти | Postgres использует RAM сервера | `shared_buffers` ≈ 25% RAM, `effective_cache_size` ≈ 70% RAM, `work_mem` 8–16MB |
| Пул соединений | Уже включён: `DB_POOL_MAX_SIZE` (8) на процесс. Gunicorn-процессы × 8 + Daphne + Celery < `max_connections` |
| PgBouncer | Несколько серверов приложения → одна база | PgBouncer в режиме `transaction`, в `.env`: `DB_PGBOUNCER=True`, `DB_CONN_MAX_AGE=0`, `DB_PORT=6432` |
| Медленные запросы | Видно, что тормозит | `CREATE EXTENSION pg_stat_statements;` и `shared_preload_libraries='pg_stat_statements'` |
| Управляемый Postgres | Бэкапы, реплики, обновления без вас | DigitalOcean / AWS RDS / Supabase: `DB_HOST=…`, `DB_SSLMODE=require` |
| Реплика для чтения | Чтение списков не нагружает основную базу | Только при очень большой нагрузке |
| Citus / YugabyteDB | Несколько серверов баз | Только при десятках миллионов записей. Код к этому готов: нет сырого SQL, ID — 64-битные |

## 9. Обновление

```bash
cd /srv/amlife
set -a; . backend/.env; set +a; deploy/scripts/backup.sh   # копия базы и фото перед обновлением
git pull
source .venv/bin/activate && pip install -r backend/requirements.txt
cd backend && python manage.py migrate && python manage.py collectstatic --noinput && cd ..
cd frontend && npm ci && npm run build && cd ..
sudo systemctl restart amlife-gunicorn amlife-daphne amlife-celery
```

## 10. Резервные копии

- База: каждую ночь `deploy/scripts/backup.sh` (таймер `amlife-backup`), формат `pg_dump -Fc`, копии старше 14 дней удаляются. Восстановление — `deploy/scripts/restore.sh`.
- Папка `backend/media/` — фото пользователей. Их нет в git, копируйте отдельно.
