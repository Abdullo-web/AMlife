from drf_yasg.inspectors import SwaggerAutoSchema
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser


class CustomAutoSchema(SwaggerAutoSchema):
    """Добавляет в Swagger типичные ошибки для каждого запроса."""

    def get_default_responses(self):
        responses = super().get_default_responses()
        method = self.method.upper()

        if method in ('POST', 'PUT', 'PATCH'):
            responses['400'] = 'Ошибка в отправленных данных'

        if method not in ('GET', 'HEAD', 'OPTIONS'):
            responses['401'] = 'Нужен вход (заголовок Authorization: Bearer <access>)'
            responses['403'] = 'Нет прав на это действие'

        if '{id}' in self.path or '{pk}' in self.path:
            responses['404'] = 'Объект не найден'

        return responses


class MultipartMixin:
    """
    Для ViewSet-ов с фотографиями.

    Swagger видит только multipart/form-data и показывает кнопку выбора файла.
    Сам API при этом принимает и JSON (например, PATCH без фото).
    """

    def get_parsers(self):
        parsers = [MultiPartParser(), FormParser()]

        # drf-yasg ставит swagger_fake_view, когда строит документацию
        if getattr(self, 'swagger_fake_view', False):
            return parsers

        return parsers + [JSONParser()]
