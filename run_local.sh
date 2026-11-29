#!/usr/bin/env bash
# =====================================================================
#  AMlife: запуск всего проекта на своём компьютере одной командой.
#
#     cd ~/Desktop/AMlife && ./run_local.sh
#
#  Запускает так же, как на сервере:
#    Gunicorn  :8000 — API в нескольких процессах (быстро)
#    Daphne    :8001 — WebSocket-чат
#    Celery          — обработка фото для поиска по фото
#    Vite      :5173 — сайт (React)
#  Остановить всё: Ctrl+C.
#
#  Нужны запущенные PostgreSQL и Redis (запускаются сами после установки):
#    brew services start postgresql@17 && brew services start redis
# =====================================================================
set -euo pipefail

cd "$(dirname "$0")"
ROOT="$(pwd)"
VENV="$ROOT/.venv/bin"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"

[ -x "$VENV/python" ] || { echo "Нет .venv. См. README.md → «Установка»."; exit 1; }
[ -f "$BACKEND/.env" ] || { echo "Нет backend/.env. Скопируйте: cp backend/.env.example backend/.env и впишите DB_PASSWORD."; exit 1; }
[ -d "$FRONTEND/node_modules" ] || { echo "Ставлю пакеты сайта (один раз)..."; (cd "$FRONTEND" && npm install); }

# Django-команды запускаются из папки backend/
cd "$BACKEND"

echo "Проверка базы и Redis..."
"$VENV/python" manage.py shell -v 0 -c "from django.db import connection; connection.ensure_connection()" \
    || { echo "Нет связи с PostgreSQL: brew services start postgresql@17, проверьте DB_* в .env"; exit 1; }
redis-cli ping > /dev/null 2>&1 || { echo "Redis не отвечает: brew services start redis"; exit 1; }
"$VENV/python" manage.py migrate --noinput -v 0

# Остановка: сигнал всей группе процессов скрипта — вместе с процессами
# Gunicorn, Daphne, Celery и Vite (у них свои дочерние процессы)
stop() {
    trap - EXIT INT TERM
    echo
    echo "Останавливаю..."
    kill -TERM 0 2>/dev/null || true
    wait 2>/dev/null || true
    echo "Всё остановлено."
}
trap stop EXIT INT TERM

# Каждая строка лога с меткой: [api] [chat] [celery] [site]
run() {
    local label=$1; shift
    "$@" > >(sed -u "s/^/[$label] /") 2>&1 &
}

# --reload: после изменения .py-файла Gunicorn перезапускается сам
run api    "$VENV/gunicorn" -c server/gunicorn.conf.py --reload --access-logfile - server.wsgi:application
run chat   "$VENV/daphne" -b 127.0.0.1 -p 8001 server.asgi:application
run celery "$VENV/celery" -A server worker -l info --pool=solo
run site   env WS_BACKEND_URL=http://127.0.0.1:8001 npm --prefix "$FRONTEND" run dev

sleep 3
cat <<EOF

  ==========================================================
   AMlife запущен

   Сайт:      http://localhost:5173
   Админка:   http://127.0.0.1:8000/admin/
   Swagger:   http://127.0.0.1:8000/swagger/

   Остановить: Ctrl+C
  ==========================================================

EOF
wait
