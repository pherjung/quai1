from datetime import datetime, timedelta
import enum
import json

from django.shortcuts import render
from django.utils.translation import gettext_lazy as _
from django.db.models import Q, Count
from calendrier.models import Shift
from exchange.rest_time import find_2serie, define_art, horary
from .models import Request_tendency
from quai1.const import LEAVES
from itertools import groupby
from operator import itemgetter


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

    if date == day_before_weekend:
        if date == first_day_serie:
            serie_start = False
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
        while date != day_before_weekend:
            date += timedelta(days=1)
            list_dates.append(date.date())
        list_dates.sort(reverse=True)
        tendencies = [(False, _('Matin'))]

    if toggle is None:
        shifts = Shift.objects.filter(date__range=[first_day_serie,
                                                   day_before_weekend],
                                      owner=request.user).exclude(shift_name='200')
        if len(shifts) > 0 and date != first_day_serie:
            list_dates = [first_day_serie]
        else:
            while date != day_before_weekend:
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
        Q(date=start_hour.date(), start_hour__lte=start_hour) | \
        Q(date=end_hour.date(), end_hour__gt=end_hour)
    return exclude


def filter_users(shifts):
    """
    Keep only users working as long as date_range
    :option shifts: Shifts satisfying the wished tendency
    :type shifts: QuerySet
    return filtered list
    return lists with continuous shifts by user
    """
    def order_by_dates(lst):
        '''
        Sort by sequencial dates
        lst: list with all shifts
        option: list
        return a list with lists
        '''
        for k, g in groupby(enumerate(lst), lambda x: timedelta(days=x[0] - x[1].date.day)):
            yield list(map(itemgetter(1), g))

    ordered = []
    # Sort by users and following date
    users = shifts.distinct('owner').values_list('owner', flat=True)
    for user in users:
        filtered_list = list(map(lambda x: x, order_by_dates(shifts.filter(owner=user))))
        ordered.extend(filtered_list)

    return ordered




def check_legality_donor(start, donor, asker):
    """
    Check that it's legal for the donor
    :option start: Define limit start or end hour
    :type start: Boolean
    :option donor: asker's shift
    :type donor: Shifts object
    :option asker: asker's shift
    :type asker: Shifts object
    :type asker: Shift object
    return Boolean
    """
    legal_time = True
    donor_time = horary(start, donor.date, donor.owner)
    if start and asker[1]:
        legal_time = donor_time <= asker[1]
    elif not start and asker[2]:
        legal_time = donor_time >= asker[2]

    return legal_time


def keep_legal_donors(donor_shifts, tendency, asker_shifts):
    """
    :option donor: Donor shifts
    :type donor: QuerySet with shifts
    :option tendency: Define if asker whish morning or night shifts
    :type tendency: Boolean
    :option asker_shifts: All asker shifts
    :type asker_shifts: List of Shifts
    """
    value = True
    if tendency:
        # Donor has morning shifts and swap with night shifts
        ix = -1
        hour = horary(not tendency, donor_shifts[ix].date, donor_shifts[ix].owner)
        asker_shift = asker_shifts.get(date=donor_shifts[ix].date)
        if asker_shift[2]:
            value = hour >= asker_shift[2]
    else:
        # Donor has night shifts and swap with morning shifts
        ix = 1
        hour = horary(tendency, donor_shifts[ix].date, donor_shifts[ix].owner)
        asker_shift = asker_shifts.get(date=donor_shifts[ix].date)
        if asker_shift[1]:
            value = hour <= asker_shift[1]

    possiblities = []
    if not value:
        return possiblities

    for idx, shift in enumerate(donor_shifts):
        donor_shift = donor_shifts[ix*idx]
        asker_var = asker_shifts.get(date=donor_shift.date)
        legal = check_legality_donor(tendency, donor_shift, asker_var)
        if legal and tendency:
            possiblities.append([donor_shift.date, donor_shifts[ix].date, donor_shift.owner])
        elif legal and not tendency:
            possiblities.append([donor_shifts[ix].date, donor_shift.date, donor_shift.owner])

    return possiblities


def save_tendencies(log, date1, date2, donor):
    """
    Save tendency
    :option log: Requested tendency
    :type log: Request_tendency_log
    :option date1: Start date wished tendency
    :type date1: datetime
    :option date2: End date wished tendency
    :type date2: datetime
    :option donor: Donor
    :type donor: CustomUser
    """
    req = Request_tendency.objects.create(
        request=log,
        start_date=date1,
        end_date=date2
    )
    req.user_shifts.add(*Shift.objects.filter(
        owner=log.user,
        date__range=[date1, date2])
    )
    req.giver_shifts.add(*Shift.objects.filter(
        owner=donor,
        date__range=[date1, date2])
    )
    req.save()