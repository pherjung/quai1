from datetime import datetime, time
import logging
from channels.layers import get_channel_layer
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.db import IntegrityError

from quai1.notification import notify
from calendarManager.send_mail import notify_mail
from calendarManager.main import update_tendency as up_tendency
from calendrier.models import Shift
from . import forms
from . import models as md
from . import tendency as td
from .update_shift import search_shifts, search_work, write_legal_leaves, write_legal_shifts
from .rest_time import horary


logger = logging.getLogger('quai1')
leave_logger = logging.getLogger('leave_bug')

@login_required
def gift_leave(request):
    "Gift a leave"
    url = reverse('calendar')
    if request.method == 'POST':
        form = forms.LeaveForms(request.POST)
        try:
            if form.is_valid():
                form_date = form.cleaned_data['date']
                give = Shift.objects.get(date=form_date, owner=request.user)
                public = form.cleaned_data['public']
                note = form.cleaned_data['note']
                gift = md.Give_leave.objects.create(shift=give, public=public, note=note)
                work = search_work(give)
                objs = []
                channel_layer = get_channel_layer()
                for shift in work:
                    objs.append(md.TakeLeave(receiver=shift.owner, request=gift, shift=shift))
                    notify(form_date, channel_layer, shift.owner.id, 'holiday')

                md.TakeLeave.objects.bulk_create(objs)
                # Notify each connected users
                logger.info("%s gifted his leave from %s", request.user, form_date)
        except IntegrityError:
            logger.error("%s gifted twice his leave from %s", request.user, form_date)
            logger.info("[TO-DO] Need to inform the user")

        url = f"{reverse('calendar')}?month={form_date.year}-{form_date.month}"
        return HttpResponseRedirect(url)


@login_required
def update_gift(request):
    "Modify comment"
    if request.method == 'POST':
        form = forms.DeleteForm(request.POST)
        if form.is_valid():
            log = md.Give_leave.objects.get(shift__owner=request.user, shift=form.cleaned_data['leave'])
            data = {
                'date': form.cleaned_data['date'],
                'leave': form.cleaned_data['leave'],
                'note': log.note,
            }
            new_form = forms.LeaveForms(initial=data)
            return render(request, 'exchange/update_gift.html', {'form': new_form})


@login_required
def save_update_gift(request):
    "Save updated comment"
    url = reverse('calendar')
    if request.method == 'POST':
        form = forms.LeaveForms(request.POST)
        if form.is_valid():
            date = form.cleaned_data['date']
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            log = md.Give_leave.objects.filter(
                shift__owner=request.user,
                shift__date=date,
            )
            if 'save-leave' in request.POST:
                log.update(note=form.cleaned_data['note'], public=form.cleaned_data['public'])

    return HttpResponseRedirect(url)

@login_required
def modify_shift(request):
    "Ask for a leave, to change the shift or to change the tendency"
    url = reverse('calendar')
    if request.method == 'POST':
        form = forms.RequestForms(request.POST)
        if form.is_valid():
            requested_date = form.cleaned_data['date']
            form_date = datetime.strptime(requested_date, "%Y-%m-%d")
            url = f"{reverse('calendar')}?month={form_date.year}-{form_date.month}"
            user_shift = Shift.objects.get(date=form_date, owner=request.user)
            note = form.cleaned_data['note']
            shift_content = form.cleaned_data['shift_content']
            public = form.cleaned_data['public']
            wish = form.cleaned_data['request_leave']
            try:
                match wish:
                    case 'request_leave':
                        wishes = md.Request_leave_log.objects.create(
                            user=request.user,
                            date=form_date,
                            user_shift=user_shift,
                            shift_content=shift_content,
                            note=note,
                            public=public,
                        )
                        logger.info("%s wishes a leave on %s", request.user, form_date)
                        write_legal_leaves(request.user, wishes, user_shift)
                    case 'schedule':
                        # Search shift starting from range start_hour_1 +/- tolerance
                        values = {
                            'start_hour1': form.cleaned_data['start_hour_1'],
                            'start_hour2': form.cleaned_data['start_hour_2'],
                            'end_hour1': form.cleaned_data['end_hour_1'],
                            'end_hour2': form.cleaned_data['end_hour_2'],
                            'tolerance_end': form.cleaned_data['tolerance_end'],
                            'tolerance_start': form.cleaned_data['tolerance_start']
                        }
                        shifts = search_shifts(request.user, values, form_date)
                        log = md.Request_shift_log.objects.create(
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
                            shift_content=shift_content,
                            note=note
                        )
                        logger.info("%s wishes to modify his shift on %s", request.user, form_date)
                        write_legal_shifts(user_shift, shifts, log)
                    case 'schedule_content':
                        if form.cleaned_data['content_hour'] == 'keep_horary' and user_shift.start_hour:
                            start_hour = user_shift.start_hour.time()
                            tolerance_start = form.cleaned_data['tolerance_start']
                            end_hour = user_shift.end_hour.time()
                            tolerance_end = form.cleaned_data['tolerance_end']
                        else:
                            start_hour, end_hour = None, None

                        values = {
                            'start_hour1': start_hour,
                            'start_hour2': None,
                            'end_hour1': end_hour,
                            'end_hour2': None,
                            'tolerance_end': form.cleaned_data['tolerance_end'],
                            'tolerance_start': form.cleaned_data['tolerance_start']
                        }
                        shifts = search_shifts(request.user, values, form_date)
                        log = md.Request_shift_log.objects.create(
                            user=request.user,
                            user_shift=user_shift,
                            date=form_date,
                            start_hour1=start_hour,
                            tolerance_start=form.cleaned_data['tolerance_start'],
                            end_hour1=end_hour,
                            tolerance_end=form.cleaned_data['tolerance_end'],
                            public=public,
                            shift_content=shift_content,
                            note=note
                        )
                        logger.info("%s wishes to modify the content of his shift on %s", request.user, form_date)
                        write_legal_shifts(user_shift, shifts, log)
                    case 'tendency':
                        tendency_end = datetime.strptime(form.cleaned_data['date_tendency'], "%Y-%m-%d")
                        start_hour = horary(True, form_date, request.user)
                        end_hour = horary(False, tendency_end, request.user)
                        asker_shifts = Shift.objects.filter(owner=request.user,
                                                            date__range=[form_date, tendency_end])
                        query = td.check_depot(asker_shifts)
                        # Not sexy at all. Need to find out how to normalize a ChoiceField to boolean
                        tendency = form.cleaned_data['tendency'] == 'True'
                        illegal = td.tendency_query(request.user, start_hour, end_hour)
                        excluded_horary = td.exclude(form_date, tendency_end, tendency)
                        # Search for people working on the same date range
                        shifts = Shift.objects.filter(query)
                        shifts = shifts.exclude(illegal | excluded_horary).order_by('owner', 'date')
                        log = md.Request_tendency_log.objects.create(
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
                        donors = td.filter_users(shifts.order_by('date').distinct())
                        logger.info("Found %s donors", len(donors))
                        donations = []
                        asker_shifts = asker_shifts.values_list('depot', 'start_hour', 'end_hour')
                        for donor in donors:
                            donations.extend(td.keep_legal_donors(list(donor), tendency, asker_shifts))

                        channel_layer = get_channel_layer()
                        for i, donation in enumerate(donations):
                            created = td.save_tendencies(log, donation[0], donation[1], donation[2])
                            if i+1 == len(donations):
                                break

                            not_same_donor = donation[2] != donations[i+1][2]
                            not_same_date1 = donation[0] != donations[i+1][0]
                            difference = any([not_same_donor, not_same_date1])
                            if created and difference:
                                notify(donation[0], channel_layer, donation[2].id, 'tendency')
                                notify_mail(donation[0], donation[2], log.user.get_full_name(), 'tendency', donation[1])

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
        form = forms.ModifyLeaveForm(request.POST)
        if form.is_valid():
            log = md.Request_leave_log.objects.get(user=request.user, id=form.cleaned_data['leave'])
            data = {
                'date': form.cleaned_data['date'].strftime("%d.%m.%Y"),
                'leave': form.cleaned_data['leave'],
                'shift_content': log.shift_content,
                'note': log.note,
                'public': log.public
            }
            new_form = forms.RequestLeaveForm(initial=data)
            return render(request, 'exchange/modify_leave.html', {'form': new_form})


@login_required
def save_update_leave(request):
    "Save updated leave"
    url = reverse('calendar')
    if request.method == 'POST':
        form = forms.RequestLeaveForm(request.POST)
        if form.is_valid():
            date = form.cleaned_data['date']
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            log = md.Request_leave_log.objects.filter(
                user=request.user,
                id=form.cleaned_data['leave'],
                date=date,
            )
            if 'save-leave' in request.POST:
                log.update(
                    shift_content=form.cleaned_data['shift_content'],
                    note=form.cleaned_data['note'],
                    public=form.cleaned_data['public'],
                )

    return HttpResponseRedirect(url)


@login_required
def update_shift(request):
    "Let user update his wish"
    if request.method == 'POST':
        form = forms.ModifyLeaveForm(request.POST)
        if form.is_valid():
            log = md.Request_shift_log.objects.get(user=request.user, id=form.cleaned_data['leave'])
            data = {
                'date': form.cleaned_data['date'].strftime("%d.%m.%Y"),
                'leave': form.cleaned_data['leave'],
                'shift_content': log.shift_content,
                'note': log.note,
                'public': log.public
            }
            new_form = forms.RequestShiftForm(initial=data)
            return render(request, 'exchange/modify_shift.html', {'form': new_form})


@login_required
def save_update_shift(request):
    "Save updated shift"
    url = reverse('calendar')
    if request.method == 'POST':
        form = forms.RequestShiftForm(request.POST)
        if form.is_valid():
            date = form.cleaned_data['date']
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            logs = md.Request_shift_log.objects.filter(
                user=request.user,
                id=form.cleaned_data['leave'],
                date=date,
            )
            if 'save-shift' in request.POST:
                helps = md.Request_shift.objects.filter(request=logs.first())
                logs.update(
                    start_hour1=form.cleaned_data['start_modify_hour_1'],
                    start_hour2=form.cleaned_data['start_modify_hour_2'],
                    end_hour1=form.cleaned_data['end_modify_hour_1'],
                    end_hour2=form.cleaned_data['end_modify_hour_2'],
                    shift_content=form.cleaned_data['shift_content'],
                    note=form.cleaned_data['note'],
                    public=form.cleaned_data['public'],
                )
                log = logs.first()
                values = {
                    'start_hour1': log.start_hour1,
                    'start_hour2': log.start_hour2,
                    'end_hour1': log.end_hour1,
                    'end_hour2': log.end_hour2,
                    'tolerance_end': log.tolerance_end,
                    'tolerance_start': log.tolerance_start
                }
                shifts = search_shifts(request.user, values, date)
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
        form = forms.ModifyLeaveForm(request.POST)
        if form.is_valid():
            log = md.Request_tendency_log.objects.get(user=request.user, id=form.cleaned_data['leave'])
            date = datetime.combine(form.cleaned_data['date'], time(0, 0))
            data = td.return_end_tendency(date, request.user)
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
            new_form = forms.RequestTendencyForm(initial=data)
            new_form.fields['date_tendency'].choices = choices
            return render(request, 'exchange/modify_tendency.html', {'form': new_form})


@login_required
def save_update_tendency(request):
    "Save updated tendency"
    url = reverse('calendar')
    if request.method == 'POST':
        form = forms.RequestTendencyForm(request.POST)
        form.fields['date_tendency'].choices = [(request.POST.get('date_tendency'), '')]
        if form.is_valid():
            date = form.cleaned_data['date']
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            log = md.Request_tendency_log.objects.filter(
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


@login_required
def delete_wish(request):
    "Delete schedule or requested leave"
    url = reverse('calendar')
    if request.method == 'POST':
        channel_layer = get_channel_layer()
        form = forms.DeleteForm(request.POST)
        if form.is_valid():
            date = form.cleaned_data['date']
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            match request.POST['shift']:
                case 'gift':
                    gifted = md.Give_leave.objects.filter(
                        shift=form.cleaned_data['leave'],
                        shift__owner=request.user
                    )
                    gives = md.TakeLeave.objects.filter(request=gifted.first())
                    date_notify = gifted.first().shift.date
                    donors = gives.values_list('receiver__id', flat=True)
                    for user in donors:
                        notify(date_notify, channel_layer, user, 'delete-holiday')
                    gives.delete()
                    gifted.delete()
                    logger.info("%s deletes his gifted leave", request.user)
                case 'shift':
                    shifts = md.Request_shift.objects.filter(
                        request__id=form.cleaned_data['leave'],
                        request__user=request.user,
                    )
                    if shifts:
                        date_notify = shifts.first().request.date
                        donors = shifts.values_list('giver_shift__owner__id', flat=True)
                        for user in donors:
                            notify(date_notify, channel_layer, user, 'delete')
                        shifts.delete()

                    logger.info("%s doesn't want to modify his shift anymore", request.user)
                    md.Request_shift_log.objects.filter(
                        id=form.cleaned_data['leave'],
                        user=request.user,
                    ).delete()
                case 'tendency':
                    tendencies = md.Request_tendency.objects.filter(
                        request__id=form.cleaned_data['leave'],
                        user_shifts__owner=request.user,
                    )
                    if tendencies:
                        date_notify = tendencies.values_list('start_date')
                        donors = tendencies.values_list('donor__id', 'start_date')
                        for user in donors:
                            notify(user[1], channel_layer, user[0], 'delete')

                        tendencies.delete()

                    logger.info("%s doesn't want to modify his tendency anymore", request.user)
                    md.Request_tendency_log.objects.filter(
                        id=form.cleaned_data['leave'],
                        user=request.user,
                    ).delete()
                case 'leave':
                    leaves = md.Request_leave.objects.filter(
                        request__user=request.user,
                        request__id=form.cleaned_data['leave'],
                    )
                    if leaves:
                        date_notify = leaves.first().request.date
                        donors = leaves.values_list('giver_shift__owner__id', flat=True)
                        for user in donors:
                            notify(date_notify, channel_layer, user, 'delete')

                    logger.info("%s dooesn't want a leave anymore", request.user)
                    leave_logger.info("%s delete his RequestLeaveLog", request.user)
                    md.Request_leave_log.objects.filter(
                        user=request.user,
                        id=form.cleaned_data['leave'],
                    ).delete()
    else:
        forms.DeleteForm()

    return HttpResponseRedirect(url)
