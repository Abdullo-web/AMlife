# AMlife — frontend

Сайт площадки на React + Vite. Работает с Django API из корня репозитория (`../`).
Описание API: [`../docs/API_CONTRACT.md`](../docs/API_CONTRACT.md), чат: [`../docs/CHAT.md`](../docs/CHAT.md).

## Запуск

Нужен Node.js 20 или новее (`node --version`).

```bash
# 1. Backend (в корне проекта, в отдельном терминале)
source .venv/bin/activate
python manage.py runserver            # http://127.0.0.1:8000
celery -A server worker -l info --pool=solo   # нужен для поиска по фото, в своём терминале

# 2. Frontend
cd frontend
npm install                           # один раз
npm run dev                           # http://localhost:5173
```

Пока работает `npm run dev`, Vite пересылает запросы `/api`, `/media` и `/ws` в Django (`vite.config.js`). Поэтому frontend и backend выглядят для браузера одним сайтом, и CORS не нужен.

Другие команды:

```bash
npm run build     # сборка для продакшена в папку dist/
npm run preview   # посмотреть собранную версию
```

### Настройки (`.env`)

Скопируйте `.env.example` в `.env`, если нужно поменять значения.

| Переменная | Для чего |
|---|---|
| `BACKEND_URL` | Адрес Django для `npm run dev`. По умолчанию `http://127.0.0.1:8000` |
| `VITE_API_URL` | Только если сайт и API на разных доменах (например, `https://api.example.com`). Пусто — тот же домен |

Название площадки, город и типы аккаунтов меняются в `src/config.js`.

## Структура

```
frontend/
├── index.html              шрифты, favicon, <div id="root">
├── vite.config.js          прокси /api, /media, /ws → Django
├── public/favicon.svg
└── src/
    ├── main.jsx            точка входа, подключение стилей
    ├── App.jsx             провайдеры: роутер, вход, избранное, уведомления
    ├── config.js           название, адрес API, типы аккаунтов, лимиты фото
    ├── api/
    │   ├── client.js       axios + JWT: подставляет токен, обновляет его при 401
    │   └── index.js        все запросы к backend по разделам
    ├── context/
    │   ├── AuthContext     текущий пользователь, вход, регистрация, выход
    │   ├── FavoritesContext что в избранном (сердечки на всех карточках)
    │   └── ToastContext    всплывающие уведомления
    ├── hooks/
    │   ├── useAsync        загрузка данных: data / loading / error / reload
    │   ├── useListing      список с фильтрами и страницами из адреса страницы
    │   ├── useQueryParams  фильтры в адресе (?category=2&page=3)
    │   ├── useChatSocket   WebSocket чата: билет, ping, переподключение
    │   ├── useStartChat    "Написать продавцу" → открыть переписку
    │   ├── useUnreadMessages  значок непрочитанных в шапке
    │   └── useDocumentTitle   заголовок вкладки
    ├── routes/
    │   ├── AppRoutes.jsx   все адреса сайта
    │   └── RequireAuth.jsx страницы только для вошедших
    ├── layouts/            MainLayout (шапка + подвал), AuthLayout (вход/регистрация)
    ├── components/
    │   ├── ui/             Button, Field, ImageInput, Photo, Avatar, Pagination,
    │   │                   ConfirmButton, Feedback (загрузка, пусто, ошибка), Ornament
    │   ├── layout/         Header (+ мобильное меню и нижняя панель), Footer, Logo, SearchBox
    │   ├── cards/          ProductCard, ServiceCard, PostCard, ItemCard, FavoriteButton
    │   ├── chat/           ConversationList, ChatThread
    │   ├── ListingFilters  фильтры каталога (колонка на десктопе, панель на телефоне)
    │   ├── ListingForm     форма товара и услуги
    │   ├── Reviews         отзывы и форма отзыва
    │   └── SellerCard      карточка продавца или мастера
    ├── pages/              по файлу на страницу (см. ниже)
    └── styles/
        ├── tokens.css      дизайн-система: цвета, шрифты, отступы, радиусы, тени
        ├── base.css        сброс стилей, типографика, фокус, reduced motion
        ├── layout.css      контейнер, сетки, раскладки страниц
        ├── ui.css          кнопки, поля, чипы, вкладки, скелетоны, уведомления
        └── pages.css       стили отдельных страниц
```

## Страницы

| Адрес | Страница | Доступ |
|---|---|---|
| `/` | HomePage | все |
| `/categories` | CategoriesPage | все |
| `/products`, `/products/:id` | ProductsPage, ProductDetailPage | все |
| `/services`, `/services/:id` | ServicesPage, ServiceDetailPage | все |
| `/posts`, `/posts/:id` | PostsPage, PostDetailPage | все |
| `/search?q=` | SearchPage | все |
| `/search/image` | ImageSearchPage | все |
| `/login`, `/register` | LoginPage, RegisterPage | гости |
| `/users/:profileId` | ProfilePage (чужой профиль) | все |
| `/profile` | ProfilePage (мой) | вошедшие |
| `/profile/edit` | EditProfilePage | вошедшие |
| `/my` | MyListingsPage | вошедшие |
| `/new` | NewListingPage — что разместить | вошедшие |
| `/products/new`, `/products/:id/edit` | CreateProductPage | магазины |
| `/services/new`, `/services/:id/edit` | CreateServicePage | мастера |
| `/posts/new`, `/posts/:id/edit` | CreatePostPage | вошедшие |
| `/favorites` | FavoritesPage | вошедшие |
| `/messages`, `/messages/:id` | ChatListPage, ChatDetailPage | вошедшие |
| всё остальное | NotFoundPage | все |

Все страницы работают с **настоящим API**. Временных данных в коде нет.

## Дизайн-система

- **Цвета.** Основной — лазурит (`--lapis-*`, бадахшанский камень). Акцент — абрикос (`--apricot-*`), только для избранного, рейтинга и значков. Фон прохладный `--bg`.
- **Шрифты.** *Unbounded* для логотипа, заголовков и цен; *Golos Text* для текста и интерфейса. Оба с кириллицей, подключаются с Google Fonts.
- **Орнамент.** Розетки в духе сюзане (`components/ui/Ornament.jsx`) — единственный декоративный элемент: hero, вход, обложка профиля, фото-заглушки.
- **Размеры.** Шрифты `--text-xs … --text-4xl`, отступы с шагом 4px (`--space-1 … --space-20`), скругления по размеру элемента (`--radius-sm` у мелких, `--radius-xl` у больших блоков).
- **Брейкпоинты:** 480 / 768 / 1024 / 1280 px. До 1024px — мобильная схема: нижняя панель вкладок, выдвижное меню, фильтры в нижней панели, чат на весь экран.
- **Доступность.** Видимый фокус, подписи у полей, `aria-*` у иконок-кнопок. Анимации отключаются при `prefers-reduced-motion`.

## Что нужно добавить в backend

Этих функций в API нет, поэтому на сайте нет и кнопок для них:

| Чего не хватает | Что сейчас на сайте |
|---|---|
| Популярность (просмотры, число добавлений в избранное) | На главной — «Новые товары» по дате, а не «Популярные» |
| Несколько фото у объявления | Одно фото, без галереи |
| Аватар автора у публикаций и комментариев (`author_avatar`) | Инициалы вместо фото |
| Смена пароля и восстановление по SMS | Нет кнопки «Забыли пароль?» |
| Вход по номеру телефона | Вход только по имени пользователя |
| WebSocket для списка переписок | Список чатов и значок непрочитанных обновляются раз в 20–30 секунд |
| Сортировка постов по лайкам | Лента только по дате |
| Отдельные категории для товаров и услуг | Одни и те же категории в обоих разделах |
| Создание категорий в API для обычных пользователей | Категории добавляет администратор в `/admin/` |
