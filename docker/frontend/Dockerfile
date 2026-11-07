# Образ frontend: сборка React (Node) → nginx со статичными файлами.
# Собирается из папки frontend/; nginx.conf берётся из docker/frontend (контекст "config" в compose.yml)

ARG NODE_IMAGE=node:22-alpine
ARG NGINX_IMAGE=nginx:1.27-alpine

# ----- 1. Сборка -----
FROM ${NODE_IMAGE} AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .
# Сайт и API на одном домене: запросы идут на /api того же адреса
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
RUN npm run build \
    && if grep -rqE '(localhost|127\.0\.0\.1):[0-9]' dist/assets/; then \
         echo "В сборке остался адрес localhost:порт"; exit 1; \
       fi

# ----- 2. nginx -----
FROM ${NGINX_IMAGE}
COPY --from=build /app/dist /usr/share/nginx/html
COPY --from=config nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
