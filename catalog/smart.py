"""
Умные функции без платного ИИ:
  - подсказка цены по похожим объявлениям;
  - «Похожие» по фото (CLIP-векторы, уже посчитанные для поиска по фото);
  - «Вам может понравиться» по истории просмотров.
"""

import re
from decimal import Decimal
from statistics import median

import numpy as np
from django.contrib.contenttypes.models import ContentType
from django.db.models import Q

from .models import ImageEmbeddingModel, Product, RecentView, Service

MODELS = {'product': Product, 'service': Service}
RECENT_LIMIT = 50
STOP_WORDS = {'для', 'и', 'в', 'на', 'с', 'по', 'от', 'до', 'новый', 'новая', 'новое', 'продам', 'срочно'}


def words(text):
    return [w for w in re.findall(r'[a-zа-яё0-9]+', (text or '').lower()) if len(w) >= 3 and w not in STOP_WORDS]


def _percentile(values, q):
    values = sorted(values)
    position = (len(values) - 1) * q
    low = int(position)
    high = min(low + 1, len(values) - 1)
    return values[low] + (values[high] - values[low]) * Decimal(position - low)


def price_hint(kind, category_id, title='', exclude_id=None):
    """
    Диапазон цен похожих объявлений: сначала та же категория + общие слова в названии,
    если таких мало — вся категория. Нужно хотя бы 3 объявления.
    """
    model = MODELS[kind]
    base = model.objects.filter(category_id=category_id, price__isnull=False)
    if hasattr(model, 'is_sold'):
        base = base.filter(is_sold=False)
    if exclude_id:
        base = base.exclude(pk=exclude_id)

    similar = base
    title_words = words(title)
    if title_words:
        query = Q()
        for word in title_words[:5]:
            query |= Q(title__icontains=word)
        similar = base.filter(query)

    prices = list(similar.values_list('price', flat=True)[:500])
    scope = 'similar'
    if len(prices) < 3:
        prices = list(base.values_list('price', flat=True)[:500])
        scope = 'category'
    if len(prices) < 3:
        return None

    low, high = _percentile(prices, 0.25), _percentile(prices, 0.75)
    return {
        'count': len(prices),
        'scope': scope,  # similar — по похожим названиям, category — по всей категории
        'low': round(low),
        'median': round(Decimal(median(prices))),
        'high': round(high),
    }


def remember_view(user, item):
    """Добавить объявление в «недавно смотрел» (не больше 50 на человека)."""
    content_type = ContentType.objects.get_for_model(item)
    RecentView.objects.update_or_create(user=user, content_type=content_type, object_id=item.pk)
    old = RecentView.objects.filter(user=user).order_by('-viewed_at').values_list('pk', flat=True)[RECENT_LIMIT:]
    if old:
        RecentView.objects.filter(pk__in=list(old)).delete()


def _vectors_by_id(kind):
    from .image_search import get_vectors
    ids, matrix = get_vectors(kind)
    return {int(pk): i for i, pk in enumerate(ids)}, matrix


def similar_items(item, limit=8):
    """Похожие по фото (CLIP) в той же категории; нет вектора — новые в категории."""
    kind = item._meta.model_name
    model = MODELS[kind]
    candidates = model.objects.filter(category_id=item.category_id).exclude(pk=item.pk)
    if hasattr(model, 'is_sold'):
        candidates = candidates.filter(is_sold=False)

    index, matrix = _vectors_by_id(kind)
    if item.pk in index and len(index) > 1:
        scores = matrix @ matrix[index[item.pk]]
        candidate_ids = set(candidates.values_list('pk', flat=True)[:2000])
        ranked = sorted(
            (pk for pk in candidate_ids if pk in index),
            key=lambda pk: scores[index[pk]], reverse=True,
        )[:limit]
        if ranked:
            found = {obj.pk: obj for obj in candidates.filter(pk__in=ranked).select_related('owner', 'category')}
            return [found[pk] for pk in ranked if pk in found]
    return list(candidates.select_related('owner', 'category').order_by('-created_at')[:limit])


def recommendations(user, limit=8):
    """
    «Вам может понравиться»: товары, похожие на недавно просмотренные
    (по фото и категориям), без своих, проданных и уже просмотренных.
    Нет истории — популярные.
    """
    product_type = ContentType.objects.get_for_model(Product)
    seen_ids = []
    if user.is_authenticated:
        seen_ids = list(
            RecentView.objects.filter(user=user, content_type=product_type)
            .order_by('-viewed_at').values_list('object_id', flat=True)[:20]
        )

    candidates = Product.objects.filter(is_sold=False).select_related('owner', 'category')
    if user.is_authenticated:
        candidates = candidates.exclude(owner=user)
    candidates = candidates.exclude(pk__in=seen_ids)

    if not seen_ids:
        return list(candidates.order_by('-views_count')[:limit]), 'popular'

    categories = set(Product.objects.filter(pk__in=seen_ids).values_list('category_id', flat=True))
    pool = list(candidates.filter(category_id__in=categories).order_by('-views_count')[:300])

    index, matrix = _vectors_by_id('product')
    seen_vectors = [matrix[index[pk]] for pk in seen_ids if pk in index]
    if seen_vectors:
        taste = np.mean(seen_vectors, axis=0)
        taste /= np.linalg.norm(taste) or 1
        pool.sort(key=lambda obj: float(matrix[index[obj.pk]] @ taste) if obj.pk in index else -1, reverse=True)

    result = pool[:limit]
    if len(result) < limit:
        # Добираем популярными из других категорий
        extra = candidates.exclude(pk__in=[obj.pk for obj in result]).order_by('-views_count')[: limit - len(result)]
        result += list(extra)
    return result, 'personal'
