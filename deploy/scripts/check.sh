#!/usr/bin/env bash
# Проверка сервера ПЕРЕД запуском и после каждого обновления. Ничего не меняет.
#
#   sudo /srv/amlife/app/deploy/scripts/check.sh
#
# В конце пишет, сколько проверок не прошло. 0 — можно запускать.
set -uo pipefail

APP=/srv/amlife/app
VENV=/srv/amlife/venv
ENV_FILE=/etc/amlife/backend.env
FAILED=0

ok()   { echo "  OK    $1"; }
fail() { echo "  ОШИБКА $1"; FAILED=$((FAILED + 1)); }
warn() { echo "  ВНИМАНИЕ $1"; }

as_amlife() {
    sudo -u amlife bash -c "set -a; . $ENV_FILE; set +a; cd $APP/backend; $*"
}

echo "Файл настроек"
if [ -f "$ENV_FILE" ]; then
    ok "$ENV_FILE есть"
    PERMS="$(stat -c %a "$ENV_FILE")"
    [ "${PERMS: -1}" = "0" ] && ok "права $PERMS (другие пользователи не читают)" || fail "права $PERMS: выполните sudo chmod 640 $ENV_FILE"
    grep -q 'ЗАМЕНИТЕ' "$ENV_FILE" && fail "в $ENV_FILE остались значения ЗАМЕНИТЕ" || ok "все значения заполнены"
    grep -qE '^DEBUG=False' "$ENV_FILE" && ok "DEBUG=False" || fail "нужно DEBUG=False"
    KEY_LEN="$(grep -E '^SECRET_KEY=' "$ENV_FILE" | cut -d= -f2- | tr -d '\n' | wc -c)"
    [ "$KEY_LEN" -ge 50 ] && ok "SECRET_KEY длиной $KEY_LEN" || fail "SECRET_KEY короче 50 символов"
else
    fail "нет $ENV_FILE (образец: deploy/production.env.example)"
fi

echo "Django"
as_amlife "$VENV/bin/python manage.py check --deploy --fail-level ERROR" > /tmp/amlife-check.txt 2>&1 \
    && ok "check --deploy без ошибок" || { fail "check --deploy:"; cat /tmp/amlife-check.txt; }
grep -E 'W005|W021' /tmp/amlife-check.txt > /dev/null && warn "HSTS для поддоменов/preload не включены — так задумано (DEPLOYMENT.md)"
if as_amlife "$VENV/bin/python manage.py migrate --check" > /dev/null 2>&1; then
    ok "все миграции применены"
else
    warn "есть неприменённые миграции: сделайте резервную копию и выполните migrate"
fi
as_amlife "$VENV/bin/python manage.py check_services" 2>/dev/null | sed 's/^/    /'

echo "Сеть: что открыто наружу"
for PORT in 5432 6379 8000 8001; do
    if ss -ltnH "sport = :$PORT" | awk '{print $4}' | grep -vqE '^(127\.0\.0\.1|\[::1\]):'; then
        fail "порт $PORT слушает не только localhost"
    else
        ok "порт $PORT только на localhost"
    fi
done
if command -v ufw > /dev/null && ufw status | grep -q 'Status: active'; then
    ok "файрвол ufw включён"
else
    warn "файрвол ufw не включён (рекомендуется: разрешить только 22, 80, 443)"
fi

echo "nginx"
nginx -t > /dev/null 2>&1 && ok "nginx -t" || { fail "nginx -t:"; nginx -t; }

echo "systemd"
for UNIT in amlife-gunicorn.service amlife-daphne.service amlife-celery.service amlife-backup.service amlife-cleanup.service; do
    if [ -f "/etc/systemd/system/$UNIT" ]; then
        systemd-analyze verify "/etc/systemd/system/$UNIT" > /dev/null 2>&1 && ok "$UNIT" || fail "$UNIT: systemd-analyze verify"
    else
        warn "$UNIT не установлен"
    fi
done

echo "Frontend"
if [ -f /srv/amlife/frontend/current/index.html ]; then
    ok "сборка на месте"
    grep -rqE '(localhost|127\.0\.0\.1):[0-9]' /srv/amlife/frontend/current/assets/ \
        && fail "в сборке остался localhost — пересоберите с .env.production" \
        || ok "в сборке нет localhost"
else
    warn "сборки frontend ещё нет (deploy/scripts/deploy_frontend.sh)"
fi

echo "Папки"
for DIR in /srv/amlife/media /srv/amlife/static /srv/amlife/backups /srv/amlife/hf-cache; do
    [ -d "$DIR" ] && ok "$DIR" || fail "нет $DIR"
done
[ "$(stat -c %U /srv/amlife/media 2>/dev/null)" = "amlife" ] && ok "media принадлежит amlife" || fail "media: sudo chown -R amlife:amlife /srv/amlife/media"

echo
if [ "$FAILED" -eq 0 ]; then
    echo "Все обязательные проверки прошли."
else
    echo "Не прошло проверок: $FAILED"
fi
exit "$FAILED"
