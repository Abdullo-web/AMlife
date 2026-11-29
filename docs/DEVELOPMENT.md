# Разработка

Запуск описан в [README.md](../README.md). Здесь — как устроен проект и как с ним работать каждый день.

## Структура

```
AMlife/
├── backend/           весь Django (manage.py, requirements.txt, .env, media/)
│   └── ... модули ниже; у каждого свои тесты в папке tests/
├── frontend/          сайт на React (отдельный проект, свой README)
├── deploy/            выкладка на сервер: nginx, systemd, скрипты
├── docs/              документация
├── backups/           резервные копии базы перед изменениями (не в git)
└── run_local.sh       запуск всего проекта

backend/
├── server/            настройки Django, urls, asgi (HTTP + WebSocket), celery.py
│   ├── permissions.py     IsOwnerOrReadOnly, IsAdminOrReadOnly — общие права
│   ├── pagination.py      по 20 записей, ?page=, ?page_size= (до 100)
│   ├── validators.py      проверка фото (JPEG/PNG/WEBP до 5 MB), фильтров
│   ├── swagger.py         ошибки 400/401/403/404 в Swagger, multipart для фото
│   ├── test_utils.py      помощники для тестов
│   └── management/commands/check_services.py
├── accounts/          пользователь, регистрация, JWT (refresh в HttpOnly cookie)
├── profiles/          профиль, подписки, избранное, отзывы
├── catalog/           категории, товары, услуги, поиск по фото (CLIP), Celery-задачи
├── posts/             публикации, лайки, комментарии
├── chat/              переписки, сообщения, WebSocket (consumers.py), online (presence.py)
├── bookings/          запись к мастеру
├── stories/           сторис
├── notifications/     уведомления
├── moderation/        жалобы, защита от мошенников
└── loadtest/          нагрузочный тест (locust)
```

Пути к Python-файлам в документации указаны от папки `backend/`, и все команды `python manage.py …` выполняются из неё.

Правила, которых держится код:
- Владелец объекта (`owner`, `author`, `user`, `sender`) всегда берётся из токена в `perform_create`. Из JSON его подменить нельзя.
- Изменять и удалять может только владелец или администратор (`server/permissions.py`).
- Списки грузятся без N+1: `select_related`, `prefetch_related`, `annotate`. Это проверяет тест `server/tests/test_performance.py`.
- Ошибки в данных возвращаются как 400 с понятным текстом, а не 500.

## Настройки (`.env`)

Скопируйте `.env.example` в `.env`. Без файла работают значения для разработки.

| Переменная | По умолчанию | Что это |
|---|---|---|
| `SECRET_KEY` | ключ для разработки | **На сервере обязательно свой** |
| `DEBUG` | `True` | На сервере `False` |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Домены сайта |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Откуда можно обращаться к API из браузера |
| `REDIS_URL` | `redis://127.0.0.1:6379` | Redis: `/0` Channels, `/1` Celery, `/2` online и билеты |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD` | `amlife`, `amlife`, пусто | PostgreSQL — единственная база проекта |
| `DB_HOST`, `DB_PORT` | `127.0.0.1`, `5432` | На этом компьютере `5433`: порт 5432 занят другой установкой PostgreSQL |
| `DB_CONN_MAX_AGE` | `60` | Сколько секунд держать соединение. С PgBouncer — `0` |
| `DB_PGBOUNCER` | `False` | `True`, если между Django и базой стоит PgBouncer (transaction mode) |
| `DB_SSLMODE` | `prefer` | `require`, если база на другом сервере |
| `DB_POOL_MAX_SIZE` | `8` | Пул соединений: не больше стольких соединений на процесс. Процессы × это число < `max_connections` Postgres (100) |
| `CACHE_REDIS_URL` | `REDIS_URL/3` | Кеш Django. Без Redis сайт работает, только без кеша |
| `API_CACHE_SECONDS` | `60` | Сколько хранить готовые ответы каталога. Изменения сбрасывают кеш сразу. `0` — выключить |
| `THROTTLE_ENABLED` | `True` | Лимиты запросов. `False` — только для нагрузочного теста |
| `THROTTLE_ANON`, `THROTTLE_USER` | `300/min`, `600/min` | Лимит гостя (на IP) и пользователя |
| `THROTTLE_AUTH` | `10/min` | Вход и регистрация с одного IP (защита от перебора паролей) |
| `THROTTLE_IMAGE_SEARCH` | `20/min` | Поиск по фото |
| `GUNICORN_WORKERS`, `GUNICORN_THREADS` | ядра (до 8), `4` | Процессы и потоки API |
| `REFRESH_COOKIE_SECURE` | `not DEBUG` | Cookie с refresh только по HTTPS |
| `REFRESH_COOKIE_SAMESITE` | `Lax` | `None` — только если сайт и API на разных доменах |

Frontend: `frontend/.env` (`BACKEND_URL`, `VITE_API_BASE_URL`), см. [frontend/README.md](../frontend/README.md).

## Тесты

```bash
cd backend
python manage.py test                     # все (349 тестов, около 2 минут)
python manage.py test chat                # одно приложение
python manage.py test catalog.tests.test_image_search   # один файл
```

- Тестам нужен запущенный Redis. Они используют базы `/14` и `/15`, а не рабочие `/0–/2`.
- Картинки из тестов сохраняются во временную папку, а не в `media/`.
- Тесты с **настоящей** моделью CLIP (`RealClipTests`) пропускаются, если модель не скачана.

## Как устроена скорость

| Что | Где | Зачем |
|---|---|---|
| Gunicorn: процессы × потоки | `server/gunicorn.conf.py` | Под Daphne обычные view идут по одному за раз. Gunicorn обрабатывает до ядра × 4 запросов одновременно |
| Daphne только для `/ws/` | `deploy/systemd/daphne.service`, `deploy/nginx/backend.conf` | WebSocket-чат |
| Пул соединений Postgres | `DATABASES` в `server/settings.py` | Соединения переиспользуются. Без пула под нагрузкой Postgres отвечал «too many clients» |
| Кеш ответов каталога | `server/api_cache.py`, `catalog/signals.py` | Товары, услуги, категории из Redis. Сброс при любом изменении. Заголовок `X-Cache: HIT/MISS` |
| Кеш, который не падает | `server/cache_backend.py` | Redis упал — сайт работает без кеша |
| Throttling | `REST_FRAMEWORK` в `server/settings.py` | Боты и перебор паролей получают 429 |
| Векторы фото в памяти | `catalog/image_search.py` | Поиск по фото не читает всю таблицу на каждый запрос |
| Индексы, pg_trgm | миграции `*_indexes`, `*_search_trgm` | Списки и поиск без чтения всей таблицы |

Кешировать можно только ответы, одинаковые для всех. Посты (`is_liked`) и профили (свой телефон) не кешируются.
Новый список, который можно кешировать: `CachedReadMixin` + `cache_group`, и сброс версии в сигнале (`bump_version`).

## Нагрузочный тест

На отдельной базе `amlife_load` (рабочая не трогается):

```bash
psql -p 5433 -d postgres -c "create database amlife_load owner amlife"    # один раз
DB_NAME=amlife_load python manage.py migrate
DB_NAME=amlife_load python manage.py seed_load_data                       # 2000 товаров, посты, лайки

# Окно 1: сервер на тестовой базе, без лимитов (все запросы идут с одного IP)
DB_NAME=amlife_load DEBUG=False SECURE_SSL_REDIRECT=False THROTTLE_ENABLED=False \
  CACHE_REDIS_URL=redis://127.0.0.1:6379/4 \
  gunicorn -c server/gunicorn.conf.py --bind 127.0.0.1:8010 server.wsgi:application

# Окно 2: 1000 посетителей, 45 секунд (или без --headless — графики на http://localhost:8089)
pip install -r requirements-dev.txt     # из папки backend/
locust -f loadtest/locustfile.py --host http://127.0.0.1:8010 --headless -u 1000 -r 100 -t 45s
```

Результаты на этом Mac (10 ядер, 5 ноября 2026):

| | Daphne, 1 процесс (было) | Gunicorn + пул + кеш (стало) |
|---|---|---|
| 300 посетителей | 220 запр/с, **8.5% ошибок** (Postgres: too many clients), p99 910 мс | 0 ошибок, медиана 2 мс, p99 160 мс |
| 1000 посетителей | — | **734 запр/с, 0 ошибок**, медиана 1 мс, p95 16 мс |
| 2000 посетителей | — | 1264 запр/с; ошибки — у Mac кончились порты для исходящих соединений (тест с одного компьютера), не у сервера |

## Полезные команды

```bash
python manage.py check_services          # Redis, Channels, Celery, CLIP — что работает
python manage.py compute_embeddings      # досчитать векторы фото без Celery
python manage.py compute_embeddings --retry-failed
python manage.py makemigrations --check --dry-run   # не забыли ли миграцию
python manage.py createsuperuser
```

## Как добавить поле в модель

1. Измените `models.py`.
2. `python manage.py makemigrations`.
3. **Посмотрите SQL перед применением:** `python manage.py sqlmigrate <app> <номер>`. Если в таблице много строк, обратите внимание на `NOT NULL` без значения по умолчанию и на новые индексы: они блокируют запись на время создания.
4. Копия базы: `pg_dump -Fc -p 5433 amlife > backups/db_$(date +%F).dump` (восстановить: `pg_restore -p 5433 -d amlife --clean backups/db_….dump`).
5. `python manage.py migrate`.
6. Добавьте поле в сериализатор и тест.

## Частые ошибки

| Что видно | Причина и решение |
|---|---|
| `Error 61 connecting to 127.0.0.1:6379` | Redis не запущен: `brew services start redis` |
| `connection to server at "127.0.0.1", port 5433 failed` | PostgreSQL не запущен: `brew services start postgresql@17` |
| `password authentication failed for user "amlife"` | Неверный `DB_PASSWORD` в `.env` или подключение к чужому PostgreSQL на 5432 — проверьте `DB_PORT` |
| В чате «Нет связи, переподключаемся» | Redis не запущен или backend остановлен. Сообщения всё равно отправляются через REST |
| Поиск по фото: `complete: false` | Celery не запущен. Запустите worker или `python manage.py compute_embeddings` |
| Поиск по фото: 503 | Модель CLIP не скачана. `python manage.py check_services` скачает её |
| На сайте «Нет связи с сервером» | Не запущен `runserver` |
| Не создаётся товар: «Товары размещают аккаунты типа Магазин» | В профиле выберите тип «Магазин» (`/profile/edit`) |
| В форме товара пустой список категорий | Добавьте категории в `/admin/` |
| `Port 8000 is already in use` | Другой `runserver` уже запущен: найдите окно или `lsof -i :8000` |
