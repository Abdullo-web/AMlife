"""
Уведомления о новых объявлениях по сохранённым поискам и о снижении цены.

Новое объявление -> Celery-задача ищет подходящие поиски. Если Celery
недоступен, проверка выполняется сразу (уведомление не теряется).
"""

import logging
from decimal import Decimal

from celery import shared_task
from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.db.models import Q

logger = logging.getLogger(__name__)


def matching_searches(item):
    from .models import SavedSearch

    kind = item._meta.model_name  # 'product' или 'service'
    searches = (
        SavedSearch.objects.filter(kind=kind)
        .exclude(user_id=item.owner_id)
        .filter(Q(category__isnull=True) | Q(category_id=item.category_id))
        .select_related('user', 'category')
    )
    if item.price is None:
        searches = searches.filter(price_min__isnull=True, price_max__isnull=True)
    else:
        searches = searches.filter(
            Q(price_min__isnull=True) | Q(price_min__lte=item.price),
            Q(price_max__isnull=True) | Q(price_max__gte=item.price),
        )
    return [search for search in searches if search.matches(item)]


def notify_saved_searches(model_label, object_id):
    from notifications.models import Notification
    from notifications.services import notify

    item = apps.get_model(model_label).objects.filter(pk=object_id).select_related('owner').first()
    if item is None or getattr(item, 'is_sold', False):
        return 0
    path = '/products' if item._meta.model_name == 'product' else '/services'
    notified = set()
    for search in matching_searches(item):
        if search.user_id in notified:
            continue  # несколько подходящих поисков у одного человека — одно уведомление
        notified.add(search.user_id)
        notify(
            search.user, item.owner, Notification.SAVED_SEARCH,
            f'{item._meta.model_name}:{item.pk}', f'«{search.label()}»: {item.title}', f'{path}/{item.pk}',
        )
    return len(notified)


@shared_task
def check_saved_searches(model_label, object_id):
    return notify_saved_searches(model_label, object_id)


def schedule_saved_search_check(item):
    try:
        check_saved_searches.delay(item._meta.label_lower, item.pk)
    except Exception as error:
        logger.warning('Celery недоступен (%s) — проверяю сохранённые поиски сразу', error)
        notify_saved_searches(item._meta.label_lower, item.pk)


def notify_price_drop(item, old_price):
    """Цена снизилась — уведомляем тех, у кого объявление в избранном."""
    from notifications.models import Notification
    from notifications.services import notify
    from profiles.models import Favorite

    from .models import money

    path = '/products' if item._meta.model_name == 'product' else '/services'
    favorites = Favorite.objects.filter(
        content_type=ContentType.objects.get_for_model(item), object_id=item.pk
    ).select_related('user')
    for favorite in favorites:
        notify(
            favorite.user, item.owner, Notification.PRICE_DROP,
            f'price:{item._meta.model_name}:{item.pk}:{item.price}',
            f'{item.title}: было {money(old_price)}, стало {money(Decimal(str(item.price)))} сом.', f'{path}/{item.pk}',
        )
