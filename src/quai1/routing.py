from channels.routing import ProtocolTypeRouter, URLRouter

from django.urls import path
from . import consumers

websocket_urlpatterns = [
    path("ws/swap_day/", consumers.SwapDayConsumer.as_asgi()),
]
