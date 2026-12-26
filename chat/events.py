"""Pushes live events to a user's open WebSocket(s). A failure here never breaks the HTTP request."""
import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

logger = logging.getLogger(__name__)


def user_group(user_id) -> str:
    return f"user_{user_id}"


def notify_users(user_ids, event: dict) -> None:
    """Send `event` to each user once the current database transaction has committed."""

    def send():
        layer = get_channel_layer()
        if layer is None:
            return
        for user_id in set(user_ids):
            try:
                async_to_sync(layer.group_send)(user_group(user_id), {"type": "chat.event", "event": event})
            except Exception:  # e.g. Redis is down: the data is saved, the user just won't get a live push
                logger.exception("Could not push live event to user %s", user_id)

    transaction.on_commit(send)
