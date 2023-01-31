import os
from django.contrib.auth import views as auth_views
from django.urls import reverse
from django.http import HttpResponseRedirect, FileResponse
from django.contrib.auth import login
from django.shortcuts import render
from django.utils.translation import get_language_from_request
from .forms import User, CustomUserCreationForm


class LoginView(auth_views.LoginView):
    form_class = User


def SignUpView(request):
    form = CustomUserCreationForm()
    template_name = 'registration/signup.html'
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            [user.depot.add(depot) for depot in form.cleaned_data['depot']]
            login(request, user)
            return HttpResponseRedirect(reverse('update'))
    return render(request, template_name, context={'form': form})


def url_file(request):
    file_lang = f'url_sopre_{get_language_from_request(request)}.pdf'
    file = os.path.join('login', 'static', 'login', file_lang)
    return FileResponse(open(file, 'rb'))
