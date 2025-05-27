import os
import logging

from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from django.contrib.auth import logout, get_user_model, views as auth_views
from django.urls import reverse, reverse_lazy
from django.http import HttpResponseRedirect, FileResponse
from django.contrib.auth import login
from django.contrib.auth.views import PasswordResetView
from django.shortcuts import render, redirect
from django.utils.translation import get_language
from quai1.settings import LANGUAGE_COOKIE_NAME
from skills.forms import SkillForm
from exchange import models
from .forms import User, CustomUserCreationForm, CustomUserChangeForm


logger = logging.getLogger('quai1')

class LoginView(auth_views.LoginView):
    form_class = User


def sign_up_view(request):
    form = CustomUserCreationForm()
    template_name = 'registration/signup.html'
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            user.depot.set(form.cleaned_data['depot'])
            login(request, user)
            logger.info("%s created", user)
            return HttpResponseRedirect(reverse('update'))

    return render(request, template_name, context={'form': form})


def url_file(request):
    file_lang = f'url_sopre_{get_language()}.pdf'
    file = os.path.join('login', 'static', 'login', file_lang)
    return FileResponse(open(file, 'rb'))


class PasswordResetView(PasswordResetView):
    email_template_name = 'login/reset_password.html'


@login_required
def update_account(request):
    if request.POST:
        user_form = CustomUserChangeForm(request.POST, instance=request.user)
        if user_form.is_valid():
            logger.info("%s updated his account", request.user)
            if 'url' in user_form.changed_data:
                user_instance = user_form.save(commit=False)
                user_instance.url_working = True
                user_instance.save()
            user_form.save()
            response = redirect(to='settings')
            response.set_cookie(LANGUAGE_COOKIE_NAME, request.user.language)
            return response
    else:
        user_form = CustomUserChangeForm(instance=request.user)

    return render(request, 'user/general.html', {'form': user_form.as_p()})


class ChangePasswordView(auth_views.PasswordChangeView):
    template_name = 'user/password.html'
    success_url = reverse_lazy('calendar')


@login_required
def update_skills(request):
    if request.POST:
        user_skills = SkillForm(request.POST, instance=request.user)
        if user_skills.is_valid():
            user = request.user
            user.route.clear()
            user.vehicle.clear()
            user.route.set(user_skills.cleaned_data['route'])
            user.vehicle.set(user_skills.cleaned_data['vehicle'])
            user.save()
            logger.info("%s updated his skills", user)
            return redirect(to='skills')
    else:
        user_skills = SkillForm(instance=request.user)

    return render(request, 'user/skills.html', {'form': user_skills.as_p()})


@login_required
def all_wishes(request):
    shifts = models.Request_shift_log.objects.filter(user=request.user).values(
        'date',
        'start_hour1',
        'start_hour2',
        'end_hour1',
        'end_hour2',
        'active',
    )
    gifts = models.Give_leave.objects.filter(shift__owner=request.user).values(
        'shift__date',
        'given',
        'who__first_name',
        'who__last_name',
    )
    leaves = models.Request_leave_log.objects.filter(user=request.user).values(
        'date',
        'active',
    )
    tendencies = models.Request_tendency_log.objects.filter(user=request.user).values(
        'start_date',
        'end_date',
        'active',
        'tendency',
    )
    context = {'shifts': shifts,
               'gifts': gifts,
               'leaves': leaves,
               'tendencies': tendencies,
    }
    return render(request, 'user/wishes.html', context)


@login_required
def delete_account(request):
    return render(request, 'user/delete_account.html')


@login_required
@require_http_methods(['POST'])
def delete(request):
    user_pk = request.user.pk
    logout(request)
    user = get_user_model()
    user.objects.filter(pk=user_pk).delete()
    logger.info("%s deleted his account", request.user)
    return HttpResponseRedirect(reverse('home'))
