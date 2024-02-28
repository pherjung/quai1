from datetime import datetime, timedelta, time
import logging
from channels.layers import get_channel_layer

from django.db.models import Q
from calendrier.models import Shift, Depot
from quai1.const import RES, LEAVES
from quai1.notification import notify
from calendarManager.send_mail import notify_mail
from .models import Give_leave, Request_leave, Request_shift
from .rest_time import start_end_hour


logger = logging.getLogger('quai1')

def exclude_illegal_donors(donors, user_shift):
    """
    Return shifts to be removed
    donors->List of donors username
    user_shift->Shift object
    return only legal shifts
    """
    donor_to_remove = []
    for donor in donors:
        # Save to the logs donator's name and his shift_name
        time_range = start_end_hour(user_shift.date, donor)
        logger.info("%s can start at %s and end at %s", donor,
                                                        time_range['start_hour'],
                                                        time_range['end_hour'])
        logger.info("Shift start at %s", user_shift.start_hour)
        if user_shift.start_hour and user_shift.start_hour < time_range['start_hour']:
            logger.info("%s can't swap his leave with %s the %s", donor,
                                                                  user_shift.owner,
                                                                  user_shift.date)
            donor_to_remove.append(donor)
        logger.info("Shift ends at %s", user_shift.end_hour)
        if user_shift.end_hour and user_shift.end_hour > time_range['end_hour']:
            logger.info("%s can't swap his leave with %s the %s", donor,
                                                                  user_shift.owner,
                                                                  user_shift.date)
            donor_to_remove.append(donor)

    return donor_to_remove


def search_leaves(user, log_id):
    """
    Search all existing wishes for a leave
    user->CustomUser
    log_id->exchange.models.Request_leave_log
    """
    depots = user.depot.all()
    # Recover all given leaves
    # gifted_leaves aren't used anymore as I expect a leave to be swap in both directions
    gifted_leaves = Give_leave.objects.filter(
        shift__date=log_id.date,
        shift__owner__depot__in=depots,
    ).exclude(shift__owner=user).values_list('shift_id', flat=True).order_by().distinct()
    logger.info("%s gifted leaves the %s found for %s", len(gifted_leaves),
                                                        log_id.date,
                                                        log_id.user)
    # Find all leaves
    available_leaves = Shift.objects.filter(
        date=log_id.date,
        start_hour=None,
        shift_name__in=LEAVES,
        owner__depot__in=depots,
    ).exclude(owner=user).order_by().distinct()
    logger.info("Total of %s leaves the %s found for %s", len(available_leaves),
                                                          log_id.date,
                                                          log_id.user)
    return gifted_leaves, available_leaves


def search_work(user_shift):
    """
    Search shifts excluding leaves
    user->CustomUser
    user_shift->Shift
    date->datetime
    """
    start_end = start_end_hour(user_shift.date, user_shift.owner)
    depots = user_shift.owner.depot.all()
    misc = Depot.objects.get(name='Misc')
    query = Q(date=user_shift.date)
    if user_shift.shift_name == RES:
        query &= Q(owner__depot__in=depots)
    else:
        query &= Q(start_hour__isnull=False) & Q(owner__depot=user_shift.depot)

    available_work = Shift.objects.filter(query).exclude(
        Q(owner=user_shift.owner) |
        Q(shift_name__in=LEAVES) |
        Q(depot=misc) |
        Q(start_hour__lt=start_end['start_hour']) |
        Q(end_hour__gt=start_end['end_hour'])
    ).order_by().distinct()
    return available_work


def write_legal_leaves(user, log_id, user_shift):
    """
    Write only legal leaves
    user->CustomUser
    log_id->Request_leave_log
    user_shift->Shift
    """
    # gifts aren't used anymore as I expect a leave to be swap in both directions
    gifts, available_leaves = search_leaves(user, log_id)
    donors = available_leaves.values_list('owner__username', flat=True)
    # Exclude unchangeable leaves
    to_remove = exclude_illegal_donors(donors, user_shift)
    Request_leave.objects.filter(request=log_id,
                                 giver_shift__owner__username__in=to_remove).delete()
    available_leaves = available_leaves.exclude(owner__username__in=to_remove)
    channel_layer = get_channel_layer()
    # Save shifts
    for give_it in available_leaves:
        # Check if available leave is not already a gift
        ask = Request_leave.objects.get_or_create(  # Here create again
            giver_shift=give_it,
            validated=False,
            request=log_id,
        )
        if ask[1]:
            notify(log_id.date, channel_layer, give_it.owner.id, 'leave')
            notify_mail(log_id.date, give_it.owner, 'leave')
            logger.info("Ask %s if he can swap his leave the %s with %s", give_it.owner,
                                                                          log_id.date,
                                                                          log_id.user)


def search_shifts(user, form, form_date, switch):
    """
    Search
    user->CustomUser object
    form->
    form_date->Datetime
    switch->Boolean
    return QuerySet with all legal Shifts
    """
    user_shift = Shift.objects.get(owner=user, date=form_date)
    hour_range = start_end_hour(form_date, user)
    if switch:
        start_hour1 = form.cleaned_data['start_hour_1']
        start_hour2 = form.cleaned_data['start_hour_2']
        end_hour1 = form.cleaned_data['end_hour_1']
        end_hour2 = form.cleaned_data['end_hour_2']
        tolerance_end = form.cleaned_data['tolerance_end']
        tolerance_start = form.cleaned_data['tolerance_start']
    else:
        start_hour1 = form.start_hour1
        start_hour2 = form.start_hour2
        end_hour1 = form.end_hour1
        end_hour2 = form.end_hour2
        tolerance_end = form.tolerance_end
        tolerance_start = form.tolerance_start

    if user_shift.depot:
        query = Q(depot=user_shift.depot) | Q(owner__depot=user_shift.depot)
        query_res = Q(owner__depot=user_shift.depot) & Q(shift_name=RES)
    else:
        query = Q(depot__in=user.depot.all()) | Q(owner__depot__in=user.depot.all())
        query_res = Q(owner__depot__in=user.depot.all()) & Q(shift_name=RES)

    query &= Q(start_hour__isnull=False)
    # Search starting from start_minus
    if start_hour1 or start_hour2:
        start = start_hour1 if start_hour1 else start_hour2
        minus = datetime.combine(form_date, start) - tolerance_start
        query &= Q(start_hour__gte=minus)
    # Search between start_minus and start_plus
    if start_hour1 and start_hour2:
        plus = datetime.combine(form_date, start_hour2) + tolerance_start
        query &= Q(start_hour__lte=plus)
    # Search starting from end_minus
    # Search between requested time
    if end_hour1 or end_hour2:
        end = end_hour1 if end_hour1 else end_hour2
        plus = datetime.combine(form_date, end) + tolerance_end
        if plus.time() <= time(6, 0):
            plus += timedelta(hours=24)
        query &= Q(end_hour__lte=plus)
    # Search between end_minus and end_plus
    if end_hour1 and end_hour2:
        minus = datetime.combine(form_date, end_hour1) - tolerance_end
        if minus.time() <= time(6, 0):
            minus += timedelta(hours=24)
        plus = datetime.combine(form_date, end_hour2) + tolerance_end
        if plus.time() <= time(6, 0):
            plus += timedelta(hours=24)
        query &= Q(end_hour__gte=minus)
        query &= Q(end_hour__lte=plus)

    user_depots = list(user.depot.all())
    shifts = Shift.objects.filter(
        query | query_res,
        date=form_date
    ).exclude(Q(owner=user) |
              Q(start_hour__lt=hour_range['start_hour']) |
              Q(end_hour__gt=hour_range['end_hour']) |
              ~(Q(depot__in=user_depots) | Q(depot__isnull=True))
    ).order_by().distinct()
    return shifts


def exclude_illegal(user, shifts):
    """
    Return shifts to be removed
    user->CustomUser
    shifts->QuerySet
    return only legal shifts
    """
    remove = set()
    for work_day in shifts:
        # Save to the logs donator's name and his shift_name
        time_range = start_end_hour(work_day.date, user)
        logger.info("%s can start at %s and end at %s", user,
                                                        time_range['start_hour'],
                                                        time_range['end_hour'])
        logger.info("Shift start at %s", work_day.start_hour)
        if work_day.start_hour and work_day.start_hour < time_range['start_hour']:
            remove.add(work_day.id)
        logger.info("Shift end at %s", work_day.end_hour)
        if work_day.end_hour and work_day.end_hour > time_range['end_hour']:
            remove.add(work_day.id)

    return shifts.filter(id__in=remove)


def exclude_illegal_shift(asker_shift, donor_shifts):
    """
    Exclude shifts that are illegal for donor
    :option asker_shift: Shift askers want to give
    :type asker_shift: Shift object
    :option donor_shifts: All shifts that asker could switch with
    :type donor_shifts: QuerySet with Shift object
    """
    remove = set()
    for donation in donor_shifts:
        time_range = start_end_hour(donation.date, donation.owner)
        logger.info("%s can start at %s and end at %s", donation.owner,
                                                        time_range['start_hour'],
                                                        time_range['end_hour'])
        logger.info("Shift start at %s", asker_shift.start_hour)
        if asker_shift.start_hour and asker_shift.start_hour < time_range['start_hour']:
            logger.info("%s can't swap his shift with %s the %s", donation.owner,
                                                                  asker_shift.owner,
                                                                  asker_shift.date)
            remove.add(donation.id)
        logger.info("Shift ends at %s", asker_shift.end_hour)
        if asker_shift.end_hour and asker_shift.end_hour > time_range['end_hour']:
            logger.info("%s can't swap his shift with %s the %s", donation.owner,
                                                                  asker_shift.owner,
                                                                  asker_shift.date)
            remove.add(donation.id)

    return donor_shifts.filter(id__in=remove)


def write_legal_shifts(user_shift, shifts, log):
    """
    Write legal shifts. Remove illegal swap offer if exists
    user_shift->Shift object
    shifts->QuerySet
    log->Request_shift_log object
    """
    to_remove = exclude_illegal_shift(user_shift, shifts)
    Request_shift.objects.filter(giver_shift_id__in=to_remove).delete()
    givers_shifts = shifts.exclude(id__in=to_remove)
    channel_layer = get_channel_layer()
    for shift in givers_shifts:
        ask = Request_shift.objects.get_or_create(
            giver_shift=shift,
            request=log,
        )
        # Notify only if it has been created
        if ask[1]:
            notify(log.date, channel_layer, shift.owner.id, 'shift')
            notify_mail(log.date, shift.owner, 'shift')
            logger.info("Ask %s if he can swap his shift the %s with %s", shift.owner,
                                                                          log.date,
                                                                          log.user)
