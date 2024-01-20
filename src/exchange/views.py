from datetime import datetime, time
import logging
from channels.layers import get_channel_layer
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.db import IntegrityError
from django.db.models import Q

from quai1.const import RES
from quai1.notification import notify
from calendarManager.update import all_shifts
from calendarManager.main import update_tendency as up_tendency
from calendrier.models import Shift
from .forms import LeaveForms, RequestForms, ModifyLeaveForm, RequestLeaveForm, RequestShiftForm, RequestTendencyForm
from .models import Give_leave, TakeLeave, Request_shift_log, Request_shift, Request_leave_log, Request_tendency_log
from .update_shift import search_shifts, search_work, write_legal_leaves, write_legal_shifts
from .rest_time import start_end_hour, horary
from .tendency import return_end_tendency, check_depot, exclude, tendency_query, filter_users, keep_legal_donors, save_tendencies


logger = logging.getLogger('quai1')

@login_required
def gift_leave(request):
    "Gift a leave"
    url = reverse('calendar')
    if request.method == 'POST':
        form = LeaveForms(request.POST)
        try:
            if form.is_valid():
                cleaned_date = form.cleaned_data['date']
                form_date = datetime.strptime(cleaned_date, "%Y-%m-%d")
                give = Shift.objects.get(date=form_date, owner=request.user)
                public = form.cleaned_data['public']
                gift = Give_leave.objects.create(shift=give, public=public)
                work = search_work(request.user, form_date)
                objs = []
                channel_layer = get_channel_layer()
                for shift in work:
                    objs.append(TakeLeave(receiver=shift.owner, request=gift, shift=shift))
                    notify(form_date, channel_layer, shift.owner.id, 'holiday')

                TakeLeave.objects.bulk_create(objs)
                # Notify each connected users
                logger.info("%s gifted his leave from %s", request.user, cleaned_date)
        except IntegrityError:
            logger.error("%s gifted twice his leave from %s", request.user, cleaned_date)
            logger.info("[TO-DO] Need to inform the user")

        url = f"{reverse('calendar')}?month={form_date.year}-{form_date.month}"
        return HttpResponseRedirect(url)


@login_required
def modify_shift(request):
    "Ask for a leave, to change the shift or to change the tendency"
    url = reverse('calendar')
    if request.method == 'POST':
        form = RequestForms(request.POST)
        if form.is_valid():
            requested_date = form.cleaned_data['date']
            form_date = datetime.strptime(requested_date, "%Y-%m-%d")
            url = f"{reverse('calendar')}?month={form_date.year}-{form_date.month}"
            hour_range = start_end_hour(form_date, request.user)
            user_shift = Shift.objects.get(date=form_date,
                                           owner=request.user)
            note = form.cleaned_data['note']
            public = form.cleaned_data['public']
            wish = form.cleaned_data['request_leave']
            try:
                match wish:
                    case 'request_leave':
                        wishes = Request_leave_log.objects.create(
                            user=request.user,
                            date=form_date,
                            user_shift=user_shift,
                            note=note,
                            public=public,
                        )
                        logger.info("%s wishes a leave on %s", request.user, form_date)
                        write_legal_leaves(request.user, wishes, user_shift)
                    case 'schedule':
                        query = search_shifts(request.user, form, form_date, True)
                        # Shift starting from range start_hour_1 +/- tolerance
                        shifts = Shift.objects.filter(
                            Q(**query) |
                            Q(date=form_date,
                              shift_name__in=RES,
                              owner__depot__in=query['depot__in'])
                        ).exclude(Q(owner=request.user) |
                                  Q(start_hour__lt=hour_range['start_hour']) |
                                  Q(end_hour__gt=hour_range['end_hour'])
                                  ).distinct()
                        log = Request_shift_log.objects.create(
                            user=request.user,
                            user_shift=user_shift,
                            date=form_date,
                            start_hour1=form.cleaned_data['start_hour_1'],
                            start_hour2=form.cleaned_data['start_hour_2'],
                            tolerance_start=form.cleaned_data['tolerance_start'],
                            end_hour1=form.cleaned_data['end_hour_1'],
                            end_hour2=form.cleaned_data['end_hour_2'],
                            tolerance_end=form.cleaned_data['tolerance_end'],
                            public=public,
                            note=note
                        )
                        logger.info("%s wishes to modify his shift on %s", request.user, form_date)
                        write_legal_shifts(user_shift, shifts, log)
                    case 'tendency':
                        tendency_end = datetime.strptime(form.cleaned_data['date_tendency'], "%Y-%m-%d")
                        end_hour = horary(False, tendency_end, request.user)
                        asker_shifts = Shift.objects.filter(owner=request.user,
                                                            date__range=[form_date, tendency_end])
                        query = check_depot(asker_shifts)
                        # Not sexy at all. Need to find out how to normalize a ChoiceField to boolean
                        tendency = form.cleaned_data['tendency'] == 'True'
                        illegal = tendency_query(request.user, hour_range['start_hour'], end_hour)
                        excluded_horary = exclude(form_date, tendency_end, tendency)
                        # Search for people working on the same date range
                        shifts = Shift.objects.filter(query)
                        shifts = shifts.exclude(illegal | excluded_horary).order_by('owner', 'date')
                        log = Request_tendency_log.objects.create(
                            user=request.user,
                            start_date=form_date,
                            end_date=tendency_end,
                            tendency=tendency,
                            public=public,
                            note=note
                        )
                        log.user_shifts.add(*asker_shifts)
                        logger.info("%s wishes to modify his tendency from %s to %s", request.user,
                                                                                      form_date,
                                                                                      tendency_end)
                        # Keep only legal possibilities and save them
                        donors = filter_users(shifts.order_by().distinct('id'))
                        logger.info("Found %s donors", len(donors))
                        donations = []
                        asker_shifts = asker_shifts.values_list('depot', 'start_hour', 'end_hour')
                        for donor in donors:
                            donations.extend(keep_legal_donors(list(donor), tendency, asker_shifts))

                        for donation in donations:
                            save_tendencies(log, donation[0], donation[1], donation[2])
            except IntegrityError:
                match wish:
                    case 'request_leave':
                        wish_txt = 'un congé'
                    case 'schedule':
                        wish_txt = 'de modifier votre tour'
                    case 'tendency':
                        wish_txt = 'de changer votre tendance'

                context = {'date': form_date,
                           'wish': wish_txt}
                return render(request, "exchange/duplicate.html", context)

    return HttpResponseRedirect(url)


@login_required
def update_leave(request):
    "Let user update his wish"
    if request.method == 'POST':
        form = ModifyLeaveForm(request.POST)
        if form.is_valid():
            log = Request_leave_log.objects.get(user=request.user, id=form.cleaned_data['leave'])
            data = {
                'date': form.cleaned_data['date'].strftime("%d.%m.%Y"),
                'leave': form.cleaned_data['leave'],
                'note': log.note,
                'public': log.public
            }
            new_form = RequestLeaveForm(initial=data)
            return render(request, 'exchange/modify_leave.html', {'form': new_form})


@login_required
def save_update_leave(request):
    "Save updated leave"
    url = reverse('calendar')
    if request.method == 'POST':
        form = RequestLeaveForm(request.POST)
        if form.is_valid():
            date = form.cleaned_data['date']
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            log = Request_leave_log.objects.filter(
                user=request.user,
                id=form.cleaned_data['leave'],
                date=date,
            )
            if 'save-leave' in request.POST:
                log.update(
                    note=form.cleaned_data['note'],
                    public=form.cleaned_data['public'],
                )

    return HttpResponseRedirect(url)


@login_required
def update_shift(request):
    "Let user update his wish"
    if request.method == 'POST':
        form = ModifyLeaveForm(request.POST)
        if form.is_valid():
            log = Request_shift_log.objects.get(user=request.user, id=form.cleaned_data['leave'])
            start = any([log.start_hour1, log.start_hour2])
            end = any([log.end_hour1, log.end_hour2])
            data = {
                'date': form.cleaned_data['date'].strftime("%d.%m.%Y"),
                'leave': form.cleaned_data['leave'],
                'start_modify': start,
                'start_modify_hour_1': log.start_hour1,
                'start_modify_hour_2': log.start_hour2,
                'end_modify': end,
                'end_modify_hour_1': log.end_hour1,
                'end_modify_hour_2': log.end_hour2,
                'note': log.note,
                'public': log.public
            }
            new_form = RequestShiftForm(initial=data)
            return render(request, 'exchange/modify_shift.html', {'form': new_form})


@login_required
def save_update_shift(request):
    "Save updated shift"
    url = reverse('calendar')
    if request.method == 'POST':
        form = RequestShiftForm(request.POST)
        if form.is_valid():
            date = form.cleaned_data['date']
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            logs = Request_shift_log.objects.filter(
                user=request.user,
                id=form.cleaned_data['leave'],
                date=date,
            )
            if 'save-shift' in request.POST:
                helps = Request_shift.objects.filter(request=logs.first())
                logs.update(
                    start_hour1=form.cleaned_data['start_modify_hour_1'],
                    start_hour2=form.cleaned_data['start_modify_hour_2'],
                    end_hour1=form.cleaned_data['end_modify_hour_1'],
                    end_hour2=form.cleaned_data['end_modify_hour_2'],
                    note=form.cleaned_data['note'],
                    public=form.cleaned_data['public'],
                )
                log = logs.first()
                query = search_shifts(request.user, log, date, False)
                shifts = all_shifts(date, query, request.user)
                to_delete = helps.exclude(giver_shift__in=shifts)
                channel_layer = get_channel_layer()
                for user in to_delete:
                    notify(date, channel_layer, user.giver_shift.owner.id, 'delete')

                to_delete.delete()
                write_legal_shifts(log.user_shift, shifts, log)

    return HttpResponseRedirect(url)


@login_required
def update_tendency(request):
    "Let user update his wish"
    if request.method == 'POST':
        form = ModifyLeaveForm(request.POST)
        if form.is_valid():
            log = Request_tendency_log.objects.get(user=request.user, id=form.cleaned_data['leave'])
            date = datetime.combine(form.cleaned_data['date'], time(0, 0))
            data = return_end_tendency(date, request.user)
            choices = []
            for i in data[1]:
                choices.append((i, i.strftime('%d.%m.%Y')))

            data = {
                'date': date.strftime("%d.%m.%Y"),
                'tendency': log.tendency,
                'leave': form.cleaned_data['leave'],
                'note': log.note,
                'public': log.public
            }
            new_form = RequestTendencyForm(initial=data)
            new_form.fields['date_tendency'].choices = choices
            return render(request, 'exchange/modify_tendency.html', {'form': new_form})


@login_required
def save_update_tendency(request):
    "Save updated tendency"
    url = reverse('calendar')
    if request.method == 'POST':
        form = RequestTendencyForm(request.POST)
        form.fields['date_tendency'].choices = [(request.POST.get('date_tendency'), '')]
        if form.is_valid():
            date = form.cleaned_data['date']
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            log = Request_tendency_log.objects.filter(
                user=request.user,
                # Rename leave to wish
                id=form.cleaned_data['leave'],
                start_date=date,
            )
            if 'save-tendency' in request.POST:
                log.update(
                    end_date=form.cleaned_data['date_tendency'],
                    tendency=form.cleaned_data['tendency'],
                    note=form.cleaned_data['note'],
                    public=form.cleaned_data['public'],
                )
                up_tendency(request.user, log)

    return HttpResponseRedirect(url)
