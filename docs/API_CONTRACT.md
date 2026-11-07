# API Contract — Marketplace

Описание всех API backend-а: адреса, кто имеет доступ, что отправлять и что приходит в ответ.
Всё ниже проверено автоматическими тестами (`python manage.py test`, 151 тест) и сквозными проверками в браузере.

Живая документация: **`/swagger/`** и **`/redoc/`**.

---

## Общие правила

### Адрес сервера

При локальной разработке: `http://127.0.0.1:8000`. Все пути ниже указаны относительно него.

### Авторизация (JWT)

1. `POST /api/accounts/login/` возвращает `access` (живёт 30 минут) и `refresh` (живёт 7 дней).
   Сайт добавляет заголовок `X-Refresh-Cookie: 1`: тогда `refresh` приходит не в JSON, а в HttpOnly cookie `refresh_token` (путь `/api/accounts/`, SameSite=Lax). JavaScript её не видит. Подробно: [FRONTEND_API_MAPPING.md](FRONTEND_API_MAPPING.md).
2. В каждый защищённый запрос добавляйте заголовок:
   ```
   Authorization: Bearer <access>
   ```
3. Когда `access` истёк (ответ `401`), получите новый: `POST /api/accounts/refresh/` (refresh в теле или в cookie).
4. Выход: `POST /api/accounts/logout/`, после этого `refresh` перестаёт работать.

### Кто что может (обозначения в таблицах)

| Обозначение | Значение |
|---|---|
| **Все** | Без входа |
| **Вошедший** | Нужен заголовок `Authorization` |
| **Владелец** | Только автор или владелец объекта. Администратор (`is_staff`) тоже может |
| **Админ** | Только `is_staff = true` |

Владелец (`owner`, `author`, `user`, `follower`, `sender`) **всегда берётся из токена**. Если передать его в JSON, значение будет проигнорировано.

### Формат запросов

- Обычные данные: `Content-Type: application/json`.
- С фотографией: `multipart/form-data` (в React это `FormData`). Те же адреса принимают и JSON, если фото не меняется.
- Фото: только **JPEG, PNG или WEBP**, до **5 MB** (в поиске по фото до 10 MB).

### Пагинация

Все списки, кроме категорий и поиска по фото, разбиты на страницы:

```
GET /api/products/?page=2&page_size=20
```

| Параметр | По умолчанию | Максимум |
|---|---|---|
| `page` | 1 | — |
| `page_size` | 20 | 100 |

Ответ:
```json
{
  "count": 57,
  "next": "http://127.0.0.1:8000/api/products/?page=3",
  "previous": "http://127.0.0.1:8000/api/products/?page=1",
  "results": [ ... ]
}
```

### Поиск и сортировка

- `?search=кран` ищет по полям, указанным у каждого списка.
- `?ordering=price` сортирует по возрастанию, `?ordering=-price` по убыванию.

### Формат данных

- Даты в формате ISO 8601 с часовым поясом Душанбе: `"2026-11-03T15:18:17.718121+05:00"`.
- Цены приходят строкой: `"50.00"`. Отправлять можно строкой или числом.
- Картинки приходят полной ссылкой: `"http://127.0.0.1:8000/media/products/a.png"` или `null`.

### Ошибки

| Код | Когда | Пример тела |
|---|---|---|
| 400 | Неправильные данные | `{"price": ["Убедитесь, что это значение больше либо равно 0."]}` |
| 400 | Общая ошибка | `{"non_field_errors": ["Уже в избранном"]}` |
| 401 | Нет токена или он истёк | `{"detail": "Учетные данные не были предоставлены."}` |
| 403 | Нет прав | `{"detail": "У вас недостаточно прав для выполнения данного действия."}` |
| 404 | Объект не найден (или он чужой и скрыт) | `{"detail": "No Product matches the given query."}` |
| 405 | Метод не разрешён | `{"detail": "Метод \"DELETE\" не разрешен."}` |
| 503 | Поиск по фото недоступен | `{"error": "Поиск по фото временно недоступен: модель не загружена."}` |

Ошибки в полях приходят словарём `{"имя_поля": ["сообщение", ...]}`.

---

## 1. Аккаунт — `/api/accounts/`

| Метод | URL | Доступ | Назначение |
|---|---|---|---|
| POST | `/api/accounts/register/` | Все | Регистрация |
| POST | `/api/accounts/login/` | Все | Вход, получение токенов |
| POST | `/api/accounts/refresh/` | Все | Новый `access` по `refresh` |
| POST | `/api/accounts/verify/` | Все | Проверить, действителен ли токен |
| POST | `/api/accounts/logout/` | Все (нужен refresh) | Выход (отзыв `refresh`). Работает и с истёкшим access |
| GET | `/api/accounts/me/` | Вошедший | Кто я (пользователь и профиль) |
| PATCH | `/api/accounts/me/` | Вошедший | Изменить `username`, `phone_number`, `email` |

### POST `/api/accounts/register/`

Запрос:
```json
{
  "username": "alice",
  "phone_number": "+992900000001",
  "password": "StrongPass123",
  "full_name": "Алиса",
  "account_type": "shop"
}
```
- `full_name` необязательно, можно пустую строку (тогда равно `username`).
- `account_type` необязательно: `customer` (по умолчанию), `master` (может создавать услуги) или `shop` (может создавать товары).
- `phone_number` приводится к виду `+992XXXXXXXXX`: пробелы и дефисы убираются, `+` добавляется. Номера `992900000001` и `+992900000001` считаются одним.
- Пароль проверяется стандартными правилами Django: не короче 8 символов, не только цифры, не слишком простой, не похож на имя.

Ответ `201`:
```json
{ "id": 4, "username": "alice", "phone_number": "+992900000001" }
```
Профиль создаётся автоматически. После регистрации нужно отдельно войти через `login`.

### POST `/api/accounts/login/`

Запрос: `{"username": "alice", "password": "StrongPass123"}`.
Вход только по `username` (не по телефону).

Ответ `200`: `{"refresh": "eyJ...", "access": "eyJ..."}`. С заголовком `X-Refresh-Cookie: 1` — только `{"access": "..."}` и cookie `refresh_token`. Неверный пароль: `401`.

### POST `/api/accounts/refresh/`

Запрос: `{"refresh": "eyJ..."}`. Ответ `200`: `{"access": "eyJ..."}`. Недействительный или отозванный токен: `401`.

### POST `/api/accounts/verify/`

Запрос: `{"token": "eyJ..."}`. Ответ `200` `{}`, если токен действителен, иначе `401`.

### POST `/api/accounts/logout/`

Запрос: `{"refresh": "eyJ..."}` или пустое тело (refresh из cookie). Ответ `205` без тела, cookie удаляется. Плохой токен: `400` (в режиме cookie — тоже `205`, cookie удаляется).

### GET `/api/accounts/me/`

Ответ `200`:
```json
{
  "id": 4,
  "username": "alice",
  "phone_number": "+992900000001",
  "email": "",
  "is_staff": false,
  "date_joined": "2026-11-03T10:00:00+05:00",
  "profile": { ...объект Profile, см. ниже... }
}
```

---

## 2. Профили — `/api/profiles/`

Профиль создаётся автоматически при регистрации. Создать его вручную или удалить нельзя (`405`).

### Объект Profile

```json
{
  "id": 1,
  "user": 4,
  "username": "alice",
  "phone_number": null,
  "full_name": "Алиса",
  "avatar": "http://127.0.0.1:8000/media/avatars/a.png",
  "bio": "Продаю сантехнику",
  "city": "Dushanbe",
  "address": "",
  "account_type": "shop",
  "rating": 4.5,
  "reviews_count": 2,
  "followers_count": 10,
  "created_at": "2026-11-03T10:00:00+05:00"
}
```
- `id` — ID профиля, `user` — ID пользователя (он используется в товарах, постах, подписках и чате).
- `phone_number` виден **только владельцу профиля**, у остальных `null`.
- `rating` — средняя оценка из отзывов (одна цифра после запятой) или `null`, если отзывов нет.
- Изменять можно: `full_name`, `avatar`, `bio`, `city`, `address`, `account_type`.

| Метод | URL | Доступ | Назначение |
|---|---|---|---|
| GET | `/api/profiles/` | Все | Список профилей |
| GET | `/api/profiles/{id}/` | Все | Один профиль |
| PUT, PATCH | `/api/profiles/{id}/` | Владелец | Изменить профиль |
| GET | `/api/profiles/me/` | Вошедший | Мой профиль |
| PATCH | `/api/profiles/me/` | Вошедший | Изменить мой профиль (можно с аватаром, multipart) |

Параметры списка: `account_type` (`customer` / `master` / `shop`), `city` (часть названия), `user` (ID пользователя — найти профиль продавца по `owner_id`), `search` (по `full_name`, `username`, `bio`), `ordering` (`created_at`, `full_name`), `page`, `page_size`.

Свои товары, услуги и посты: `GET /api/products/?owner=<мой user id>`, `GET /api/services/?owner=<id>`, `GET /api/posts/?author=<id>`.

---

## 3. Подписки — `/api/follows/`

Объект: `{"id": 1, "follower": "bob", "follower_id": 5, "following": 4, "following_username": "alice", "created_at": "..."}`

| Метод | URL | Доступ | Назначение |
|---|---|---|---|
| GET | `/api/follows/` | Все | Список подписок. `?follower=<user id>`: на кого он подписан. `?following=<user id>`: кто на него подписан |
| POST | `/api/follows/` | Вошедший | Подписаться: `{"following": 4}` |
| GET | `/api/follows/{id}/` | Все | Одна подписка |
| DELETE | `/api/follows/{id}/` | Владелец | Отписаться |

Ошибки `400`: подписка на себя, повторная подписка.

---

## 4. Избранное — `/api/favorites/`

Можно добавлять товары, услуги и посты. Каждый пользователь видит только своё избранное. Если товар удалён, он автоматически исчезает из избранного.

Объект:
```json
{
  "id": 1,
  "user": "alice",
  "content_type": "product",
  "object_id": 7,
  "item": {
    "id": 7,
    "title": "Кран",
    "price": "50.00",
    "city": "Dushanbe",
    "image": "http://127.0.0.1:8000/media/products/a.png"
  },
  "created_at": "..."
}
```
У поста в `item` поля `price` и `city` равны `null`.

| Метод | URL | Доступ | Назначение |
|---|---|---|---|
| GET | `/api/favorites/` | Вошедший | Моё избранное. `?type=product` / `service` / `post` |
| POST | `/api/favorites/` | Вошедший | Добавить: `{"content_type": "product", "object_id": 7}` |
| GET | `/api/favorites/{id}/` | Вошедший (своё) | Одна запись |
| DELETE | `/api/favorites/{id}/` | Вошедший (своё) | Убрать из избранного (чужое → `404`) |

Ошибки `400`: «Уже в избранном», «Такого объекта не существует», неверный `content_type`.

---

## 5. Отзывы — `/api/reviews/`

Объект: `{"id": 1, "author": "bob", "author_id": 5, "profile": 1, "profile_name": "Алиса", "rating": 5, "text": "Отлично", "created_at": "...", "updated_at": "..."}`

| Метод | URL | Доступ | Назначение |
|---|---|---|---|
| GET | `/api/reviews/` | Все | Отзывы. `?profile=<id профиля>` |
| POST | `/api/reviews/` | Вошедший | Оставить отзыв: `{"profile": 1, "rating": 5, "text": "..."}` |
| GET | `/api/reviews/{id}/` | Все | Один отзыв |
| PUT, PATCH, DELETE | `/api/reviews/{id}/` | Владелец | Изменить или удалить свой отзыв |

`profile` — это **ID профиля**, а не пользователя. Ошибки `400`: оценка не от 1 до 5, отзыв самому себе, повторный отзыв, попытка перенести отзыв на другой профиль.

---

## 6. Категории — `/api/categories/`

Объект: `{"id": 1, "name": "Сантехника", "products_count": 12, "services_count": 3, "created_at": "..."}`

Список **без пагинации** (обычный массив), отсортирован по названию.

| Метод | URL | Доступ | Назначение |
|---|---|---|---|
| GET | `/api/categories/` | Все | Все категории |
| GET | `/api/categories/{id}/` | Все | Одна категория |
| POST | `/api/categories/` | Админ | Создать: `{"name": "Электрика"}` |
| PUT, PATCH | `/api/categories/{id}/` | Админ | Переименовать |
| DELETE | `/api/categories/{id}/` | Админ | Удалить. Если в категории есть товары или услуги, ответ `400`, и категория остаётся |

---

## 7. Товары — `/api/products/` и услуги — `/api/services/`

Товары и услуги устроены одинаково.

Объект:
```json
{
  "id": 7,
  "owner": "alice",
  "owner_id": 4,
  "category": 1,
  "category_name": "Сантехника",
  "title": "Кран",
  "description": "Хороший кран",
  "price": "50.00",
  "city": "Dushanbe",
  "image": "http://127.0.0.1:8000/media/products/a.png",
  "created_at": "..."
}
```

| Поле при создании | Товар | Услуга |
|---|---|---|
| `category` (ID) | обязательно | обязательно |
| `title` (2–200 символов) | обязательно | обязательно |
| `description` | обязательно | обязательно |
| `price` (≥ 0) | обязательно | необязательно (`null` = «договорная») |
| `city` | по умолчанию `Dushanbe` | по умолчанию `Dushanbe` |
| `image` | необязательно | необязательно |

| Метод | URL | Доступ | Назначение |
|---|---|---|---|
| GET | `/api/products/` | Все | Список товаров |
| GET | `/api/products/{id}/` | Все | Подробно |
| POST | `/api/products/` | Вошедший с `account_type = shop` (или админ) | Создать |
| PUT, PATCH | `/api/products/{id}/` | Владелец / админ | Изменить |
| DELETE | `/api/products/{id}/` | Владелец / админ | Удалить |
| GET, POST, PUT, PATCH, DELETE | `/api/services/...` | То же, но создавать может `account_type = master` | Услуги |

Создание без нужного типа аккаунта → `403` с объяснением.

Параметры списка:

| Параметр | Пример | Описание |
|---|---|---|
| `search` | `?search=кран` | По названию, описанию, городу, названию категории |
| `category` | `?category=1` | ID категории |
| `city` | `?city=dush` | Часть названия города (регистр не важен) |
| `owner` | `?owner=4` | ID владельца |
| `price_min` | `?price_min=10` | Цена от |
| `price_max` | `?price_max=500` | Цена до |
| `ordering` | `?ordering=-price` | `created_at`, `price`, `title` (по умолчанию `-created_at`, новые сверху) |
| `page`, `page_size` | | Пагинация |

Неправильные значения (`?price_min=abc`, `?category=abc`, отрицательная цена) → `400`.

---

## 8. Публикации — `/api/posts/`

Объект:
```json
{
  "id": 3,
  "author": "alice",
  "author_id": 4,
  "title": "Мой пост",
  "description": "Текст",
  "image": null,
  "likes_count": 5,
  "comments_count": 2,
  "is_liked": true,
  "created_at": "...",
  "updated_at": "..."
}
```
`is_liked` показывает, поставил ли лайк текущий пользователь. У анонимного посетителя всегда `false`.

| Метод | URL | Доступ | Назначение |
|---|---|---|---|
| GET | `/api/posts/` | Все | Лента (новые сверху). `?author=<user id>`, `?search=` (название, описание), `?ordering=created_at` |
| GET | `/api/posts/{id}/` | Все | Один пост |
| POST | `/api/posts/` | Вошедший | Создать: `title`, `description`, `image` (необязательно) |
| PUT, PATCH, DELETE | `/api/posts/{id}/` | Владелец / админ | Изменить или удалить |
| POST | `/api/posts/{id}/like/` | Вошедший | Поставить лайк. `201` `{"liked": true, "likes_count": 6}`. Если лайк уже есть, `200` |
| DELETE | `/api/posts/{id}/like/` | Вошедший | Убрать лайк. `204`. Если лайка не было, `404` |

## 9. Лайки — `/api/likes/`

Для фронтенда удобнее `/api/posts/{id}/like/`. Этот адрес оставлен для совместимости.

Объект: `{"id": 1, "user": "bob", "post": 3, "created_at": "..."}`

| Метод | URL | Доступ | Назначение |
|---|---|---|---|
| GET | `/api/likes/` | Все | Список. `?post=<id>` |
| POST | `/api/likes/` | Вошедший | `{"post": 3}`. Повторный лайк → `400` |
| GET | `/api/likes/{id}/` | Все | Один лайк |
| DELETE | `/api/likes/{id}/` | Владелец | Убрать (чужой → `403`) |

Изменять лайк нельзя (`PUT`/`PATCH` → `405`).

## 10. Комментарии — `/api/comments/`

Объект: `{"id": 1, "user": "bob", "user_id": 5, "post": 3, "text": "Круто", "created_at": "...", "updated_at": "..."}`

| Метод | URL | Доступ | Назначение |
|---|---|---|---|
| GET | `/api/comments/` | Все | Комментарии (старые сверху). `?post=<id>` |
| POST | `/api/comments/` | Вошедший | `{"post": 3, "text": "Круто"}` |
| GET | `/api/comments/{id}/` | Все | Один комментарий |
| PUT, PATCH, DELETE | `/api/comments/{id}/` | Владелец / админ | Изменить или удалить |

Пустой текст и перенос комментария к другому посту → `400`.

---

## 11. Чат — `/api/chat/`

Подробно, со всеми событиями WebSocket: **[CHAT.md](CHAT.md)**.

Все адреса доступны только **вошедшим**. Каждый видит только свои переписки: чужая → `404`, сообщение в чужую → `403`.

| Метод | URL | Назначение |
|---|---|---|
| GET | `/api/chat/conversations/` | Мои переписки (сверху — с последним сообщением). В `participants_info` есть `is_online` и `last_seen` |
| POST | `/api/chat/conversations/` | Начать чат: `{"participants": [5]}`. Новая → `201`, существующая → `200` |
| GET | `/api/chat/conversations/{id}/` | Одна переписка |
| POST | `/api/chat/conversations/{id}/read/` | Отметить сообщения собеседника прочитанными (+ `read_receipt` по WebSocket) |
| GET | `/api/chat/messages/?conversation=<id>` | Сообщения (старые сверху, с пагинацией) |
| POST | `/api/chat/messages/` | `{"conversation": 3, "text": "Привет", "client_id": "uuid"}` → `201` (новое) или `200` (такой `client_id` уже был). Сообщение сразу приходит по WebSocket |
| POST | `/api/chat/ws-ticket/` | `{"ticket": "...", "expires_in": 60}` — одноразовый билет для WebSocket. Redis недоступен → `503` |

Сообщение: `{"id", "conversation", "sender", "sender_id", "text", "client_id", "is_read", "created_at"}`. `text` от 1 до 5000 символов.

### WebSocket

```
ws://127.0.0.1:8000/ws/chat/<conversation_id>/?ticket=<билет>
```

От клиента: `message`, `typing`, `typing_stopped`, `read`, `ping`.
От сервера: `message`, `read_receipt`, `typing`, `typing_stopped`, `presence`, `pong`, `error`.
Форматы событий описаны в [CHAT.md](CHAT.md). Нужен запущенный Redis.

---

## 12. Поиск по фото — `/api/search/image/`

Подробно: **[IMAGE_SEARCH.md](IMAGE_SEARCH.md)**.

| Метод | URL | Доступ |
|---|---|---|
| POST | `/api/search/image/` | Все |

Запрос `multipart/form-data`: `image` (JPEG/PNG/WEBP, до 10 MB), `type` (необязательно: `product`, `service`, `post`).

Ответ `200`:
```json
{
  "count": 3,
  "pending": 0,
  "failed": 0,
  "complete": true,
  "results": [
    {"type": "product", "id": 7, "title": "Кран", "description": "Хороший кран",
     "price": "50.00", "city": "Dushanbe",
     "image": "http://127.0.0.1:8000/media/products/a.png", "similarity": 0.9927}
  ]
}
```

- `similarity` — оценка сходства модели CLIP (косинусное сходство, обычно 0.5–1). **Это не вероятность совпадения.**
- `complete: false` — часть фото ещё обрабатывается в фоне (`pending`), и они пока не участвуют в поиске.

Ошибки: `400` (нет фото, не картинка, неверный формат или размер, неверный `type`), `503` (модель CLIP не загружена).

---

## 13. Служебные адреса

| URL | Назначение |
|---|---|
| `/swagger/` | Swagger UI (кнопка **Authorize**: `Bearer <access>`) |
| `/redoc/` | ReDoc |
| `/swagger/?format=openapi` | Схема OpenAPI в JSON |
| `/admin/` | Админка Django |
| `/media/...` | Загруженные картинки (только при `DEBUG=True`) |
