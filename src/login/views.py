from django.urls import reverse
from django.http import HttpResponseRedirect, FileResponse
import os
from django.contrib.auth import login
from django.shortcuts import render
from .forms import CustomUserCreationForm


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
    file = os.path.join('static', 'login', 'url_sopre_fr.pdf')
    return FileResponse(open(file, 'rb'))
