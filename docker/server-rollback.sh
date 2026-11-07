#!/usr/bin/env bash
# Откат: student.softclub.tj снова ведёт на старый проект (drf/student).
#
#     cd ~/amlife/docker && sudo bash server-rollback.sh            # только nginx
#     cd ~/amlife/docker && sudo bash server-rollback.sh --stop     # + остановить наши контейнеры
#
# Данные (база, фото) сохраняются в Docker-томах — ничего не удаляется.
set -euo pipefail

cd "$(dirname "$0")"
SITES_AVAILABLE=/etc/nginx/sites-available
SITES_ENABLED=/etc/nginx/sites-enabled

[ "$(id -u)" -eq 0 ] || { echo "Запустите так: sudo bash $0"; exit 1; }

rm -f "$SITES_ENABLED/amlife-student.conf"
for NAME in drf student; do
    [ -f "$SITES_AVAILABLE/$NAME" ] && ln -sf "$SITES_AVAILABLE/$NAME" "$SITES_ENABLED/$NAME"
done
nginx -t
systemctl reload nginx
echo "nginx: student.softclub.tj снова ведёт на старый проект."

if [ "${1:-}" = "--stop" ]; then
    docker compose -f compose.server.yml --env-file .env stop
    echo "Контейнеры «AMlife» остановлены (данные сохранены)."
fi
