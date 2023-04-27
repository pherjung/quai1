from datetime import datetime, timedelta
import json

from django.shortcuts import render
from django.utils.translation import gettext_lazy as _
from django.db.models import Q, Count
from calendrier.models import Shift
from exchange.rest_time import find_2serie, define_art, horary
from .models import Request_tendency
from quai1.const import LEAVES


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


def exclude(date1, date2, tendency):
    """
    Determine the time to be excluded
    :option date1: Start date
    :type date1: Datetime
    :option date2: End date
    :type date2: Datetime
    :option tendency: Wished tendency
    :type tendency: Boolean
    Return Query
    """
    if tendency:
        # Search night shift
        horary = Q(date=date1) & \
            Q(start_hour__lte=date1.replace(hour=8)) | \
            Q(date=date2) & \
            Q(start_hour__lte=date2.replace(hour=8))
    else:
        # Search morning shift
        horary = Q(date=date1,
                  end_hour__gt=date1.replace(hour=17)) | \
            Q(date=date2,
              end_hour__gt=date2.replace(hour=17))

    return horary


def tendency_query(owner, start_hour, end_hour, tendency):
    """
    Construct the query excluding own shifts and illegal hours
    :option owner: User
    :type owner: CustomUser
    :option start_hour: Legal start hour
    :type start_hour: datetime
    :option end_hour: Legal end hour
    :type end_hour: datetime
    :option tendency: Wished tendency
    :type tendency: Boolean
    Return Query
    """
    exclude = Q(owner=owner) | \
        Q(shift_name__in=LEAVES) | \
        Q(date=start_hour, start_hour__lte=start_hour) | \
        Q(date=end_hour, end_hour__gt=end_hour)
    return exclude


def filter_users(shifts, date1, date2):
    """
    Keep only users working as long as date_range
    :option shifts: Shifts satisfying the wished tendency
    :type shifts: QuerySet
    :option date1: Start of wished tendency
    :type date1: datetime
    :option date2: End of wished tendency
    :type date2: datetime
    return filtered QuerySet
    """
    date_range = (date2-date1).days+1
    user_counted = shifts.values('owner').annotate(total=Count('owner'))
    to_exclude = user_counted.exclude(total=date_range).values('owner')
    shifts = shifts.exclude(owner__in=to_exclude)
    return shifts.distinct('owner')


def check_legality_donor(asker_start, asker_end, date1, date2, donor):
    """
    Check that it's legal for the donor
    :option asker_start: Start hour asker's shift
    :type asker_start: datetime
    :option asker_end: End hour asker's shift
    :type asker_end: datetime
    :option date1: Legal start hour donor
    :type date1: datetime
    :option date2:
    :type date2:
    :option donor: Donor
    :type donor: CustomUser
    return Boolean
    """
    donor_start = horary(True, date1, donor)
    if not asker_start:
        asker_start = donor_start

    donor_end = horary(False, date2, donor)
    if not donor_end:
        asker_end = donor_end

    # Only keeep legal changes
    return asker_start >= donor_start and donor_end >= asker_end


def save_tendencies(log, asker, date1, date2, donor):
    """
    Save tendency
    :option log: Requested tendency
    :type log: Request_tendency_log
    :option asker: Asker
    :type asker: CustomUser
    :option date1: Start date wished tendency
    :type date1: datetime
    :option date2: End date wished tendency
    :type date2: datetime
    :option donor: Donor
    :type donor: CustomUser
    """
    req = Request_tendency.objects.create(request=log)
    req.user_shifts.add(*Shift.objects.filter(
        owner=asker,
        date__range=[date1, date2])
    )
    req.giver_shifts.add(*Shift.objects.filter(
        owner=donor,
        date__range=[date1, date2])
    )
