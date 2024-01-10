import json
from datetime import datetime
import re
import logging

from django.contrib.auth.decorators import login_required
from channels.layers import get_channel_layer
from django.utils.translation import gettext_lazy as _
from django.core.mail import send_mail
from django.template.defaulttags import register
from django.shortcuts import render
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.db.models import Q
from quai1.const import LEAVES, RES
from quai1.notification import notify
from exchange.models import Request_leave, Request_leave_log, Give_leave, TakeLeave, Request_shift, Request_shift_log, Request_tendency, Request_tendency_log, Request_tendency_possibility
from exchange.update_shift import exclude_illegal
from calendrier.models import Shift
from skills.views import compare
import inform.possibility as poss
from .forms import AcceptDeclineDateForm, AcceptDeclineShiftForm, AcceptDeclineTendencyForm, DeleteForm, ValidateForm, ValidateLeaveForm


logger = logging.getLogger('quai1')

@register.filter
def get_item(dictionary, key):
    return dictionary.get(key)


@login_required
def gifts(request):
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    gifted_leaves = Give_leave.objects.filter(
        shift__owner=request.user,
        shift__date=date,
        given=False,
    ).values_list(
        'shift',
        'shift__date')
    if gifted_leaves.exists():
        data = {
            'date': date.date(),
            'leave': gifted_leaves.first()[0],
        }
        gifts_form = DeleteForm(initial=data)
    else:
        gifts_form = None

    context = {'gifts': gifted_leaves,
               'gifts_form': gifts_form}
    return render(request, 'inform/gifts.html', context)


@login_required
def wishes(request):
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    tendency = Request_tendency_log.objects.filter(
        user=request.user,
        start_date=date,
        active=True
    ).values_list('id', 'start_date', 'end_date', 'tendency', 'note')
    tendency_form = None
    if tendency.exists():
        initial_data = {
            'date': date.date(),
            'leave': tendency.first()[0],
        }
        tendency_form = DeleteForm(initial=initial_data).as_p()

    user_wishes = Request_leave_log.objects.filter(
        user=request.user,
        active=True,
        date=date,
    ).values_list('id', 'date', 'note')
    wish = None
    if user_wishes.exists():
        initial_data = {
            'date': date.date(),
            'leave': user_wishes.first()[0],
        }
        wish = DeleteForm(initial=initial_data).as_p()

    schedules = Request_shift_log.objects.filter(
        user=request.user,
        active=True,
        date=date,
    ).values_list(
        'date',
        'note',
        'start_hour1',
        'start_hour2',
        'end_hour1',
        'end_hour2',
        'id')
    schedules_form = None
    if schedules.exists():
        initial_data = {
            'date': date.date(),
            'leave': schedules.first()[6],
        }
        schedules_form = DeleteForm(initial=initial_data)

    context_wish = {
        'tendency': tendency,
        'tendency_form': tendency_form,
        'wishes': user_wishes,
        'wishes_form': wish,
        'schedules': schedules,
        'schedules_form': schedules_form
    }
    context_shift = to_accept_shift(date, request.user)
    context_leave = to_accept_leave(date, request.user)
    context_tendency = to_accept_tendency(date, request.user)
    context = {
        **context_wish,
        **context_shift,
        **context_leave,
        **context_tendency,
    }
    return render(request, 'inform/global_wishes.html', context)


@login_required
def delete_wish(request):
    "Delete schedule or requested leave"
    if request.method == 'POST':
        channel_layer = get_channel_layer()
        form = DeleteForm(request.POST)
        if form.is_valid():
            date = form.cleaned_data['date']
            match request.POST['shift']:
                case 'gift':
                    gifted = Give_leave.objects.filter(
                        shift=form.cleaned_data['leave'],
                        shift__owner=request.user
                    )
                    gives = TakeLeave.objects.filter(request=gifted.first())
                    date_notify = gifted.first().shift.date
                    donors = gives.values_list('receiver__id', flat=True)
                    for user in donors:
                        notify(date_notify, channel_layer, user, 'delete-holiday')
                    gives.delete()
                    gifted.delete()
                    logger.info("%s deletes his gifted leave", request.user)
                case 'shift':
                    shifts = Request_shift.objects.filter(
                        request__id=form.cleaned_data['leave'],
                        request__user=request.user,
                    )
                    if shifts.exists():
                        date_notify = shifts.first().request.date
                        donors = shifts.values_list('giver_shift__owner__id', flat=True)
                        for user in donors:
                            notify(date_notify, channel_layer, user, 'delete')
                        shifts.delete()

                    logger.info("%s doesn't want to modify his shift anymore", request.user)
                    Request_shift_log.objects.filter(
                        id=form.cleaned_data['leave'],
                        user=request.user,
                    ).update(active=False)
                case 'tendency':
                    tendencies = Request_tendency.objects.filter(
                        request__id=form.cleaned_data['leave'],
                        user_shifts__owner=request.user,
                    )
                    if tendencies.exists():
                        date_notify = tendencies.values_list('start_date')
                        donors = tendencies.values_list('donor__id', 'start_date')
                        for user in donors:
                            notify(user[1], channel_layer, user[0], 'delete')

                        tendencies.delete()

                    logger.info("%s doesn't want to modify his tendency anymore", request.user)
                    Request_tendency_log.objects.filter(
                        id=form.cleaned_data['leave'],
                        user=request.user,
                    ).update(active=False)
                case 'leave':
                    leaves = Request_leave.objects.filter(
                        request__id=form.cleaned_data['leave'],
                        request__user=request.user,
                    )
                    if leaves.exists():
                        date_notify = leaves.first().request.date
                        donors = leaves.values_list('giver_shift__owner__id', flat=True)
                        for user in donors:
                            notify(date_notify, channel_layer, user, 'delete')

                        leaves.delete()

                    logger.info("%s dooesn't want a leave anymore", request.user)
                    Request_leave_log.objects.filter(
                        user=request.user,
                        id=form.cleaned_data['leave'],
                    ).update(active=False)
    else:
        DeleteForm()

    url = f"{reverse('calendar')}?month={date.year}-{date.month}"
    return HttpResponseRedirect(url)


@login_required
def retrieve_ungiven_leaves(request):
    "Donator side"
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    # Recover all the leave the connected user can exchange
    request_leaves = Request_leave.objects.filter(
        giver_shift__date=date,
        giver_shift_id__owner=request.user,
        accepted=None)
    already_gifted = list(
        request_leaves.order_by().distinct('given_shift').values_list('given_shift')
    )
    # Do not propose a leave if the donor already has one
    requester_ids_list = request_leaves.order_by().distinct(
        'request__user').values_list('request__user', flat=True)
    gifted_leave = Give_leave.objects.filter(
        shift__owner__in=requester_ids_list,
        # shift__date__gte=datetime.now(),
        given=False
    ).exclude(shift_id__in=already_gifted)
    # Check that donor can receive the gift
    giver_dates = gifted_leave.order_by().distinct('shift__date').values('shift__date')
    donor_shifts = Shift.objects.filter(
        (Q(owner=request.user) & Q(date__in=giver_dates)) &
        (Q(start_hour__isnull=False) | Q(shift_name__in=RES))
    )
    gifted_shifts = gifted_leave.filter(shift__date__in=donor_shifts.values('date'))
    # Check that asker can swap back
    for gift in gifted_shifts:
        my_shifts = donor_shifts.filter(date=gift.shift.date)
        excluded = exclude_illegal(gift.shift.owner, my_shifts)
        excluded_dates = excluded.values_list('date', flat=True)
        gifted_shifts = gifted_shifts.exclude(shift__owner__username=gift.shift.owner,
                                              shift__date__in=excluded_dates)

    given_leaves = {}
    for i in request_leaves.values_list('request__user_shift', 'request__user'):
        dates = gifted_shifts.filter(shift__owner=i[1]).values_list('shift__date', flat=True)
        values = gifted_leave.filter(shift__date__in=list(dates),
                                     shift__owner=i[1]
                                     ).values_list('shift__date', 'shift__date')
        default = [
            # ('0001-01-01', ('Aucun congé en retour')),
            ('default', ('Sélectionner des dates')),
            ]
        if values.exists():
            default = list(values) + default

        form = AcceptDeclineDateForm()
        form.fields['date'].initial = date.date()
        form.fields['accept_decline_date'].choices = default
        given_leaves[i[0]] = form.as_p()

    context = {'request_leaves': request_leaves.filter(request__date=date,
                                                       accepted=None),
               'given_leaves': given_leaves}
    return render(request, 'inform/exchanges.html', context)


@login_required
def recover_ungiven_shifts(request):
    """
    Recover all shifts the connected user can exchange
    """
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    req = Request_shift.objects.filter(
        giver_shift_id__owner=request.user,
        request__date=date,
        accepted=None)
    skills = {}
    shifts_forms = {}
    for item2 in req:
        data = {
            'date': date.date(),
            'shift': item2.request.user_shift.shift_name,
            'kind': 'shift',
        }
        shifts_forms[item2.request.user_shift] = AcceptDeclineShiftForm(initial=data).as_p()
        skills[item2.id] = compare(item2.giver_shift.owner, item2.request.user)

    context = {'request_shifts': req,
               'request_shifts_forms': shifts_forms,
               'skills': skills}
    return render(request, 'inform/exchanges_shift.html', context)


@login_required
def recover_ungiven_tendencies(request):
    """
    Recover all tendency the connected user can exchange
    """
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    req = Request_tendency.objects.filter(
        start_date=date,
        donor=request.user,
        accepted=None).distinct('id')
    tendencies_forms = {}
    skills = {}
    for item in req:
        data = {
            'date': date.date(),
            'shift': item.id,
            'kind': 'tendency',
            'flexibility': False,
        }
        tendencies_forms[item.id] = AcceptDeclineTendencyForm(initial=data).as_p()
        giver = item.giver_shifts.first().owner
        asker = item.request.user
        skills[item.request.id] = compare(giver, asker)

    context = {'request_tendencies': req,
               'request_tendencies_forms': tendencies_forms,
               'skills': skills}
    return render(request, 'inform/exchanges_tendencies.html', context)


# Leaves and Shifts should be seperated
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
                form = AcceptDeclineShiftForm(request.POST)
            case 'tendency':
                dates = None
                form = AcceptDeclineTendencyForm(request.POST)
            case _:
                wished_back = request.POST['accept_decline_date']
                form = AcceptDeclineDateForm(request.POST)
                form.fields['accept_decline_date'].choices = [(wished_back, (wished_back))]

        if form.is_valid():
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
                case 'tendency':
                    logs = Request_tendency.objects.filter(id=shift, donor=request.user)
                    log = logs.first()
                    request_id = log.request
                    if not accepted:
                        logs.update(accepted=accepted, confirmed=False)
                        logger.info("%s declines to swap his tendency from %s to %s", request.user,
                                                                                      log.start_date,
                                                                                      log.end_date)
                        return HttpResponseRedirect(url)

                    not_flexible = form.cleaned_data['flexibility']
                    logs.update(accepted=accepted, not_flexible=not_flexible)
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
                    req.filter(donor=request.user, giver_shifts__date__in=days).exclude(id=shift).update(accepted=False)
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
                # Decline leave
                case _ as art if not art and not accepted:
                    leave_user = Request_leave.objects.filter(
                            request__user_shift=shift,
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
                    selected_dates = []
                    if wished_back == 'default':
                        datepicker = form.cleaned_data['datepicker']
                        regex_match = r'[\d4]{4}-[\d]{2}-[\d]{2}'
                        dates = re.findall(regex_match, datepicker)
                        selected_dates.extend(dates)
                    else:
                        selected_dates = []

                    reqs = Request_leave.objects.filter(
                        request__user_shift=shift,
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
                            if wish.start_hour or wish.shift_name in RES:
                                req.wished_dates.add(wish)
                        except Shift.DoesNotExist:
                            # User don't wish a leave back
                            if user_date == datetime(1, 1, 1):
                                req.no_wished_dates =True
                                req.save()
                            else:
                                continue
            if accepted:
                logger.info("Inform %s that he can confirm his wish the %s", request.user, date)
                channel_layer = get_channel_layer()
                msg = _("Bonjour,\r\n\r\nUn collègue a accepté de vous dépanner")
                msg2 = _("Veuillez accéder à quai1.pherjung.ch pour clore l'échange.")
                msg_end = _("L'équipe quai1++")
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
            AcceptDeclineDateForm()
        elif 'flexibility' in request.POST:
            AcceptDeclineTendencyForm()
        else:
            AcceptDeclineShiftForm()

    return HttpResponseRedirect(url)


# Should be renamed to_confirm_leave
def to_accept_leave(date, user):
    """Show accepted leaves"""
    accepted_leaves = Request_leave.objects.filter(
        request__user=user,
        request__date=date,
        accepted=True,
        validated=False)
    leave_forms = {}
    skills = {}
    dates = {}
    for leave in accepted_leaves:
        # donor_wished_dates = leave.wished_dates.all().exclude(date__lte=today)
        donor_wished_dates = leave.wished_dates.all()
        logger.info("%s may get a leave the %s", user, date)
        logger.info("In exchange to %s, %s wishes back the: %s",
            date,
            leave.giver_shift.owner,
            donor_wished_dates.values_list('date', flat=True))
        donor_dates_values = donor_wished_dates.values_list('date', flat=True)
        give_back = Shift.objects.filter(date__in=donor_dates_values,
                                         owner=user,
                                         shift_name__in=LEAVES,
        )
        give_back_values = give_back.values_list('date', flat=True)
        # Keep only dates that asker can give back
        donor_wished_dates = donor_wished_dates.filter(date__in=give_back_values)
        dont_give_back = exclude_illegal(user, donor_wished_dates)
        # Remove all illegal shifts
        legal_donor_wished_dates = donor_wished_dates.exclude(id__in=dont_give_back)
        if leave.no_wished_dates:
            legal_donor_wished_dates = [datetime(1, 1, 1)]

        form = ValidateLeaveForm(
            form_id=leave.id,
            request_leave=leave.id,
            date=date.date(),
            dates=legal_donor_wished_dates
        )
        leave_forms[leave.id] = form.as_p()
        skills[leave.id] = compare(leave.request.user, leave.giver_shift.owner)
        if legal_donor_wished_dates:
            dates[leave.id] = True
        else:
            dates[leave.id] = False

    context = {'accepted_leaves': accepted_leaves,
               'leave_forms': leave_forms,
               'skills': skills,
               'dates': dates}
    return context


def confirm_leave(request):
    "Asker confirm leave"
    if request.method == 'POST':
        form_id = request.POST['form_id']
        selected_date = request.POST['date']
        leave_log_id = request.POST['request_leave']  # better key name
        date = datetime.strptime(request.POST['return_date'], '%Y-%m-%d')
        url = f"{reverse('calendar')}?month={date.year}-{date.month}"
        form = ValidateLeaveForm(
            request.POST,
            form_id=form_id,
            request_leave=int(leave_log_id),
            date=selected_date,
            dates=[date],
        )
        if form.is_valid():
            leave_log_id = form.cleaned_data['request_leave']
            exchanged_date = form.cleaned_data['return_date']
            request_leave = Request_leave.objects.get(id=leave_log_id)
            if exchanged_date != '0001-01-01':
                shift = Shift.objects.get(date=exchanged_date,
                                          owner=request.user)
                # Asker side
                Give_leave.objects.update_or_create(
                    shift=shift,
                    defaults={'given': True,
                              'who': request_leave.giver_shift.owner},
                )
                # Donor side
                Give_leave.objects.filter(shift=request_leave.giver_shift).update(
                    given=True,
                    who=request.user)

                req = Request_leave_log.objects.filter(
                    user=request_leave.giver_shift.owner,
                    date=exchanged_date,
                )
                Request_leave.objects.filter(request=req.first()).update(accepted=False)
                req.update(active=False)
            else:
                shift = None

            Request_leave.objects.filter(
                id=leave_log_id
            ).update(validated=True, given_shift=shift)
            logger.info("Leave on %s confirmed by %s. He'll work for %s the %s", date,
                                                                                 request.user,
                                                                                 request_leave.giver_shift.owner,
                                                                                 exchanged_date)
            Request_leave.objects.filter(
                Q(request__user=request.user) |
                Q(giver_shift__owner=request_leave.giver_shift.owner),
                request__date=request_leave.request.user_shift.date,
            ).exclude(id=leave_log_id).delete()
            Request_leave_log.objects.filter(
                user=request.user,
                id=request_leave.request.id,
            ).update(active=False)
        else:
            url = reverse('calendar')
            print("You have to give back a leave")
    return HttpResponseRedirect(url)


def to_accept_shift(date, user):
    """Show accepted shifts"""
    # Show accepted shifts
    accepted_shifts = Request_shift.objects.filter(
        request__user=user,
        request__date=date,
        accepted=True,
        confirmed=False,
    )
    shift_forms = {}
    for switch in accepted_shifts:
        data = {
            'form_id': switch.request.id,
            'date': date.date(),
            'request_leave': switch.request.user_shift.id,
            'exchange': switch.giver_shift.id,
        }
        shift_forms[switch.request.id] = ValidateForm(initial=data)
    context = {'accepted_shifts': accepted_shifts,
               'shift_forms': shift_forms}
    return context


@login_required
def confirm_shift(request):
    if request.method == 'POST':
        form = ValidateForm(request.POST)
        if form.is_valid():
            date = form.cleaned_data['date']
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            request_shift = Request_shift.objects.filter(
                request__user_shift=form.cleaned_data['request_leave'],
                giver_shift=form.cleaned_data['exchange'],
            )
            request_shift.update(confirmed=True)
            request_1 = request_shift.first()
            logger.info("%s confirmed to swap his shift with %s the %s", request.user,
                                                                         request_1.giver_shift.owner,
                                                                         request_1.request.date)
            Request_shift.objects.filter(
                request__user_shift=form.cleaned_data['request_leave'],
            ).exclude(
                giver_shift=form.cleaned_data['exchange'],
            ).delete()
            Request_shift_log.objects.filter(
                id=request_1.id,
            ).update(active=False)
        else:
            url = reverse('calendar')

    return HttpResponseRedirect(url)


def to_accept_tendency(date, user):
    "Show accepted tendency"
    # Show legal possibilities
    possibilities = Request_tendency_possibility.objects.filter(
        request__user=user,
        request__start_date=date
    )
    tendency_forms = {}
    users = {}
    mails = {}
    if possibilities.exists():
        user_shifts = possibilities.first().request.user_shifts.values_list('shift_name', flat=True)
        # Show accepted tendencies
        for switch in possibilities.filter(legal=True):
            date_range = f'{switch.request.start_date} - {switch.request.end_date}'
            data = {
                'form_id': switch.request.id,
                'date': switch.request.start_date,
                'request_leave': date_range,
                'exchange': switch.id,
            }
            tendency_forms[switch.id] = ValidateForm(initial=data)
            query = switch.given_shifts.order_by()
            values_raw = list(
                query.values_list('date', 'owner__first_name', 'owner__last_name', 'shift_name')
            )
            values = json.dumps(
                list(map(
                    # date, donor's first and last name, donor's shift_name, asker's shift_name
                    lambda x, y: {'date': [
                        x[0].strftime('%Y-%m-%d'),
                        f'{x[1]} {x[2]}',
                        f'{x[3]}',
                        f'{y}'
                    ]},
                    values_raw, user_shifts)),
                default=str)
            users[switch.id] = values
            address = str()
            for mail in query.distinct('owner').values_list('owner__email', flat=True):
                address += f'{mail};'

            mails[switch.id] = address[:-1]

    accepted_tendencies = Request_tendency.objects.filter(
        request__user=user,
        request__start_date=date,
        accepted=True,
        confirmed__isnull=True,
    ).distinct()
    context = {'possibilities': possibilities.filter(legal=True),
               'illegal_possibilities': possibilities.filter(legal=False),
               'accepted_tendencies': accepted_tendencies,
               'tendency_forms': tendency_forms,
               'users': users,
               'mails': mails}
    return context


@login_required
def confirm_tendency(request):
    if request.method == 'POST':
        form = ValidateForm(request.POST)
        if form.is_valid():
            date = form.cleaned_data['date']
            request_log = form.cleaned_data['form_id']
            exchange = form.cleaned_data['exchange']
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            possibilities = Request_tendency_possibility.objects.filter(
                request=request_log,
                request__user=request.user
            )
            choosen = possibilities.filter(id=exchange)
            logger.info("%s choosed the possibility with ID %s", request.user, choosen.first().id)
            choosen.update(choosen=True)
            possibilities.exclude(id=exchange).update(choosen=False)
            request_tendency = Request_tendency.objects.filter(
                request=request_log,
                request__user=request.user
            )
            users = choosen.first().given_shifts.all().order_by().distinct('owner').values_list('owner')
            logger.info("%s confirmed to swap his tendency with %s", request.user, users)
            request_tendency.update(accepted=False)
            request_tendency.filter(giver_shifts__in=choosen.values('given_shifts')).update(accepted=True, confirmed=True)
            Request_tendency_log.objects.filter(id=request_log).update(active=False)
        else:
            url = reverse('calendar')

    return HttpResponseRedirect(url)


@login_required
def helping(request):
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    # Given leaves
    accepted_leaves = Request_leave.objects.filter(
        Q(giver_shift__date=date) | Q(given_shift__date=date),
        giver_shift_id__owner=request.user,
        accepted=True,
    )
    # Return leave
    return_leave = accepted_leaves.filter(given_shift__date=date)
    # Given shifts
    accepted_shifts = Request_shift.objects.filter(
        giver_shift_id__owner=request.user,
        request__date=date,
        accepted=True,
    ).values_list(
        'request__user_shift__shift_name',
        'request__user_shift__date',
        'request__user_shift__start_hour',
        'request__user_shift__end_hour',
        'request__user_shift__owner__first_name',
        'request__user_shift__owner__last_name',
        'request__note',
        'request__user_shift__owner__phone_nb',
        'request__user_shift__depot')
    # Given tendencies
    accepted_tendencies = Request_tendency.objects.filter(
        giver_shifts__owner=request.user,
        start_date=date,
        accepted=True
    )
    final = Request_tendency_possibility.objects.filter(
        request__in=accepted_tendencies.order_by('request').distinct().values('request'),
        choosen=True,
    ).distinct()
    swaped_days = None
    if accepted_tendencies:
        if final.exists():
            my_shifts = final.first().given_shifts.filter(owner=request.user).values('date')
            swaped_days = final.first().request.user_shifts.filter(date__in=my_shifts)
        else:
            swaped_days = accepted_tendencies.first().user_shifts.all()

    context = {'accepted_leaves': accepted_leaves.filter(giver_shift__date=date),
               'return_leave': return_leave,
               'accepted_shifts': accepted_shifts,
               'accepted_tendencies': swaped_days}
    return render(request, 'inform/helping.html', context)


@login_required
def summary_received(request):
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    # Given leaves
    accepted_leaves = Request_leave.objects.filter(
        Q(giver_shift__date=date) | Q(given_shift__date=date),
        request__user=request.user,
        accepted=True,
    ).values_list(
        'request__date',
        'giver_shift__owner__first_name',
        'giver_shift__owner__last_name',
        'request__note',
        'given_shift__date',
        'giver_shift__owner',
        'giver_shift__owner__phone_nb',
        'no_wished_dates')
    # return_leave
    return_leave = accepted_leaves.filter(given_shift__date=date)
    if accepted_leaves:
        owner = accepted_leaves.first()[5]
    else:
        owner = None

    return_shift = Shift.objects.filter(date=date, owner=owner)
    # Given shifts
    accepted_shifts = Request_shift.objects.filter(
        request__user=request.user,
        request__date=date,
        accepted=True,
    ).values_list(
        'giver_shift__shift_name',
        'request__date',
        'giver_shift__start_hour',
        'giver_shift__end_hour',
        'giver_shift__owner__first_name',
        'giver_shift__owner__last_name',
        'request__note',
        'giver_shift__owner__phone_nb',
        'giver_shift__depot',
        )
    # Choosen possibility
    possibility = Request_tendency_possibility.objects.filter(
        request__user=request.user,
        request__start_date=date,
        choosen=True
    )

    context = {'accepted_leaves': accepted_leaves.filter(giver_shift__date=date),
               'return_leave': return_leave,
               'return_shift': return_shift.first(),
               'accepted_shifts': accepted_shifts,
               'possibility': possibility.first()}
    return render(request, 'inform/summary.html', context)
