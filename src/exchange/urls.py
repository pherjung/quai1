from django.urls import path
from . import views
from . import tendency


urlpatterns = [
    path('validate/', views.gift_leave, name='form'),
    path('validate_shift/', views.modify_shift, name='request_leave'),
    path('dates_tendency/', tendency.dates, name='dates_tendency'),
]
