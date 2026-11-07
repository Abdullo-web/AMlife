#!/usr/bin/env bash
# Восстановление базы из копии. Рабочую базу этот скрипт НЕ ТРОГАЕТ.
#
#   Проверить копию (восстановить во временную базу, посчитать данные, удалить её):
#     sudo deploy/scripts/restore.sh --check /srv/amlife/backups/db_2026-11-03_0330.dump
#
#   Восстановить в НОВУЮ базу (например, amlife_restored):
#     sudo deploy/scripts/restore.sh --into amlife_restored /srv/amlife/backups/db_....dump
#   Затем, если всё верно: в /etc/amlife/backend.env поменять DB_NAME=amlife_restored
#   и перезапустить: sudo systemctl restart amlife-gunicorn amlife-daphne amlife-celery
#
# Запускать от root (нужны права пользователя postgres на создание базы).
set -euo pipefail

usage() {
    echo "Использование: $0 --check ФАЙЛ.dump  |  $0 --into НОВАЯ_БАЗА ФАЙЛ.dump"
    exit 1
}

[ "$(id -u)" -eq 0 ] || { echo "Запустите через sudo"; exit 1; }
[ $# -ge 2 ] || usage

MODE="$1"
if [ "$MODE" = "--check" ]; then
    TARGET="amlife_restore_check_$(date +%s)"
    FILE="$2"
elif [ "$MODE" = "--into" ]; then
    [ $# -eq 3 ] || usage
    TARGET="$2"
    FILE="$3"
else
    usage
fi

[ -f "$FILE" ] || { echo "Нет файла $FILE"; exit 1; }

# Защита: не восстанавливаем поверх существующей базы
if runuser -u postgres -- psql -tAc "SELECT 1 FROM pg_database WHERE datname='$TARGET'" | grep -q 1; then
    echo "База $TARGET уже существует. Выберите другое имя — существующие базы скрипт не перезаписывает."
    exit 1
fi

OWNER="${DB_USER:-amlife}"
echo "→ Создаю пустую базу $TARGET (владелец $OWNER)"
runuser -u postgres -- createdb --owner "$OWNER" "$TARGET"

echo "→ Восстанавливаю $FILE"
runuser -u postgres -- pg_restore --no-owner --role "$OWNER" --dbname "$TARGET" --exit-on-error "$FILE"

echo "→ Что внутри:"
runuser -u postgres -- psql -d "$TARGET" -c "
    SELECT 'пользователи' AS что, count(*) FROM accounts_user
    UNION ALL SELECT 'товары', count(*) FROM catalog_product
    UNION ALL SELECT 'услуги', count(*) FROM catalog_service
    UNION ALL SELECT 'публикации', count(*) FROM posts_post
    UNION ALL SELECT 'сообщения', count(*) FROM chat_message;"

if [ "$MODE" = "--check" ]; then
    runuser -u postgres -- dropdb "$TARGET"
    echo "Копия читается и восстанавливается. Временная база $TARGET удалена."
else
    echo "Готово: данные в базе $TARGET. Рабочая база не изменялась."
fi
