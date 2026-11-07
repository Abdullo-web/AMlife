# Frontend ↔ API: какая страница что вызывает

Все запросы идут через один клиент `frontend/src/api/client.js` (Axios). Адрес задаёт `VITE_API_BASE_URL`, по умолчанию `/api`.
Функции запросов разложены по файлам `frontend/src/api/*.js`. Ниже путь указан без префикса `/api`.

Обозначения: 🔒 — нужен вход (заголовок `Authorization: Bearer <access>`).

---

## Как устроена авторизация

| Шаг | Запрос | Что происходит |
|---|---|---|
| Регистрация | `POST /accounts/register/` `{username, phone_number, password, full_name, account_type}` | Сразу после неё — вход |
| Вход | `POST /accounts/login/` `{username, password}` + заголовок `X-Refresh-Cookie: 1` | Ответ `{access}`. **refresh** сервер кладёт в cookie `refresh_token` (HttpOnly, SameSite=Lax, путь `/api/accounts/`) |
| Текущий пользователь | 🔒 `GET /accounts/me/` | `{id, username, phone_number, email, is_staff, profile}` |
| Открытие сайта / F5 | `POST /accounts/refresh/` (тело пустое, refresh из cookie) | Новый `access`, затем `GET /accounts/me/`. Нет cookie → гость |
| Access истёк | Любой запрос → `401` → `POST /accounts/refresh/` → повтор запроса | Если 401 пришло сразу от нескольких запросов, обновление выполняется один раз. Запросы login и refresh сами не повторяются, поэтому бесконечного цикла нет |
| Refresh истёк | `POST /accounts/refresh/` → `401` | Сервер удаляет cookie, сайт показывает «Сессия истекла. Войдите снова.» и выходит из аккаунта |
| Выход | `POST /accounts/logout/` (refresh из cookie) | Токен попадает в чёрный список, cookie удаляется |

Где хранятся токены:
- `access` — только в памяти страницы (переменная в `client.js`). В `localStorage` его нет.
- `refresh` — только в HttpOnly cookie. JavaScript её не видит, поэтому при XSS её не украсть.

Swagger и другие клиенты без заголовка `X-Refresh-Cookie` получают `refresh` в JSON, как раньше.

---

## Страницы

### Шапка и общие части

| Где | Метод и адрес | Данные |
|---|---|---|
| Значок непрочитанных (раз в 30 с и при переходе) | 🔒 `GET /chat/conversations/?page_size=50` | сумма `unread_count` |
| Сердечки на всех карточках (при входе) | 🔒 `GET /favorites/?page_size=100` | какие объекты уже в избранном |
| Сердечко: добавить | 🔒 `POST /favorites/` | `{content_type: "product"\|"service"\|"post", object_id}` |
| Сердечко: убрать | 🔒 `DELETE /favorites/{id}/` | id записи избранного |

### HomePage `/`

| Запрос | Для чего |
|---|---|
| `GET /categories/` | категории и быстрые ссылки в hero |
| `GET /products/?page_size=8` | «Новые товары» (сортировка по дате) |
| `GET /services/?page_size=6` | «Услуги мастеров» |
| `GET /posts/?page_size=3` | «Лента» |

### CategoriesPage `/categories`
`GET /categories/` → `[{id, name, products_count, services_count}]`, ссылки на `/products?category=` и `/services?category=`.

### ProductsPage `/products` и ServicesPage `/services`

| Запрос | Параметры из адреса страницы |
|---|---|
| `GET /products/` или `GET /services/` | `search`, `category`, `city`, `price_min`, `price_max`, `owner`, `ordering` (`price`, `-price`), `page` |
| `GET /categories/` | список категорий в фильтре |
| `GET /profiles/?account_type=master&page_size=12` | лента мастеров (только ServicesPage) |

Ответ: `{count, next, previous, results}`, по 20 на страницу.

### ProductDetailPage `/products/:id`

| Запрос | Для чего |
|---|---|
| `GET /products/{id}/` | товар |
| `GET /profiles/?user={owner_id}` | карточка продавца |
| `GET /products/?owner={owner_id}&page_size=5` | «Ещё у продавца» |
| `GET /products/?category={category}&page_size=5` | «Похожие» |
| 🔒 `POST /chat/conversations/` `{participants: [owner_id]}` | «Написать продавцу» → `/messages/{id}` |
| 🔒 `DELETE /products/{id}/` | удаление (владелец или администратор) |

### ServiceDetailPage `/services/:id`
`GET /services/{id}/`, `GET /profiles/?user={owner_id}`, `GET /reviews/?profile={id}`, 🔒 `POST /reviews/` `{profile, rating, text}`, `GET /services/?owner=`, 🔒 `POST /chat/conversations/`, 🔒 `DELETE /services/{id}/`.

### CreateProductPage и CreateServicePage `/products/new`, `/products/:id/edit`, `/services/...`

| Запрос | Данные |
|---|---|
| `GET /categories/` | список категорий |
| `GET /products/{id}/` | при редактировании |
| 🔒 `POST /products/` | новый товар |
| 🔒 `PATCH /products/{id}/` | изменения |

Тело: `title`, `category`, `price`, `city`, `description`, `image`.
- Если выбрано фото — `FormData`: браузер сам ставит `multipart/form-data` с boundary.
- Без фото — JSON.
- Пустая цена у услуги отправляется как `null` («по договорённости»).

Форму видят только аккаунты нужного типа (магазин / мастер). Остальным сразу показывается подсказка, потому что backend всё равно ответит 403.

### PostsPage, PostDetailPage, CreatePostPage

| Запрос | Для чего |
|---|---|
| `GET /posts/?page=` (+ `search`, `author`) | лента |
| `GET /posts/{id}/` | публикация (`likes_count`, `comments_count`, `is_liked`) |
| 🔒 `POST /posts/{id}/like/` / 🔒 `DELETE /posts/{id}/like/` | лайк / убрать лайк |
| `GET /comments/?post={id}&page_size=100` | комментарии |
| 🔒 `POST /comments/` `{post, text}` | новый комментарий |
| 🔒 `DELETE /comments/{id}/` | удалить свой комментарий |
| 🔒 `POST /posts/`, 🔒 `PATCH /posts/{id}/` | создание и изменение (FormData, если есть фото) |
| 🔒 `DELETE /posts/{id}/` | удаление |

### SearchPage `/search?q=`
Параллельно: `GET /products/?search=q&page_size=8`, `GET /services/?search=q&page_size=4`, `GET /posts/?search=q&page_size=3`.

### ImageSearchPage `/search/image`
`POST /search/image/` — `FormData` с полями `image` (файл) и `type` (необязательно: `product` / `service` / `post`).
Ответ `{count, pending, failed, complete, results: [{type, id, title, description, price, city, image, similarity}]}`. При `complete: false` страница предлагает повторить поиск.

### LoginPage, RegisterPage
См. «Как устроена авторизация».

### ProfilePage `/profile` (мой) и `/users/:profileId` (чужой)

| Запрос | Для чего |
|---|---|
| 🔒 `GET /profiles/me/` или `GET /profiles/{id}/` | профиль (`rating`, `reviews_count`, `followers_count`) |
| `GET /products/?owner={user}` | вкладка «Товары» |
| `GET /services/?owner={user}` | вкладка «Услуги» |
| `GET /posts/?author={user}` | вкладка «Публикации» |
| `GET /reviews/?profile={id}`, 🔒 `POST /reviews/` | вкладка «Отзывы» |
| 🔒 `GET /follows/?follower={me}&following={user}` | подписан ли я |
| 🔒 `POST /follows/` `{following}` / 🔒 `DELETE /follows/{id}/` | подписаться / отписаться |
| 🔒 `POST /chat/conversations/` | «Написать» |

### EditProfilePage `/profile/edit`
🔒 `PATCH /profiles/me/` `{full_name, bio, city, address, account_type, avatar}` (FormData, если выбран аватар), 🔒 `PATCH /accounts/me/` `{email}`, затем 🔒 `GET /accounts/me/`, чтобы обновить шапку.

### MyListingsPage `/my`
🔒 `GET /products/?owner={me}` / `GET /services/?owner={me}` / `GET /posts/?author={me}` (`page_size=100`), 🔒 `DELETE /{тип}/{id}/`.

### FavoritesPage `/favorites`
🔒 `GET /favorites/?type=&page_size=100` → `{id, content_type, object_id, item: {id, title, price, city, image}}`. Убрать: 🔒 `DELETE /favorites/{id}/`.

### ChatListPage `/messages` и ChatDetailPage `/messages/:id`

| Запрос | Для чего |
|---|---|
| 🔒 `GET /chat/conversations/?page_size=50` | список (раз в 20 с и после нового сообщения) |
| 🔒 `GET /chat/conversations/{id}/` | собеседник: `participants_info` с `is_online`, `last_seen` |
| 🔒 `GET /profiles/?user={id}` | ссылка на профиль собеседника |
| 🔒 `GET /chat/messages/?conversation={id}&page_size=50&page=` | сначала последняя страница, раньше — по кнопке |
| 🔒 `POST /chat/ws-ticket/` | одноразовый билет перед каждым подключением WebSocket |
| `WS /ws/chat/{id}/?ticket=` | сообщения, `typing`, `read`, `presence`, `ping` (см. CHAT.md) |
| 🔒 `POST /chat/messages/` `{conversation, text, client_id}` | запасной путь, если WebSocket не подключён |
| 🔒 `POST /chat/conversations/{id}/read/` | отметка «прочитано», если WebSocket не подключён |

WebSocket (`hooks/useChatSocket.js`):
- одно подключение на открытую переписку, создаётся один раз и закрывается при уходе со страницы;
- `ping` раз в 25 секунд;
- при обрыве переподключается через 1, 2, 4 … 15 секунд, после переподключения догружает пропущенные сообщения;
- адрес: `ws://` при разработке, `wss://` на сайте с HTTPS;
- у каждого сообщения есть `client_id`, поэтому повторная отправка через WebSocket или REST не создаёт дубль.

---

## Обработка ошибок (`frontend/src/utils/errors.js`)

| Код | Что видит пользователь |
|---|---|
| 400 | Ошибки под конкретными полями формы (из ответа DRF) |
| 401 | Автоматическое обновление токена. Если не вышло — «Сессия истекла. Войдите снова.» и страница входа |
| 403 | Сообщение сервера (`detail`) или «Недостаточно прав для этого действия.» |
| 404 | «Ничего не нашлось» и кнопка «На главную» |
| 500 | «Ошибка на сервере. Попробуйте позже.» — без traceback и HTML |
| 503 | «Сервис временно недоступен…» (например, поиск по фото без модели или чат без Redis) |
| Нет сети | «Нет связи с сервером. Проверьте интернет и запущен ли backend.» |

## CORS

При разработке CORS не нужен: Vite пересылает `/api`, `/media` и `/ws` в Django, и для браузера это один сайт.
Для случая, когда frontend и API на разных адресах, в `server/settings.py` разрешены **только** адреса из `CORS_ALLOWED_ORIGINS` (`http://localhost:5173`, `http://127.0.0.1:5173`), с cookie (`CORS_ALLOW_CREDENTIALS = True`) и заголовками `authorization`, `content-type`, `x-refresh-cookie`. Разрешения «для всех доменов» нет.
