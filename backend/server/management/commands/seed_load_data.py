"""
Тестовые данные для нагрузочного теста (loadtest/locustfile.py).

Запускайте ТОЛЬКО на отдельной базе, не на рабочей:
    DB_NAME=amlife_load python manage.py migrate
    DB_NAME=amlife_load python manage.py seed_load_data

Фото не создаются (без Celery и CLIP), записи добавляются пачками.
"""

import random

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from accounts.models import User
from catalog.models import Category, Product, Service
from posts.models import Like, Post
from profiles.models import Profile

WORDS = (
    'телефон ноутбук кроссовки куртка диван стол стул лампа часы сумка '
    'ремонт доставка уборка маникюр стрижка фото видео сантехник электрик '
    'repair phone shoes jacket table chair watch bag clean design'
).split()
CITIES = ['Dushanbe', 'Khujand', 'Bokhtar', 'Kulob', 'Istaravshan']


def text(n):
    return ' '.join(random.choice(WORDS) for _ in range(n))


class Command(BaseCommand):
    help = 'Заполняет ОТДЕЛЬНУЮ базу тестовыми данными для нагрузочного теста'

    def add_arguments(self, parser):
        parser.add_argument('--products', type=int, default=2000)
        parser.add_argument('--services', type=int, default=500)
        parser.add_argument('--posts', type=int, default=500)
        parser.add_argument('--users', type=int, default=50)

    def handle(self, *args, **options):
        db_name = connection.settings_dict['NAME']
        if 'load' not in db_name and 'test' not in db_name:
            raise CommandError(
                f'База "{db_name}" похожа на рабочую. Запустите с DB_NAME=amlife_load.'
            )
        if Product.objects.exists():
            raise CommandError('В базе уже есть товары — данные уже созданы.')

        random.seed(42)
        with transaction.atomic():
            users = []
            for i in range(options['users']):
                user = User(username=f'load{i}', phone_number=f'+99290{i:07d}')
                user.set_unusable_password()
                users.append(user)
            User.objects.bulk_create(users)
            users = list(User.objects.filter(username__startswith='load'))

            Profile.objects.bulk_create(
                [
                    Profile(
                        user=u, full_name=f'Магазин {u.id}',
                        account_type=random.choice(['shop', 'master', 'customer']),
                        city=random.choice(CITIES),
                    )
                    for u in users
                ],
                ignore_conflicts=True,
            )

            categories = Category.objects.bulk_create(
                [Category(name=name) for name in
                 ['Электроника', 'Одежда', 'Дом', 'Красота', 'Ремонт', 'Авто', 'Дети', 'Спорт']]
            )

            def items(model, count, with_price=True):
                return [
                    model(
                        owner=random.choice(users),
                        category=random.choice(categories),
                        title=text(3).capitalize(),
                        description=text(25),
                        price=random.randint(10, 20000) if with_price else None,
                        city=random.choice(CITIES),
                    )
                    for _ in range(count)
                ]

            Product.objects.bulk_create(items(Product, options['products']), batch_size=1000)
            Service.objects.bulk_create(items(Service, options['services']), batch_size=1000)

            posts = Post.objects.bulk_create(
                [
                    Post(author=random.choice(users), title=text(4), description=text(30))
                    for _ in range(options['posts'])
                ],
                batch_size=1000,
            )
            likes = {
                (random.choice(users).id, random.choice(posts).id)
                for _ in range(options['posts'] * 3)
            }
            Like.objects.bulk_create(
                [Like(user_id=u, post_id=p) for u, p in likes], batch_size=1000
            )

        self.stdout.write(self.style.SUCCESS(
            f'Готово: {len(users)} пользователей, {options["products"]} товаров, '
            f'{options["services"]} услуг, {len(posts)} постов, {len(likes)} лайков'
        ))
