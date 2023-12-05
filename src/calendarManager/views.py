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
    users = User.objects.filter(depot__in=user.depot.all())
    thread = Thread(target=main.write_data, args=(user, True))
    thread.start()
    # Once the new user is created, look if he can help
    [main.apply(person) for person in users]
    depots = user.depot.values('route', 'vehicle')
    skill_form = SkillForm(selected=depots)
    if request.method == 'POST':
        skill_form = SkillForm(request.POST, selected=depots)
        if skill_form.is_valid():
            [user.route.add(el) for el in skill_form.cleaned_data['route']]
            [user.vehicle.add(it) for it in skill_form.cleaned_data['vehicle']]
            return HttpResponseRedirect(reverse('calendar'))
    return render(request, 'registration/skills.html', context={'skills': skill_form})
