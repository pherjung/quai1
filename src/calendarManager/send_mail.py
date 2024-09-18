import sys
import os
import locale
import logging
from datetime import datetime, time
from dateutil.relativedelta import relativedelta
import django

QUAI1 = os.path.join(__file__, os.pardir, os.pardir)
sys.path.append(os.path.abspath(QUAI1))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quai1.settings')
django.setup()

from django.utils.translation import gettext_lazy as _
from django.utils.text import format_lazy
from django.core.mail import send_mail
from exchange.models import Request_shift, Request_leave, Request_tendency
from login.models import CustomUser


logger = logging.getLogger('quai1')

def default_mail_delete(date1, wish, mail, date2=None):
    """
    Set default text to send to user when the system deletes his wishes

    date1 : str
        date of the wish. Format %d.%m.%Y
    wish : str
        kind of wish to delete
    mail : str
        mail address of asker
    date2 : str
        date of the wish
    """
    reason = _("En effet, vous avez maintenant un congé.")
    match wish:
        case 'leave':
            subject_raw = _("{date1} | Votre souhait pour un congé a été supprimé")
            raw_msg = _("Suite à une modification de SOPRE, votre souhait du {date1} pour obtenir un congé a été supprimé.")
        case 'shift':
            subject_raw = _("{date1} | Votre souhait pour modifier votre tour a été supprimé")
            raw_msg = _("Suite à une modification de SOPRE, votre souhait du {date1} pour modifier votre tour a été supprimé.")
        case 'tendency':
            subject_raw = _("{date1} - {date2} | Votre souhait pour modifier votre tendance a été supprimé")
            raw_msg = _("Suite à une modification de SOPRE, votre souhait du {date1} au {date2} vient d'être supprimé.")
            reason = _("En effet, votre série est mainteant interrompue.")
        case 'gift':
            subject_raw = _("{date1} - Le congé mis en concours a été supprimé")
            raw_msg = _("Suite à une modification de SOPRE, votre congé du {date1} mis en concours a été supprimé.")
            reason = _("En effet, vous travaillez ce jour-là.")

    subject = format_lazy(subject_raw, date1=date1, date2=date2)
    msg = format_lazy('Bonjour,\r\n\r\n' + raw_msg + '\r\n' + reason, date1=date1, date2=date2)
    end = _("L'équipe LF-help")
    send_mail(
        subject,
        f"{msg}\r\n\r\n{end}",
        None,
        recipient_list=[mail],
    )


def notify_mail(date, contact, receiver, kind, end_date=None):
    """
    Notify user that he can help if he haven't received an e-mail since his last connected
    """
    today = datetime.now()
    date_clean = datetime.combine(date, time(0, 0))
    date_txt = date_clean.strftime('%d.%m.%Y')
    os.environ['LC_ALL'] = contact.language+'_CH.UTF-8'
    locale.setlocale(locale.LC_ALL, '')
    subject = format_lazy("Vous pouvez dépanner {collegue} le {date}", collegue=receiver, date=date_clean.strftime('%A %d.%m.%Y'))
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
        msg = _("Bonjour,\r\n\r\nVous pouvez dépanner pour un échange de")
        msg2 = _("Veuillez vous connecter à lf-help.ch afin d'initialiser l'échange.")
        msg_end = _("L'équipe LF-help")
        send_mail(
            subject,
            f"{msg} {value}{msg2}\r\n\r\n{msg_end}",
            None,
            recipient_list=[contact.email],
        )
        # Don't send an email again
        logger.info("Mail sent. Donor may help for a %s", kind)
        usr.update(send_mail=False)


def user_help(donor):
    today = datetime.now()
    start = today+relativedelta(month=3)
    start.replace(day=1)
    shifts = Request_shift.objects.filter(giver_shift__owner=donor,
                                          accepted=None,
                                          request__date__gte=start)
    shifts_len = len(shifts)
    leaves = Request_leave.objects.filter(giver_shift__owner=donor,
                                          accepted=None,
                                          request__date__gte=start)
    leaves_len = len(leaves)
    tendency = Request_tendency.objects.filter(donor=donor,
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
