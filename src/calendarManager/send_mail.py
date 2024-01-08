import sys
import os
from datetime import datetime, time
from dateutil.relativedelta import relativedelta
import django

QUAI1 = os.path.join(__file__, os.pardir, os.pardir)
sys.path.append(os.path.abspath(QUAI1))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quai1.settings')
django.setup()

from django.utils.translation import gettext_lazy as _
from django.core.mail import send_mail
from exchange.models import Request_shift, Request_leave, Request_tendency
from login.models import CustomUser


def notify_mail(date, contact, kind, end_date=None):
    """
    Notify user that he can help if he haven't received an e-mail since his last connected
    """
    today = datetime.now()
    date_clean = datetime.combine(date, time(0, 0))
    date_txt = date_clean.strftime('%d.%m.%Y')
    date_diff = (date_clean-today).days
    usr = CustomUser.objects.filter(id=contact.id)
    can_send_mail = usr.first().send_mail
    match kind:
        case 'leave':
            value = _("congé le %(day)s.\r\n") % {"day": date_txt}
        case 'shift':
            value = _("tour le %(day)s.\r\n") % {"day": date_txt}
        case 'tendency':
            end_date_clean = datetime.combine(end_date, time(0, 0))
            end_date_txt = end_date_clean.strftime('%d.%m.%Y')
            if date_clean == end_date_clean:
                value = _("tendance le %(day1)s\r\n") % {"day1": date_txt}
            else:
                value = _("tendance du %(day1)s au %(day2)s.\r\n") % {"day1": date_txt, "day2": end_date_txt}

    if date_diff <= 60 and can_send_mail:
        msg = _("Bonjour,\r\n\r\nVous pouvez dépanner un collègue pour un échange de")
        msg2 = _("Veuillez vous connecter à quai1.pherjung.ch afin de finaliser l'échange.")
        msg_end = _("L'équipe quai1++")
        send_mail(
            _("Vous pouvez dépanner un collègue ce mois-ci"),
            f"{msg} {value}{msg2}\r\n\r\n{msg_end}",
            None,
            recipient_list=[contact.email],
        )
        # Don't send an email again
        usr.update(send_mail=False)


def user_help(user):
    today = datetime.now()
    start = today+relativedelta(month=3)
    start.replace(day=1)
    shifts = Request_shift.objects.filter(giver_shift__owner=user,
                                          accepted=None,
                                          request__date__gte=start)
    shifts_len = len(shifts)
    leaves = Request_leave.objects.filter(giver_shift__owner=user,
                                          accepted=None,
                                          request__date__gte=start)
    leaves_len = len(leaves)
    tendency = Request_tendency.objects.filter(donor=user,
                                               accepted=None,
                                               start_date__gte=start)
    tendency_len = len(tendency)
    # Generate mail
    if shifts_len or leaves_len or tendency_len:
        count = shifts_len + leaves_len + tendency_len
        month = start.strftime("%m.%Y")
        send_mail(
            "Récapitulatif",
            f"Bonjour,\n\rÀ partir du {month}, vous pouvez aider {count} fois.\n\rMeilleures salutations,\nL'équipe quai1++",
            None,
            recipient_list=[user.email],
        )



if __name__ == '__main__':
    # Notify only users who wish to receive an e-mail
    users = CustomUser.objects.filter(url_working=True, notification_mail=True)
    for user in users:
        user_help(user)
