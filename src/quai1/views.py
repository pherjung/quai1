from django.shortcuts import render
from django.utils.translation import get_language_from_request


def info(request):
    file = f'quai1/info_{get_language_from_request(request)}.html'
    return render(request, file)
