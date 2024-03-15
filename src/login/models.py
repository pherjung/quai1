from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.core.validators import RegexValidator
from django.db import models
from django.utils.safestring import mark_safe
from skills.models import Route, Vehicle
from django.dispatch import receiver
from django.contrib.auth.signals import user_logged_in


class ShortTermPlanning(models.Model):
    email = models.EmailField()

    def __str__(self):
        return self.email


class LongTermPlanning(models.Model):
    email = models.EmailField()

    def __str__(self):
        return self.email


class Depot(models.Model):
    name = models.CharField(_('Dépôt'),
                            max_length=20)
    region = models.CharField(max_length=10,
                              null=True)
    route = models.ManyToManyField(Route)
    vehicle = models.ManyToManyField(Vehicle)
    short_term_planning = models.ForeignKey(ShortTermPlanning, null=True, on_delete=models.CASCADE)
    long_term_planning = models.ForeignKey(LongTermPlanning, null=True, on_delete=models.CASCADE)

    def __str__(self):
        return self.name


class CustomUser(AbstractUser):
    language = models.CharField(_('Langue'),
                                max_length=20,
                                choices=settings.LANGUAGES,
                                default=settings.LANGUAGE_CODE)
    notification_mail = models.BooleanField(default=True)
    send_mail = models.BooleanField(default=True)
    url_regex = RegexValidator(regex=r"\S+kalender-api\S+")
    url = models.URLField(_('URL du calendrier SOPREweb'),
                          validators=[url_regex],
                          max_length=150,
                          help_text=mark_safe("<a href='/accounts/sopre' target='_blank'>Help</a>"))
    url_working = models.BooleanField(default=True)
    depot = models.ManyToManyField(Depot)
    phoneNbRegex = RegexValidator(regex=r"^\+?1?[\s|\d]{8,25}$")
    phone_nb = models.CharField(_('Numéro de téléphone'),
                                validators=[phoneNbRegex],
                                max_length=16,
                                unique=True)
    route = models.ManyToManyField(Route)
    vehicle = models.ManyToManyField(Vehicle)

    def __str__(self):
        return self.username


@receiver(user_logged_in)
def update_user(request, **kwargs):
    """
    Mark user as connected
    """
    CustomUser.objects.filter(username=request.user).update(send_mail=True)
