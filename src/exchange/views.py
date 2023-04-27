from datetime import datetime
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.db import IntegrityError
from django.db.models import Q

from calendrier.models import Shift
from .forms import LeaveForms, RequestLeaveForms
from .models import Give_leave, Request_shift_log, Request_leave_log, Request_tendency_log
from .update_shift import search_shifts, write_legal_leaves, write_legal_shifts
from .rest_time import define_art, start_end_hour, horary
from .tendency import check_depot, exclude, tendency_query, filter_users, check_legality_donor, save_tendencies


def save_leave(request):
    "Gift a leave"
    if request.method == 'POST':
        form = LeaveForms(request.POST)
        try:
            if form.is_valid():
                cleaned_date = form.cleaned_data['date']
                form_date = datetime.strptime(cleaned_date, "%Y-%m-%d")
                give = Shift.objects.get(date=form_date, owner=request.user)
                Give_leave.objects.create(shift=give)
        except IntegrityError:
            print('Congé déjà posé')
        return HttpResponseRedirect(reverse('calendar'))


def modify_shift(request):
    "Ask for a leave, to change the shift or to change the tendency"
    if request.method == 'POST':
        form = RequestLeaveForms(request.POST)
        if form.is_valid():
            requested_date = form.cleaned_data['date']
            form_date = datetime.strptime(requested_date, "%Y-%m-%d")
            hour_range = start_end_hour(form_date.date(), request.user)
            user_shift = Shift.objects.get(date=form_date,
                                           owner=request.user)
            note = form.cleaned_data['note']
            if form.cleaned_data['request_leave'] == 'request_leave':
                wishes = Request_leave_log.objects.create(
                    user=request.user, date=form_date,
                    note=note, active=True
                )
                write_legal_leaves(request.user, wishes, user_shift)
            elif form.cleaned_data['request_leave'] == 'schedule':
                query = search_shifts(request.user, form, form_date, True)
                # Shift starting from range start_hour_1 +/- tolerance
                shifts = Shift.objects.filter(
                    Q(**query)
                    | Q(date=form_date,
                        shift_name__iregex=(r'^200'),
                        owner__depot__in=query['depot__in'])
                ).exclude(Q(owner=request.user)
                          | Q(start_hour__lt=hour_range['start_hour'])
                          | Q(end_hour__gt=hour_range['end_hour'])
                          ).distinct()
                log = Request_shift_log.objects.create(
                    user=request.user,
                    date=form_date,
                    start_hour1=form.cleaned_data['start_hour_1'],
                    start_hour2=form.cleaned_data['start_hour_2'],
                    tolerance_start=form.cleaned_data['tolerance_start'],
                    end_hour1=form.cleaned_data['end_hour_1'],
                    end_hour2=form.cleaned_data['end_hour_2'],
                    tolerance_end=form.cleaned_data['tolerance_end'],
                    note=note
                )
                write_legal_shifts(user_shift, shifts, note, log)
            elif form.cleaned_data['request_leave'] == 'tendency':
                tendency_end = datetime.strptime(form.cleaned_data['date_tendency'], "%Y-%m-%d")
                end_hour = horary(False, tendency_end, request.user)
                asker_shifts = Shift.objects.filter(owner=request.user,
                                                   date__range=[form_date, tendency_end]
                                                   ).values_list('depot', 'start_hour', 'end_hour')
                depot = check_depot(request.user, asker_shifts)
                # Not sexy at all. Need to find out how to normalize a ChoiceField to boolean
                tendency = form.cleaned_data['tendency'] == 'True'
                illegal = tendency_query(request.user, hour_range['start_hour'], end_hour, tendency)
                excluded_horary = exclude(form_date, tendency_end, tendency)
                # Search for people working on the same date range
                shifts = Shift.objects.filter(
                    date__range=[form_date, tendency_end],
                    owner__depot__in=depot,
                ).exclude(illegal | excluded_horary).order_by('owner', 'date')
                # Keep only users working as long as date_range
                donors = filter_users(shifts, form_date, tendency_end)
                log = Request_tendency_log.objects.create(
                    user=request.user,
                    start_date=form_date,
                    end_date=tendency_end,
                    tendency=form.cleaned_data['tendency'],
                    note=note
                )
                # Check if it's legal for the donor
                for donor in donors:
                    donor_legal = check_legality_donor(
                        asker_shifts.first()[1],  # start_hour
                        asker_shifts.last()[2],  # end_hour
                        form_date,
                        tendency_end,
                        donor.owner
                    )
                    if donor_legal:
                        save_tendencies(log, request.user, form_date, tendency_end, donor.owner)

    return HttpResponseRedirect(reverse('calendar'))
