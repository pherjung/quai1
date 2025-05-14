from django.urls import path
from . import views
from . import tendency


urlpatterns = [
    path('validate/', views.gift_leave, name='form'),
    path('validate_shift/', views.modify_shift, name='request_leave'),
    path('wish/delete/', views.delete_wish),
    path('update-gift/', views.update_gift),
    path('update-gift/save/', views.save_update_gift),
    path('update-leave/', views.update_leave),
    path('update-leave/save/', views.save_update_leave),
    path('update-shift/', views.update_shift),
    path('update-shift/save/', views.save_update_shift),
    path('update-tendency/', views.update_tendency),
    path('update-tendency/save/', views.save_update_tendency),
    path('dates_tendency/', tendency.dates, name='dates_tendency'),
]
