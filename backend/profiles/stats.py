"""
Статистика продавца: GET /api/profiles/me/stats/?days=30

Итоги за период, график по дням (просмотры, лайки, избранное, комментарии)
и самые просматриваемые объявления. Видит только сам продавец.
"""

from datetime import datetime, time, timedelta

from django.contrib.contenttypes.models import ContentType
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from catalog.models import ListingComment, ListingDailyView, ListingLike, Product, Service

from .models import Favorite, Follow


def _my_listings(user):
    """Q-условие «лайк/избранное/комментарий относится к моему товару или услуге»."""
    product_type = ContentType.objects.get_for_model(Product)
    service_type = ContentType.objects.get_for_model(Service)
    product_ids = list(Product.objects.filter(owner=user).values_list('id', flat=True))
    service_ids = list(Service.objects.filter(owner=user).values_list('id', flat=True))
    return (
        Q(content_type=product_type, object_id__in=product_ids) | Q(content_type=service_type, object_id__in=service_ids)
    ), product_ids, service_ids


def _by_day(queryset, field='created_at'):
    return {
        row['day']: row['n']
        for row in queryset.annotate(day=TruncDate(field)).values('day').annotate(n=Count('id'))
    }


def seller_stats(user, days):
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    since = timezone.make_aware(datetime.combine(start, time.min))
    mine, product_ids, service_ids = _my_listings(user)

    views = {
        row['date']: row['n']
        for row in ListingDailyView.objects.filter(owner=user, date__gte=start)
        .values('date').annotate(n=Sum('views'))
    }
    likes = _by_day(ListingLike.objects.filter(mine, created_at__gte=since))
    favorites = _by_day(Favorite.objects.filter(mine, created_at__gte=since))
    comments = _by_day(ListingComment.objects.filter(mine, created_at__gte=since).exclude(user=user))

    daily = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        daily.append({
            'date': day.isoformat(),
            'views': views.get(day, 0),
            'likes': likes.get(day, 0),
            'favorites': favorites.get(day, 0),
            'comments': comments.get(day, 0),
        })

    top = []
    for model, kind in ((Product, 'product'), (Service, 'service')):
        for item in model.objects.filter(owner=user).order_by('-views_count')[:5]:
            top.append({
                'type': kind, 'id': item.id, 'title': item.title,
                'image': item.image.url if item.image else None,
                'views_count': item.views_count,
            })
    top.sort(key=lambda item: item['views_count'], reverse=True)

    return {
        'days': days,
        'totals': {
            'views': sum(day['views'] for day in daily),
            'likes': sum(day['likes'] for day in daily),
            'favorites': sum(day['favorites'] for day in daily),
            'comments': sum(day['comments'] for day in daily),
            'new_followers': Follow.objects.filter(following=user, created_at__gte=since).count(),
            'listings': len(product_ids) + len(service_ids),
            'sold': Product.objects.filter(owner=user, is_sold=True).count(),
            'views_all_time': (
                (Product.objects.filter(owner=user).aggregate(n=Sum('views_count'))['n'] or 0)
                + (Service.objects.filter(owner=user).aggregate(n=Sum('views_count'))['n'] or 0)
            ),
        },
        'daily': daily,
        'top': top[:5],
    }
