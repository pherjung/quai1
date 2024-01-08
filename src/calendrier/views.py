from datetime import datetime, timedelta

from calendar import Calendar, monthrange
from django.shortcuts import render
from django.db.models import Q
from django.contrib.auth.decorators import login_required
from quai1.const import LEAVES
from exchange.forms import LeaveForms, RequestForms
from exchange import models as wish
from .models import Shift


def monthly_calendar(request):
    events = []
    datum = get_date(request.GET.get('month', None))
    month_days = Calendar(0).monthdatescalendar(datum.year, datum.month)
    shifts = Shift.objects.filter(owner=request.user,
                                  date__range=[month_days[0][0],
                                               month_days[-1][-1]]
                                  ).values('date', 'shift_name',
                                           'start_hour', 'end_hour')
    # User gift his leave
    gifted_leaves = wish.Give_leave.objects.filter(
        Q(shift__owner=request.user) | Q(who=request.user),
        shift__date__range=[month_days[0][0], month_days[-1][-1]])
    # User can receive a leave
    gifted_work = wish.TakeLeave.objects.filter(
        receiver=request.user,
        taken=None,
        request__shift__date__range=[month_days[0][0], month_days[-1][-1]]
    )
    # User ask for help
    asked_leaves = wish.Request_leave_log.objects.filter(
        user=request.user,
        date__range=[month_days[0][0], month_days[-1][-1]],
        active=True).values_list('id')
    asked_shifts = wish.Request_shift_log.objects.filter(
        user=request.user,
        date__range=[month_days[0][0], month_days[-1][-1]],
        active=True).values_list('id')
    asked_tendencies = wish.Request_tendency_log.objects.filter(
        user=request.user,
        start_date__range=[month_days[0][0], month_days[-1][-1]],
        active=True
    ).values_list('id')
    # User can help or has an accepted swap offer
    work = wish.Request_shift.objects.filter(
        Q(request__user=request.user) | Q(giver_shift__owner=request.user),
        request__date__range=[month_days[0][0], month_days[-1][-1]],
    ).values_list('accepted', 'confirmed',
                  'giver_shift__start_hour',
                  'giver_shift__end_hour',
                  'request__user_shift__start_hour',
                  'request__user_shift__end_hour')
    leaves = wish.Request_leave.objects.filter(
        Q(request__user=request.user) | Q(giver_shift__owner=request.user),
        request__date__range=[month_days[0][0], month_days[-1][-1]],
    ).values_list('validated', 'request__user_shift__shift_name')
    tendencies = wish.Request_tendency.objects.filter(
        Q(request__user=request.user) | Q(donor=request.user),
        start_date__range=[month_days[0][0], month_days[-1][-1]])
    for week in month_days:
        week_events = []
        for day in week:
            validated = gifted = swaped = top_div = bottom = None
            accepted = swaped_leave = swaped_shift = swaped_tendency = validated_tendency = validated_gift = validated_shift = validated_leave = False
            try:
                shift = shifts.get(date=day)
                if shift['date'].month == datum.month:
                    top_div = 'default'
                    # User gift his leave
                    gifted = gifted_leaves.filter(shift__owner=request.user,
                                                  shift__date=day,
                                                  given=False)
                    given_gift = gifted_leaves.filter(shift__owner=request.user,
                                                      shift__date=day,
                                                      given=True)
                    if gifted.exists():
                        top_div = 'gift'
                        gifted = 'fa-gift'

                    # User can get a leave
                    holiday = gifted_work.filter(request__shift__date=day)
                    if holiday.exists():
                        gifted = 'fa-umbrella-beach'

                    # User receive a gifted leave
                    return_leave = gifted_leaves.filter(who=request.user,
                                                        shift__date=day,
                                                        given=True)
                    if given_gift.exists() or return_leave.exists():
                        accepted = 'fa-arrow-right-arrow-left'

                    if given_gift.exists():
                        top_div = 'received'
                        validated_gift = True

                    if return_leave.exists():
                        top_div = 'give'
                        validated_gift = True

                    # User ask for help
                    div_leave = asked_leaves.filter(date=day)
                    div_shift = asked_shifts.filter(date=day)
                    div_tendency = asked_tendencies.filter(start_date=day)
                    if div_leave.exists() or div_shift.exists() or div_tendency.exists():
                        top_div = 'wish'
                    # User can help
                    swap_shift = work.filter(request__date=day,
                                             giver_shift__owner=request.user,
                                             accepted=None)
                    swap_leave = leaves.filter(request__date=day,
                                               giver_shift__owner=request.user,
                                               accepted=None)
                    swap_tendency = tendencies.filter(start_date=day,
                                                      giver_shifts__owner=request.user,
                                                      accepted=None).distinct()
                    bottom_div = []
                    if swap_shift.exists():
                        bottom_div.append('shift')

                    if swap_leave.exists():
                        bottom_div.append('leave')

                    if swap_tendency.exists():
                        bottom_div.append('tendency')

                    # Set default class if there are now swap
                    if not any([swap_shift.exists(), swap_leave.exists(), swap_tendency.exists()]):
                        bottom_div = ['default-swap']

                    bottom = ' '.join(bottom_div)
                    # Accepted swap offer - shift
                    ok_shift_asker = work.filter(request__date=day,
                                                 request__user=request.user,
                                                 accepted=True)
                    ok_shift_giver = work.filter(request__date=day,
                                                 giver_shift__owner=request.user,
                                                 accepted=True).values_list('confirmed')
                    # Mandatory because filter is used instead of get
                    if ok_shift_asker.exists() or ok_shift_giver.exists():
                        accepted = 'fa-envelope'
                        validated_shift = work.filter(request__date=day,
                                                      confirmed=True)
                        # Check if swap is applied
                        if validated_shift.exists():
                            top_div = 'give' if ok_shift_giver else 'received'
                            accepted = 'fa-arrow-right-arrow-left'
                            hours = work.filter(request__date=day,
                                                confirmed=True)
                            if hours.exists():
                                # Set a boolean value if hour are the same
                                swaped_shift = hours.first()[2:4] == hours.first()[4:]

                    # Accepted swap offer - leave
                    ok_leave_asker = leaves.filter(request__date=day,
                                                   request__user=request.user,
                                                   accepted=True)
                    ok_leave_giver = leaves.filter(request__date=day,
                                                   giver_shift__owner=request.user,
                                                   accepted=True)
                    # Mandatory because filter is used instead of get
                    if ok_leave_asker.exists() or ok_leave_giver.exists():
                        accepted = 'fa-envelope'
                        validated_leave = leaves.filter(request__date=day,
                                                        validated=True)
                        # Check if swap is applied
                        if validated_leave.exists():
                            accepted = 'fa-arrow-right-arrow-left'
                            swaped_leave = validated_leave.first()[1] in LEAVES
                            top_div = 'give' if ok_leave_giver else 'received'

                    # Accepted swap offer - tendency
                    ok_tendency_asker = tendencies.filter(
                        request__start_date=day,
                        request__user=request.user,
                        accepted=True
                    ).distinct()
                    ok_tendency_giver = tendencies.filter(
                        start_date=day,
                        donor=request.user,
                        accepted=True).distinct().values_list('confirmed')
                    ok_tendency_giver_choosen = False
                    if ok_tendency_giver.exists():
                        requests = ok_tendency_giver.values('request')
                        poss = wish.Request_tendency_possibility.objects.filter(choosen=True, request__in=requests).distinct()
                        if poss.filter(given_shifts__owner=request.user, given_shifts__date=day):
                            ok_tendency_giver_choosen = True

                    if ok_tendency_asker.exists() or ok_tendency_giver_choosen:
                        accepted = 'fa-envelope'
                        validated_tendency = tendencies.filter(
                            start_date=day,
                            confirmed=True).distinct()
                        asker = request.user == tendencies.first().user_shifts.all().first().owner
                        # Check if tendency is applied
                        if validated_tendency:
                            accepted = 'fa-arrow-right-arrow-left'
                            top_div = 'received' if asker else 'give'
                            # Find out who asked for help
                            if asker:
                                swap1 = validated_tendency.first().giver_shifts.all().first().start_hour
                            else:
                                swap1 = validated_tendency.first().user_shifts.all().first().start_hour

                            swaped_tendency = shift['start_hour'] == swap1

                    validated = validated_shift or validated_leave or validated_tendency or validated_gift
                    swaped = 'green' if swaped_shift or swaped_leave or swaped_tendency else 'red'
                    if len(ok_shift_giver) > 0:
                        if not ok_shift_giver.first()[0]:
                            top_div = 'helping'
                            accepted = 'fa-clock'

                    if len(ok_leave_giver) > 0:
                        if not ok_leave_giver.first()[0]:
                            top_div = 'helping'
                            accepted = 'fa-clock'

                    if len(ok_tendency_giver) > 0:
                        if not ok_tendency_giver.first()[0]:
                            top_div = 'helping'
                            accepted = 'fa-clock'
                else:
                    shift = None
            except Shift.DoesNotExist:
                shift = None
            week_events += [[shift, accepted, validated, swaped,
                             gifted, top_div, bottom]]

        events.append(week_events)
    context = {'events': events,
               'full_date': datum,
               'next_month': next_month(datum)}
    return context


@login_required
def view_calendar(request):
    context = monthly_calendar(request)
    context['form'] = LeaveForms()
    context['shift_form'] = RequestForms()
    return render(request, 'calendrier/body.html', context)


def get_date(date):
    if date:
        year, month = (int(value) for value in date.split('-'))
        return datetime(year=year, month=month, day=1)

    now = datetime.today().replace(day=1, hour=5, minute=30)
    return now


def next_month(date):
    days_month = monthrange(date.year, date.month)[1]
    coming_date = date + timedelta(days=days_month)
    return coming_date.year, coming_date.month


@login_required
def values(request):
    context = monthly_calendar(request)
    return render(request, 'calendrier/cal.html', context)


@login_required
def help(request):
    return render(request, 'calendrier/help.html')

