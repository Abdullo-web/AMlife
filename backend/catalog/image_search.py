import logging
import os
import threading
import time

import numpy as np
from django.conf import settings
from django.db.models import Count, Q
from PIL import Image

from server.api_cache import bump_version, get_version

from .models import Product, Service, ImageEmbeddingModel
from posts.models import Post


logger = logging.getLogger(__name__)

# Модель CLIP в формате ONNX: работает без torch, весит ~90 МБ вместо ~3 ГБ.
# Это та же openai/clip-vit-base-patch32, переведённая в ONNX (сжатие int8).
MODEL_REPO = "Xenova/clip-vit-base-patch32"
MODEL_FILE = os.getenv("CLIP_ONNX_FILE", "onnx/vision_model_quantized.onnx")

# Подготовка картинки — как в оригинальном CLIP
IMAGE_SIZE = 224
CLIP_MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
CLIP_STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)

# Что можно искать по фото: тип -> модель
SEARCH_MODELS = {
    "product": Product,
    "service": Service,
    "post": Post,
}

_session = None
_model_lock = threading.Lock()

# Векторы фото в памяти процесса: {тип: (версия, время загрузки, ids, матрица)}.
# Версия хранится в Redis и растёт при любом изменении фото (bump_vectors),
# поэтому все процессы перечитывают векторы, как только они поменялись.
VECTORS_GROUP = 'image-vectors'
_vectors = {}
_vectors_lock = threading.Lock()


class ModelNotLoadedError(Exception):
    """Модель CLIP не скачана или повреждена."""


def get_clip_model():
    """Загружает модель один раз на процесс (сначала с диска, иначе скачивает)."""
    global _session

    # Lock: если два запроса придут одновременно, модель загрузится один раз
    with _model_lock:
        if _session is None:
            import onnxruntime
            from huggingface_hub import hf_hub_download

            try:
                path = hf_hub_download(MODEL_REPO, MODEL_FILE, local_files_only=True)
            except Exception:
                logger.info("CLIP нет на диске, скачиваю %s/%s", MODEL_REPO, MODEL_FILE)
                try:
                    path = hf_hub_download(MODEL_REPO, MODEL_FILE)
                except Exception as error:
                    raise ModelNotLoadedError(str(error))

            options = onnxruntime.SessionOptions()
            # Сервер общий — не занимаем все ядра
            options.intra_op_num_threads = int(os.getenv("CLIP_THREADS", "2"))

            try:
                _session = onnxruntime.InferenceSession(
                    path, options, providers=["CPUExecutionProvider"]
                )
            except Exception as error:
                raise ModelNotLoadedError(str(error))

    return _session


def preprocess(image):
    """PIL-картинка -> массив 1x3x224x224, как ожидает CLIP."""
    image = image.convert("RGB")

    # Короткая сторона = 224, затем вырезаем центр 224x224
    scale = IMAGE_SIZE / min(image.size)
    width = max(IMAGE_SIZE, round(image.width * scale))
    height = max(IMAGE_SIZE, round(image.height * scale))
    image = image.resize((width, height), Image.BICUBIC)

    left = (width - IMAGE_SIZE) // 2
    top = (height - IMAGE_SIZE) // 2
    image = image.crop((left, top, left + IMAGE_SIZE, top + IMAGE_SIZE))

    pixels = np.asarray(image, dtype=np.float32) / 255.0
    pixels = (pixels - CLIP_MEAN) / CLIP_STD
    return pixels.transpose(2, 0, 1)[np.newaxis].astype(np.float32)


def get_image_embedding(image):
    """Картинка (PIL) -> вектор из 512 чисел длиной 1."""
    session = get_clip_model()

    outputs = session.run(None, {session.get_inputs()[0].name: preprocess(image)})
    names = [output.name for output in session.get_outputs()]
    embeds = outputs[names.index("image_embeds")] if "image_embeds" in names else outputs[0]

    vector = np.asarray(embeds[0], dtype=np.float32)
    return vector / np.linalg.norm(vector)


def update_object_embedding(obj):
    """
    Считает и сохраняет вектор фото объекта. Вызывается из Celery-задачи
    и из команды manage.py compute_embeddings.

    ModelNotLoadedError пробрасывается дальше (можно повторить позже).
    Если файл повреждён — статус 'failed'.
    """
    model_class = obj.__class__
    image_name = obj.image.name if obj.image else ''

    if not image_name:
        return

    try:
        with obj.image.open("rb") as file:
            image = Image.open(file)
            image.load()

        embedding = get_image_embedding(image)

    except ModelNotLoadedError:
        raise

    except Exception as error:
        logger.warning(
            "Не удалось обработать фото %s ID=%s: %s",
            model_class.__name__, obj.pk, error
        )
        model_class.objects.filter(pk=obj.pk, image=image_name).update(
            image_embedding=None,
            embedding_status=ImageEmbeddingModel.EMBEDDING_FAILED,
        )
        return

    # Сохраняем, только если фото не поменяли, пока мы считали.
    # .update() не вызывает save(), поэтому новая задача не создаётся.
    updated = model_class.objects.filter(pk=obj.pk, image=image_name).update(
        image_embedding=embedding.tolist(),
        embedding_status=ImageEmbeddingModel.EMBEDDING_READY,
    )
    if updated:
        bump_vectors()


def bump_vectors():
    """Векторы изменились — процессы перечитают их при следующем поиске."""
    bump_version(VECTORS_GROUP)


def get_vectors(object_type):
    """
    Возвращает (ids, matrix) готовых векторов одного типа.
    matrix — float32, N x 512: 100 000 фото = ~200 МБ и ~10 мс на поиск.
    Из базы читаются только id и вектор, без описаний и картинок.
    """
    cache_seconds = settings.IMAGE_SEARCH_CACHE_SECONDS
    version = get_version(VECTORS_GROUP)

    cached = _vectors.get(object_type)
    if (
        cache_seconds > 0 and cached
        and cached[0] == version and time.monotonic() - cached[1] < cache_seconds
    ):
        return cached[2], cached[3]

    with _vectors_lock:
        rows = list(
            SEARCH_MODELS[object_type].objects.filter(
                embedding_status=ImageEmbeddingModel.EMBEDDING_READY
            ).values_list('id', 'image_embedding')
        )
        rows = [(pk, vector) for pk, vector in rows if vector]
        ids = np.array([pk for pk, _ in rows], dtype=np.int64)
        matrix = (
            np.array([vector for _, vector in rows], dtype=np.float32)
            if rows else np.zeros((0, 512), dtype=np.float32)
        )
        _vectors[object_type] = (version, time.monotonic(), ids, matrix)
        return ids, matrix


def search_similar_images(uploaded_image, limit=20, object_type=None):
    """
    Ищет похожие фото среди объектов с готовым вектором.

    Возвращает словарь:
        results — найденные объекты (самые похожие первыми),
        pending — сколько фото ещё обрабатывается (их нет в results),
        failed  — сколько фото не удалось обработать.
    """
    query_embedding = get_image_embedding(uploaded_image)

    if object_type:
        search_models = {object_type: SEARCH_MODELS[object_type]}
    else:
        search_models = SEARCH_MODELS

    candidates = []
    pending = 0
    failed = 0

    for object_type, model_class in search_models.items():
        counts = model_class.objects.aggregate(
            pending=Count('id', filter=Q(embedding_status=ImageEmbeddingModel.EMBEDDING_PENDING)),
            failed=Count('id', filter=Q(embedding_status=ImageEmbeddingModel.EMBEDDING_FAILED)),
        )
        pending += counts['pending']
        failed += counts['failed']

        ids, matrix = get_vectors(object_type)
        if not len(ids):
            continue

        # Векторы длиной 1, поэтому произведение = косинусное сходство.
        # Одно умножение матрицы на вектор вместо цикла по объектам.
        scores = matrix @ query_embedding

        # Лучшие совпадения без полной сортировки (с запасом: объект могли удалить)
        top = min(len(ids), limit + 10)
        best = np.argpartition(-scores, top - 1)[:top]
        candidates.extend(
            (float(scores[i]), object_type, int(ids[i])) for i in best
        )

    candidates.sort(reverse=True)
    candidates = candidates[:limit + 10]

    # Из базы — только найденные объекты, одним запросом на тип
    objects = {}
    for object_type in {c[1] for c in candidates}:
        wanted = [pk for _, t, pk in candidates if t == object_type]
        found = SEARCH_MODELS[object_type].objects.filter(
            id__in=wanted, embedding_status=ImageEmbeddingModel.EMBEDDING_READY
        )
        if hasattr(SEARCH_MODELS[object_type], 'is_sold'):
            found = found.filter(is_sold=False)  # проданное в поиске по фото не показываем
        for obj in found:
            objects[(object_type, obj.id)] = obj

    results = []
    for score, object_type, pk in candidates:
        obj = objects.get((object_type, pk))
        if obj is None:
            continue  # удалён или фото поменяли — вектор устарел

        price = getattr(obj, "price", None)
        results.append({
            "type": object_type,
            "id": obj.id,
            "title": obj.title,
            "description": obj.description,
            "price": str(price) if price is not None else None,
            "city": getattr(obj, "city", None),
            "image": obj.image.url if obj.image else None,
            "similarity": round(score, 4),
        })

    return {
        "results": results[:limit],
        "pending": pending,
        "failed": failed,
    }
