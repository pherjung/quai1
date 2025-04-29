from django.urls import path

from . import views


urlpatterns = [
    path('signup/', views.sign_up_view, name='signup'),
    path('password_reset/', views.PasswordResetView.as_view(), name="password_reset"),
    path('sopre', views.url_file),
    path('settings', views.update_account, name='settings'),
    path('password', views.ChangePasswordView.as_view(), name='password'),
    path('skills', views.update_skills, name='skills'),
    path('wishes', views.all_wishes, name='wishes'),
    path('delete_account', views.delete_account, name='delete_account'),
    path('delete', views.delete),
]
