"""Проверки блокировок — используются в чате и подписках."""

from django.db.models import Q

from .models import Block


def is_blocked(user_a, user_b):
    """Есть ли блокировка между двумя пользователями (в любую сторону). Принимает объекты или id."""
    a = getattr(user_a, 'pk', user_a)
    b = getattr(user_b, 'pk', user_b)
    return Block.objects.filter(Q(blocker_id=a, blocked_id=b) | Q(blocker_id=b, blocked_id=a)).exists()


def block_relations(user):
    """(кого заблокировал я, кто заблокировал меня) — два множества id, одним запросом."""
    mine, me = set(), set()
    for blocker_id, blocked_id in Block.objects.filter(
        Q(blocker_id=user.pk) | Q(blocked_id=user.pk)
    ).values_list('blocker_id', 'blocked_id'):
        if blocker_id == user.pk:
            mine.add(blocked_id)
        else:
            me.add(blocker_id)
    return mine, me


BLOCKED_MESSAGE = 'Нельзя написать: один из вас заблокировал другого.'
