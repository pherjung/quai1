from quai1 import const
from datetime import datetime, time, timedelta as td
from calendrier.models import Shift


def define_art(shift):
    """
    shift->shift object
    Return a string. Define which art of shift it is
    """
    if shift.start_hour:
        start = shift.start_hour.time()
        end = shift.end_hour.time()
    else:
        return None

    # middle shift. Starts at 06:00 or ends at 20:00
    if start >= time(6) and end <= time(20):
        art_shift = 'middle'

    # evening shift. Ends between 20:00 and 00:00
    if time(20) < end <= time(23, 59) or end == time():
        art_shift = 'evening'

    # night shift starts or ends between 00:01 and 03:59
    if time(0) < start < time(4):
        art_shift = 'night-start'
    if end < time(4):
        art_shift = 'night-end'

    # morning shift starts between 04:00 and 06:00 or ends at 05:00
    if time(4) <= start <= time(6):
        art_shift = 'morning-start'
    if time(4) < end < time(5):
        art_shift = 'morning-end'

    return art_shift


def find_2serie(last, date, username, next_serie):
    """
    Find previous/next leave
    last->Boolean
    date->datetime.date
    username->str
    :option next_serie: Search overnext serie
    :type next_serie: Boolean
    return datetime
    """
    i = 1
    serie = 0
    not_exist = 0
    day = None
    while True:
        a = 1
        new_date = date-td(days=i) if last else date+td(days=i)
        # Important in case a wish is set in December, where there are no shifts
        if not_exist > 2:
            break
        try:
            day = Shift.objects.get(date=new_date,
                                    owner__username=username)
        except Shift.DoesNotExist:
            i += 1
            not_exist += 1
            if not_exist > 1:
                break
            continue
        if day.shift_name in const.LEAVES and next_serie:
            while True:
                new_date = date-td(days=i+a) if last else date+td(days=i+a)
                # Important in case a wish is set in December, where there are no shifts
                try:
                    leave_day = Shift.objects.get(date=new_date,
                                                  owner__username=username)
                except Shift.DoesNotExist:
                    a += 1
                    not_exist += 1
                    if not_exist > 1:
                        break
                    continue
                if leave_day.start_hour or leave_day.shift_name == '200':
                    serie += 1
                    i += a
                    break
                a += 1
        elif day.shift_name in const.LEAVES and not next_serie:
            break

        if serie == 2:
            break

        i += 1

    day = day.date if day else date.date()
    return day


def find(last, date, username):
    """
    Find previous/next working day with horary
    last->Boolean
    date->datetime.date
    username->str
    return calendar Shift model
    """
    serie = find_2serie(last, date, username, True)
    start_date = date
    increment = 1
    art = None
    while start_date != serie:
        new_date = date-td(days=increment) if last else date+td(days=increment)
        # Important in case a wish is set in December, where there are no shifts
        try:
            day = Shift.objects.get(date=new_date,
                                    owner__username=username)
        except Shift.DoesNotExist:
            increment += 1
            continue
        if day.end_hour:
            art = define_art(day)
            serie = day
            break

        # In case next day are leaves
        increment += 1
        start_date = start_date-td(1) if last else start_date+td(1)

    art = art if art else None
    increment = increment if art else 0
    return serie, increment, art


def horary(last, datum, username):
    """
    Search start/end hour
    last->Boolean
    search_day->calendrier.models.Shift
    datum->datetime.date
    username->str
    return datetime.datetime object
    """
    work_day = find(last, datum, username)
    if isinstance(work_day[0], Shift):
        work_end = work_day[0].end_hour
        start_raw = work_end if last else work_day[0].start_hour
    else:
        work_day = [None, 0]
    day = datum
    hours = 12 if last else -12
    match work_day[1]:
        case 0:
            # If no shift -> start at 00:00, end at 12:00 +1
            if last:
                hours = 0
                start_raw = datetime.combine(datum, time())
            else:
                start_raw = datetime.combine(datum, time(23, 59))
                hours = 0
                day += td(1)  # Is it a good idea?
        case 1:
            if last and work_day[2] in ['night-start', 'morning-start']:
                hours = 0
                start_raw = start_raw.replace(hour=0, minute=0)
            elif not last:
                buffer = work_day[0].start_hour+td(hours=hours)
                if buffer.date() == work_day[0].start_hour.date():
                    day += td(1)
        case 2:
            if last:
                leave_date = work_day[0].date+td(1)
            else:
                leave_date = work_day[0].date-td(1)

            leave = Shift.objects.get(owner__username=username,
                                      date=leave_date).shift_name
            if leave in const.RT:
                if last and work_end.time() <= time(12):
                    hours = 0
                    start_raw = start_raw.replace(hour=0, minute=0)
                elif not last and start_raw.date() == work_day[0].start_hour.date():
                    day += td(1)

            else:
                if last:
                    if work_day[0].start_hour.date() == work_end.date():
                        start_raw = start_raw.replace(hour=0, minute=0)
                        hours = 0
                else:
                    day += td(1)
        # If there are several leaves
        case _:
            hours = 9 if last else -9
            buffer = work_day[0].start_hour+td(hours=hours)
            if buffer.date() == work_day[0].start_hour.date():
                if last:
                    start_raw = start_raw.replace(hour=0, minute=0)
                    hours = 0
                else:
                    day += td(1)

    start_raw += td(hours=hours)
    start_raw = start_raw.replace(day.year, day.month, day.day)
    return start_raw


def start_end_hour(datum, username):
    """
    date->datetime.date
    username->str
    return a dict with 2 datetime.time objects
    """
    horary_range = {'start_hour': horary(True, datum, username),
                    'end_hour': horary(False, datum, username)}
    return horary_range
