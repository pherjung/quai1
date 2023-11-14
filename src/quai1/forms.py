from django import forms
from django.utils.translation import gettext_lazy as _
from login.models import Depot


class PublicWishes(forms.Form):
    def depot(self):
        return forms.ChoiceField(
            label="Souhaits du dépôt",
            choices=[*Depot.objects.all().values_list('id', 'name')],
            required=True)
