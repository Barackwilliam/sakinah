"""Live updates over WebSockets: new messages, read receipts, incoming calls and call set-up arrive at once.

Every signed-in page opens one socket (static/js/live.js) and joins its user's group. When something happens the
server sends a small nudge ({"t": "msg", "from": 12}) and the page fetches the details through the normal views it
already uses, so permissions and rendering stay in one place. Polling stays on as a slow backup: if the socket can't
connect, nothing breaks, it is only slower.

With REDIS_URL set the nudges cross processes (Redis channel layer); without it they stay inside one process."""
import logging
from asgiref.sync import async_to_sync
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.db import transaction
from django.urls import path

log = logging.getLogger(__name__)


def group(user_id): return f"u{user_id}"


class LiveConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401); return
        self.group = group(user.pk)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if getattr(self, "group", None): await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("t") == "ping": await self.send_json({"t": "pong"})   # keeps proxies from closing a quiet socket

    async def nudge(self, event):
        await self.send_json(event["data"])


websocket_urlpatterns = [path("ws/live/", LiveConsumer.as_asgi())]


def push(user_id, **data):
    """Nudge every open page of this user, once the current database transaction has committed."""
    if not user_id: return
    def send():
        try:
            from channels.layers import get_channel_layer
            layer = get_channel_layer()
            if layer: async_to_sync(layer.group_send)(group(user_id), {"type": "nudge", "data": data})
        except Exception as e:   # a live update that fails must never break saving a message or a call
            log.warning("Live push to user %s failed: %s", user_id, e)
    transaction.on_commit(send)
