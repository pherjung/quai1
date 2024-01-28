import json
from datetime import datetime
import logging
from channels.layers import get_channel_layer

from django.contrib.auth.decorators import login_required
from django.utils.translation import gettext_lazy as _
from django.template.defaulttags import register
from django.shortcuts import render
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.db.models import Q
from quai1.const import LEAVES, RES
from quai1.notification import notify
import exchange.models as md
from exchange.update_shift import exclude_illegal
from calendrier.models import Shift
from skills.views import compare
from . import forms


logger = logging.getLogger('quai1')

@register.filter
def get_item(dictionary, key):
    return dictionary.get(key)


@register.filter
def get_bound_item(bound, position):
    return bound[position]


@login_required
def gifts(request):
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    gifted_leaves = md.Give_leave.objects.filter(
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
        gifts_form = forms.DeleteForm(initial=data)
    else:
        gifts_form = None

    context = {'gifts': gifted_leaves,
               'gifts_form': gifts_form}
    return render(request, 'inform/gifts.html', context)


@login_required
def wishes(request):
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    tendency = md.Request_tendency_log.objects.filter(
        user=request.user,
        start_date=date,
        active=True
    ).values('id', 'start_date', 'end_date', 'tendency', 'note')
    tendency_form = None
    if tendency.exists():
        initial_data = {
            'date': date.date(),
            'leave': tendency.first()['id'],
        }
        tendency_form = forms.DeleteForm(initial=initial_data).as_p()

    user_wishes = md.Request_leave_log.objects.filter(
        user=request.user,
        active=True,
        date=date,
    ).values('id', 'note')
    wish = None
    if user_wishes.exists():
        initial_data = {
            'date': date.date(),
            'leave': user_wishes.first()['id'],
        }
        wish = forms.DeleteForm(initial=initial_data).as_p()

    schedules = md.Request_shift_log.objects.filter(
        user=request.user,
        active=True,
        date=date,
    ).values(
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
            'leave': schedules.first()['id'],
        }
        schedules_form = forms.DeleteForm(initial=initial_data)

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
                    if shifts.exists():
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
                    if tendencies.exists():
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
                    md.Request_leave_log.objects.filter(
                        user=request.user,
                        id=form.cleaned_data['leave'],
                    ).delete()
    else:
        forms.DeleteForm()

    return HttpResponseRedirect(url)


@login_required
def retrieve_ungiven_leaves(request):
    "Donator side"
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    # Recover all the leave the connected user can exchange
    request_leaves = md.Request_leave.objects.filter(
        giver_shift__date=date,
        giver_shift_id__owner=request.user,
        accepted=None)
    already_gifted = list(
        request_leaves.order_by().distinct('given_shift').values_list('given_shift')
    )
    # Do not propose a leave if the donor already has one
    requester_ids_list = request_leaves.order_by().distinct(
        'request__user').values_list('request__user', flat=True)
    gifted_leave = md.Give_leave.objects.filter(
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
    for i in request_leaves.values_list('request', 'request__user'):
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

        data = {
            'date': date.date(),
            'request': i[0],
        }
        form = forms.AcceptDeclineDateForm(initial=data)
        form.fields['accept_decline_date'].choices = default
        given_leaves[i[0]] = form.as_p()

    context = {
        'request_leaves': request_leaves.filter(request__date=date, accepted=None),
        'given_leaves': given_leaves
    }
    return render(request, 'inform/exchanges.html', context)


@login_required
def recover_ungiven_shifts(request):
    """
    Recover all shifts the connected user can exchange
    """
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    req = md.Request_shift.objects.filter(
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
        shifts_forms[item2.request.user_shift] = forms.AcceptDeclineShiftForm(initial=data).as_p()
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
    req = md.Request_tendency.objects.filter(
        start_date=date,
        donor=request.user,
        accepted=None).distinct('id')
    askers = req.values_list('request', flat=True).distinct()
    tendencies_forms = {}
    tendencies = {}
    skills = {}
    for item in askers:
        variants = req.filter(request=item).values_list('id', flat=True)
        data = {
            'request': item,
            'date': date.date(),
            'variant': variants,
        }
        form = forms.AcceptDeclineTendencyForm(initial=data)
        tendencies_forms[item] = form
        asker = req.filter(request=item).first().request.user
        skills[item] = compare(request.user, asker)
        tendencies[item] = req.filter(request=item)

    context = {
        'askers': askers,
        'request_tendencies': tendencies,
        'request_tendencies_forms': tendencies_forms,
        'skills': skills
    }
    return render(request, 'inform/exchanges_tendencies.html', context)


# Should be renamed to_confirm_leave
def to_accept_leave(date, user):
    """Show accepted leaves"""
    accepted_leaves = md.Request_leave.objects.filter(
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

        data = {
            'form_id': leave.id,
            'request_leave': leave.id,
            'date': date.date(),
            'dates': legal_donor_wished_dates
        }
        form = forms.ValidateLeaveForm(initial=data)
        choices = []
        for i in legal_donor_wished_dates:
            if not isinstance(i, Shift) and i != datetime(1, 1, 1):
                user = md.Request_leave.objects.get(
                    id=leave.id).giver_shift.owner
                a = Shift.objects.get(date=i, owner=user)
            else:
                a = i

            if i != datetime(1, 1, 1):
                depot = a.depot.name if a.depot else '-'
                data = f"{a.date}, {depot}, {a.shift_name}"
                choices.append((a.date, data))
            else:
                choices.append(('0001-01-01', 'Aucun congé souhaité en retour'))

        if not choices:
            choices.append(('default', 'Veuillez contacter votre collègue'))

        form.fields['return_date'].choices = choices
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
    url = reverse('calendar')
    if request.method == 'POST':
        return_date = request.POST['return_date']
        form = forms.ValidateLeaveForm(request.POST)
        form.fields['return_date'].choices = [(return_date, return_date)]
        if form.is_valid():
            leave_log_id = form.cleaned_data['request_leave']
            exchanged_date = form.cleaned_data['return_date']
            date = datetime.strptime(exchanged_date, '%Y-%m-%d')
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            request_leave = md.Request_leave.objects.get(id=leave_log_id)
            req = request_leave.request
            if exchanged_date != '0001-01-01':
                giver = request_leave.giver_shift.owner
                shift = Shift.objects.get(date=exchanged_date, owner=request.user)
                giver_shift = Shift.objects.get(date=exchanged_date, owner=giver)
                # Remove given wished date
                other_helps = md.Request_leave.objects.filter(
                    giver_shift__owner=giver,
                    wished_dates__date=exchanged_date,
                )
                for other_wish in other_helps:
                    other_wish.wished_dates.remove(giver_shift)

                # Asker side
                md.Give_leave.objects.update_or_create(
                    shift=shift,
                    defaults={'given': True, 'who': giver},
                )
                # Donor side case he gives his leave
                md.Give_leave.objects.filter(shift=request_leave.giver_shift).update(
                    given=True,
                    who=request.user)

                req.active = False
                req.save()
            else:
                shift = None

            md.Request_leave.objects.filter(id=leave_log_id).update(validated=True, given_shift=shift)
            logger.info("Leave on %s confirmed by %s. He'll work for %s the %s", date,
                                                                                 request.user,
                                                                                 giver,
                                                                                 exchanged_date)
            to_del = md.Request_leave.objects.filter(Q(request=req) | Q(giver_shift__owner=giver)).exclude(id=leave_log_id)
            channel_layer = get_channel_layer()
            for delete in to_del:
                notify(req.date, channel_layer, delete.giver_shift.owner.id, 'delete')
            to_del.delete()
            md.Request_leave_log.objects.filter(user=request.user, id=req.id).update(active=False)

    return HttpResponseRedirect(url)


def to_accept_shift(date, user):
    """Show accepted shifts"""
    # Show accepted shifts
    accepted_shifts = md.Request_shift.objects.filter(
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
        shift_forms[switch.request.id] = forms.ValidateForm(initial=data)
    context = {'accepted_shifts': accepted_shifts,
               'shift_forms': shift_forms}
    return context


@login_required
def confirm_shift(request):
    url = reverse('calendar')
    if request.method == 'POST':
        form = forms.ValidateForm(request.POST)
        if form.is_valid():
            date = form.cleaned_data['date']
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            request_shift = md.Request_shift.objects.filter(
                request__user_shift=form.cleaned_data['request_leave'],
                giver_shift=form.cleaned_data['exchange'],
            )
            request_shift.update(confirmed=True)
            request_1 = request_shift.first()
            logger.info("%s confirmed to swap his shift with %s the %s", request.user,
                                                                         request_1.giver_shift.owner,
                                                                         request_1.request.date)
            md.Request_shift.objects.filter(request=request_1.request).exclude(id=request_1.id).delete()
            md.Request_shift_log.objects.filter(id=request_1.request.id).update(active=False)

    return HttpResponseRedirect(url)


def to_accept_tendency(date, user):
    "Show accepted tendency"
    # Show legal possibilities
    possibilities = md.Request_tendency_possibility.objects.filter(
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
            tendency_forms[switch.id] = forms.ValidateForm(initial=data)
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

    accepted_tendencies = md.Request_tendency.objects.filter(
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
    url = reverse('calendar')
    if request.method == 'POST':
        form = forms.ValidateForm(request.POST)
        if form.is_valid():
            date = form.cleaned_data['date']
            request_log = form.cleaned_data['form_id']
            exchange = form.cleaned_data['exchange']
            url = f"{reverse('calendar')}?month={date.year}-{date.month}"
            possibilities = md.Request_tendency_possibility.objects.filter(
                request=request_log,
                request__user=request.user
            )
            choosen = possibilities.filter(id=exchange)
            logger.info("%s choosed the possibility with ID %s", request.user, choosen.first().id)
            choosen.update(choosen=True)
            possibilities.exclude(id=exchange).update(choosen=False)
            request_tendency = md.Request_tendency.objects.filter(
                request=request_log,
                request__user=request.user
            )
            users = choosen.first().given_shifts.all().order_by().distinct('owner').values_list('owner')
            logger.info("%s confirmed to swap his tendency with %s", request.user, users)
            accepted = request_tendency.filter(accepted=True, giver_shifts__in=choosen.values('given_shifts'))
            accepted.update(confirmed=True)
            request_tendency.filter(request=request_log).exclude(id__in=accepted).update(accepted=False)
            md.Request_tendency_log.objects.filter(id=request_log).update(active=False)

    return HttpResponseRedirect(url)


@login_required
def helping(request):
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    # Given leaves
    accepted_leaves = md.Request_leave.objects.filter(
        Q(giver_shift__date=date) | Q(given_shift__date=date),
        giver_shift_id__owner=request.user,
        accepted=True,
    )
    # Return leave
    return_leave = accepted_leaves.filter(given_shift__date=date)
    # Let user update return leave
    request_leave_log = accepted_leaves.values_list('request', flat=True)
    if accepted_leaves:
        form = forms.UpdateReturnLeaveForm(initial={'request': request_leave_log[0]})
    else:
        form = forms.UpdateReturnLeaveForm()

    # Given shifts
    accepted_shifts = md.Request_shift.objects.filter(
        giver_shift_id__owner=request.user,
        request__date=date,
        accepted=True,
    )
    # Given tendencies
    accepted_tendencies = md.Request_tendency.objects.filter(
        giver_shifts__owner=request.user,
        start_date=date,
        accepted=True
    )
    final = md.Request_tendency_possibility.objects.filter(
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
               'return_leave_form': form,
               'accepted_shifts': accepted_shifts,
               'accepted_tendencies': swaped_days}
    return render(request, 'inform/helping.html', context)


@login_required
def summary_received(request):
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    # Given leaves
    accepted_leaves = md.Request_leave.objects.filter(
        Q(giver_shift__date=date) | Q(given_shift__date=date),
        request__user=request.user,
        accepted=True,
    ).values(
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
        owner = accepted_leaves.first()['giver_shift__owner']
    else:
        owner = None

    return_shift = Shift.objects.filter(date=date, owner=owner)
    # Given shifts
    accepted_shifts = md.Request_shift.objects.filter(
        request__user=request.user,
        request__date=date,
        accepted=True,
    ).values(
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
    possibility = md.Request_tendency_possibility.objects.filter(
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
