from datetime import datetime

from django.shortcuts import render
from django.utils.translation import get_language
from django.db.models import Q
from login.models import Depot
from exchange.models import Request_leave_log, Request_shift_log, Request_tendency_log, Give_leave
from .const import RES
from .forms import PublicWishes


def info(request):
    file = f'quai1/info_{get_language()}.html'
    return render(request, file)


def public_wishes(request):
    form = PublicWishes()
    context = {'depot': form.as_p}
    if request.method == 'GET':
        if 'depot' in request.GET:
            depot = request.GET['depot']
            if depot != '6':
                today = datetime.today()
                shifts = Request_shift_log.objects.filter(
                    (Q(user__depot=depot) & Q(user_shift__shift_name__in=RES)) | Q (user_shift__depot=depot),
                    date__gte=today,
                    public=True,
                    active=True,
                ).order_by('date').distinct()
                leaves = Request_leave_log.objects.filter(
                    Q(public=True) & Q(date__gte=today) &
                    (Q(user_shift__start_hour__isnull=True) & Q(user__depot=depot)) |
                    (Q(user_shift__start_hour__isnull=False) & Q(user_shift__depot=depot)),
                    active=True,
                ).order_by('date').distinct()
                gifted_leaves = Give_leave.objects.filter(
                    shift__date__gte=today,
                    public=True,
                    shift__owner__depot=depot,
                ).order_by('shift__date')
                tendencies = Request_tendency_log.objects.filter(
                    (Q(start_date__gte=today) | Q(end_date__gte=today)) &
                    Q(user_shifts__depot=depot) & Q(public=True) |
                    Q(user_shifts__shift_name__in=RES) & Q(user__depot=depot),
                    active=True,
                ).order_by('start_date').distinct()
                context['depot_name'] = Depot.objects.get(id=depot).name
                context['shifts'] = shifts
                context['leaves'] = leaves
                context['gifted_leaves'] = gifted_leaves
                context['tendencies'] = tendencies

    return render(request, 'quai1/public_wishes.html', context)
