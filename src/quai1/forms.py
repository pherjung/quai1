from django.db import connection
from django import forms
from django.utils.translation import gettext_lazy as _
from login.models import Depot


class PublicWishes(forms.Form):
    cursor = connection.cursor()
    table_names = connection.introspection.table_names(cursor)
    if 'login_depot' not in table_names:
        choices = [None, None]
    else:
        choices = [*Depot.objects.all().exclude(name='Misc').values_list('id', 'name')]

    depot = forms.ChoiceField(
        label="Souhaits du dépôt",
        choices=choices,
        required=True)
