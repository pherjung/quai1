import os
from django.contrib.auth import views as auth_views
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseRedirect, FileResponse
from django.contrib.auth import login
from django.shortcuts import render, redirect
from django.utils.translation import get_language_from_request
from .forms import User, CustomUserCreationForm, CustomUserChangeForm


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


@login_required
def update_account(request):
    if request.POST:
        user_form = CustomUserChangeForm(request.POST, instance=request.user)
        if user_form.is_valid():
            user_form.save()
            return redirect(to='settings')
    else:
        user_form = CustomUserChangeForm(instance=request.user)

    return render(request, 'user/general.html', {'form': user_form.as_p()})


class ChangePasswordView(auth_views.PasswordChangeView):
    template_name = 'user/password.html'
    success_url = reverse_lazy('calendar')
