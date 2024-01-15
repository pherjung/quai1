import logging
from django.db.models import Q

from quai1.const import RES, LEAVES
from calendrier.models import Shift
from exchange.models import Request_shift
from exchange.rest_time import start_end_hour


logger = logging.getLogger('quai1')


def all_shifts(date, query, user):
    """Find all shifts from a choosen user
    date->datetime.date
    query->dict
    excluded->list with int
    user_id->CustomUser
    return a django.db.models.query.QuerySet
    """
    hour_range = start_end_hour(date, user.username)
    shifts = Shift.objects.filter(
        Q(**query)
        | Q(date=date,
            shift_name__in=RES,
            owner__depot__in=query['depot__in'])
    ).exclude(Q(owner=user)
              | Q(start_hour__lt=hour_range['start_hour'])
              | Q(end_hour__gt=hour_range['end_hour'])).distinct()
    return shifts
