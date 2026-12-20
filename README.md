# AMlife — площадка товаров и услуг

Marketplace для Душанбе: магазины продают товары, мастера предлагают услуги, пользователи переписываются в чате, ставят лайки, оставляют отзывы и ищут похожие вещи по фотографии.

| Часть | Технологии |
|---|---|
| Backend | Django 5.2, Django REST Framework, SimpleJWT, drf-yasg (Swagger), Gunicorn |
| Чат | Django Channels, Daphne, Redis, WebSocket |
| Поиск по фото | CLIP (`openai/clip-vit-base-patch32`), Celery |
| Frontend | React 19, Vite, React Router, Axios ([frontend/README.md](frontend/README.md)) |
| База | PostgreSQL 17 (пул соединений, индексы под списки, pg_trgm для поиска) |
| Кеш и защита | Redis: готовые ответы каталога, лимиты запросов (throttling) |

## Структура

```
AMlife/
├── backend/        Django: API, чат, Celery (manage.py, requirements.txt, .env)
│   ├── server/     настройки проекта
│   ├── accounts/ profiles/ catalog/ chat/ bookings/
│   ├── posts/ stories/ notifications/ moderation/
│   │   └── tests/  тесты модуля
│   └── media/      загруженные фото (не в git)
├── frontend/       сайт на React (Vite)
├── deploy/         выкладка на сервер: nginx, systemd, скрипты
├── docs/           документация
└── run_local.sh    запуск всего проекта одной командой
```

Python-окружение `.venv` лежит в корне проекта, все Django-команды выполняются из папки `backend/`.

## Быстрый старт

Нужны: **Python 3.13**, **Node.js 20+**, **Redis**, **PostgreSQL 17**. На macOS: `brew install python node redis postgresql@17`.

### 1. Один раз: установка

```bash
cd ~/Desktop/AMlife

# Python-окружение и пакеты
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend

# База данных PostgreSQL (запустится и после перезагрузки компьютера)
brew services start postgresql@17
psql -d postgres -c "create role amlife login createdb password 'ПАРОЛЬ'" -c "create database amlife owner amlife"
cp .env.example .env        # впишите DB_PASSWORD (и DB_PORT, если Postgres не на 5432)
python manage.py migrate

# Администратор (для /admin/ и создания категорий)
python manage.py createsuperuser

# Frontend
cd ../frontend && npm install && cd ..

# Redis (запустится и после перезагрузки компьютера)
brew services start redis
```

Модель CLIP (ONNX, около 90 МБ) скачается сама при первом поиске по фото. Можно скачать заранее: `python manage.py check_services`.

### 2. Каждый день: запуск одной командой

```bash
cd ~/Desktop/AMlife
./run_local.sh
```

Скрипт запускает всё так же, как на сервере, и пишет логи в одно окно с метками:

| Метка | Что | Порт |
|---|---|---|
| `[api]` | Gunicorn — API в нескольких процессах | 8000 |
| `[chat]` | Daphne — WebSocket-чат | 8001 |
| `[celery]` | Celery — обработка фото для поиска | — |
| `[site]` | Vite — сайт | 5173 |

Остановить всё: **Ctrl+C**. После изменения `.py`-файла API перезапускается сам.

Если порт 8000 занят другой программой (например, Docker Desktop), скрипт сам выберет свободный порт для API (8002 и дальше) и покажет его. Задать порт вручную: `API_PORT=8005 ./run_local.sh`.

### 2а. Или по отдельности (три окна терминала)

Удобно, если нужен отладчик Django. `runserver` медленнее: всё в одном процессе.

**Окно 1 — backend (API + WebSocket):**
```bash
cd ~/Desktop/AMlife
source .venv/bin/activate
cd backend
python manage.py runserver
```
`runserver` работает через Daphne (он в `INSTALLED_APPS`), поэтому и HTTP, и WebSocket доступны сразу.

**Окно 2 — Celery (обработка фото для поиска):**
```bash
cd ~/Desktop/AMlife
source .venv/bin/activate
cd backend
celery -A server worker -l info --pool=solo
```

**Окно 3 — сайт:**
```bash
cd ~/Desktop/AMlife/frontend
npm run dev
```

### 3. Адреса

| Что | Адрес |
|---|---|
| Сайт | http://localhost:5173 |
| Swagger | http://127.0.0.1:8000/swagger/ |
| ReDoc | http://127.0.0.1:8000/redoc/ |
| Админка | http://127.0.0.1:8000/admin/ |
| API | http://127.0.0.1:8000/api/ |

### 4. Первые шаги на пустой базе

1. В админке http://127.0.0.1:8000/admin/ → **Categories** добавьте несколько категорий. Без них нельзя создать товар или услугу.
2. На сайте зарегистрируйтесь как **«Магазин»** и разместите товар с фото.
3. Зарегистрируйтесь вторым пользователем в другом браузере или в режиме инкогнито. Откройте товар и нажмите «Написать продавцу».

## Проверка, что всё работает

```bash
cd ~/Desktop/AMlife
source .venv/bin/activate
cd backend

python manage.py check               # настройки Django
python manage.py check_services      # Redis, Channels, Celery worker, CLIP
python manage.py test                # все тесты backend (нужен запущенный Redis)

cd ../frontend && npm run build      # сборка сайта без ошибок
```

### Как проверить поиск по фото
1. Запущены `runserver` и `celery`.
2. Разместите товар с фото. Через 1–2 секунды Celery посчитает вектор фото (в окне Celery появится `succeeded`).
3. На сайте: камера в строке поиска → загрузите похожее фото → «Найти похожие».
4. Если фото загружали без Celery, досчитайте векторы командой `python manage.py compute_embeddings`.

### Как проверить чат
1. Два пользователя в двух разных браузерах (или обычное окно + инкогнито).
2. Первый открывает чужой товар → «Написать продавцу» и пишет сообщение.
3. Второй открывает «Сообщения». Сообщение приходит сразу, видно «печатает…», «в сети» и галочки «прочитано».

## Документация

| Файл | О чём |
|---|---|
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | Разработка: структура, тесты, полезные команды, частые ошибки |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Выкладка на сервер: nginx, Daphne, Celery, HTTPS, PostgreSQL |
| [docs/API_CONTRACT.md](docs/API_CONTRACT.md) | Все API: адреса, форматы, права |
| [docs/FRONTEND_API_MAPPING.md](docs/FRONTEND_API_MAPPING.md) | Какая страница сайта какой API вызывает |
| [docs/CHAT.md](docs/CHAT.md) | Чат и WebSocket |
| [docs/IMAGE_SEARCH.md](docs/IMAGE_SEARCH.md) | Поиск по фото |
| [docs/PROJECT_AUDIT.md](docs/PROJECT_AUDIT.md) | Аудит проекта и текущее состояние |
| [frontend/README.md](frontend/README.md) | Frontend: структура, дизайн-система |
