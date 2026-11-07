#!/usr/bin/env bash
# =====================================================================
#  Установка «AMlife» на сервер в Docker и подключение student.softclub.tj.
#  Версия для сервера: PostgreSQL в контейнере (compose.server.yml).
#
#     cd ~/amlife/docker && sudo bash server-install.sh
#
#  Что делает:
#    1. проверяет место на диске и свободный порт 8081;
#    2. собирает образы, только если их ещё нет;
#    3. запускает контейнеры и ждёт ответа сайта;
#    4. сохраняет копию старых настроек nginx для student.softclub.tj;
#    5. отключает старые ссылки drf и student (файлы остаются) и включает наш сайт;
#       если nginx -t не прошёл — сразу возвращает всё как было.
#
#  Ничего не удаляет: другие сайты, контейнеры и файлы не трогает.
#  Откат: sudo bash server-rollback.sh
# =====================================================================
set -euo pipefail

cd "$(dirname "$0")"
DOCKER_DIR="$(pwd)"
AMLIFE_DIR="$(dirname "$DOCKER_DIR")"
PORT=8081
DOMAIN=student.softclub.tj
SITES_AVAILABLE=/etc/nginx/sites-available
SITES_ENABLED=/etc/nginx/sites-enabled
OUR_CONF=amlife-student.conf
OLD_LINKS=(drf student)

[ "$(id -u)" -eq 0 ] || { echo "Запустите так: sudo bash $0"; exit 1; }
[ -f "$DOCKER_DIR/.env" ] || { echo "Нет $DOCKER_DIR/.env"; exit 1; }

compose() { docker compose -f "$DOCKER_DIR/compose.server.yml" --env-file "$DOCKER_DIR/.env" "$@"; }

images_ready() {
    docker image inspect amlife-backend:latest amlife-frontend:latest > /dev/null 2>&1
}

echo "1/6 Проверки"
FREE_MB=$(df -Pm / | awk 'NR==2 {print $4}')
echo "  свободно на диске: ${FREE_MB} МБ"
if images_ready; then NEED_MB=300; else NEED_MB=1200; fi
if [ "$FREE_MB" -lt "$NEED_MB" ]; then
    echo "  Мало места (нужно хотя бы $NEED_MB МБ). Ничего не делаю."
    exit 1
fi
if ss -ltnH "sport = :$PORT" | grep -q . && ! compose ps --status running frontend 2>/dev/null | grep -q frontend; then
    echo "  Порт $PORT занят другим приложением. Ничего не делаю."
    exit 1
fi
echo "  OK"

echo "2/6 Образы"
if images_ready; then
    echo "  уже собраны — пропускаю"
else
    [ -f "$AMLIFE_DIR/frontend/dist/index.html" ] || { echo "  Нет frontend/dist — соберите сайт (npm run build) и скопируйте"; exit 1; }
    compose build
fi

echo "3/6 Запуск контейнеров (Redis, миграции, backend, celery, 2 nginx)"
compose up -d --no-build
echo -n "  жду, пока сайт ответит"
for _ in $(seq 1 60); do
    if curl -fsS -o /dev/null -H "Host: $DOMAIN" -H "X-Forwarded-Proto: https" "http://127.0.0.1:$PORT/api/categories/"; then
        echo " — OK"
        break
    fi
    echo -n "."
    sleep 3
done
curl -fsS -o /dev/null -H "Host: $DOMAIN" -H "X-Forwarded-Proto: https" "http://127.0.0.1:$PORT/api/categories/" \
    || { echo; echo "  Сайт в Docker не отвечает. nginx сервера НЕ менялся."; compose ps -a; compose logs --tail 30 migrate backend; exit 1; }

echo "4/6 Копия старых настроек nginx"
BACKUP="$AMLIFE_DIR/nginx-backup-$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP"
for NAME in "${OLD_LINKS[@]}"; do
    [ -f "$SITES_AVAILABLE/$NAME" ] && cp -a "$SITES_AVAILABLE/$NAME" "$BACKUP/"
done
ls -l "$SITES_ENABLED" > "$BACKUP/sites-enabled.txt"
echo "  сохранено в $BACKUP"

echo "5/6 Подключаю наш сайт к nginx"
cp "$DOCKER_DIR/host-nginx/student.softclub.tj.conf" "$SITES_AVAILABLE/$OUR_CONF"
for NAME in "${OLD_LINKS[@]}"; do
    # Удаляем только ССЫЛКИ в sites-enabled; файлы в sites-available остаются
    if [ -L "$SITES_ENABLED/$NAME" ]; then
        rm "$SITES_ENABLED/$NAME"
        echo "  отключён старый $NAME (файл остался)"
    fi
done
ln -sf "$SITES_AVAILABLE/$OUR_CONF" "$SITES_ENABLED/$OUR_CONF"

if ! nginx -t; then
    echo "  nginx -t не прошёл — возвращаю как было"
    rm -f "$SITES_ENABLED/$OUR_CONF"
    for NAME in "${OLD_LINKS[@]}"; do
        [ -f "$SITES_AVAILABLE/$NAME" ] && ln -sf "$SITES_AVAILABLE/$NAME" "$SITES_ENABLED/$NAME"
    done
    nginx -t && echo "  старые настройки восстановлены"
    exit 1
fi
systemctl reload nginx
echo "  nginx перезагружен"

echo "6/6 Проверка через https://$DOMAIN (на этом сервере)"
for URL in / /api/ /swagger/ /api/categories/ /admin/login/; do
    CODE=$(curl -s -o /dev/null -w '%{http_code}' --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN$URL")
    echo "  $URL → $CODE"
done

echo
echo "Готово: https://$DOMAIN"
echo "Создать администратора:"
echo "  cd $DOCKER_DIR && sudo docker compose -f compose.server.yml exec backend python manage.py createsuperuser"
echo "Откат: sudo bash $DOCKER_DIR/server-rollback.sh"
