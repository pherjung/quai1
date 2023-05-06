import json
from datetime import datetime
from django.template.defaulttags import register
from django.shortcuts import render
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.db.models import Q
from exchange.models import Request_leave, Request_leave_log, Give_leave, Request_shift, Request_shift_log, Request_tendency, Request_tendency_log
from exchange.update_shift import exclude_illegal
from calendrier.models import Shift
from skills.views import compare
from .forms import AcceptDeclineDateForm, AcceptDeclineForm, DeleteForm, ValidateForm, ValidateLeaveForm


@register.filter
def get_item(dictionary, key):
    return dictionary.get(key)


def gifts(request):
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    gifted_leaves = Give_leave.objects.filter(
        shift__owner=request.user,
        shift__date=date,
        given=False,
    ).values_list(
        'shift',
        'shift__date')
    gifts_form = {}
    for item in gifted_leaves:
        gifts_form[item[0]] = DeleteForm(leave_id=item[0])

    context = {'gifts': gifted_leaves,
               'gifts_form': gifts_form}
    return render(request, 'inform/gifts.html', context)


def wishes(request):
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    tendency = Request_tendency_log.objects.filter(
        user=request.user,
        start_date=date,
        active=True
    ).values_list('id', 'start_date', 'end_date', 'tendency', 'note')
    tendency_form = {}
    for serie in tendency:
        tendency_form[serie[0]] = DeleteForm(leave_id=serie[0]).as_p()

    user_wishes = Request_leave_log.objects.filter(
        user=request.user,
        active=True,
        date=date,
    ).values_list('id', 'date', 'note')
    wishes_dict = {}
    for item in user_wishes:
        wishes_dict[item[0]] = DeleteForm(leave_id=item[0]).as_p()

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
    schedules_form = {}
    for day in schedules:
        schedules_form[day[6]] = DeleteForm(leave_id=day[6])

    context = {'tendency': tendency,
               'tendency_form': tendency_form,
               'wishes': user_wishes,
               'wishes_form': wishes_dict,
               'schedules': schedules,
               'schedules_form': schedules_form}
    return render(request, 'inform/user_wishes.html', context)


def delete_wish(request):
    "Delete schedule or requested leave"
    if request.method == 'POST':
        shift = request.POST['leave']
        form = DeleteForm(request.POST, leave_id=shift)
        if form.is_valid():
            match request.POST['shift']:
                case 'gift':
                    Give_leave.objects.filter(
                        shift=shift,
                        shift__owner=request.user
                    ).delete()
                case 'shift':
                    Request_shift.objects.filter(
                        request__id=form.cleaned_data['leave'],
                        user_shift__owner=request.user,
                    ).delete()
                    Request_shift_log.objects.filter(
                        id=form.cleaned_data['leave'],
                        user=request.user,
                    ).update(active=False)
                case 'tendency':
                    Request_tendency.objects.filter(
                        request__id=form.cleaned_data['leave'],
                        user_shifts__owner=request.user,
                    ).delete()
                    Request_tendency_log.objects.filter(
                        id=form.cleaned_data['leave'],
                        user=request.user,
                    ).update(active=False)
                case 'leave':
                    Request_leave.objects.filter(
                        request__id=form.cleaned_data['leave'],
                        user_shift__owner=request.user,
                    ).delete()
                    Request_leave_log.objects.filter(
                        user=request.user,
                        id=form.cleaned_data['leave'],
                    ).update(active=False)
    else:
        DeleteForm()

    return HttpResponseRedirect(reverse('calendar'))


def retrieve_ungiven_leaves(request):
    "Donator side"
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    # Recover all the leave the connected user can exchange
    request_leaves = Request_leave.objects.filter(
        giver_shift__date=date,
        giver_shift_id__owner=request.user,
        user_shift__date=date,
        accepted=None)
    # Recover all requesters
    requester_ids = []
    for user in request_leaves:
        requester_ids.append([user.user_shift_id, user.user_shift.owner_id,
                              user.given_shift, user.id])

    keeped_date = {}
    for users in request_leaves:
        keeped_date[users.user_shift.owner.id] = []

    already_gifted = []
    for used_gift in request_leaves:
        if used_gift.given_shift:
            already_gifted.append(used_gift.given_shift.id)
    # Recover all leaves requesters give
    given_leaves = {}
    # Do not propose a leave if the donor already has one
    gifted_leave = Give_leave.objects.filter(
        shift__owner__in=[uids[1] for uids in requester_ids],
        shift__date__gte=datetime.now(),
        given=False
    ).exclude(shift_id__in=already_gifted)
    delete = set()
    for gift in gifted_leave:
        it = Shift.objects.get(date=gift.shift.date,
                               owner=request.user)
        if it.shift_name not in ['200', '201']:  # 201 is a bug
            if not it.start_hour:
                delete.add(gift.id)
    gifted_shifts = [shift.shift for shift in gifted_leave.exclude(id__in=delete)]
    excluded = exclude_illegal(request.user, gifted_shifts, True)
    [gifted_shifts.remove(it) for it in excluded]
    for keep in gifted_shifts:
        keeped_date[keep.owner.id].append(keep.date)

    for i in requester_ids:
        values = gifted_leave.filter(shift__date__in=keeped_date[i[1]],
                                     shift__owner=i[1]
                                     ).values_list('shift', 'shift__date',
                                                   'shift__owner__username',
                                                   'shift__owner')
        given_leaves[i[0]] = AcceptDeclineDateForm(user_dates=values).as_p()
    context = {'request_leaves': request_leaves.filter(request__date=date,
                                                       accepted=None),
               'given_leaves': given_leaves}
    return render(request, 'inform/exchanges.html', context)


def recover_ungiven_shifts(request):
    """
    Recover all shifts the connected user can exchange
    """
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    req = Request_shift.objects.filter(
        giver_shift_id__owner=request.user,
        user_shift__date=date,
        accepted=None)
    skills = {}
    shifts_forms = {}
    for item2 in req:
        shifts_forms[item2.user_shift] = AcceptDeclineForm(
            shift_id=item2.user_shift.shift_name,
            kind_id='shift').as_p()
        skills[item2.id] = compare(item2.giver_shift.owner, item2.user_shift.owner)

    context = {'request_shifts': req,
               'request_shifts_forms': shifts_forms,
               'skills': skills}
    return render(request, 'inform/exchanges_shift.html', context)


def recover_ungiven_tendencies(request):
    """
    Recover all tendency the connected user can exchange
    """
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    req = Request_tendency.objects.filter(
        request__start_date=date,
        giver_shifts__owner=request.user,
        accepted=None).distinct('giver_shifts__owner')
    tendencies_forms = {}
    skills = {}
    for item in req:
        tendencies_forms[item.id] = AcceptDeclineForm(
            shift_id=item.id,
            kind_id='tendency').as_p()
        giver = item.giver_shifts.first().owner
        asker = item.user_shifts.first().owner
        skills[item.request.id] = compare(giver, asker)

    context = {'request_tendencies': req,
               'request_tendencies_forms': tendencies_forms,
               'skills': skills}
    return render(request, 'inform/exchanges_tendencies.html', context)


# Leaves and Shifts should be seperated
def accept(request):
    """
    Accept or decline leaves or shifts
    """
    if request.method == 'POST':
        shift = request.POST['id']
        status = request.POST.get('status')
        kind = request.POST.get('kind')
        if 'accept_decline_date' in request.POST:
            dates = request.POST['accept_decline_date']
            form = AcceptDeclineDateForm(request.POST, user_dates=dates)
        else:
            dates = None
            form = AcceptDeclineForm(request.POST, shift_id=shift, kind_id=kind)

        if form.is_valid():
            if dates:
                date_leave = form.cleaned_data['accept_decline_date']
            if status == 'Decline':
                match kind:
                    # Decline leave
                    case 'shift':
                        Request_leave.objects.filter(
                            user_shift=shift,
                            giver_shift__owner=request.user
                        ).update(accepted=False)
                    case 'tendency':
                        Request_tendency.objects.filter(
                            id=shift,
                            giver_shifts__owner=request.user,
                        ).distinct().update(accepted=False)
                    # Decline shift
                    case 'leave':
                        Request_shift.objects.filter(
                            user_shift=shift,
                            giver_shift__owner=request.user
                        ).update(accepted=False)
            elif status == 'Accept':
                match dates:
                    case 'default':
                        selected_dates = form.cleaned_data['datepicker'].split(',')
                        req = Request_leave.objects.filter(
                            user_shift=shift,
                            giver_shift__owner=request.user)
                        req.update(accepted=True)
                        for choice in selected_dates:
                            date = datetime.strptime(choice, '%Y-%m-%d')
                            try:
                                wish = Shift.objects.get(date=date,
                                                         owner=request.user)
                            except Shift.DoesNotExist:
                                continue
                            if wish.start_hour or wish.shift_name in ['200', '201']:
                                req[0].wished_dates.add(wish)
                    # Date is choosen -> accept leave
                    case str():
                        Request_leave.objects.filter(
                            user_shift=shift,
                            giver_shift__owner=request.user,
                        ).update(
                            accepted=True,
                            given_shift=date_leave,
                        )
                match kind:
                    # No date provided, as it is a shift swap
                    case 'shift':
                        Request_shift.objects.filter(
                            user_shift=shift,
                            giver_shift__owner=request.user,
                        ).update(accepted=True)
                    case 'tendency':
                        Request_tendency.objects.filter(
                            id=shift,
                            giver_shifts__owner=request.user,
                        ).distinct().update(accepted=True)
    else:
        if 'accept_decline_date' in request.POST:
            AcceptDeclineDateForm()
        else:
            AcceptDeclineForm()

    return HttpResponseRedirect(reverse('calendar'))


# Should be renamed to_confirm_leave
def to_accept_leave(request):
    """Show accepted leaves"""
    today = datetime.today()
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    accepted_leaves = Request_leave.objects.filter(
        user_shift__owner=request.user,
        user_shift__date=date,
        accepted=True,
        validated=False)
    leave_forms = {}
    skills = {}
    for leave in accepted_leaves:
        dates = []
        if leave.wished_dates.all():
            wished = leave.wished_dates.all().exclude(date=today)
            delete = set()
            for gift in wished:
                it = Shift.objects.get(date=gift.date,
                                       owner=request.user)
                if it.start_hour or it in ['200', '201']:  # 201 is a bug
                    print('removed', it.shift_name, it.id, it.date,
                          it.owner.username)
                    delete.add(gift.id)
            gifted_shifts = exclude_illegal(request.user,
                                            wished.exclude(id__in=delete).order_by('date'),
                                            True, True)
            exclude = [shift.id for shift in gifted_shifts]
            union = delete.union(exclude)
            dates.extend(list(wished.exclude(id__in=union).order_by('date')))
        else:
            dates.append(Shift.objects.get(date=leave.given_shift.date,
                                           owner=leave.giver_shift.owner))
        form = ValidateLeaveForm(request_leave=leave.id,
                                 dates=dates)
        leave_forms[leave.id] = form.as_p()
        skills[leave.id] = compare(leave.user_shift.owner, leave.giver_shift.owner)

    context = {'accepted_leaves': accepted_leaves,
               'leave_forms': leave_forms,
               'skills': skills}
    return render(request, 'inform/wishes.html', context)


def confirm_leave(request):
    "Asker confirm leave"
    if request.method == 'POST':
        leave_log_id = request.POST['request_leave']  # better key name
        date = datetime.strptime(request.POST['return_date'], '%Y-%m-%d')
        form = ValidateLeaveForm(request.POST,
                                 request_leave=int(leave_log_id),
                                 dates=[date.date()])
        if form.is_valid():
            leave_log_id = form.cleaned_data['request_leave']
            exchanged_date = form.cleaned_data['return_date']
            shift = Shift.objects.get(date=exchanged_date,
                                      owner=request.user)
            request_leave = Request_leave.objects.get(id=leave_log_id)
            Give_leave.objects.update_or_create(
                shift=shift,
                defaults={'given': True,
                          'who': request_leave.giver_shift.owner},
            )
            Request_leave.objects.filter(
                id=leave_log_id
            ).update(validated=True, given_shift=shift)
            Request_leave.objects.filter(
                Q(user_shift__owner=request.user)
                | Q(giver_shift__owner=request_leave.giver_shift.owner),
                user_shift__date=request_leave.user_shift.date,
            ).exclude(id=leave_log_id).delete()
            Request_leave_log.objects.filter(
                user=request.user,
                id=request_leave.request.id,
            ).update(active=False)
        else:
            print("You have to give back a leave")
    return HttpResponseRedirect(reverse('calendar'))


def to_accept_shift(request):
    """Show accepted shifts"""
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    # Show accepted shifts
    accepted_shifts = Request_shift.objects.filter(
        user_shift__owner=request.user,
        user_shift__date=date,
        accepted=True,
        confirmed=False,
    ).values_list(
        'user_shift__date',
        'giver_shift__owner__first_name',
        'giver_shift__owner__last_name',
        'giver_shift__start_hour',
        'giver_shift__end_hour',
        'user_shift',
        'giver_shift',
        'request',
        'giver_shift__owner__email')
    shift_forms = {}
    for switch in accepted_shifts:
        shift_forms[switch[7]] = ValidateForm(request_leave=switch[5],
                                              exchange=switch[6])
    context = {'accepted_shifts': accepted_shifts,
               'shift_forms': shift_forms}
    return render(request, 'inform/wishes.html', context)


def confirm_shift(request):
    if request.method == 'POST':
        validate_data = request.POST['request_leave']
        exchange = request.POST['exchange']
        form = ValidateForm(request.POST,
                            request_leave=validate_data,
                            exchange=exchange)
        if form.is_valid():
            request_shift = Request_shift.objects.filter(
                user_shift=form.cleaned_data['request_leave'],
                giver_shift=form.cleaned_data['exchange'],
            ).values('request')
            request_shift.update(confirmed=True)
            Request_shift.objects.filter(
                user_shift=form.cleaned_data['request_leave'],
            ).exclude(
                giver_shift=form.cleaned_data['exchange'],
            ).delete()
            Request_shift_log.objects.filter(
                id=request_shift[0]['request'],
            ).update(active=False)

    return HttpResponseRedirect(reverse('calendar'))


def to_accept_tendency(request):
    "Show accepted tendency"
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    # Show accepted tendencies
    accepted_tendencies = Request_tendency.objects.filter(
        user_shifts__owner=request.user,
        request__start_date=date,
        accepted=True,
        confirmed=False,
    ).distinct()
    tendency_forms = {}
    for switch in accepted_tendencies:
        date_range = f'{switch.request.start_date} - {switch.request.end_date}'
        tendency_forms[switch.request.id] = ValidateForm(
            request_leave=date_range,
            exchange=switch.request.id)
        print('debug', tendency_forms[switch.request.id])

    context = {'accepted_tendencies': accepted_tendencies,
               'tendency_forms': tendency_forms}
    return render(request, 'inform/wishes_tendencies.html', context)


def confirm_tendency(request):
    if request.method == 'POST':
        validate_data = request.POST['request_leave']
        exchange = request.POST['exchange']
        form = ValidateForm(request.POST,
                            request_leave=validate_data,
                            exchange=exchange)
        if form.is_valid():
            request_tendency = Request_tendency.objects.filter(request=exchange)
            request_tendency.filter(
                user_shifts__owner=request.user
            ).distinct().update(confirmed=True)
            request_tendency.exclude(confirmed=True).delete()
            Request_tendency_log.objects.filter(id=exchange).update(active=False)

    return HttpResponseRedirect(reverse('calendar'))


def helping(request):
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    # Given leaves
    accepted_leaves = Request_leave.objects.filter(
        giver_shift_id__owner=request.user,
        giver_shift__date=date,
        accepted=True,
    ).values_list(
        'user_shift__shift_name',
        'user_shift__date',
        'user_shift__start_hour',
        'user_shift__end_hour',
        'user_shift__owner__first_name',
        'user_shift__owner__last_name',
        'note',
        'given_shift__date')
    # Given shifts
    accepted_shifts = Request_shift.objects.filter(
        giver_shift_id__owner=request.user,
        request__date=date,
        accepted=True,
    ).values_list(
        'user_shift__shift_name',
        'user_shift__date',
        'user_shift__start_hour',
        'user_shift__end_hour',
        'user_shift__owner__first_name',
        'user_shift__owner__last_name',
        'note')
    # Given tendencies
    accepted_tendencies = Request_tendency.objects.filter(
        giver_shifts__owner=request.user,
        request__start_date=date,
        accepted=True
    ).distinct()

    context = {'accepted_leaves': accepted_leaves,
               'accepted_shifts': accepted_shifts,
               'accepted_tendencies': accepted_tendencies}
    return render(request, 'inform/helping.html', context)


def summary_received(request):
    date = datetime.strptime(json.loads(request.body), '%Y-%m-%d')
    # Given leaves
    accepted_leaves = Request_leave.objects.filter(
        user_shift__owner=request.user,
        giver_shift__date=date,
        accepted=True,
    ).values_list(
        'request__date',
        'giver_shift__owner__first_name',
        'giver_shift__owner__last_name',
        'note',
        'given_shift__date')
    # Given shifts
    accepted_shifts = Request_shift.objects.filter(
        user_shift__owner=request.user,
        request__date=date,
        accepted=True,
    ).values_list(
        'giver_shift__shift_name',
        'request__date',
        'giver_shift__start_hour',
        'giver_shift__end_hour',
        'giver_shift__owner__first_name',
        'giver_shift__owner__last_name',
        'note')
    # Given tendencies
    accepted_tendencies = Request_tendency.objects.filter(
        user_shifts__owner=request.user,
        request__start_date=date,
        accepted=True
    ).distinct()

    context = {'accepted_leaves': accepted_leaves,
               'accepted_shifts': accepted_shifts,
               'accepted_tendencies': accepted_tendencies}
    return render(request, 'inform/summary.html', context)
