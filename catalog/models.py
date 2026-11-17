from django.db import models, transaction
from django.conf import settings
from django.contrib.contenttypes.fields import GenericRelation
from django.core.validators import MinValueValidator


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class ImageEmbeddingModel(models.Model):
    """
    Общая часть для Product, Service и Post: вектор картинки для поиска по фото.

    Когда картинка появляется или меняется, старый вектор сбрасывается,
    статус становится 'pending', и Celery в фоне считает новый вектор.
    В модели-наследнике должно быть поле image.
    """

    EMBEDDING_NONE = 'none'          # фото нет
    EMBEDDING_PENDING = 'pending'    # фото есть, вектор ещё считается
    EMBEDDING_READY = 'ready'        # вектор готов, объект участвует в поиске
    EMBEDDING_FAILED = 'failed'      # фото не удалось обработать

    EMBEDDING_STATUSES = [
        (EMBEDDING_NONE, 'Нет фото'),
        (EMBEDDING_PENDING, 'Обрабатывается'),
        (EMBEDDING_READY, 'Готово'),
        (EMBEDDING_FAILED, 'Ошибка'),
    ]

    image_embedding = models.JSONField(
        null=True,
        blank=True,
        editable=False
    )
    embedding_status = models.CharField(
        max_length=10,
        choices=EMBEDDING_STATUSES,
        default=EMBEDDING_NONE,
        editable=False,
        db_index=True
    )

    class Meta:
        abstract = True

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        # Запоминаем, какое фото было в базе, чтобы заметить замену.
        # Если image не загружали (.only/.defer), сравнивать не с чем.
        if 'image' in instance.__dict__:
            instance._saved_image_name = instance.__dict__['image'] or ''
        return instance

    def save(self, *args, **kwargs):
        current_image = self.image.name if self.image else ''
        saved_image = getattr(self, '_saved_image_name', None)
        update_fields = kwargs.get('update_fields')

        is_new = self._state.adding
        image_may_change = update_fields is None or 'image' in update_fields
        image_changed = image_may_change and (is_new or (
            saved_image is not None and saved_image != current_image
        ))

        if image_changed:
            self.image_embedding = None
            self.embedding_status = (
                self.EMBEDDING_PENDING if current_image else self.EMBEDDING_NONE
            )
            if update_fields is not None:
                kwargs['update_fields'] = set(update_fields) | {
                    'image_embedding', 'embedding_status'
                }

        super().save(*args, **kwargs)
        self._saved_image_name = self.image.name if self.image else ''

        if image_changed and current_image:
            # Задачу отправляем только после успешного сохранения в базу
            from .tasks import schedule_embedding
            transaction.on_commit(lambda: schedule_embedding(self))


class Service(ImageEmbeddingModel):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='services'
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='services'
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)]
    )
    city = models.CharField(max_length=100, default='Dushanbe')
    image = models.ImageField(
        upload_to='services/',
        blank=True,
        null=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    # Сколько раз открывали карточку (один посетитель — не чаще раза в час)
    views_count = models.PositiveIntegerField('просмотры', default=0, editable=False)

    # Не поле в базе: при удалении услуги удаляются и записи в избранном
    favorites = GenericRelation('profiles.Favorite')
    # и лайки с комментариями
    likes = GenericRelation('catalog.ListingLike')
    comments = GenericRelation('catalog.ListingComment')
    # дополнительные фото (галерея)
    gallery = GenericRelation('catalog.ListingImage')

    class Meta:
        # Индексы под списки: новые сверху, фильтр по категории / владельцу, сортировка по цене
        indexes = [
            models.Index(fields=['-created_at'], name='service_created_idx'),
            models.Index(fields=['category', '-created_at'], name='service_category_created_idx'),
            models.Index(fields=['owner', '-created_at'], name='service_owner_created_idx'),
            models.Index(fields=['price'], name='service_price_idx'),
            models.Index(fields=['-views_count'], name='service_views_idx'),  # «Популярное»
        ]

    def __str__(self):
        return self.title


class Product(ImageEmbeddingModel):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='products'
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='products'
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)]
    )
    city = models.CharField(max_length=100, default='Dushanbe')
    image = models.ImageField(
        upload_to='products/',
        blank=True,
        null=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    # Сколько раз открывали карточку (один посетитель — не чаще раза в час)
    views_count = models.PositiveIntegerField('просмотры', default=0, editable=False)

    # Продано: товар не виден в каталоге и поиске, но не удаляется
    is_sold = models.BooleanField('продано', default=False)
    sold_at = models.DateTimeField(null=True, blank=True, editable=False)

    # Не поле в базе: при удалении товара удаляются и записи в избранном
    favorites = GenericRelation('profiles.Favorite')
    # и лайки с комментариями
    likes = GenericRelation('catalog.ListingLike')
    comments = GenericRelation('catalog.ListingComment')
    # дополнительные фото (галерея)
    gallery = GenericRelation('catalog.ListingImage')

    class Meta:
        # Индексы под списки: новые сверху, фильтр по категории / владельцу, сортировка по цене
        indexes = [
            models.Index(fields=['-created_at'], name='product_created_idx'),
            models.Index(fields=['category', '-created_at'], name='product_category_created_idx'),
            models.Index(fields=['owner', '-created_at'], name='product_owner_created_idx'),
            models.Index(fields=['price'], name='product_price_idx'),
            models.Index(fields=['-views_count'], name='product_views_idx'),  # «Популярное»
            # каталог: только не проданные, новые сверху
            models.Index(fields=['is_sold', '-created_at'], name='product_sold_created_idx'),
        ]

    def __str__(self):
        return self.title


class ListingLike(models.Model):
    """Лайк товара или услуги (у постов — свой posts.Like)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='listing_likes')
    content_type = models.ForeignKey('contenttypes.ContentType', on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'content_type', 'object_id'], name='unique_listing_like'),
        ]
        indexes = [
            models.Index(fields=['content_type', 'object_id'], name='listing_like_object_idx'),
        ]


class ListingComment(models.Model):
    """Комментарий к товару или услуге."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='listing_comments')
    content_type = models.ForeignKey('contenttypes.ContentType', on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['content_type', 'object_id', 'created_at'], name='listing_comment_object_idx'),
        ]

    def __str__(self):
        return f'{self.user} — {self.text[:30]}'


MAX_EXTRA_IMAGES = 9  # плюс главное фото — всего до 10


class ListingImage(models.Model):
    """
    Дополнительное фото товара или услуги (галерея).
    Главное фото — поле image у самого объявления: оно на карточке и в поиске по фото.
    """

    content_type = models.ForeignKey('contenttypes.ContentType', on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    image = models.ImageField(upload_to='gallery/')
    position = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['position', 'id']
        indexes = [
            models.Index(fields=['content_type', 'object_id', 'position'], name='listing_image_object_idx'),
        ]


class ListingDailyView(models.Model):
    """Просмотры объявления за день — для статистики продавца (график по дням)."""

    content_type = models.ForeignKey('contenttypes.ContentType', on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    date = models.DateField()
    views = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['content_type', 'object_id', 'date'], name='unique_listing_day'),
        ]
        indexes = [
            models.Index(fields=['owner', 'date'], name='listing_day_owner_idx'),
        ]


MAX_SAVED_SEARCHES = 20


def money(value):
    """3000.00 -> «3 000», 99.50 -> «99.50»."""
    if value == value.to_integral():
        return f'{value:,.0f}'.replace(',', ' ')
    return f'{value:,.2f}'.replace(',', ' ')


class SavedSearch(models.Model):
    """
    Сохранённый поиск: «сообщить, когда появится iPhone до 5000».
    Новое подходящее объявление -> уведомление (catalog/saved_search.py).
    """

    KINDS = [('product', 'Товары'), ('service', 'Услуги')]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='saved_searches')
    kind = models.CharField(max_length=10, choices=KINDS, default='product')
    query = models.CharField('слова', max_length=100, blank=True)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, null=True, blank=True, related_name='+')
    city = models.CharField(max_length=100, blank=True)
    price_min = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    price_max = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['kind', 'category'], name='saved_search_kind_idx'),
        ]

    def __str__(self):
        return f'{self.user}: {self.label()}'

    def label(self):
        """Короткое описание для уведомления: «iphone · до 5000 · Dushanbe»."""
        parts = [self.query or ('все товары' if self.kind == 'product' else 'все услуги')]
        if self.category_id:
            parts.append(self.category.name)
        if self.price_min is not None and self.price_max is not None:
            parts.append(f'{money(self.price_min)}–{money(self.price_max)} сом.')
        elif self.price_max is not None:
            parts.append(f'до {money(self.price_max)} сом.')
        elif self.price_min is not None:
            parts.append(f'от {money(self.price_min)} сом.')
        if self.city:
            parts.append(self.city)
        return ' · '.join(parts)

    def matches(self, item):
        """Подходит ли объявление под этот поиск (категория и цена уже отобраны запросом)."""
        if self.city and self.city.lower() not in (item.city or '').lower():
            return False
        text = f'{item.title} {item.description}'.lower()
        return all(word in text for word in self.query.lower().split())


class RecentView(models.Model):
    """Что пользователь недавно открывал — для «Вам может понравиться». Хранится до 50 последних."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='recent_views')
    content_type = models.ForeignKey('contenttypes.ContentType', on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    viewed_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'content_type', 'object_id'], name='unique_recent_view'),
        ]
        indexes = [models.Index(fields=['user', '-viewed_at'], name='recent_view_user_idx')]
