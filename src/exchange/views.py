from datetime import datetime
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
from calendrier.models import Shift
from .forms import LeaveForms, RequestForms
from .models import Give_leave, TakeLeave, Request_shift_log, Request_leave_log, Request_tendency_log
from .update_shift import search_shifts, search_work, write_legal_leaves, write_legal_shifts
from .rest_time import start_end_hour, horary
from .tendency import check_depot, exclude, tendency_query, filter_users, keep_legal_donors, save_tendencies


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
