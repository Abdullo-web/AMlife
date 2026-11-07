#!/bin/sh
# Ждём, пока PostgreSQL примет подключение, потом запускаем команду контейнера.
set -e

if [ -n "$DB_NAME" ]; then
    echo "Жду PostgreSQL ($DB_HOST:$DB_PORT)..."
    python - <<'EOF'
import os, sys, time
import psycopg

for attempt in range(60):
    try:
        psycopg.connect(
            host=os.environ.get('DB_HOST', 'db'),
            port=os.environ.get('DB_PORT', '5432'),
            dbname=os.environ['DB_NAME'],
            user=os.environ.get('DB_USER', ''),
            password=os.environ.get('DB_PASSWORD', ''),
            connect_timeout=2,
        ).close()
        sys.exit(0)
    except psycopg.OperationalError:
        time.sleep(1)

print('PostgreSQL не отвечает 60 секунд')
sys.exit(1)
EOF
fi

exec "$@"
