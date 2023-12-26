"""quai1 URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.views.i18n import JavaScriptCatalog
from login.views import LoginView
from quai1 import views as quai1
from calendrier import views
from calendarManager import views as cal

urlpatterns = [
    path('', LoginView.as_view(redirect_authenticated_user=True), name='home'),
    path('calendar/jsi18n/', JavaScriptCatalog.as_view(), name='javascript-catalog'),
    path('wishes/', quai1.public_wishes, name='public_wishes'),
    path('info/', quai1.info, name='info'),
    path('admin/', admin.site.urls),
    path('accounts/', include('login.urls')),
    path('accounts/', include('django.contrib.auth.urls')),
    path('calendar/', views.view_calendar, name='calendar'),
    path('calendar/', include('exchange.urls')),
    path('calendar/', include('inform.urls')),
    path('calendar/calendar', views.values, name='value'),
    path('calendar/help', views.help, name='help'),
    path('update/', cal.save_calendar, name='update'),
]
