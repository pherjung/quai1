from django.urls import path
from . import views


urlpatterns = [
    path('gifts/', views.gifts),
    path('exchanges_leave', views.retrieve_ungiven_leaves),
    path('exchanges_shift', views.recover_ungiven_shifts),
    path('exchanges_tendency', views.recover_ungiven_tendencies),
    path('exchanges/accept/', views.accept),
    path('to_accept_leave', views.to_accept_leave),
    path('to_accept_shift', views.to_accept_shift),
    path('to_accept_tendency', views.to_accept_tendency),
    path('confirm_leave/', views.confirm_leave),
    path('confirm_shift/', views.confirm_shift),
    path('confirm_tendency/', views.confirm_tendency),
    path('wishes/', views.wishes),
    path('wish/delete/', views.delete_wish),
    path('helping/', views.helping),
    path('summary_received/', views.summary_received),
]
