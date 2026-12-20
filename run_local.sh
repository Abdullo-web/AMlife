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

# Порт API: 8000, а если он занят (например, Docker Desktop) — первый свободный с 8002.
# Можно задать вручную: API_PORT=8005 ./run_local.sh
port_busy() { lsof -nP -iTCP:"$1" -sTCP:LISTEN > /dev/null 2>&1; }
if [ -z "${API_PORT:-}" ]; then
    API_PORT=8000
    if port_busy 8000; then
        API_PORT=8002
        while port_busy "$API_PORT"; do API_PORT=$((API_PORT + 1)); done
        echo "Порт 8000 занят другой программой — API будет на порту $API_PORT"
    fi
fi
port_busy 8001 && { echo "Порт 8001 (чат) занят. Возможно, AMlife уже запущен в другом окне — остановите его (Ctrl+C)."; exit 1; }
port_busy 5173 && { echo "Порт 5173 (сайт) занят. Возможно, AMlife уже запущен в другом окне — остановите его (Ctrl+C)."; exit 1; }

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
run api    env GUNICORN_BIND="127.0.0.1:$API_PORT" "$VENV/gunicorn" -c server/gunicorn.conf.py --reload --access-logfile - server.wsgi:application
run chat   "$VENV/daphne" -b 127.0.0.1 -p 8001 server.asgi:application
run celery "$VENV/celery" -A server worker -l info --pool=solo
run site   env BACKEND_URL="http://127.0.0.1:$API_PORT" WS_BACKEND_URL=http://127.0.0.1:8001 npm --prefix "$FRONTEND" run dev

sleep 3
cat <<EOF

  ==========================================================
   AMlife запущен

   Сайт:      http://localhost:5173
   Админка:   http://127.0.0.1:$API_PORT/admin/
   Swagger:   http://127.0.0.1:$API_PORT/swagger/

   Остановить: Ctrl+C
  ==========================================================

EOF
wait
