import logging

from PIL import Image, UnidentifiedImageError

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.parsers import MultiPartParser, FormParser

from server.validators import ALLOWED_IMAGE_FORMATS
from .image_search import search_similar_images, ModelNotLoadedError, SEARCH_MODELS

from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi


logger = logging.getLogger(__name__)

MAX_SEARCH_IMAGE_MB = 10


search_result_schema = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={
        'count': openapi.Schema(type=openapi.TYPE_INTEGER, description='Сколько найдено'),
        'pending': openapi.Schema(
            type=openapi.TYPE_INTEGER,
            description='Сколько фото ещё обрабатывается (они пока не участвуют в поиске)'
        ),
        'failed': openapi.Schema(type=openapi.TYPE_INTEGER, description='Сколько фото не удалось обработать'),
        'complete': openapi.Schema(
            type=openapi.TYPE_BOOLEAN,
            description='true — искали по всем фото; false — часть фото ещё обрабатывается'
        ),
        'results': openapi.Schema(
            type=openapi.TYPE_ARRAY,
            items=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'type': openapi.Schema(type=openapi.TYPE_STRING, enum=list(SEARCH_MODELS.keys())),
                    'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                    'title': openapi.Schema(type=openapi.TYPE_STRING),
                    'description': openapi.Schema(type=openapi.TYPE_STRING),
                    'price': openapi.Schema(type=openapi.TYPE_STRING, x_nullable=True),
                    'city': openapi.Schema(type=openapi.TYPE_STRING, x_nullable=True),
                    'image': openapi.Schema(type=openapi.TYPE_STRING, format='uri'),
                    'similarity': openapi.Schema(
                        type=openapi.TYPE_NUMBER,
                        description='Оценка сходства модели CLIP (косинусное сходство, обычно 0–1). '
                                    'Больше — похожее. Это не вероятность совпадения.'
                    ),
                },
            ),
        ),
    },
)


class ImageSearchView(APIView):

    permission_classes = [AllowAny]
    throttle_scope = 'image_search'  # нейросеть — тяжёлый запрос

    parser_classes = [
        MultiPartParser,
        FormParser
    ]

    @swagger_auto_schema(
        operation_description=(
            "Загрузите фотографию, чтобы найти похожие товары, услуги и публикации. "
            "Ищутся только объекты, у которых фото уже обработано. "
            "Если complete = false, часть фото ещё обрабатывается в фоне."
        ),
        manual_parameters=[
            openapi.Parameter(
                name='image',
                in_=openapi.IN_FORM,
                type=openapi.TYPE_FILE,
                required=True,
                description=f'Фотография JPEG, PNG или WEBP (до {MAX_SEARCH_IMAGE_MB} MB)'
            ),
            openapi.Parameter(
                name='type',
                in_=openapi.IN_FORM,
                type=openapi.TYPE_STRING,
                required=False,
                enum=list(SEARCH_MODELS.keys()),
                description='Искать только среди: product, service или post'
            ),
        ],
        consumes=['multipart/form-data'],
        responses={
            200: openapi.Response('Результаты поиска', search_result_schema),
            400: 'Нет фото, файл не картинка, неподходящий формат или слишком большой',
            503: 'Модель поиска по фото не загружена',
        }
    )
    def post(self, request):

        uploaded_file = request.FILES.get("image")
        object_type = request.data.get("type") or None

        if not uploaded_file:
            return Response(
                {"error": "Загрузите фотографию в поле image."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if object_type and object_type not in SEARCH_MODELS:
            return Response(
                {"error": "type должен быть product, service или post."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if uploaded_file.size > MAX_SEARCH_IMAGE_MB * 1024 * 1024:
            return Response(
                {"error": f"Максимальный размер фотографии — {MAX_SEARCH_IMAGE_MB} MB."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            image = Image.open(uploaded_file)
            image_format = image.format
            image.load()
            image = image.convert("RGB")

        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            return Response(
                {"error": "Файл не является корректным изображением."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if image_format not in ALLOWED_IMAGE_FORMATS:
            return Response(
                {"error": "Разрешены только фотографии JPEG, PNG или WEBP."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            search = search_similar_images(
                uploaded_image=image,
                limit=20,
                object_type=object_type
            )

        except ModelNotLoadedError as error:
            logger.error("CLIP не загружен: %s", error)

            return Response(
                {"error": "Поиск по фото временно недоступен: модель не загружена."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        except Exception:
            logger.exception("IMAGE SEARCH ERROR")

            return Response(
                {"error": "Ошибка при поиске по фотографии."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        results = search["results"]

        # Полные ссылки на картинки, как в остальных API
        for item in results:
            if item["image"]:
                item["image"] = request.build_absolute_uri(item["image"])

        return Response({
            "count": len(results),
            "pending": search["pending"],
            "failed": search["failed"],
            "complete": search["pending"] == 0,
            "results": results,
        })
