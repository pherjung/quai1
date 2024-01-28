import logging
import re
from datetime import datetime
from channels.layers import get_channel_layer

from django.contrib.auth.decorators import login_required
from django.utils.translation import gettext_lazy as _
from django.shortcuts import render
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.core.mail import send_mail
from quai1.const import LEAVES
from quai1.notification import notify
from calendrier.models import Shift
from exchange.models import Request_leave, TakeLeave, Request_shift, Request_tendency
import inform.possibility as poss
from . import forms



logger = logging.getLogger('quai1')


def extract_dates(datepicker):
    regex_match = r'[\d4]{4}-[\d]{2}-[\d]{2}'
    return re.findall(regex_match, datepicker)


@login_required
def accept(request):
    """
    Accept or decline leaves or shifts
    """
    if request.method == 'POST':
        shift = request.POST['id']
        status = request.POST.get('status')
        accepted = status == 'Accept'
        kind = request.POST.get('kind')
        match kind:
            case 'shift':
                dates = None
                form = forms.AcceptDeclineShiftForm(request.POST)
            case _:
                wished_back = request.POST['accept_decline_date']
                form = forms.AcceptDeclineDateForm(request.POST)
                form.fields['accept_decline_date'].choices = [(wished_back, (wished_back))]

        if form.is_valid():
            request_id = form.cleaned_data['request']
            date = form.cleaned_data['date']
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            match kind:
                case 'shift':
                    shifts = Request_shift.objects.filter(
                            request__user_shift=shift,
                            giver_shift__owner=request.user
                    )
                    shifts.update(accepted=accepted)
                    shift_1 = shifts.first()
                    user = shift_1.request.user
                    date_notify = shift_1.request.date
                    value = _("le %(day)s.") % {"day": date_notify.strftime('%d.%m.%Y')}
                    logger.info("%s agrees to swap his shift the %s with %s", request.user,
                                                                              shift_1.request.date,
                                                                              shift_1.request.user)
                # Decline leave
                case _ as art if not art and not accepted:
                    leave_user = Request_leave.objects.filter(
                            request_id=request_id,
                            giver_shift__owner=request.user
                    )
                    leave_user.update(accepted=False)
                    lv = leave_user.first()
                    logger.info("%s declines to swap his leave the %s with %s", request.user,
                                                                                lv.request.date,
                                                                                lv.giver_shift.date)
                # Accepted leave
                case _ as art if not art and accepted:
                    # 0001-01-01
                    wished_back = form.cleaned_data['accept_decline_date']
                    if wished_back == 'default':
                        selected_dates = extract_dates(form.cleaned_data['datepicker'])
                    else:
                        selected_dates = []

                    reqs = Request_leave.objects.filter(
                        request_id=request_id,
                        giver_shift__owner=request.user)
                    reqs.update(accepted=True)
                    req = reqs.first()
                    user = req.request.user
                    date_notify = req.request.date
                    value = _("le %(day)s.") % {"day": date_notify.strftime('%d.%m.%Y')}
                    take = TakeLeave.objects.filter(
                        shift__date=date_notify,
                        receiver=user,
                        request__shift__owner=request.user,
                    ).update(taken=True)
                    TakeLeave.objects.filter(
                        request__shift__date=date_notify,
                        request__shift__owner=request.user).exclude(id=take).update(taken=False)
                    logger.info("%s agrees to swap his leave the %s with %s", request.user,
                                                                              req.request.date,
                                                                              req.giver_shift.date)
                    logger.info("%s wants %s in exchange", request.user, selected_dates)
                    for choice in selected_dates:
                        req = reqs.first()
                        user_date = datetime.strptime(choice, '%Y-%m-%d')
                        try:
                            wish = Shift.objects.get(date=user_date,
                                                     owner=request.user)
                            if wish.shift_name not in LEAVES:
                                req.wished_dates.add(wish)
                        except Shift.DoesNotExist:
                            # User don't wish a leave back
                            if user_date == datetime(1, 1, 1):
                                req.no_wished_dates = True
                                req.save()
                            else:
                                continue
            if accepted:
                logger.info("Inform %s that he can confirm his wish the %s", request.user, date)
                channel_layer = get_channel_layer()
                msg = _("Bonjour,\r\n\r\nUn collègue a accepté de vous dépanner")
                msg2 = _("Veuillez accéder à lf-help.ch pour clore l'échange.")
                msg_end = _("L'équipe LF-help")
                send_mail(
                    _("Confirmez votre souhait"),
                    f"{msg} {value}\r\n{msg2}\r\n\r\n{msg_end}",
                    None,
                    recipient_list=[user.email],
                )
                notify(date, channel_layer, user.id, 'gift')
        else:
            # Only AcceptDeclineDateForm can be no valid
            logger.info("%s accepted a leave without asking a leave back", request.user)
            return render(request, "inform/no_dates.html")
    else:
        url = reverse('calendar')
        if 'accept_decline_date' in request.POST:
            forms.AcceptDeclineDateForm()
        else:
            forms.AcceptDeclineShiftForm()

    return HttpResponseRedirect(url)



@login_required
def accept_tendency(request):
    "Donor accept or decline a tendency"
    if request.method == 'POST':
        accepted = request.POST.get('status') == 'Accept'
        date = request.POST.get('date')
        date = datetime.strptime(date, '%Y-%m-%d')
        url = f"{reverse('calendar')}?month={date.year}-{date.month}"
        # User decline the tendency
        if not accepted:
            request_id = request.POST.get('request')
            req = Request_tendency.objects.filter(
                request=request_id,
                donor=request.user
            )
            req.update(accepted=False, confirmed=False)
            logger.info("%s declines to swap his tendency from %s to %s", request.user,
                                                                          req.first().start_date,
                                                                          req.first().end_date)
            return HttpResponseRedirect(url)

        form = forms.AcceptDeclineTendencyForm(request.POST, initial=request.POST)
        if form.is_valid():
            date = form.cleaned_data['date']
            variant = form.cleaned_data['variant']
            not_flexible = form.cleaned_data['flexibility']
            logs = Request_tendency.objects.filter(id=variant, donor=request.user)
            log = logs.first()
            request_id = log.request
            logs.update(accepted=True, not_flexible=not_flexible)
            user = request_id.user
            logger.info("%s agrees to swap his tendency from %s to %s", request.user,
                                                                        log.start_date,
                                                                        log.end_date)
            req = Request_tendency.objects.filter(request=request_id.id)
            if date == log.end_date:
                value = _("le %(day1)s") % {"day1": date.strftime('%d.%m.%Y')}
            else:
                value = _("du %(day1)s au %(day2)s.") % {"day1": date.strftime('%d.%m.%Y'), "day2": log.end_date.strftime('%d.%m.%Y')}
            days = log.giver_shifts.all().values_list('date', flat=True)
            req.filter(donor=request.user, giver_shifts__date__in=days).exclude(id=variant).update(accepted=False)
            df, users_more_days = poss.return_accepted_df(request_id.start_date,
                                                          request_id.end_date,
                                                          req.filter(accepted=True))
            possibilities = poss.construct_possibilities(df)
            logger.info("All possibilities are: %s", possibilities)
            if not possibilities.empty:
                illegal = poss.remove_illegal_first_last(request_id.tendency, users_more_days, possibilities)
                logger.info("For %s, lines are illegal: %s", request.user, illegal)
                if not_flexible:
                    illegal = poss.remove_illegal_first_last(not request_id.tendency, users_more_days, possibilities)
                    logger.info("%s is not flexible, remove lines %s", request.user, illegal)

                illegal = poss.remove_illegal_not_following(illegal, users_more_days, possibilities)
                poss.save_all_possibilities(request_id, req, possibilities, set(illegal))
            if accepted:
                logger.info("Inform %s that he can confirm his wish the %s", request.user, date)
                channel_layer = get_channel_layer()
                msg = _("Bonjour,\r\n\r\nUn collègue a accepté de vous dépanner")
                msg2 = _("Veuillez accéder à lf-help.ch pour clore l'échange.")
                msg_end = _("L'équipe LF-help")
                send_mail(
                    _("Confirmez votre souhait"),
                    f"{msg} {value}\r\n{msg2}\r\n\r\n{msg_end}",
                    None,
                    recipient_list=[user.email],
                )
                notify(date, channel_layer, user.id, 'gift')
        # Form is invalid
        else:
            return render(request, "inform/no_tendency.html")
    else:
        url = reverse('calendar')
        forms.AcceptDeclineTendencyForm()

    return HttpResponseRedirect(url)


def update_accepted_leave(request):
    if request.method == 'POST':
        form = forms.UpdateReturnLeaveForm(request.POST)
        if form.is_valid():
            request_leave = Request_leave.objects.filter(request_id=form.cleaned_data['request'],
                                                         giver_shift__owner=request.user)
            # Propagate datas from wished_dates
            dates_raw = request_leave.values_list('wished_dates__date', flat=True)
            dates = ', '.join(map(lambda x: x.strftime("%Y-%m-%d"), dates_raw))
            data = {
                'date': request_leave.first().request.date,
                'request': request_leave.first().request.id,
                'datepicker': dates,
            }
            form = forms.AcceptDeclineDateForm(initial=data)
            form.fields['accept_decline_date'].choices = [('default', 'Sélectionner des dates')]

    return render(request, "inform/update_accepted_leave.html", {'form': form})


def save_update_accepted_leave(request):
    url = reverse('calendar')
    if request.method == 'POST':
        form = forms.AcceptDeclineDateForm(request.POST)
        form.fields['accept_decline_date'].choices = [('default', 'Sélectionner des dates')]
        if form.is_valid():
            date = form.cleaned_data['date']
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            request_leave = Request_leave.objects.get(
                request=form.cleaned_data['request'],
                giver_shift__owner=request.user
            )
            if 'save-return-leave' in request.POST:
                request_leave.wished_dates.clear()
                new_dates = extract_dates(form.cleaned_data['datepicker'])
                for wish_back in new_dates:
                    wish_back_date = datetime.strptime(wish_back, "%Y-%m-%d")
                    shift = Shift.objects.get(date=wish_back_date, owner=request.user)
                    if shift.shift_name not in LEAVES:
                        request_leave.wished_dates.add(shift)

    return HttpResponseRedirect(url)
