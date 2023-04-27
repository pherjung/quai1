from datetime import datetime, timedelta
import json

from django.shortcuts import render
from django.utils.translation import gettext_lazy as _
from calendrier.models import Shift
from exchange.rest_time import find_2serie, define_art


def dates(request):
    "Return dates to toggle tendency"
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    day_before_weekend = find_2serie(False, date, request.user, False)
    last_shift = Shift.objects.filter(date=day_before_weekend,
                                      owner=request.user
    )
    if last_shift:
        day_before_weekend -= timedelta(days=1)
    first_day_serie = find_2serie(True, date, request.user, False)
    first_day_serie += timedelta(days=1)
    yesterday = date-timedelta(days=1)
    yesterday_shift = Shift.objects.get(date=yesterday, owner=request.user)
    toggle_last_day = define_art(yesterday_shift)
    list_dates = []
    tendencies = [(False, _('Matin')), (True, _('Soir'))]
    match toggle_last_day:
        case 'evening' | 'night-end' | 'morning-end':
            serie_start = False
            list_dates.append(first_day_serie)
            tendencies = [(False, _('Matin'))]
        case 'night-start' | 'morning-start' | 'middle':
            serie_start = True
        case None:
            serie_start = True

    if date.date() == day_before_weekend:
        if date.date() == first_day_serie:
            serie_start = False
            list_dates = None
        else:
            serie_start = False
            list_dates = [first_day_serie]

    user_shift = Shift.objects.get(date=date, owner=request.user)
    toggle = define_art(user_shift)
    if toggle in ('night-start', 'morning-start') and serie_start:
        list_dates.append(day_before_weekend)
        tendencies = [(True, _('Soir'))]

    if toggle == 'middle':
        list_dates.append(day_before_weekend)

    if toggle in ('evening', 'night-end', 'morning-end') and serie_start:
        while date.date() != day_before_weekend:
            date += timedelta(days=1)
            list_dates.append(date.date())
        list_dates.sort(reverse=True)
        tendencies = [(False, _('Matin'))]

    if toggle is None:
        shifts = Shift.objects.filter(date__range=[first_day_serie,
                                                   day_before_weekend],
                                      owner=request.user).exclude(shift_name='200')
        if len(shifts) > 0 and date.date() != first_day_serie:
            list_dates = [first_day_serie]
        else:
            while date.date() != day_before_weekend:
                date += timedelta(days=1)
                list_dates.append(date.date())
            list_dates.sort(reverse=True)

    context = {'serie_start': serie_start,
               'dates': list_dates,
               'tendencies': tendencies}
    return render(request, 'tendency/dates.html', context)


def check_depot(user, shifts):
    """
    Check that the serie contains the same depot
    :option user: User
    :type user: CustomUser
    :option shifts: Range of shifts
    :type shifts: QuerySet
    return list with id of all depot
    """
    depots_raw = shifts.values_list('depot', flat=True).exclude(depot__isnull=True).order_by().distinct()
    match len(depots_raw):
        case 1:
            depots = depots_raw
        case _:
            print('Multiple or none depots found. Not yet properly managed')
            depots = user.depot.all().values_list('id', flat=True)

    return list(depots)
