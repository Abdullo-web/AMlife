from drf_yasg import openapi

# Описания параметров фильтров для Swagger.
# Сами фильтры работают в get_queryset() у ViewSet-ов.
# Параметры search, ordering, page и page_size Swagger добавляет сам.


category_param = openapi.Parameter(
    'category',
    openapi.IN_QUERY,
    description='ID категории',
    type=openapi.TYPE_INTEGER,
)

city_param = openapi.Parameter(
    'city',
    openapi.IN_QUERY,
    description='Город, например Dushanbe',
    type=openapi.TYPE_STRING,
)

owner_param = openapi.Parameter(
    'owner',
    openapi.IN_QUERY,
    description='ID владельца (пользователя). Например, свои товары: ?owner=<мой id>',
    type=openapi.TYPE_INTEGER,
)

price_min_param = openapi.Parameter(
    'price_min',
    openapi.IN_QUERY,
    description='Минимальная цена',
    type=openapi.TYPE_NUMBER,
)

price_max_param = openapi.Parameter(
    'price_max',
    openapi.IN_QUERY,
    description='Максимальная цена',
    type=openapi.TYPE_NUMBER,
)
