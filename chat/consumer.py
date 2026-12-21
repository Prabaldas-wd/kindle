from channels.generic.websocket import WebsocketConsumer
from asgiref.sync import async_to_sync
import json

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