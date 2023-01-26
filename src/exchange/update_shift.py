from datetime import datetime, timedelta, time

from calendrier.models import Shift
from .models import Give_leave, Request_leave, Request_shift
from .rest_time import start_end_hour


def search_leaves(user, log_id):
    """
    Search all existing wishes for a leave
    user->CustomUser
    log_id->exchange.models.Request_leave_log
    """
    # Recover all given leaves
    gifted_leaves = Give_leave.objects.filter(
        shift__date=log_id.date,
        shift__owner__depot__in=[x.id for x in user.depot.all()],
    ).exclude(shift__owner=user).values_list('shift_id').distinct()
    # Recover ID of all leaves not owned by requester
    available_leaves = Shift.objects.filter(
        date=log_id.date,
        start_hour=None,
        shift_name__iregex=r'(C|R)T*',
        owner__depot__in=[x.id for x in user.depot.all()]
    ).exclude(owner=user).distinct()
    return gifted_leaves, list(available_leaves)


def write_legal_leaves(user, log_id, user_shift):
    """
    Write legal leaves. Remove illegal leaves offer if exist
    user->CustomUser
    log_id->exchange.models.Request_leave_log
    user_shift->calendrier.models.Shift
    """
    gifts, available_leaves = search_leaves(user, log_id)
    # Exclude unchangeable leaves
    to_remove = exclude_illegal(user, available_leaves)
    Request_leave.objects.filter(giver_shift_id__in=to_remove).delete()
    [available_leaves.remove(illegal) for illegal in to_remove]
    # Save shifts
    give_it = 0
    gift = False  # Useful in case len(give) is 0
    while give_it < len(available_leaves):
        for index in enumerate(gifts):
            gift = bool(available_leaves[give_it].id in gifts[index[0]])

        Request_leave.objects.get_or_create(
            user_shift=user_shift,
            giver_shift=available_leaves[give_it],
            note=log_id.note,
            validated=gift,
            request=log_id,
        )
        give_it += 1


def search_shifts(user, form, form_date, switch):
    """
    Search
    user->CustomUser object
    form->
    form_date->
    switch->Boolean
    """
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

    query = {'date': form_date,
             'depot__in': [x.id for x in user.depot.all()],
             }
    condition = 0
    condition += bool(start_hour1)
    condition += bool(start_hour2)
    condition += 3 if end_hour1 else 0
    condition += 3 if end_hour2 else 0
    match condition:
        # Search starting from start_minus
        case 1:
            start = start_hour1 if start_hour1 else start_hour2
            minus = datetime.combine(form_date, start) - tolerance_start
            query['start_hour__gt'] = minus
        # Search between start_minus and start_plus
        case 2:
            minus = datetime.combine(form_date, start_hour1) - tolerance_start
            plus = datetime.combine(form_date, start_hour2) + tolerance_start
            query['start_hour__range'] = [minus, plus]
        # Search starting from end_minus
        # Search between requested time
        case 3:
            end = end_hour1 if end_hour1 else end_hour2
            plus = datetime.combine(form_date, end) + tolerance_end
            if plus.time() <= time(6, 0):
                plus += timedelta(hours=24)
            query['end_hour__lt'] = plus
        # Search between end_minus and end_plus
        case 6:
            minus = datetime.combine(form_date, end_hour1) - tolerance_end
            if minus.time() <= time(6, 0):
                minus += timedelta(hours=24)
            plus = datetime.combine(form_date, end_hour2) + tolerance_end
            if plus.time() <= time(6, 0):
                plus += timedelta(hours=24)
            query['end_hour__range'] = [minus, plus]
        case 4:
            start = start_hour1 if start_hour1 else start_hour2
            minus = datetime.combine(form_date, start) - tolerance_start
            end = end_hour1 if end_hour1 else end_hour2
            plus = datetime.combine(form_date, end) + tolerance_end
            if plus.time() <= time(6, 0):
                plus += timedelta(hours=24)
            query['start_hour__gt'] = minus
            query['end_hour__lt'] = plus
        case _:
            # To-do
            print('catch false case')
    return query


def exclude_illegal(user, shifts, dates=False, me=False):
    """
    Return shifts to be removed
    user->CustomUser
    shifts->QuerySet
    dates->Boolean. Set True if shifts has various dates
    me->Boolean. Set True if asker give a leave back
    return only legal shifts
    """
    remove = set()
    if not dates and shifts:
        user_shift = Shift.objects.get(owner=user, date=shifts[0].date)
    for tour in list(shifts):
        # Check if my shift is legal for tour.owner
        owner = user if me else tour.owner.username
        if dates:
            user_shift = Shift.objects.get(date=tour.date,
                                           owner=user)

        time_range = start_end_hour(tour.date, owner)
        if user_shift.start_hour and user_shift.start_hour < time_range['start_hour']:
            remove.add(tour)
        if user_shift.end_hour and user_shift.end_hour > time_range['end_hour']:
            remove.add(tour)

    return remove


def write_legal_shifts(user_shift, shifts, note, log):
    """
    Write legal shifts. Remove illegal swap offer if exists
    user_shift->Shift object
    shifts->QuerySet
    note->str
    log->Request_shift_log object
    """
    to_remove = exclude_illegal(user_shift.owner, shifts)
    users_shifts = list(shifts)
    Request_shift.objects.filter(giver_shift_id__in=to_remove).delete()
    [users_shifts.remove(illegal) for illegal in to_remove]
    shift_it = 0
    while shift_it < len(users_shifts):
        Request_shift.objects.create(
            user_shift=user_shift,
            giver_shift=shifts[shift_it],
            note=note,
            request=log,
        )
        shift_it += 1
