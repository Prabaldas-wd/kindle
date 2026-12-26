from channels.generic.websocket import AsyncJsonWebsocketConsumer, WebsocketConsumer
from asgiref.sync import async_to_sync
import json

from .events import user_group

class MainConsumer(WebsocketConsumer):
    def connect(self,**kwargs):
        self.room_name = "main_room"
        self.group_name = "main_room"
        async_to_sync(self.channel_layer.group_add)(
            self.group_name,
            self.channel_name
        )
        self.accept()
        self.send(text_data=json.dumps({
            "message":"You are successfully connected",
        }))

    def receive(self, text_data=None, bytes_data=None):
        # Called with either text_data or bytes_data for each frame
        # You can call:
        self.send(text_data="Hello world!")
        # Or, to send a binary frame:
        self.send(bytes_data="Hello world!")
        # Want to force-close the connection? Call:
        self.close()
        # Or add a custom WebSocket error code!
        self.close(code=4123)

    def disconnect(self, close_code):
        pass

class LiveConsumer(AsyncJsonWebsocketConsumer):
    """
    ws://host/ws/live/?token=<access token>

    One socket per signed-in browser tab. The server pushes events:
      {"kind": "message", "match_id": ..., "message": {...}}
      {"kind": "match",   "match_id": ...}
      {"kind": "read",    "match_id": ...}
    Sending messages and swiping happen over normal HTTP; this socket only listens.
    """

    async def connect(self):
        user = self.scope.get("user")
        if user is None or not user.is_authenticated:
            await self.close(code=4401)
            return
        self.group = user_group(user.id)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        group = getattr(self, "group", None)
        if group:
            await self.channel_layer.group_discard(group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("type") == "ping":
            await self.send_json({"kind": "pong"})

    async def chat_event(self, message):
        await self.send_json(message["event"])
