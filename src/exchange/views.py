from datetime import datetime
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.db import IntegrityError
from django.db.models import Q
from django.db.models import Count

from calendrier.models import Shift
from quai1.const import LEAVES
from .forms import LeaveForms, RequestLeaveForms
from .models import Give_leave, Request_shift_log, Request_leave_log, Request_tendency_log, Request_tendency
from .update_shift import search_shifts, write_legal_leaves, write_legal_shifts
from .rest_time import define_art, start_end_hour, horary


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
                end_hour = start_end_hour(tendency_end, request.user)
                asker_shifts = Shift.objects.filter(owner=request.user,
                                                   date__range=[form_date, tendency_end]
                                                   ).values_list('depot', 'start_hour', 'end_hour')
                asker_depots = asker_shifts.values_list('depot').exclude(depot__isnull=True).order_by().distinct()
                match len(asker_depots):
                    case 0:
                        depots = request.depots.all()
                    case 1:
                        depot = asker_depots[0][0]
                    case _:
                        print('There are several depots in this serie. Not yet managed')
                        depot = None

                # Not sexy at all. Need to find out how to normalize a ChoiceField to boolean
                if form.cleaned_data['tendency'] == 'True':
                    # Search night shift
                    start = Q(date=form_date) & \
                        Q(start_hour__lte=form_date.replace(hour=8)) | \
                        Q(date=tendency_end) & \
                        Q(start_hour__lte=tendency_end.replace(hour=8))
                else:
                    # Search morning shift
                    start = Q(date=form_date,
                              end_hour__gte=form_date.replace(hour=17)) | \
                        Q(date=tendency_end,
                          end_hour__gte=tendency_end.replace(hour=17))

                exclude = Q(owner=request.user) | \
                    Q(shift_name__in=LEAVES) | \
                    Q(date=form_date, start_hour__lte=hour_range['start_hour']) | \
                    Q(date=tendency_end,
                      end_hour__gte=end_hour['end_hour'])
                # Search for people working on the same date range
                shifts = Shift.objects.filter(
                    date__range=[form_date, tendency_end],
                    owner__depot=depot,
                ).exclude(exclude | start).order_by('owner', 'date')
                # Keep only users working as long as date_range
                date_range = (tendency_end-form_date).days+1
                user_counted = shifts.values('owner').annotate(total=Count('owner'))
                to_exclude = user_counted.exclude(total=date_range).values('owner')
                shifts = shifts.exclude(owner__in=to_exclude)
                users = shifts.distinct('owner')
                log = Request_tendency_log.objects.create(
                    user=request.user,
                    start_date=form_date,
                    end_date=tendency_end,
                    tendency=form.cleaned_data['tendency'],
                    note=note
                )
                # Check if it's legal for the donor
                asker_start = asker_shifts[0][1]
                asker_end = asker_shifts[date_range-1][2]
                for user in users:
                    donor_start = horary(True, form_date, user.owner)
                    if not asker_start:
                        asker_start = donor_start

                    donor_end = horary(False, tendency_end, user.owner)
                    if not asker_end:
                        asker_end = donor_end

                    # Only keeep legal changes
                    if asker_start >= donor_start and donor_end >= asker_end:
                        req = Request_tendency.objects.create(request=log)
                        req.user_shifts.add(*Shift.objects.filter(owner=request.user,
                                                                  date__range=[form_date,
                                                                               tendency_end]))
                        req.giver_shifts.add(*shifts.filter(owner=user.owner))
    return HttpResponseRedirect(reverse('calendar'))
