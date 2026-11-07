from decimal import Decimal, InvalidOperation

from rest_framework import serializers


MAX_IMAGE_SIZE_MB = 5
ALLOWED_IMAGE_FORMATS = ['JPEG', 'PNG', 'WEBP']


def validate_image_file(image):
    """Проверяет размер и формат загруженной картинки."""
    if image is None:
        return image

    if image.size > MAX_IMAGE_SIZE_MB * 1024 * 1024:
        raise serializers.ValidationError(
            f'Максимальный размер фотографии — {MAX_IMAGE_SIZE_MB} MB.'
        )

    # DRF ImageField уже открыл файл через Pillow и сохранил его в image.image
    image_format = getattr(getattr(image, 'image', None), 'format', None)

    if image_format and image_format not in ALLOWED_IMAGE_FORMATS:
        raise serializers.ValidationError(
            'Разрешены только фотографии JPEG, PNG или WEBP.'
        )

    return image


def get_int_param(request, name):
    """Читает целое число из ?name=..., при ошибке возвращает 400."""
    value = request.query_params.get(name)

    if value in (None, ''):
        return None

    if not value.isdigit():
        raise serializers.ValidationError(
            {name: 'Должно быть целым числом.'}
        )

    return int(value)


def get_price_param(request, name):
    """Читает цену из ?name=..., при ошибке возвращает 400."""
    value = request.query_params.get(name)

    if value in (None, ''):
        return None

    try:
        price = Decimal(value)
    except InvalidOperation:
        price = None

    if price is None or not price.is_finite():
        raise serializers.ValidationError(
            {name: 'Должно быть числом.'}
        )

    if price < 0:
        raise serializers.ValidationError(
            {name: 'Цена не может быть отрицательной.'}
        )

    return price
