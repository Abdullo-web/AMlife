#!/usr/bin/env bash
# Обновление backend на сервере. Frontend не трогает.
#
#   sudo /srv/amlife/app/deploy/scripts/deploy_backend.sh
#
# Порядок: резервная копия → код → пакеты → миграции → static → проверка → перезапуск.
# Если любой шаг падает — скрипт останавливается, службы продолжают работать на старом коде.
set -euo pipefail

APP=/srv/amlife/app
VENV=/srv/amlife/venv
ENV_FILE=/etc/amlife/backend.env

[ "$(id -u)" -eq 0 ] || { echo "Запустите через sudo"; exit 1; }

as_amlife() {
    sudo -u amlife bash -c "set -a; . $ENV_FILE; set +a; cd $APP/backend; $*"
}

echo "1/7 Резервная копия базы и фото (без неё миграции не запускаем)"
as_amlife "$APP/deploy/scripts/backup.sh"

echo "2/7 Код"
if [ -d "$APP/.git" ]; then
    sudo -u amlife git -C "$APP" pull --ff-only
else
    echo "  (не git — код уже загружен вручную, например через rsync)"
fi

echo "3/7 Python-пакеты"
sudo -u amlife "$VENV/bin/pip" install --quiet -r "$APP/backend/requirements.txt"

echo "4/7 Миграции: что будет применено"
as_amlife "$VENV/bin/python manage.py showmigrations --plan" | grep '\[ \]' || echo "  новых миграций нет"
as_amlife "$VENV/bin/python manage.py migrate --noinput"

echo "5/7 Static (админка, Swagger)"
as_amlife "$VENV/bin/python manage.py collectstatic --noinput" | tail -1

echo "6/7 Проверка настроек"
as_amlife "$VENV/bin/python manage.py check --deploy --fail-level ERROR"

echo "7/7 Перезапуск служб"
systemctl restart amlife-gunicorn amlife-daphne amlife-celery
sleep 3
systemctl is-active --quiet amlife-gunicorn && echo "  amlife-gunicorn работает" || { echo "  amlife-gunicorn НЕ запустился: journalctl -u amlife-gunicorn -n 50"; exit 1; }
systemctl is-active --quiet amlife-daphne && echo "  amlife-daphne работает" || { echo "  amlife-daphne НЕ запустился: journalctl -u amlife-daphne -n 50"; exit 1; }
systemctl is-active --quiet amlife-celery && echo "  amlife-celery работает" || { echo "  amlife-celery НЕ запустился: journalctl -u amlife-celery -n 50"; exit 1; }

API_DOMAIN="$(grep -E '^API_DOMAIN=' "$ENV_FILE" | cut -d= -f2-)"
CODE="$(curl -s -o /dev/null -w '%{http_code}' "https://$API_DOMAIN/api/categories/")"
[ "$CODE" = "200" ] && echo "API отвечает: https://$API_DOMAIN/api/categories/ → 200" || echo "ВНИМАНИЕ: API ответил $CODE"
