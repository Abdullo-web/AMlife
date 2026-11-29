import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer


logger = logging.getLogger(__name__)


def group_name(conversation_id):
    return f'chat_{conversation_id}'


def send_to_conversation(conversation_id, event):
    """
    Отправляет событие всем, кто подключён к переписке по WebSocket.
    Используется из обычных (не async) REST-views.

    Если Redis не работает, REST-запрос не падает — просто пишем в лог.
    """
    try:
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(group_name(conversation_id), event)
    except Exception as error:
        logger.warning('Не удалось отправить событие в WebSocket: %s', error)
