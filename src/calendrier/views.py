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
            validated = icon_swap = swaped = tendency_line = None
            top_div = []
            bottom = []
            accepted = swaped_leave = swaped_shift = swaped_tendency = validated_tendency = validated_gift = validated_shift = validated_leave = False
            try:
                shift = shifts.get(date=day)
                if shift['date'].month == datum.month:
                    top_div = ['default']
                    # User gift his leave
                    gifted = gifted_leaves.filter(shift__owner=request.user,
                                                  shift__date=day,
                                                  given=False)
                    given_gift = gifted_leaves.filter(shift__owner=request.user,
                                                      shift__date=day,
                                                      given=True)
                    if gifted:
                        top_div.append('gift')
                        icon_swap = 'fa-gift'

                    # User can get a leave
                    holiday = gifted_work.filter(request__shift__date=day)
                    if holiday:
                        icon_swap = 'fa-train-tram'

                    # User receive a gifted leave
                    return_leave = gifted_leaves.filter(who=request.user,
                                                        shift__date=day,
                                                        given=True)
                    if given_gift:
                        accepted = 'fa-train-tram'
                        icon_swap = 'fa-arrow-right-arrow-left'
                        top_div.append('received')
                        validated_gift = True
                        if given_gift.first().shift.shift_name not in LEAVES:
                            swaped = 'green'
                        else:
                            swaped = 'red'


                    if return_leave:
                        bottom.append('help_confirmed')
                        icon_swap = 'fa-train-tram'
                        top_div.append('give')
                        validated_gift = True
                        if return_leave.first().shift.shift_name not in LEAVES:
                            swaped = 'green'
                        else:
                            swaped = 'red'

                    # User ask for help
                    div_leave = asked_leaves.filter(date=day)
                    div_shift = asked_shifts.filter(date=day)
                    div_tendency = asked_tendencies.filter(start_date=day)
                    if div_leave or div_shift or div_tendency:
                        top_div.append('wish')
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
                    if swap_shift:
                        bottom.append('shift')
                        icon_swap = 'fa-arrow-right-arrow-left'

                    if swap_leave:
                        bottom.append('leave')
                        icon_swap = 'fa-arrow-right-arrow-left'

                    if swap_tendency:
                        bottom.append('tendency')
                        icon_swap = 'fa-arrow-right-arrow-left'

                    # Accepted swap offer - shift
                    ok_shift_asker = work.filter(request__date=day,
                                                 request__user=request.user,
                                                 accepted=True)
                    ok_shift_giver = work.filter(request__date=day,
                                                 giver_shift__owner=request.user,
                                                 accepted=True).values_list('confirmed')

                    if len(ok_shift_giver) > 0:
                        icon_swap = 'fa-arrow-right-arrow-left'
                        if not ok_shift_giver.first()[0]:
                            top_div.append('helping')
                            bottom.insert(0, 'help_accepted')
                        else:
                            # TO-DO allow to help only if applied on SOPRE
                            bottom = ['help_confirmed']

                    # Mandatory because filter is used instead of get
                    if ok_shift_asker:
                        accepted = 'fa-envelope'
                        top_div.append('wish_accepted')

                    if ok_shift_asker or ok_shift_giver:
                        validated_shift = work.filter(request__date=day,
                                                      confirmed=True)
                        # Check if swap is applied
                        if validated_shift:
                            if ok_shift_giver:
                                top_div.append('give')
                            else:
                                top_div.append('received')
                                accepted = 'fa-arrow-right-arrow-left'
                            # Disabled as it doesn't work
                            # hours = work.filter(request__date=day,
                            #                     confirmed=True)
                            # if hours:
                                # Set a boolean value if hour are the same
                                # swaped_shift = hours.first()[2:4] == hours.first()[4:]
                                # swaped = 'green' if swaped_shift else 'red'

                    # Accepted swap offer - leave
                    ok_leave_asker = leaves.filter(request__date=day,
                                                   request__user=request.user,
                                                   accepted=True)
                    ok_leave_giver = leaves.filter(request__date=day,
                                                   giver_shift__owner=request.user,
                                                   accepted=True)
                    if len(ok_leave_giver) > 0:
                        icon_swap = 'fa-arrow-right-arrow-left'
                        if not ok_leave_giver.first()[0]:
                            top_div.append('helping')
                            bottom.insert(0, 'help_accepted')
                        else:
                            # TO-DO allow to help only if applied on SOPRE
                            bottom = ['help_confirmed']

                    # Mandatory because filter is used instead of get
                    if ok_leave_asker:
                        accepted = 'fa-envelope'
                        top_div.append('wish_accepted')

                    if ok_leave_asker or ok_leave_giver:
                        validated_leave = leaves.filter(request__date=day,
                                                        validated=True)
                        # Check if swap is applied
                        if validated_leave:
                            swaped_leave = validated_leave.first()[1] in LEAVES
                            if ok_leave_giver:
                                top_div.append('give')
                            else:
                                top_div.append('received')
                                accepted = 'fa-arrow-right-arrow-left'

                            swaped = 'green' if swaped_leave else 'red'

                    # Accepted swap offer - tendency
                    ok_tendency_asker = tendencies.filter(
                        #request__start_date=day,
                        user_shifts__date=day,
                        request__user=request.user,
                        accepted=True
                    ).order_by().distinct()
                    ok_tendency_giver = tendencies.filter(
                        giver_shifts__date=day,
                        donor=request.user,
                        accepted=True
                    ).order_by().distinct()
                    if len(ok_tendency_giver.filter(start_date=day)) > 0:
                        icon_swap = 'fa-arrow-right-arrow-left'
                        if not ok_tendency_giver.values_list('confirmed', flat=True).first():
                            top_div.append('helping')
                            bottom.insert(0, 'help_accepted')
                            # accepted = 'fa-clock'
                        else:
                            # TO-DO allow to help only if applied on SOPRE
                            bottom = ['help_confirmed']

                    if ok_tendency_asker.filter(request__start_date=day):
                        accepted = 'fa-envelope'
                        top_div.append('wish_accepted')

                    if ok_tendency_asker.filter(request__start_date=day) or ok_tendency_giver.filter(confirmed=True, start_date=day):
                        validated_tendency = tendencies.filter(
                            start_date=day,
                            confirmed=True
                        ).order_by().distinct()
                        asker = request.user != tendencies.first().donor
                        # Check if tendency is applied
                        if validated_tendency:
                            if asker:
                                top_div.append('received')
                                accepted = 'fa-arrow-right-arrow-left'
                            else:
                                top_div.append('give')
                            # Find out who asked for help
                            # Disabled as it doesn't work
                            # if asker:
                            #     swap1 = validated_tendency.first().giver_shifts.all().first().start_hour
                            # else:
                            #     swap1 = validated_tendency.first().user_shifts.all().first().start_hour

                            # Disabled as it doesn't work
                            # swaped_tendency = shift['start_hour'] == swap1
                            # swaped = 'green' if swaped_tendency else 'red'

                    if ok_tendency_asker.filter(user_shifts__date=day):
                        if ok_tendency_asker.filter(confirmed=True):
                            tendency_line = 'wish-bottom-confirmed'
                        else:
                            tendency_line = 'wish-bottom'

                    validated = validated_shift or validated_leave or validated_tendency or validated_gift

                    if len(ok_shift_giver) > 0:
                        if not ok_shift_giver.first()[0]:
                            top_div.append('helping')
                            accepted = 'fa-clock'

                    if len(ok_leave_giver) > 0:
                        if not ok_leave_giver.first()[0]:
                            top_div.append('helping')
                            accepted = 'fa-clock'

                    if len(ok_tendency_giver.filter(start_date=day)) > 0:
                        if not ok_tendency_giver.values_list('confirmed', flat=True).first():
                            top_div.append('helping')
                            accepted = 'fa-clock'

                    if ok_tendency_giver.filter(confirmed=None, giver_shifts__date=day).exclude(start_date=day):
                        tendency_line = 'helping-bottom'

                    if ok_tendency_giver.filter(confirmed=True, giver_shifts__date=day).exclude(start_date=day):
                        req = ok_tendency_giver.values('request')
                        poss = wish.Request_tendency_possibility.objects.filter(choosen=True, request__in=req).distinct()
                        if poss.filter(given_shifts__owner=request.user, given_shifts__date=day):
                            tendency_line = 'helping-bottom-confirmed'

                    # Set default class if there are now swap
                    if not bottom:
                        bottom = ['default-swap']

                else:
                    shift = None
            except Shift.DoesNotExist:
                shift = None
            week_events += [[shift, accepted, validated, swaped,
                             icon_swap, top_div, tendency_line, bottom]]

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


def help(request):
    return render(request, 'calendrier/help.html')

