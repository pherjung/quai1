from datetime import datetime, timedelta
import json
import logging

from django.shortcuts import render
from django.utils.translation import gettext_lazy as _
from django.db.models import Q, Count
from calendrier.models import Shift
from exchange.rest_time import find_2serie, define_art, horary
from .models import Request_tendency
from quai1.const import LEAVES, RES
from itertools import groupby
from operator import itemgetter


logger = logging.getLogger(__name__)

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
    toggle_yesterday = define_art(yesterday_shift)
    shift_before_weekend = Shift.objects.get(date=day_before_weekend, owner=request.user)
    toggle_last_day = define_art(shift_before_weekend)
    list_dates = []
    tendencies = [(False, _('Matin')), (True, _('Soir'))]
    # Need to check what kind of shift is yesterday to check if it's the start of the serie
    match toggle_yesterday:
        case 'evening' | 'night-end' | 'morning-end':
            serie_start = False
            list_dates.append(first_day_serie)
            tendencies = [(False, _('Matin'))]
        case 'night-start' | 'morning-start' | 'middle' | None:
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
        if toggle_last_day in ('night-start', 'morning-start'):
            list_dates.append(day_before_weekend)
            tendencies = [(True, _('Soir'))]
        else:
            while date != day_before_weekend:
                date += timedelta(days=1)
                list_dates.append(date.date())

    if toggle == 'middle':
        list_dates.append(day_before_weekend)

    if toggle in ('evening', 'night-end', 'morning-end') and serie_start:
        while date != day_before_weekend:
            date += timedelta(days=1)
            list_dates.append(date.date())
        if toggle_last_day in ('evening', 'night-end', 'morning-end'):
            tendencies = [(False, _('Matin'))]

    if toggle is None:
        shifts = Shift.objects.filter(date__range=[first_day_serie, day_before_weekend],
                                      owner=request.user).exclude(shift_name__in=RES)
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


def check_depot(shifts):
    """
    Return a query to search each shifts
    :option shifts: Range of shifts
    :type shifts: QuerySet
    return a Query
    """
    # owner_depot doesn't contain all depot
    user_depot = shifts.first().owner.depot.all()
    dates_depots = shifts.values_list('date', 'depot')
    depot = dates_depots.first()[1]
    start = dates_depots.first()[0]
    end = dates_depots.last()[0]
    match len(dates_depots.order_by().distinct('depot')):
        case 1:
            # Case the default depot is None, use user's depot as default value
            if depot:
                query_depot = (
                    Q(date__range=[start, end]) &
                    Q(owner__depot=depot) &
                    Q(start_hour__isnull=False)
                )
                query_depot |= (
                    Q(date__range=[start, end]) &
                    Q(owner__depot=depot) &
                    Q(shift_name__in=RES)
                )
            else:
                query_depot = (
                    Q(date__range=[start, end]) &
                    Q(owner__depot__in=user_depot) &
                    Q(shift_name__in=RES)
                )
                query_depot |= (
                    Q(date__range=[start, end]) &
                    Q(owner__depot__in=user_depot) &
                    Q(start_hour__isnull=False)
                )

        case _:
            query_depot = Q()
            for value in dates_depots:
                if value[1]:
                    query_depot |= (
                        Q(date=value[0]) &
                        Q(owner__depot=value[1]) &
                        Q(start_hour__isnull=False)
                    )
                    query_depot |= (
                        Q(date=value[0]) &
                        Q(owner__depot=value[1]) &
                        Q(shift_name__in=RES)
                    )
                else:
                    query_depot |= (
                        Q(date=value[0]) &
                        Q(owner__depot__in=user_depot) &
                        Q(start_hour__isnull=False)
                    )
                    query_depot |= (
                        Q(date=value[0]) &
                        Q(owner__depot__in=user_depot) &
                        Q(shift_name__in=RES)
                    )

    return query_depot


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
    days = (date2-date1).days
    date_range = [date1+timedelta(days=i) for i in range(0, days+1)]
    if tendency:
        # Search night shift
        to_replace = date_range[0].replace(hour=8)
        illegal_hours = Q(date=date_range[0]) & Q(start_hour__lt=to_replace)
        for date in date_range[1:]:
            to_replace = date.replace(hour=8)
            illegal_hours |= Q(date=date) & Q(start_hour__lt=to_replace)

    else:
        # Search morning shift
        to_replace = date_range[0].replace(hour=17)
        illegal_hours = Q(date=date_range[0]) & Q(end_hour__gt=to_replace)
        for date in date_range[1:]:
            to_replace = date.replace(hour=17)
            illegal_hours |= (Q(date=date) & Q(end_hour__gt=to_replace))

    return illegal_hours


def tendency_query(owner, start_hour, end_hour):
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
    exclude_horaries = Q(owner=owner) | \
        Q(shift_name__in=LEAVES) | \
        Q(date=start_hour.date(), start_hour__lte=start_hour) | \
        Q(date=end_hour.date(), end_hour__gt=end_hour)
    return exclude_horaries


def filter_users(shifts):
    """
    Filter to keep only the consecutive days by user
    :option shifts: Shifts satisfying the wished tendency
    :type shifts: QuerySet
    return filtered list
    return lists with consecutive shifts by user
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
    users = shifts.order_by().distinct('owner').values_list('owner', flat=True)
    for user in users:
        filtered_list = list(map(lambda x: x, order_by_dates(shifts.filter(owner=user))))
        ordered.extend(filtered_list)

    return ordered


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
        # Check end hour of donor's last day
        ix = -1
        hour = horary(False, donor_shifts[ix].date, donor_shifts[ix].owner)
        logger.info("%s can end at %s the %s", donor_shifts[ix].owner, hour, donor_shifts[ix].date)
        asker_shift = asker_shifts.get(date=donor_shifts[ix].date)
        if asker_shift[2]:
            logger.info("Asker's shift ends at %s", asker_shift[2])
            value = hour >= asker_shift[2]
    else:
        # Check start hour of donor's first day
        ix = 1
        hour = horary(True, donor_shifts[0].date, donor_shifts[0].owner)
        logger.info("%s can start at %s the %s", donor_shifts[0].owner,
                                                 hour,
                                                 donor_shifts[0].date)
        asker_shift = asker_shifts.get(date=donor_shifts[0].date)
        if asker_shift[1]:
            logger.info("Asker's shift starts at %s", asker_shift[1])
            value =  hour <= asker_shift[1]

    possiblities = []
    if not value:
        return possiblities

    for idx, shift in enumerate(donor_shifts):
        legal = True
        donor_shift = donor_shifts[ix*idx]
        asker_var = asker_shifts.get(date=donor_shift.date)
        if tendency:
            legal_hour = horary(True, donor_shift.date, donor_shift.owner)
            logger.info("%s can start at %s the %s", donor_shift.owner,
                                                     legal_hour,
                                                     donor_shift.date)
            if asker_var[1]:
                logger.info("Shift starts at %s", asker_var[1])
                legal = legal_hour <= asker_var[1]
        else:
            legal_hour = horary(False, donor_shift.date, donor_shift.owner)
            logger.info("%s can end at %s the %s", donor_shift.owner, legal_hour, donor_shift.date)
            if asker_var[2]:
                logger.info("Shift ends at %s", asker_var[2])
                legal = legal_hour >= asker_var[2]


        if legal and tendency:
            logger.info("Legal to ask %s to swap his tendency from %s to %s", donor_shift.owner,
                                                                              donor_shift.date,
                                                                              donor_shifts[ix].date)
            possiblities.append([donor_shift.date, donor_shifts[ix].date, donor_shift.owner])
        elif legal and not tendency:
            logger.info("Legal to ask %s to swap his tendency from %s to %s", donor_shift.owner,
                                                                              donor_shifts[0].date,
                                                                              donor_shift.date)
            possiblities.append([donor_shifts[0].date, donor_shift.date, donor_shift.owner])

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
    req, created = Request_tendency.objects.update_or_create(
        donor=donor,
        request=log,
        start_date=date1,
        end_date=date2,
        accepted=None,
    )
    req.user_shifts.add(*Shift.objects.filter(
        owner=log.user,
        date__range=[date1, date2])
    )
    req.giver_shifts.add(*Shift.objects.filter(
        owner=donor,
        date__range=[date1, date2])
    )
    logger.info("Ask %s if he wants to swap his tendency from %s to %s", donor, date1, date2)
