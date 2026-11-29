from drf_yasg import openapi


account_type_param = openapi.Parameter(
    'account_type',
    openapi.IN_QUERY,
    description='Тип аккаунта: customer, master или shop',
    type=openapi.TYPE_STRING,
    enum=['customer', 'master', 'shop'],
)

follower_param = openapi.Parameter(
    'follower',
    openapi.IN_QUERY,
    description='ID пользователя: на кого он подписан',
    type=openapi.TYPE_INTEGER,
)

following_param = openapi.Parameter(
    'following',
    openapi.IN_QUERY,
    description='ID пользователя: кто на него подписан',
    type=openapi.TYPE_INTEGER,
)

profile_param = openapi.Parameter(
    'profile',
    openapi.IN_QUERY,
    description='ID профиля: отзывы об этом профиле',
    type=openapi.TYPE_INTEGER,
)

type_param = openapi.Parameter(
    'type',
    openapi.IN_QUERY,
    description='Тип объекта: product, service или post',
    type=openapi.TYPE_STRING,
    enum=['product', 'service', 'post'],
)

user_param = openapi.Parameter(
    'user',
    openapi.IN_QUERY,
    description='ID пользователя: найти его профиль (например, продавца товара по owner_id)',
    type=openapi.TYPE_INTEGER,
)
