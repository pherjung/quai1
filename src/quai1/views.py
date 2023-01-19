from django.shortcuts import render


def info(request):
    return render(request, 'quai1/info.html')
