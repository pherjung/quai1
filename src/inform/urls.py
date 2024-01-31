from django.urls import path
from . import views, views_donor


urlpatterns = [
    path('gifts/', views.gifts),
    path('exchanges_leave', views.retrieve_ungiven_leaves),
    path('exchanges_shift', views.recover_ungiven_shifts),
    path('exchanges_tendency', views.recover_ungiven_tendencies),
    path('exchanges/accept-leave/', views_donor.accept_leave),
    path('exchanges/accept-shift/', views_donor.accept_shift),
    path('exchanges/accept-tendency/', views_donor.accept_tendency),
    path('update-accepted-leave/', views_donor.update_accepted_leave),
    path('update-accepted-leave/save/', views_donor.save_update_accepted_leave),
    path('confirm_leave/', views.confirm_leave),
    path('confirm_shift/', views.confirm_shift),
    path('confirm_tendency/', views.confirm_tendency),
    path('wishes/', views.wishes),
    path('wish/delete/', views.delete_wish),
    path('helping/', views.helping),
    path('summary_received/', views.summary_received),
]
