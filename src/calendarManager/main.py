import sys
import os
from datetime import datetime, timedelta, time
import concurrent.futures
import re
import logging
import django
import vobject
import requests

QUAI1 = os.path.join(__file__, os.pardir, os.pardir)
sys.path.append(os.path.abspath(QUAI1))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quai1.settings')
django.setup()

from django.utils.translation import gettext_lazy as _
from django.utils.text import format_lazy
from django.db.models import Q
from django.db.utils import OperationalError
from django.core.mail import send_mail
from quai1.const import LEAVES, RES
from login.models import CustomUser, Depot
from calendrier.models import Shift
from exchange.models import Give_leave, TakeLeave, Request_shift, Request_shift_log, Request_leave, Request_leave_log, Request_tendency, Request_tendency_log
from calendarManager.update import all_shifts
from exchange.update_shift import search_work, search_shifts, write_legal_shifts, write_legal_leaves
from exchange.tendency import tendency_query, exclude, filter_users, keep_legal_donors, check_depot, save_tendencies
from exchange.rest_time import horary
import inform.possibility as poss



logger = logging.getLogger('quai1')

def lang(url_raw):
    """
    Change language to French
    url_raw->str
    """
    url = url_raw.split('&')[0]
    return f"{url}&sprache=fr"


def flag_user(user):
    """
    Flag user with a non working URL
    """
    logger.info("Something is wrong with the URL of %s", user.username)
    user.url_working = False
    user.save()


def write_missing_data(today, shifts, user):
    """
    Insert missing shift with default values
    today->datetime.datetime
    shifts->list of Shift
    user->login.models.CustomUser
    """
    today += timedelta(days=1)

    def date(value):
        return value.date
    shifts.sort(key=date)
    dates = [shift.date for shift in shifts]
    dates = list(dict.fromkeys(dates))
    # Find missing dates
    missing_dates = []
    for date in dates:
        while True:
            shift_date = datetime.strptime(date, '%Y-%m-%d')
            if today.date() != shift_date.date():
                missing_dates.append(today.date())
                today += timedelta(days=1)
            else:
                break
        today += timedelta(days=1)

    # Fill the gap
    missed_shifts = [
        Shift(shift_name='200', start_hour=None, end_hour=None,
              owner=user, date=f'{i}') for i in missing_dates
    ]
    return missed_shifts


def write_data(user, past):
    """
    Update or create calendar
    user->login.models.CustomUser
    past->Boolean
    """
    url = lang(user.url)
    try:
        request = requests.get(url)
        if request.status_code != 200:
            logger.error('Error %s with %s %s', request.status_code, user.id, user.username)
            flag_user(user)
            return None
    except requests.exceptions.RequestException:
        logger.error('Error RequestException with %s', user.username)
        flag_user(user)
        return None

    request.encoding = request.apparent_encoding
    depots = Depot.objects.all()
    cal = vobject.readOne(request.text)
    events = cal.getSortedChildren()
    regex = re.compile(r"Dépôt\s+:\s(\D+)\n")
    date = datetime.now()-timedelta(days=30) if past else datetime.now()
    batch = []

    for entry in events:
        if entry.name == 'VEVENT':
            start = entry.getChildValue('dtstart')
            dtst = datetime(year=start.year,
                            month=start.month,
                            day=start.day)
            # Do not apply events before today
            if dtst < date:
                continue
            end = entry.getChildValue('dtend')
            shift_name = entry.getChildValue('summary').split(': ')[1]
            begin = start if isinstance(start, datetime) else None
            ende = end if isinstance(end, datetime) else None
            place = re.search(regex, entry.getChildValue('description'))
            # Happens dispatchers mistakenly allocate shifts from other depot
            try:
                depot = depots.get(name=place.group(1)) if place else None
            except Depot.DoesNotExist:
                depot = depots.get(name="Misc")
                logger.info("Found unsaved depot for %s", user)

            values = {'shift_name': shift_name,
                      'depot': depot,
                      'date': start.strftime('%Y-%m-%d'),
                      'start_hour': begin,
                      'end_hour': ende,
                      'owner': user,
                      }
            if isinstance(start, datetime):
                batch.append(Shift(**values))
            # Some holidays are only "one" event
            else:
                while start < end:
                    values['date'] = start.strftime('%Y-%m-%d')
                    batch.append(Shift(**values))
                    start += timedelta(1)

    batch.extend(write_missing_data(date, batch, user))
    Shift.objects.bulk_update_or_create(
        batch,
        ['shift_name', 'depot', 'start_hour', 'end_hour'],
        match_field=['date', 'owner']
    )


def update_shifts(user, request_shift_logs):
    """
    Check if shift (still) corresponds to the need. Update if necessary
    user_id->CustomUser object
    request_shift_logs->django.db.models.query.QuerySet
    """
    raw_msg = _("Votre souhait du {date} vient d'être supprimé, car c'est maintenant un congé.")
    end = _("L'équipe LF-help")
    for log in request_shift_logs:
        # Remove wish if user's shift become a leave
        exchanges = Request_shift.objects.filter(request_id=log.id)
        msg = format_lazy(raw_msg, date=log.date.strftime('%d.%m.%Y'))
        if log.user_shift.shift_name in LEAVES:
            send_mail(
                _("Votre souhait pour modifier votre tour a été supprimé par le système"),
                f"Bonjour,\r\n\r\n{msg}\r\n\r\n{end}",
                None,
                recipient_list=[log.user.email],
            )
            log.delete()
            continue

        # Search all eligible shifts
        query = search_shifts(user, log, log.date, False)
        shifts = all_shifts(log.date, query, user)
        # Delete existing illegal help
        exchanges.exclude(giver_shift__in=shifts).delete()
        write_legal_shifts(log.user_shift, shifts, log)


def update_leave(user, request_leave_logs):
    """
    Update leaves
    username->CustomUser
    request_leave_logs->django.db.models.query.QuerySet
    """
    raw_msg = _("Votre souhait du {date} vient d'être supprimé, car c'est maintenant un congé.")
    end = _("L'équipe LF-help")
    for log in request_leave_logs:
        user_shift = Shift.objects.get(date=log.date, owner=user)
        msg = format_lazy(raw_msg, date=log.date.strftime('%d.%m.%Y'))
        # Remove wish if user's shift is now a leave
        if user_shift.shift_name in LEAVES:
            logger.info("%s's wish at %s is now a leave", user, log.date)
            send_mail(
                _("Votre souhait pour obtenir un congé a été supprimé par le système"),
                f"Bonjour,\r\n\r\n{msg}\r\n\r\n{end}",
                None,
                recipient_list=[log.user.email],
            )
            log.delete()
            continue
        # Remove wish if giver's shift isn't a leave anymore
        leaves_wishes = Request_leave.objects.filter(request=log.id)
        for req in leaves_wishes:
            if req.giver_shift.shift_name not in LEAVES:
                logger.info("The %s %s hasn't a leave anymore", log.date, req.giver_shift.owner)
                req.delete()
        write_legal_leaves(user, log, user_shift)


def check_horary(shifts, tendency):
    """
    Check that first and last shift still correspond to the wish
    :option shifts: Range of shifts
    :type shifts: QuerySet
    :option tendency: Wished tendency
    :type tendency: Boolean
    return Boolean
    """
    length = 2 if len(shifts) >= 2 else 1
    hour = time(0, 0)
    start_date = datetime.combine(shifts.first().date, hour)
    end_date = datetime.combine(shifts.last().date, hour)
    user_horary = exclude(start_date, end_date, tendency)
    donor_shifts = shifts.filter(date__in=[start_date, end_date]).exclude(user_horary)
    return len(donor_shifts) == length


def check_serie(shifts):
    """
    Check if the serie is not broken with leaves
    :option shifts: Range of shifts
    :type shifts: QuerySet
    return Boolean
    """
    start = shifts.first().date
    end = shifts.last().date
    range_date = (end-start).days+1
    user_shifts = shifts.exclude(shift_name__in=LEAVES)
    return len(user_shifts) == range_date


def update_tendency(user, request_tendency_logs):
    """
    Update tendencies
    :option user: User
    :type user: CustomUser
    :option request_tendency_logs: Request to swap tendencies
    :type request_tendency_logs: QuerySet
    """
    raw_msg = _("Votre souhait du {date1} au {date2} vient d'être supprimé.")
    reason  = _("En effet, votre série est mainteant interrompue par un congé.")
    end = _("L'équipe LF-help")
    construct_possibilities = False
    logs = request_tendency_logs.values('id')
    donations = Request_tendency.objects.filter(
        request__user=user.id,
        request__id__in=logs,
    )
    # Remove useless donations
    for donate in donations:
        master = donate.request
        shifts_asker = donate.user_shifts.all().values_list('depot', 'start_hour', 'end_hour')
        tendency = master.tendency
        # Check that the help is still legal
        donor_shifts = list(donate.giver_shifts.all())
        donor_legal = keep_legal_donors(donor_shifts, tendency, shifts_asker)
        # Check that the donor still has a continuous serie
        still_serie = check_serie(donate.giver_shifts.all())
        # Check that the donor still can help
        horary_donor = check_horary(donate.giver_shifts.all(), tendency)
        # Maybe replace with not all(horary_donor, still_serie, donor_legal) ?
        if not horary_donor or not still_serie or not donor_legal:
            logger.info("Can't swap tendency anymore, delete it")
            donate.delete()
            construct_possibilities = True

    for log in request_tendency_logs:
        # Check that the user still has a continuous serie
        asker_shifts = Shift.objects.filter(owner=user.id,
                                            date__range=[log.start_date, log.end_date])
        is_serie = check_serie(asker_shifts)
        # Check that the user still needs help
        # horary_asker = check_horary(asker_shifts, log.tendency)
        if not is_serie:
            msg = format_lazy(
                raw_msg,
                date1=log.start_date.strftime('%d.%m.%Y'),
                date2=log.end_date.strftime('%d.%m.%Y')
            )
            send_mail(
                _("Votre souhait pour modifier votre tendance a été supprimé par le système"),
                f"Bonjour,\r\n\r\n{msg} {reason}\r\n\r\n{end}",
                None,
                recipient_list=[log.user.email],
            )
            logger.info("Delete tendency log %s", log.id)
            log.delete()
            continue

        # Search new people
        start_date = datetime.combine(log.start_date, time(0, 0))
        end_date = datetime.combine(log.end_date, time(0, 0))
        start_hour = horary(True, log.start_date, user)
        end_hour = horary(False, log.end_date, user)
        illegal = tendency_query(log.user, start_hour, end_hour)
        excluded_horary = exclude(start_date, end_date, log.tendency)
        query = check_depot(asker_shifts)
        shifts = Shift.objects.filter(query).order_by().distinct('id')
        # Is that really necessary?
        shifts = Shift.objects.filter(query).exclude(illegal)
        shifts = Shift.objects.filter(query).exclude(illegal | excluded_horary).order_by('owner', 'date')
        donors = filter_users(shifts.order_by().distinct('id'))
        gives = []
        for donor in donors:
            gives.extend(keep_legal_donors(donor, log.tendency, asker_shifts.values_list('depot', 'start_hour', 'end_hour')))
            construct_possibilities = True

        for give in gives:
            already_helping = Request_tendency.objects.filter(
                Q(accepted=True,) | (Q(accepted=False) & Q(confirmed=False)),
                giver_shifts__owner=give[2]
            )
            date_found = already_helping.filter(
                Q(start_date__gte=give[0]) |
                Q(end_date__lte=give[1])
            )
            if not date_found.exists():
                save_tendencies(log, give[0], give[1], give[2])

        # Save new possibilities
        if construct_possibilities:
            df, users_more_days = poss.return_accepted_df(
                log.start_date,
                log.end_date,
                donations.filter(accepted=True)
            )
            possibilities = poss.construct_possibilities(df)
            if not possibilities.empty:
                illegal = poss.remove_illegal_first_last(
                    log.tendency,
                    users_more_days,
                    possibilities
                )
                illegal = poss.remove_illegal_not_following(illegal, users_more_days, possibilities)
                not_flexible = donations.filter(not_flexible=True, accepted=True)
                for not_flexible_user in not_flexible.values_list('donor', flat=True):
                    illegal = poss.remove_illegal_first_last(
                        not illegal,
                        users_more_days[not_flexible_user],
                        possibilities
                    )

                poss.save_all_possibilities(log, donations, possibilities, set(illegal))


def update_take_leave(take):
    """
    Remove TakeLeave object if it's a leave
    take: TakeLeave object
    """
    if take.shift.shift_name in LEAVES:
        take.delete()


def update_gift(user, log):
    """
    Check that each gifted leaves still are a leave
    user: CustomUser
    log: Give_Leave object
    """
    raw_msg = _("Votre donation du {date} vient d'être supprimée, car vous n'avez plus congé.")
    end = _("L'équipe LF-help")
    take_leaves = TakeLeave.objects.filter(request=log)
    if log.shift.shift_name not in LEAVES:
        msg = format_lazy(raw_msg, date=log.shift.date.strftime('%d.%m.%Y'))
        take_leaves.delete()
        send_mail(
            _("Le congé mis en concours a été supprimé par le système"),
            f"Bonjour,\r\n\r\n{msg}\r\n\r\n{end}",
            None,
            recipient_list=[log.shift.owner.email],
        )
        log.delete()
        return

    # Find all eligible shifts
    shifts = search_work(user, log.shift, log.shift.date)
    batch = (TakeLeave(shift=id, receiver=id.owner, request=log) for id in shifts)
    TakeLeave.objects.bulk_create(batch)

    # Remove beneficiary with illegal horaries
    take_leaves.exclude(shift__in=shifts).delete()


def apply(user):
    """
    apply update
    user->CustomUser object
    """
    today = datetime.now()
    shifts_log = Request_shift_log.objects.filter(
        user=user.id,
        # date__gt=today,
        active=True,
    )
    update_shifts(user, shifts_log)
    leaves_log = Request_leave_log.objects.filter(
        user=user.id,
        # date__gt=today,
        active=True,
    )
    update_leave(user, leaves_log)
    tendency_logs = Request_tendency_log.objects.filter(
        user=user.id,
        # start_date__gt=today,
        active=True,
    )
    if tendency_logs.exists():
        update_tendency(user, tendency_logs)

    gifts = Give_leave.objects.filter(
        shift__owner=user,
        # shift__date__gt=today,
        given=False,
    )
    for gift in gifts:
        update_gift(user, gift)

    holidays = TakeLeave.objects.filter(
        shift__owner=user,
        # shift__date__gt=today,
        taken=None,
    )
    for holiday in holidays:
        update_take_leave(holiday)


def enable_users(disabled_user):
    """
    Check if enabled user has now a working URL
    """
    url = lang(disabled_user.url)
    try:
        request = requests.get(url)
        if request.status_code == 200:
            logger.info('Enable account %s. Code was %s', disabled_user.username, request.status_code)
            disabled_user.url_working = True
            disabled_user.save()
        else:
            logger.info('For %s, code was %s', disabled_user.username, request.status_code)
    except requests.exceptions.RequestException:
        logger.info('URL is still not working for %s', disabled_user.username)

    return None


if __name__ == '__main__':
    try:
        users = CustomUser.objects.all()
        ok_users = users.filter(url_working=True)
        disabled_users = users.filter(url_working=False)
        # First update all calendars
        with concurrent.futures.ThreadPoolExecutor() as executor:
            executor.map(write_data, users, [True]*len(users))
            executor.map(enable_users, disabled_users, [True]*len(disabled_users))

        # Then check if there are differences
        map(apply, users)
    except OperationalError:
        pass
