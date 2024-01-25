from django.urls import path

from . import views


urlpatterns = [
    path('signup/', views.sign_up_view, name='signup'),
    path('save_account/', views.save_account, name='save_account'),
    path('sopre', views.url_file),
    path('settings', views.update_account, name='settings'),
    path('password', views.ChangePasswordView.as_view(), name='password'),
    path('skills', views.update_skills, name='skills'),
    path('wishes', views.all_wishes, name='wishes'),
    path('delete_account', views.delete_account, name='delete_account'),
    path('delete', views.delete),
]
