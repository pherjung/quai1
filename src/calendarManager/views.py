from threading import Thread
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.urls import reverse
from django.http import HttpResponseRedirect
from login.models import CustomUser as User
from calendarManager import main
from skills.forms import SkillForm


@login_required
def save_calendar(request):
    user = User.objects.get(username=request.user)
    thread = Thread(target=main.write_data, args=(user, True))
    thread.start()
    depots = user.depot.values('route', 'vehicle')
    skill_form = SkillForm(selected=depots)
    if request.method == 'POST':
        skill_form = SkillForm(request.POST, selected=depots)
        if skill_form.is_valid():
            user.route.set(skill_form.cleaned_data['route'])
            user.vehicle.set(skill_form.cleaned_data['vehicle'])
            return HttpResponseRedirect(reverse('calendar'))

    return render(request, 'registration/skills.html', context={'skills': skill_form})
