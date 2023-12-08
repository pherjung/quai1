import json
from channels.generic.websocket import AsyncWebsocketConsumer


class SwapDayConsumer(AsyncWebsocketConsumer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.session = None

    async def connect(self):
        self.session = self.scope["user"].username
        await self.channel_layer.group_add(self.session, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.session, self.channel_name)

    async def notify(self, text_data):
        message = text_data["message"]
        # Send data to WebSocket
        await self.send(json.dumps({'message': message}))
