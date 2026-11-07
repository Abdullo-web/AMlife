#!/usr/bin/env bash
# Обновление frontend на сервере. Backend не трогает.
#
#   sudo /srv/amlife/app/deploy/scripts/deploy_frontend.sh
#
# Собирает React в новую папку releases/<время>, проверяет сборку и переключает
# ссылку current на неё. Пользователи не видят "полусобранный" сайт.
# Откат: sudo ln -sfn /srv/amlife/frontend/releases/<прошлая> /srv/amlife/frontend/current
set -euo pipefail

APP=/srv/amlife/app
FRONT=/srv/amlife/frontend
RELEASE="$FRONT/releases/$(date +%Y%m%d_%H%M%S)"
KEEP=5

[ "$(id -u)" -eq 0 ] || { echo "Запустите через sudo"; exit 1; }
[ -f "$APP/frontend/.env.production" ] || {
    echo "Нет $APP/frontend/.env.production (образец: frontend/.env.production.example)"
    exit 1
}

echo "1/4 Сборка"
cd "$APP/frontend"
sudo -u amlife npm ci --no-audit --no-fund
sudo -u amlife npm run build

echo "2/4 Проверка сборки"
[ -f dist/index.html ] || { echo "Нет dist/index.html"; exit 1; }
if grep -rqE '(localhost|127\.0\.0\.1):[0-9]' dist/assets/; then
    echo "В сборке есть localhost — проверьте VITE_API_BASE_URL в .env.production"
    exit 1
fi
API="$(grep -E '^VITE_API_BASE_URL=' .env.production | cut -d= -f2-)"
grep -rq "$API" dist/assets/ || { echo "В сборке нет адреса API $API"; exit 1; }
echo "  OK: адрес API $API"

echo "3/4 Публикация в $RELEASE"
mkdir -p "$FRONT/releases"
cp -r dist "$RELEASE"
chown -R root:root "$RELEASE"
chmod -R a+rX "$RELEASE"
ln -sfn "$RELEASE" "$FRONT/current"

echo "4/4 Оставляю последние $KEEP сборок"
ls -1dt "$FRONT"/releases/*/ | tail -n +$((KEEP + 1)) | xargs -r rm -rf

echo "Готово. Сайт уже обновлён (nginx перезапускать не нужно)."
