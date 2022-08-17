from django.urls import path
from . import views


urlpatterns = [
    path('gifts/', views.gifts),
    path('exchanges', views.exchanges, name='exchanges'),
    path('exchanges/accept/', views.accept),
    path('to_accept_leave', views.to_accept_leave),
    path('to_accept_shift', views.to_accept_shift),
    path('confirm_leave/', views.confirm_leave),
    path('confirm_shift/', views.confirm_shift),
    path('wishes/', views.wishes),
    path('wish/delete/', views.delete_wish),
    path('helping/', views.helping),
    path('summary_received/', views.summary_received),
]
