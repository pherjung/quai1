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
    return datetime.combine(day, time())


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
    adjacent_shift = None
    stock_leave = 0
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

        if not adjacent_shift and day.shift_name not in const.LEAVES:
            adjacent_shift = day

        if day.end_hour:
            serie = day
            break

        if not adjacent_shift and day.shift_name in const.LEAVES :
            stock_leave += 1

        # In case next day are leaves
        increment += 1
        start_date = start_date-td(1) if last else start_date+td(1)

    return serie, adjacent_shift, stock_leave


def horary(last, datum, username):
    """
    Search start/end hour
    last->Boolean
    search_day->calendrier.models.Shift
    datum->datetime.date
    username->str
    return datetime.datetime object
    """
    day = datetime.combine(datum, time())
    first_shift_horary, adjacent_shift, count_leaves = find(last, datum, username)
    if isinstance(adjacent_shift, Shift) and adjacent_shift.start_hour:
        type_shift = define_art(adjacent_shift)
        work_end = adjacent_shift.end_hour
        if last:
            start_raw = work_end
            hours = 12
        else:
            start_raw = adjacent_shift.start_hour
            hours = -12
    else:
        type_shift = None
        hours = 0
        work_end = day.replace(hour=23, minute=59)
        if last:
            start_raw = datetime.combine(datum, time())
        else:
            start_raw = work_end
            day += td(1)

    match count_leaves:
        case 0:
            if type_shift:
                if last:
                    buffer = adjacent_shift.end_hour+td(hours=hours)
                    if buffer.date() == adjacent_shift.start_hour.date():
                        start_raw = datetime.combine(datum, time())
                        hours = 0
                        print('set hour to 0')
                else:
                   buffer = adjacent_shift.start_hour+td(hours=hours)
                   if buffer.date() == adjacent_shift.start_hour.date():
                       day += td(1)
        case 1:
            # log only one leave
            if type_shift:
                leave_date = adjacent_shift.date + (td(1) if last else td(-1))
                leave = Shift.objects.get(owner__username=username,
                                          date=leave_date).shift_name
                if leave in const.RT:
                    hours = 9 if last else -9
                    if last and work_end.time() <= time(12) and work_end.date() == adjacent_shift.date:
                        hours = 0
                        start_raw = start_raw.replace(hour=0, minute=0)
                else:
                    if last:
                        if adjacent_shift.start_hour.date() == work_end.date():
                            hours = 0
                            start_raw = start_raw.replace(hour=0, minute=0)
            else:
                if last:
                    start_raw = start_raw.replace(hour=0, minute=0)
                else:
                    start_raw = start_raw.replace(hour=23, minute=59)
        # If there are several leaves
        case _:
            if type_shift:
                hours = 9 if last else -9
                if last:
                    buffer = adjacent_shift.end_hour+td(hours=hours)
                    if buffer.date() == adjacent_shift.start_hour.date():
                        hours = 0
                        start_raw = start_raw.replace(hour=0, minute=0)
                        print('1 set hour to 0')
                else:
                    buffer = adjacent_shift.start_hour+td(hours=hours)
                    if buffer.date() == adjacent_shift.start_hour.date():
                        day += td(1)
            else:
                if last:
                    start_raw = start_raw.replace(hour=0, minute=0)
                else:
                    start_raw = start_raw.replace(hour=23, minute=59)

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
