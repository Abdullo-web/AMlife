"""
Демо-наполнение сайта: 22 пользователя (user1 … user22) со своими темами —
телефоны, машины, красота, маникюр, одежда, мебель, ремонт и т.д.
У каждого разный набор: только товары, только услуги, только посты или вперемешку.
Плюс лайки, комментарии, подписки, отзывы и избранное.

    python manage.py seed_demo --reset --yes     # УДАЛИТЬ ВСЁ (всех пользователей и данные) и заполнить заново
    python manage.py seed_demo                   # заполнить, если пользователей user1… ещё нет

Пароль у всех: user123456789. Администратора создайте сами: python manage.py createsuperuser

Фото берутся из demo/photos/<тема>/*.jpg (открытые лицензии, авторы — demo/photos/credits.json).
Если папки нет — рисуется простая картинка с названием.
"""

import io
import random
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.contrib.sessions.models import Session
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont

from accounts.models import User
from catalog.models import Category, ListingComment, ListingDailyView, ListingImage, ListingLike, Product, Service
from chat.models import Conversation
from posts.models import Comment, Like, Post
from profiles.models import Favorite, Follow, Review

PASSWORD = 'user123456789'
PHOTOS_DIR = Path(settings.BASE_DIR) / 'demo' / 'photos'

# Тема пользователя: (ключ папки фото, имя профиля, тип аккаунта, город, категория,
#   сколько товаров/услуг/постов, товары, услуги, посты)
# Товар/услуга: (название, цена, описание). Пост: (заголовок, текст).
THEMES = [
    ('phones', 'Мобайл Центр', 'shop', 'Dushanbe', 'Телефоны', (7, 1, 2), [
        ('iPhone 15, 128 ГБ, чёрный', 9800, 'Новый, запечатан, гарантия магазина 1 год.'),
        ('Samsung Galaxy S24, 256 ГБ', 8900, 'Официальная версия, все цвета в наличии.'),
        ('Xiaomi Redmi Note 13', 2300, 'Отличная камера и батарея на 2 дня. Есть рассрочка.'),
        ('Samsung Galaxy A35', 3200, 'Большой экран, NFC, две SIM-карты.'),
        ('Защитное стекло и чехол', 90, 'Подбор под любую модель, наклеим бесплатно.'),
        ('Беспроводные наушники', 450, 'Шумоподавление, до 30 часов работы.'),
        ('Power bank 20 000 мАч', 250, 'Быстрая зарядка, два USB-порта.'),
    ], [
        ('Ремонт телефонов, замена экрана', 200, 'Замена экрана за 40 минут, гарантия 3 месяца.'),
    ], [
        ('Новая партия смартфонов', 'Привезли новые модели — приходите выбрать свой цвет.'),
        ('Рассрочка без переплат', 'Оформим за 15 минут, нужен только паспорт.'),
    ]),
    ('cars', 'Авто Душанбе', 'shop', 'Dushanbe', 'Авто', (6, 0, 3), [
        ('Toyota Camry 2019', 245000, 'Пробег 78 000 км, один владелец, растаможена.'),
        ('Hyundai Sonata 2020', 210000, 'Газ/бензин, комплектация с камерой и подогревом.'),
        ('Mercedes-Benz E-Class 2016', 290000, 'Полная история обслуживания.'),
        ('Lexus RX 350 2018', 420000, 'Полный привод, кожаный салон, без ДТП.'),
        ('Chevrolet Cobalt 2022', 98000, 'Экономичная, идеальна для такси и города.'),
        ('Kia K5 2021', 230000, 'Как новая, пробег 35 000 км.'),
    ], [], [
        ('Свежие поступления на этой неделе', 'Пять машин из Кореи уже на площадке — звоните.'),
        ('Как проверить машину перед покупкой', 'Смотрите историю, толщину краски и ходовую. Проверим вместе.'),
        ('Обмен с доплатой', 'Принимаем ваш автомобиль в зачёт.'),
    ]),
    ('beauty', 'Салон «Нигина»', 'master', 'Dushanbe', 'Красота', (0, 6, 3), [], [
        ('Женская стрижка и укладка', 120, 'Подбор формы под тип лица.'),
        ('Окрашивание волос', 350, 'Профессиональные краски, тонирование в подарок.'),
        ('Макияж на свадьбу и торжество', 400, 'Стойкий макияж на весь день, выезд к невесте.'),
        ('Наращивание ресниц', 180, 'Классика и 2D, держится 3–4 недели.'),
        ('Коррекция и окрашивание бровей', 80, 'Хной или краской, 30 минут.'),
        ('Уход за лицом', 250, 'Чистка, маска и массаж лица.'),
    ], [
        ('Свободные окна на субботу', 'Есть время на стрижку и макияж — записывайтесь в чате.'),
        ('Свадебный образ: до и после', 'Невеста Мадина — макияж и причёска нашего салона.'),
        ('Скидка 15% студенткам', 'Покажите студенческий билет на ресепшене.'),
    ]),
    ('nails', 'Маникюр у Шахло', 'master', 'Khujand', 'Маникюр и педикюр', (0, 7, 3), [], [
        ('Маникюр с покрытием гель-лаком', 120, 'Стерильные инструменты, более 200 оттенков.'),
        ('Педикюр аппаратный', 160, 'Уход за стопами и покрытие.'),
        ('Наращивание ногтей', 220, 'Любая длина и форма, дизайн в подарок.'),
        ('Дизайн ногтей', 40, 'Стразы, рисунки, втирка — за один ноготь.'),
        ('Снятие гель-лака', 30, 'Бережное снятие без вреда ногтям.'),
        ('Мужской маникюр', 90, 'Аккуратно и без покрытия.'),
        ('SPA-уход для рук', 70, 'Скраб, маска и парафин.'),
    ], [
        ('Осенние оттенки', 'Тёплые бордовые и шоколадные — самые популярные в этом месяце.'),
        ('Как сохранить маникюр дольше', 'Перчатки при уборке и масло для кутикулы каждый день.'),
        ('Запись на неделю открыта', 'Пишите заранее, окна быстро заканчиваются.'),
    ]),
    ('women_clothes', 'Бутик «Гулчехра»', 'shop', 'Dushanbe', 'Одежда', (5, 0, 0), [
        ('Платье из атласа с национальным узором', 480, 'Размеры 42–50, шьём под заказ за 3 дня.'),
        ('Вечернее платье в пол', 650, 'Для свадеб и праздников.'),
        ('Тёплое пальто', 890, 'Шерсть, размеры S–XL.'),
        ('Летний сарафан', 260, 'Хлопок, лёгкий и удобный.'),
        ('Комплект юбка и блузка', 390, 'Для офиса и учёбы.'),
    ], [], []),
    ('men_clothes', 'Street Shop', 'shop', 'Bokhtar', 'Одежда', (4, 0, 4), [
        ('Кроссовки беговые', 520, 'Лёгкие, размеры 39–45.'),
        ('Мужская куртка демисезонная', 720, 'Водоотталкивающая ткань, капюшон.'),
        ('Худи оверсайз', 280, 'Плотный хлопок, 6 цветов.'),
        ('Классические туфли', 450, 'Натуральная кожа.'),
    ], [], [
        ('Новая коллекция кроссовок', 'Свежие модели к осени — уже в магазине.'),
        ('Как подобрать размер обуви', 'Меряйте стопу вечером и добавляйте 0.5 см.'),
        ('Скидки выходного дня', 'Минус 20% на худи в субботу и воскресенье.'),
        ('Образ недели', 'Худи, джинсы и белые кроссовки — классика.'),
    ]),
    ('furniture', 'Мебель Хаус', 'shop', 'Dushanbe', 'Дом и мебель', (3, 4, 3), [
        ('Угловой диван', 4200, 'Раскладной, ящик для белья, ткань на выбор.'),
        ('Обеденный стол и 6 стульев', 3100, 'Массив дерева, доставка бесплатно.'),
        ('Шкаф-купе 2 метра', 2800, 'С зеркалом, сборка включена.'),
    ], [
        ('Сборка мебели', 100, 'Шкафы, кухни, кровати — аккуратно и быстро.'),
        ('Кухня на заказ', 900, 'Замер и дизайн-проект бесплатно, цена за метр.'),
        ('Перетяжка мягкой мебели', 600, 'Диваны и кресла, большой выбор ткани.'),
        ('Доставка и подъём мебели', 80, 'По Душанбе, грузчики.'),
    ], [
        ('Новая кухня для клиента', 'Белый глянец и столешница под камень.'),
        ('Скидка на диваны', '10% на все угловые диваны до конца месяца.'),
        ('Как выбрать диван', 'Обратите внимание на механизм и плотность наполнителя.'),
    ]),
    ('appliances', 'Техно Дом', 'shop', 'Khujand', 'Бытовая техника', (7, 3, 0), [
        ('Холодильник No Frost', 4800, 'Двухкамерный, класс A++.'),
        ('Стиральная машина 7 кг', 3600, 'Инверторный мотор, тихая.'),
        ('Микроволновая печь', 850, 'Гриль, 25 литров.'),
        ('Пылесос беспроводной', 1400, 'До 60 минут работы.'),
        ('Кондиционер 12 000 BTU', 3900, 'Инвертор, тепло/холод.'),
        ('Электрический чайник', 180, 'Стекло, подсветка.'),
        ('Газовая плита 4 конфорки', 2100, 'С духовкой.'),
    ], [
        ('Установка кондиционера', 350, 'Монтаж за один день, гарантия.'),
        ('Подключение стиральной машины', 120, 'Вода и слив, выезд в день заказа.'),
        ('Ремонт холодильников', 200, 'Заправка фреоном, замена мотора.'),
    ], []),
    ('bakery', 'Пекарня «Нон»', 'shop', 'Dushanbe', 'Еда', (6, 0, 2), [
        ('Лепёшка тандырная', 4, 'Горячая, каждое утро с 6:00.'),
        ('Самса с мясом', 8, 'Слоёное тесто, тандыр.'),
        ('Торт «Наполеон»', 160, 'На заказ, 2 кг.'),
        ('Сладкие булочки, набор 6 шт.', 30, 'С кунжутом и изюмом.'),
        ('Хлеб на закваске', 15, 'Без дрожжей.'),
        ('Печенье домашнее, 1 кг', 60, 'К чаю, разные виды.'),
    ], [], [
        ('Горячая самса с 7 утра', 'Приходите на завтрак!'),
        ('Принимаем заказы на торты', 'Свадьбы, дни рождения — за 2 дня.'),
    ]),
    ('flowers', 'Цветы «Лола»', 'shop', 'Dushanbe', 'Цветы и подарки', (5, 1, 2), [
        ('Букет из 25 роз', 450, 'Красные или белые, упаковка в подарок.'),
        ('Букет тюльпанов', 220, 'Весенний микс.'),
        ('Корзина с цветами', 600, 'Для юбилея и свадьбы.'),
        ('Комнатные растения', 90, 'Фикусы, монстеры, орхидеи.'),
        ('Шары с гелием, 10 шт.', 120, 'Любые цвета и надписи.'),
    ], [
        ('Оформление свадьбы цветами', 2500, 'Зал, стол молодожёнов и арка.'),
    ], [
        ('Доставка за 1 час', 'Привезём букет по Душанбе быстро.'),
        ('Букет недели', 'Пионовидные розы и эвкалипт.'),
    ]),
    ('kids', 'Детский мир', 'shop', 'Kulob', 'Детям', (6, 0, 0), [
        ('Конструктор 500 деталей', 180, 'Развивает моторику, от 6 лет.'),
        ('Детская коляска 3 в 1', 2200, 'Люлька, прогулочный блок и автокресло.'),
        ('Мягкая игрушка мишка', 70, '60 см, гипоаллергенная.'),
        ('Детский велосипед', 650, 'Для 4–7 лет, боковые колёса.'),
        ('Развивающий коврик', 160, 'С игрушками и музыкой.'),
        ('Школьный рюкзак', 220, 'Ортопедическая спинка.'),
    ], [], []),
    ('fitness', 'Тренер Фарход', 'master', 'Dushanbe', 'Спорт', (0, 5, 3), [
        ('Персональная тренировка', 100, 'План под вашу цель: похудение или масса.'),
        ('Программа питания', 150, 'Рацион на месяц из обычных продуктов.'),
        ('Групповые тренировки', 250, 'Абонемент на месяц, 12 занятий.'),
        ('Онлайн-ведение', 300, 'Тренировки и отчёты в чате.'),
        ('Растяжка и йога', 80, 'Для начинающих.'),
    ], [], [
        ('Результат клиента за 3 месяца', 'Минус 12 кг и отличная форма.'),
        ('5 упражнений дома', 'Приседания, отжимания, планка, выпады, берпи.'),
        ('Набор в группу', 'Старт в понедельник, осталось 4 места.'),
    ]),
    ('renovation', 'Ремонт Про', 'master', 'Dushanbe', 'Ремонт', (0, 6, 2), [
        ('Ремонт квартир под ключ', 150, 'Цена за м². Смета бесплатно.'),
        ('Укладка плитки', 60, 'Цена за м², ванные и кухни.'),
        ('Штукатурка и покраска стен', 35, 'Цена за м².'),
        ('Натяжные потолки', 70, 'Цена за м², монтаж за день.'),
        ('Электромонтаж', 50, 'Цена за точку.'),
        ('Укладка ламината', 30, 'Цена за м².'),
    ], [], [
        ('До и после: кухня', 'Закончили за 12 дней.'),
        ('Бесплатный выезд на замер', 'Звоните, приедем в удобное время.'),
    ]),
    ('plumbing', 'Сантехник Бахтиёр', 'master', 'Khujand', 'Ремонт', (0, 5, 0), [
        ('Вызов сантехника за 1 час', 80, 'Устранение протечек.'),
        ('Установка смесителя', 60, 'Со своим инструментом.'),
        ('Установка бойлера', 150, 'Подключение и проверка.'),
        ('Прочистка канализации', 100, 'Профессиональный трос.'),
        ('Замена труб', 200, 'Пластик и металл.'),
    ], [], []),
    ('cleaning', 'Чистый дом', 'master', 'Dushanbe', 'Уборка', (0, 4, 1), [
        ('Генеральная уборка квартиры', 400, 'Окна, кухня, санузлы.'),
        ('Уборка после ремонта', 600, 'Вынос мусора включён.'),
        ('Химчистка дивана', 250, 'Выезд к вам домой.'),
        ('Мойка окон', 20, 'Цена за окно.'),
    ], [], [
        ('Скидка 10% на первую уборку', 'Напишите «первый раз» в чате.'),
    ]),
    ('barber', 'Barber Shop 777', 'master', 'Dushanbe', 'Красота', (0, 5, 3), [
        ('Мужская стрижка', 60, 'Классика и фейд.'),
        ('Стрижка бороды', 40, 'Оформление и уход.'),
        ('Стрижка + борода', 90, 'Комплекс со скидкой.'),
        ('Детская стрижка', 40, 'До 12 лет.'),
        ('Королевское бритьё', 70, 'Горячее полотенце и опасная бритва.'),
    ], [], [
        ('Фейд недели', 'Плавный переход и чёткий контур.'),
        ('Работаем до 22:00', 'Без выходных.'),
        ('Приведи друга — скидка 20%', 'Обоим на следующую стрижку.'),
    ]),
    ('photo', 'Фотограф Сухроб', 'master', 'Dushanbe', 'Фото и видео', (2, 4, 4), [
        ('Фотоаппарат Canon EOS 250D', 5200, 'Пробег 8 000 кадров, объектив китовый.'),
        ('Объектив 50 мм f/1.8', 1200, 'Для портретов.'),
    ], [
        ('Свадебная фотосъёмка', 2000, 'Весь день, 500+ фото.'),
        ('Портретная съёмка', 300, '1 час, 30 фото в обработке.'),
        ('Видеосъёмка мероприятий', 1500, 'Монтаж клипа включён.'),
        ('Предметная съёмка для магазинов', 20, 'Цена за фото.'),
    ], [
        ('Осенняя фотосессия в горах', 'Варзоб, золотые деревья — записывайтесь.'),
        ('Из последней свадьбы', 'Красивая пара и много эмоций.'),
        ('Советы: как позировать', 'Расслабьтесь и смотрите чуть выше камеры.'),
        ('Свободные даты на ноябрь', 'Осталось 3 субботы.'),
    ]),
    ('english', 'Учитель Мадина', 'master', 'Dushanbe', 'Обучение', (0, 3, 2), [
        ('Английский язык для начинающих', 400, 'Месяц, 12 занятий.'),
        ('Подготовка к IELTS', 600, 'Месяц, пробные тесты.'),
        ('Разговорный клуб', 150, 'Месяц, 8 встреч.'),
    ], [], [
        ('Набор в группы', 'Старт 1-го числа, утро и вечер.'),
        ('Слово дня: opportunity', 'Возможность. Пример: This is a great opportunity.'),
    ]),
    ('autoservice', 'Автосервис «Мотор»', 'master', 'Bokhtar', 'Авто', (2, 6, 1), [
        ('Моторное масло 5W-30, 4 л', 280, 'Оригинал.'),
        ('Аккумулятор 60 Ач', 750, 'Гарантия 1 год.'),
    ], [
        ('Замена масла', 50, 'Работа, масло отдельно.'),
        ('Компьютерная диагностика', 80, 'Ошибки и рекомендации.'),
        ('Ремонт ходовой', 200, 'Подвеска и рулевое.'),
        ('Шиномонтаж', 60, 'Балансировка включена.'),
        ('Ремонт двигателя', 1500, 'Капитальный и частичный.'),
        ('Заправка кондиционера', 120, 'Проверка на утечки.'),
    ], [
        ('Подготовка к зиме', 'Проверьте аккумулятор и антифриз — сделаем за 30 минут.'),
    ]),
    ('jewelry', 'Ювелир «Тилло»', 'shop', 'Dushanbe', 'Украшения', (6, 0, 2), [
        ('Золотое кольцо с камнем', 2400, '585 проба.'),
        ('Серьги золотые', 1800, 'Классический дизайн.'),
        ('Серебряная цепочка', 320, '925 проба, 50 см.'),
        ('Обручальные кольца, пара', 3900, 'Гравировка в подарок.'),
        ('Браслет с национальным орнаментом', 950, 'Ручная работа.'),
        ('Часы женские', 1200, 'Позолота, японский механизм.'),
    ], [], [
        ('Новая коллекция к свадебному сезону', 'Комплекты для невест.'),
        ('Гравировка бесплатно', 'При покупке обручальных колец.'),
    ]),
    ('travel', 'Дилшод', 'customer', 'Dushanbe', None, (0, 0, 5), [], [], [
        ('Искандеркуль утром', 'Тишина и бирюзовая вода — лучшее место для выходных.'),
        ('Дорога на Памир', 'Самая красивая трасса, которую я видел.'),
        ('Семь озёр', 'Каждое озеро своего цвета. Советую!'),
        ('Варзоб осенью', 'Час от города — и уже горы.'),
        ('Хорог', 'Ботанический сад и вкусный чай.'),
    ]),
    ('food', 'Зарина', 'customer', 'Khujand', None, (0, 0, 6), [], [], [
        ('Мой плов по-ходжентски', 'Секрет — в зирре и терпении.'),
        ('Курутоб дома', 'Фатир, курут и свежие овощи.'),
        ('Шашлык на выходных', 'Маринад: лук, зира, немного уксуса.'),
        ('Самбуса из тандыра', 'Попробовала испечь сама — получилось!'),
        ('Чай с чак-чаком', 'Лучший вечер с семьёй.'),
        ('Лагман', 'Тянула лапшу руками первый раз.'),
    ]),
]

COMMENTS = [
    'Отлично!', 'Сколько стоит доставка?', 'Очень красиво 👍', 'А есть другой цвет?',
    'Спасибо, полезно', 'Где вы находитесь?', 'Супер!', 'Можно в рассрочку?',
    'Записался 🙂', 'Класс!', 'Цена актуальна?', 'Рекомендую!',
]
LISTING_COMMENTS = [
    'Есть в наличии?', 'Сколько стоит доставка?', 'Можно в рассрочку?', 'Цена окончательная?',
    'Где вы находитесь?', 'Можно записаться на завтра?', 'Беру! Написал в чат', 'Отличное качество, рекомендую',
]
REVIEWS = [
    (5, 'Всё отлично, рекомендую!'), (5, 'Быстро и качественно.'), (4, 'Хорошо, но пришлось подождать.'),
    (5, 'Очень вежливые, буду обращаться ещё.'), (4, 'Цена соответствует качеству.'), (5, 'Лучшие в городе!'),
]


def drawn_photo(title):
    """Запасная картинка, если нет фото: градиент и название."""
    image = Image.new('RGB', (1200, 900), '#2b3a67')
    draw = ImageDraw.Draw(image)
    for y in range(900):
        draw.line([(0, y), (1200, y)], fill=(43 - y // 40, 58 - y // 30, 103 - y // 20))
    font = ImageFont.load_default(size=56)
    draw.text((600, 450), title[:40], font=font, fill='white', anchor='mm')
    buffer = io.BytesIO()
    image.save(buffer, 'JPEG', quality=85)
    return buffer.getvalue()


def add_listing_social(users, listings, rnd):
    """Лайки и комментарии к товарам и услугам (вопросы покупателей и ответы продавцов)."""
    for item in listings:
        content_type = ContentType.objects.get_for_model(item)
        others = [u for u in users if u.id != item.owner_id]
        ListingLike.objects.bulk_create(
            [ListingLike(user=u, content_type=content_type, object_id=item.id) for u in rnd.sample(others, rnd.randint(0, 8))],
            ignore_conflicts=True,
        )
        for author in rnd.sample(others, rnd.randint(0, 2)):
            ListingComment.objects.create(user=author, content_type=content_type, object_id=item.id, text=rnd.choice(LISTING_COMMENTS))
            if rnd.random() < 0.6:
                ListingComment.objects.create(user_id=item.owner_id, content_type=content_type, object_id=item.id,
                                              text=rnd.choice(['Да, есть!', 'Напишите в чат — ответим', 'Да, конечно', 'Доставка бесплатно по городу']))


def add_daily_views(listings, rnd):
    """Раскладывает просмотры объявлений по дням за месяц — для графика в статистике."""
    today = timezone.localdate()
    rows = []
    for item in listings:
        item.refresh_from_db(fields=['views_count'])
        weights = [rnd.random() * (1 + day / 15) for day in range(30)]
        total = sum(weights)
        for day, weight in enumerate(weights):
            views = round(item.views_count * weight / total)
            if views:
                rows.append(ListingDailyView(
                    content_type=ContentType.objects.get_for_model(item), object_id=item.id,
                    owner_id=item.owner_id, date=today - timedelta(days=29 - day), views=views,
                ))
    ListingDailyView.objects.bulk_create(rows)


def make_banner(key):
    """Баннер 1500×500 из фото темы (середина кадра)."""
    files = sorted((PHOTOS_DIR / key).glob('*.jpg')) if (PHOTOS_DIR / key).exists() else []
    if not files:
        return None
    image = Image.open(files[-1]).convert('RGB')
    height = min(image.height, image.width // 3)
    top = (image.height - height) // 2
    image = image.crop((0, top, image.width, top + height)).resize((1500, 500))
    buffer = io.BytesIO()
    image.save(buffer, 'JPEG', quality=82)
    return ContentFile(buffer.getvalue(), name=f'demo_banner_{key}.jpg')


STORY_CAPTIONS = ['Новинки уже в продаже!', 'Скидки до конца недели 🔥', 'Сегодня работаем до 21:00',
                  'Свежее поступление', 'Как мы работаем ✨', 'Запись открыта на завтра']


def add_stories(users, rnd):
    """1–3 сторис у части продавцов (живут 24 часа, как настоящие)."""
    from stories.models import Story
    sellers = [u for u in users if u.profile.account_type != 'customer']
    for index, user in enumerate(rnd.sample(sellers, min(10, len(sellers)))):
        key = THEMES[int(user.username[4:]) - 1][0]
        photos = Photos(key, rnd)
        for n in range(rnd.randint(1, 3)):
            Story.objects.create(author=user, caption=rnd.choice(STORY_CAPTIONS),
                                 image=photos.next(f'demo_story_{key}_{n}', user.username))


def add_gallery(item, photos, rnd, key):
    """1–3 дополнительных фото к объявлению (галерея)."""
    content_type = ContentType.objects.get_for_model(item)
    for n in range(rnd.randint(1, 3)):
        ListingImage.objects.create(
            content_type=content_type, object_id=item.id, position=n + 1,
            image=photos.next(f'demo_{key}_g{item.id}_{n}', item.title),
        )


class Photos:
    """Фото темы по очереди; закончились — начинаем сначала."""

    def __init__(self, key, rnd):
        files = sorted((PHOTOS_DIR / key).glob('*.jpg')) if (PHOTOS_DIR / key).exists() else []
        rnd.shuffle(files)
        self.files, self.index = files, 0

    def next(self, name, title):
        if self.files:
            data = self.files[self.index % len(self.files)].read_bytes()
            self.index += 1
        else:
            data = drawn_photo(title)
        return ContentFile(data, name=f'{name}.jpg')


class Command(BaseCommand):
    help = 'Демо-наполнение: user1…user22 с товарами, услугами, постами и фото'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Сначала удалить ВСЕХ пользователей и все данные')
        parser.add_argument('--yes', action='store_true', help='Подтверждение для --reset')

    def handle(self, *args, **options):
        if options['reset']:
            if not options['yes']:
                raise CommandError('--reset удаляет ВСЕХ пользователей и все данные. Добавьте --yes, если уверены.')
            self.reset()
        elif User.objects.filter(username='user1').exists():
            raise CommandError('user1 уже есть. Чтобы начать заново: python manage.py seed_demo --reset --yes')

        rnd = random.Random(2026)
        now = timezone.now()

        def some_time_ago():
            return now - timedelta(days=rnd.randint(0, 30), hours=rnd.randint(0, 23), minutes=rnd.randint(0, 59))

        with transaction.atomic():
            users, products, services, posts = [], [], [], []
            for i, (key, full_name, account_type, city, category_name, plan, theme_products, theme_services, theme_posts) in enumerate(THEMES, start=1):
                user = User.objects.create_user(
                    username=f'user{i}', password=PASSWORD, phone_number=f'+99290{i:07d}',
                )
                profile = user.profile
                profile.full_name = full_name
                profile.account_type = account_type
                profile.city = city
                profile.bio = f'{full_name}. {city}. Пишите в чат — ответим быстро.'
                if account_type != 'customer':
                    banner = make_banner(key)
                    if banner:
                        profile.banner = banner
                profile.save()
                users.append(user)

                category = Category.objects.get_or_create(name=category_name)[0] if category_name else None
                photos = Photos(key, rnd)
                n_products, n_services, n_posts = plan
                self.stdout.write(f'  user{i}: {full_name} — товаров {n_products}, услуг {n_services}, постов {n_posts}')

                for j, (title, price, text) in enumerate(theme_products[:n_products]):
                    products.append(Product.objects.create(
                        owner=user, category=category, title=title, description=text, price=price,
                        city=city, image=photos.next(f'demo_{key}_p{j}', title),
                    ))
                    add_gallery(products[-1], photos, rnd, key)
                for j, (title, price, text) in enumerate(theme_services[:n_services]):
                    services.append(Service.objects.create(
                        owner=user, category=category, title=title, description=text, price=price,
                        city=city, image=photos.next(f'demo_{key}_s{j}', title),
                    ))
                    add_gallery(services[-1], photos, rnd, key)
                for j, (title, text) in enumerate(theme_posts[:n_posts]):
                    posts.append(Post.objects.create(
                        author=user, title=title, description=text,
                        image=photos.next(f'demo_{key}_post{j}', title),
                    ))

            # Разные даты за последний месяц — лента выглядит живой
            for model, objects in ((Product, products), (Service, services), (Post, posts)):
                for obj in objects:
                    fields = {'created_at': some_time_ago()}
                    if model is not Post:
                        # Немногие объявления очень популярны, большинство — средне
                        fields['views_count'] = int(rnd.paretovariate(1.3) * 15)
                    model.objects.filter(pk=obj.pk).update(**fields)

            add_daily_views(products + services, rnd)
            add_stories(users, rnd)

            # Мастерам — расписание для онлайн-записи: пн–сб 9:00–18:00, сеанс 60 минут
            from datetime import time as clock
            from bookings.models import BookingSettings, WorkingHours
            for master in [u for u in users if u.profile.account_type == 'master']:
                BookingSettings.objects.get_or_create(master=master)
                WorkingHours.objects.bulk_create(
                    [WorkingHours(master=master, weekday=day, start=clock(9), end=clock(18)) for day in range(6)]
                )

            sellers = [u for u in users if u.profile.account_type != 'customer']
            # Часть продавцов — проверенные (значок ✔)
            for seller in sellers[::3]:
                seller.profile.is_verified = True
                seller.profile.verified_at = now
                seller.profile.save(update_fields=['is_verified', 'verified_at'])

            for post in posts:
                for fan in rnd.sample([u for u in users if u != post.author], rnd.randint(2, 9)):
                    Like.objects.create(user=fan, post=post)
                for author in rnd.sample([u for u in users if u != post.author], rnd.randint(0, 3)):
                    Comment.objects.create(user=author, post=post, text=rnd.choice(COMMENTS))

            for user in users:
                for other in rnd.sample([u for u in users if u != user], rnd.randint(3, 8)):
                    Follow.objects.create(follower=user, following=other)

            for seller in sellers:
                for author in rnd.sample([u for u in users if u != seller], rnd.randint(1, 5)):
                    rating, text = rnd.choice(REVIEWS)
                    Review.objects.create(author=author, profile=seller.profile, rating=rating, text=text)

            add_listing_social(users, products + services, rnd)

            product_type = ContentType.objects.get_for_model(Product)
            service_type = ContentType.objects.get_for_model(Service)
            for user in users:
                for item in rnd.sample(products, rnd.randint(0, 4)) + rnd.sample(services, rnd.randint(0, 2)):
                    if item.owner_id != user.id:
                        Favorite.objects.get_or_create(
                            user=user, object_id=item.id,
                            content_type=product_type if isinstance(item, Product) else service_type,
                        )

        self.stdout.write(self.style.SUCCESS(
            f'\nГотово: {len(users)} пользователей (user1 … user{len(users)}), {len(products)} товаров, '
            f'{len(services)} услуг, {len(posts)} постов, лайки, комментарии, подписки, отзывы, избранное.\n'
            f'Пароль у всех: {PASSWORD}\n'
            f'Администратор: python manage.py createsuperuser'
        ))

    def reset(self):
        self.stdout.write(self.style.WARNING('Удаляю всех пользователей и все данные...'))
        with transaction.atomic():
            counts = {
                'чатов': Conversation.objects.all().delete()[0],
                'постов (с лайками и комментариями)': Post.objects.all().delete()[0],
                'товаров': Product.objects.all().delete()[0],
                'услуг': Service.objects.all().delete()[0],
                'категорий': Category.objects.all().delete()[0],
                'пользователей (с профилями, отзывами, подписками)': User.objects.all().delete()[0],
            }
            Session.objects.all().delete()
        for name, count in counts.items():
            self.stdout.write(f'  удалено {name}: {count}')

        # Файлы фото из media (папки товаров, услуг, постов, аватаров)
        removed = 0
        for folder in ('products', 'services', 'posts', 'avatars', 'gallery', 'banners', 'stories'):
            path = Path(settings.MEDIA_ROOT) / folder
            if path.is_dir():
                for file in path.iterdir():
                    if file.is_file():
                        file.unlink()
                        removed += 1
        self.stdout.write(f'  удалено файлов фото: {removed}')
