#!/usr/bin/env bash
# Подставляет ваши домены в конфигурацию nginx и кладёт её в /etc/nginx/sites-available/.
# Домены берутся из /etc/amlife/backend.env (FRONTEND_DOMAIN, API_DOMAIN).
#
#   sudo deploy/scripts/render_configs.sh --http-only   # первый запуск: только HTTP для получения сертификатов
#   sudo deploy/scripts/render_configs.sh               # после certbot: полная конфигурация с HTTPS
#
# Файлы в deploy/nginx/ остаются шаблонами с example.com — их не нужно править руками.
set -euo pipefail

ENV_FILE="${ENV_FILE:-/etc/amlife/backend.env}"
SRC_DIR="$(cd "$(dirname "$0")/../nginx" && pwd)"
OUT_DIR="${OUT_DIR:-/etc/nginx/sites-available}"
ENABLED_DIR="${ENABLED_DIR:-/etc/nginx/sites-enabled}"
# Для проверки в другой папке можно передать свою команду, например "nginx -t -c /tmp/test.conf"
NGINX_CHECK_CMD="${NGINX_CHECK_CMD:-nginx -t}"

[ -f "$ENV_FILE" ] || { echo "Нет $ENV_FILE"; exit 1; }
WEB="$(grep -E '^FRONTEND_DOMAIN=' "$ENV_FILE" | cut -d= -f2-)"
API="$(grep -E '^API_DOMAIN=' "$ENV_FILE" | cut -d= -f2-)"
[ -n "$WEB" ] && [ -n "$API" ] || { echo "Задайте FRONTEND_DOMAIN и API_DOMAIN в $ENV_FILE"; exit 1; }

render() {
    # Сначала api.example.com, потом example.com — через временные метки, чтобы не задеть одно другим
    sed -e 's/api\.example\.com/__AMLIFE_API__/g' \
        -e 's/example\.com/__AMLIFE_WEB__/g' \
        -e "s/__AMLIFE_API__/$API/g" \
        -e "s/__AMLIFE_WEB__/$WEB/g" \
        "$1"
}

mkdir -p "$OUT_DIR" "$ENABLED_DIR" "${ACME_DIR:-/var/www/certbot}"

if [ "${1:-}" = "--http-only" ]; then
    # Только порт 80: проверка Let's Encrypt. Остальное — 503, пока нет HTTPS.
    for NAME in frontend backend; do
        if [ "$NAME" = frontend ]; then DOMAINS="$WEB www.$WEB"; else DOMAINS="$API"; fi
        cat > "$OUT_DIR/amlife-$NAME.conf" <<EOF
server {
    listen 80;
    listen [::]:80;
    server_name $DOMAINS;
    location /.well-known/acme-challenge/ { root /var/www/certbot; }
    location / { return 503; }
}
EOF
    done
    echo "Записана временная HTTP-конфигурация (только для получения сертификатов)."
else
    render "$SRC_DIR/frontend.conf" > "$OUT_DIR/amlife-frontend.conf"
    render "$SRC_DIR/backend.conf" > "$OUT_DIR/amlife-backend.conf"
    echo "Записана полная конфигурация: сайт $WEB, API $API."
fi

ln -sf "$OUT_DIR/amlife-frontend.conf" "$ENABLED_DIR/amlife-frontend.conf"
ln -sf "$OUT_DIR/amlife-backend.conf" "$ENABLED_DIR/amlife-backend.conf"

$NGINX_CHECK_CMD
echo "Проверка nginx прошла. Применить: sudo systemctl reload nginx"
