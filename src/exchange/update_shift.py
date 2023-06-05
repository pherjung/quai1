from datetime import datetime, timedelta, time

from calendrier.models import Shift
from .models import Give_leave, Request_leave, Request_shift
from .rest_time import start_end_hour


def exclude_illegal_donors(donors, user_shift):
    """
    Return shifts to be removed
    donors->List of donors username
    user_shift->Shift object
    return only legal shifts
    """
    donor_to_remove = list()
    for donor in donors:
        # Save to the logs donator's name and his shift_name
        time_range = start_end_hour(user_shift.date, donor)
        print('update_shift|Check', user_shift.date, 'for', donor, 'with shift', user_shift.id)
        if user_shift.start_hour and user_shift.start_hour < time_range['start_hour']:
            print('update_shift|illegal start-hour', user_shift.id, donor)
            donor_to_remove.append(donor)
        if user_shift.end_hour and user_shift.end_hour > time_range['end_hour']:
            print('update_shift|illegal, end-hour', user_shift.id, donor)
            donor_to_remove.append(donor)

    return donor_to_remove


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
    ).exclude(shift__owner=user).values_list('shift_id', flat=True).distinct()
    # Find all leaves
    available_leaves = Shift.objects.filter(
        date=log_id.date,
        start_hour=None,
        shift_name__iregex=r'(C|R)T*',
        owner__depot__in=[x.id for x in user.depot.all()]
    ).exclude(owner=user).distinct()
    return gifted_leaves, available_leaves


def write_legal_leaves(user, log_id, user_shift):
    """
    Write only legal leaves
    user->CustomUser
    log_id->Request_leave_log
    user_shift->Shift
    """
    gifts, available_leaves = search_leaves(user, log_id)
    donors = available_leaves.values_list('owner__username', flat=True)
    # Exclude unchangeable leaves
    to_remove = exclude_illegal_donors(donors, user_shift)
    Request_leave.objects.filter(request=log_id,
                                 giver_shift__owner__username__in=to_remove).delete()
    available_leaves = available_leaves.exclude(owner__username__in=to_remove)
    # Save shifts
    gift = False
    for give_it in available_leaves:
        # Check if available leave is not already a gift
        gift = bool(available_leaves.filter(id__in=gifts))
        Request_leave.objects.get_or_create(  # Here create again
            user_shift=user_shift,
            giver_shift=give_it,
            note=log_id.note,
            validated=False,
            request=log_id,
        )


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


def exclude_illegal(user, shifts, me=False):
    """
    Return shifts to be removed
    user->CustomUser
    shifts->QuerySet
    dates->Boolean. Set True if shifts has various dates
    me->Boolean. Set True if asker give a leave back
    return only legal shifts
    """
    remove = set()
    for tour in shifts:
        # Check if shift is legal for the user
        # Save to the logs donator's name and his shift_name
        owner = user if me else tour.owner.username
        if me:
            user_shift = tour
        else:
            user_shift = Shift.objects.get(owner=user, date=tour.date)

        time_range = start_end_hour(tour.date, owner)
        if user_shift.start_hour and user_shift.start_hour < time_range['start_hour']:
            remove.add(tour.id)
        if user_shift.end_hour and user_shift.end_hour > time_range['end_hour']:
            remove.add(tour.id)

    return shifts.filter(id__in=remove)


def write_legal_shifts(user_shift, shifts, note, log):
    """
    Write legal shifts. Remove illegal swap offer if exists
    user_shift->Shift object
    shifts->QuerySet
    note->str
    log->Request_shift_log object
    """
    to_remove = exclude_illegal(user_shift.owner, shifts)
    Request_shift.objects.filter(giver_shift_id__in=to_remove).delete()
    givers_shifts = shifts.exclude(id__in=to_remove)
    for shift in givers_shifts:
        Request_shift.objects.create(
            user_shift=user_shift,
            giver_shift=shift,
            note=note,
            request=log,
        )
