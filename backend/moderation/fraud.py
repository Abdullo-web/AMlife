"""
Защита от мошенников — правила, без платного ИИ.

check_text()       — признаки в тексте: предоплата, номер карты, ссылки, «уйдём в другой мессенджер».
message_warning()  — предупреждение получателю сообщения в чате.
check_listing()    — подозрительное объявление -> FraudFlag в админке (текст, цена намного ниже рынка).
Ничего не удаляется автоматически: решает администратор.
"""

import re
from datetime import timedelta

from django.utils import timezone

RULES = [
    ('prepay', 'просят предоплату или перевод',
     re.compile(r'предоплат|аванс|задаток|оплат\w* вперёд|переведи|переведите|перевод на карт|скинь\w* (деньги|на карт)'
                r'|на карт[уе]|номер карты|western union|золотая корона|qiwi|usdt|биткоин|крипт', re.I)),
    ('card', 'номер банковской карты', re.compile(r'(?<!\d)(?:\d[ -]?){15}\d(?!\d)')),
    ('link', 'ссылка на другой сайт', re.compile(r'https?://|www\.|\bwa\.me\b|\bt\.me/|telegram\.me|bit\.ly', re.I)),
    ('off_platform', 'зовут общаться вне сайта',
     re.compile(r'(пиши|напиши|пишите|напишите|звони|звоните)\w* (мне )?(в|на) (телеграм|telegram|whatsapp|ватсап|вотсап|вайбер|viber)'
                r'|только (в )?(whatsapp|telegram|ватсап|телеграм)', re.I)),
    ('urgent', 'давят срочностью', re.compile(r'срочно перевед|только сегодня оплат|бронь только после оплат', re.I)),
]
LABELS = {code: label for code, label, _ in RULES}
NEW_ACCOUNT_DAYS = 7


def check_text(text):
    """Коды найденных признаков: ['prepay', 'link', ...]."""
    return [code for code, _, pattern in RULES if pattern.search(text or '')]


def message_warning(text):
    """Текст предупреждения для получателя или '' — если всё спокойно."""
    reasons = [r for r in check_text(text) if r in ('prepay', 'card', 'off_platform', 'urgent')]
    if not reasons:
        return ''
    return 'Осторожно: ' + ', '.join(LABELS[r] for r in reasons) + '. Не переводите деньги заранее незнакомым.'


def is_new_account(user):
    return user.date_joined > timezone.now() - timedelta(days=NEW_ACCOUNT_DAYS)


def flag(obj, author, reasons, score):
    """Создать или обновить открытый флаг на объект."""
    from django.contrib.contenttypes.models import ContentType

    from .models import FraudFlag

    content_type = ContentType.objects.get_for_model(obj)
    existing = FraudFlag.objects.filter(content_type=content_type, object_id=obj.pk, status=FraudFlag.NEW).first()
    if existing:
        existing.reasons = sorted(set(existing.reasons) | set(reasons))
        existing.score = max(existing.score, score)
        existing.save(update_fields=['reasons', 'score', 'updated_at'])
        return existing
    return FraudFlag.objects.create(content_type=content_type, object_id=obj.pk, author=author, reasons=reasons, score=score)


def check_listing(item):
    """Товар или услуга: подозрительный текст или цена намного ниже рынка."""
    from catalog.smart import price_hint

    reasons = check_text(f'{item.title}\n{item.description}')
    if item.price:
        hint = price_hint(item._meta.model_name, item.category_id, item.title, exclude_id=item.pk)
        if hint and hint['count'] >= 5 and item.price < hint['low'] / 4:
            reasons.append('too_cheap')
    if not reasons:
        return None
    score = len(reasons) * 30 + (30 if is_new_account(item.owner) else 0)
    return flag(item, item.owner, reasons, min(score, 100))


def check_message(message):
    """Опасное сообщение от нового аккаунта (предоплата, номер карты) — на проверку."""
    reasons = check_text(message.text)
    if {'prepay', 'card'} & set(reasons) and is_new_account(message.sender):
        return flag(message, message.sender, reasons, min(len(reasons) * 30 + 30, 100))
    return None


LABELS['too_cheap'] = 'цена намного ниже рынка'
