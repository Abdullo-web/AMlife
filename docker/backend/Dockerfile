# Образ backend: Django + Daphne (HTTP и WebSocket) и Celery worker.
# Собирается из корня проекта: docker compose -f docker/compose.yml build
# (из корня — чтобы взять и backend/, и docker/backend/entrypoint.sh)
# Базовый образ можно взять из зеркала, если Docker Hub медленный:
#   PYTHON_IMAGE=mirror.gcr.io/library/python:3.13-slim
ARG PYTHON_IMAGE=python:3.13-slim
FROM ${PYTHON_IMAGE}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/opt/hf-cache \
    HF_HUB_DISABLE_TELEMETRY=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt .
RUN pip install -r requirements.txt

# Работаем не от root. Папки создаём сразу с нужным владельцем,
# чтобы не делать chown потом (он скопировал бы модель второй раз и увеличил образ)
RUN useradd --create-home --uid 1000 amlife \
    && mkdir -p /data/media /data/static /opt/hf-cache \
    && chown amlife:amlife /data /data/media /data/static /opt/hf-cache
USER amlife

# Модель CLIP для поиска по фото: ONNX, сжатая (~90 МБ), без torch.
# Скачивается при сборке, чтобы сервер не зависел от сайта Hugging Face.
RUN python -c "from huggingface_hub import hf_hub_download; \
hf_hub_download('Xenova/clip-vit-base-patch32', 'onnx/vision_model_quantized.onnx')"
# Дальше — только модель с диска, без обращений в интернет
ENV HF_HUB_OFFLINE=1

# Код Django лежит в папке backend/ проекта → в образе это /app
COPY --chown=amlife:amlife backend/ .
COPY docker/backend/entrypoint.sh /usr/local/bin/amlife-entrypoint


EXPOSE 8000
ENTRYPOINT ["/usr/local/bin/amlife-entrypoint"]
CMD ["daphne", "--bind", "0.0.0.0", "--port", "8000", "--proxy-headers", "server.asgi:application"]
