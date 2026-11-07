#!/usr/bin/env bash
# Резервная копия: база PostgreSQL + фото пользователей.
#
#   Вручную:  sudo -u amlife bash -c 'set -a; . /etc/amlife/backend.env; /srv/amlife/app/deploy/scripts/backup.sh'
#   По ночам: таймер amlife-backup.timer (переменные берёт из /etc/amlife/backend.env)
#
# Копии старше BACKUP_KEEP_DAYS дней (по умолчанию 14) удаляются.
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/srv/amlife/backups}"
KEEP_DAYS="${BACKUP_KEEP_DAYS:-14}"
STAMP="$(date +%F_%H%M)"

: "${DB_NAME:?Нет DB_NAME — запускайте с переменными из /etc/amlife/backend.env}"
: "${MEDIA_ROOT:?Нет MEDIA_ROOT}"

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

DB_FILE="$BACKUP_DIR/db_$STAMP.dump"
MEDIA_FILE="$BACKUP_DIR/media_$STAMP.tar.gz"

echo "→ База $DB_NAME → $DB_FILE"
PGPASSWORD="${DB_PASSWORD:-}" pg_dump \
    --host "${DB_HOST:-127.0.0.1}" --port "${DB_PORT:-5432}" \
    --username "${DB_USER:-amlife}" \
    --format=custom --no-owner --no-privileges \
    --file "$DB_FILE" "$DB_NAME"

# Проверяем, что копия читается (иначе узнаем о проблеме только при восстановлении)
pg_restore --list "$DB_FILE" > /dev/null
echo "  OK, $(du -h "$DB_FILE" | cut -f1)"

echo "→ Фото $MEDIA_ROOT → $MEDIA_FILE"
tar -czf "$MEDIA_FILE" -C "$(dirname "$MEDIA_ROOT")" "$(basename "$MEDIA_ROOT")"
tar -tzf "$MEDIA_FILE" > /dev/null
echo "  OK, $(du -h "$MEDIA_FILE" | cut -f1)"

echo "→ Удаляю копии старше $KEEP_DAYS дней"
find "$BACKUP_DIR" -maxdepth 1 -type f \( -name 'db_*.dump' -o -name 'media_*.tar.gz' \) -mtime +"$KEEP_DAYS" -print -delete

echo "Готово."
