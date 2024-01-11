from datetime import datetime


from django import forms
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError
from calendrier.models import Shift
from exchange.models import Request_leave
import re


class AcceptDeclineDateForm(forms.Form):
    def clean(self):
        "Check AcceptDeclineDateForm is valid"
        cleaned_data = super().clean()
        accept_decline_date = cleaned_data.get('accept_decline_date')
        datepicker = cleaned_data.get('datepicker')

        if accept_decline_date != 'default' and datepicker:
            raise ValidationError("Both fields are filled")

        if accept_decline_date == 'default' and not datepicker:
            raise ValidationError("One of the fields should be filled.")

        if datepicker:
            regex_match = r'[\d4]{4}-[\d]{2}-[\d]{2}'
            dates = re.findall(regex_match, datepicker)
            if not dates:
                raise ValidationError("Aucune date valide")

        return cleaned_data

    date = forms.DateField(label="",
                           widget=forms.HiddenInput())
    accept_decline_date = forms.ChoiceField(label="",
                                            required=False,
                                            choices=[],
                                            widget=forms.Select(
                                                attrs={'onchange':
                                                       'toggle_datepicker(this)'}
                                            ))
    datepicker = forms.CharField(label="",
                                 required=False,
                                 widget=forms.TextInput(
                                    attrs={
                                        'id': 'dates',
                                        'class': 'form-control',
                                        'placeholder': _('Date(s) à sélectionner')
                                    }
                                ))


class DeleteForm(forms.Form):
    date = forms.DateField(label="", widget=forms.HiddenInput())
    leave = forms.CharField(label="", widget=forms.HiddenInput())


class AcceptDeclineShiftForm(forms.Form):
    date = forms.DateField(label="", widget=forms.HiddenInput())
    shift = forms.CharField(label="", widget=forms.HiddenInput())
    kind = forms.CharField(label="", widget=forms.HiddenInput())


class AcceptDeclineTendencyForm(forms.Form):
    def __init__(self, *args, **kwargs):
        self.data = kwargs.pop('initial')
        self.request = self.data['request']
        self.date = self.data['date']
        self.flexibility = self.data['flexibility']
        self.variant = self.data['variant']
        self.variants = []
        if isinstance(self.variant, str):
            self.variant = [self.data['variant']]

        for a in self.variant:
            self.variants.append((a, ''))

        super().__init__(*args, **kwargs)
        self.fields['request'].initial = self.request
        self.fields['date'].initial = self.date
        self.fields['flexibility'].initial = self.flexibility
        self.fields['variant'].choices = self.variants


    def clean(self):
        cleaned_data = super().clean()
        variant = cleaned_data.get('variant')
        if not variant:
            raise ValidationError("Please select a variant")


    request = forms.IntegerField(label="", widget=forms.HiddenInput())
    date = forms.DateField(label="", widget=forms.HiddenInput())
    flexibility = forms.BooleanField(label="Échanger tous les jours ou rien",
                                     help_text="Échanger uniquement du début à la fin. Réduit considérablement les chances d'échange",
                                     required=False)
    variant = forms.ChoiceField(
        label="",
        required=False,
        widget=forms.RadioSelect()
    )


class ValidateForm(forms.Form):
    """Validated shift or leave"""
    form_id = forms.IntegerField(label="", widget=forms.HiddenInput())
    date = forms.DateField(label="", widget=forms.HiddenInput())
    request_leave = forms.CharField(label="", widget=forms.HiddenInput())
    exchange = forms.CharField(label="", widget=forms.HiddenInput())


class ValidateLeaveForm(forms.Form):
    """Validated leave"""
    def __init__(self, *args, **kwargs):
        self.request_leave = kwargs.pop('request_leave')
        self.date = kwargs.pop('date')
        self.dates = kwargs.pop('dates')
        self.form_id = kwargs.pop('form_id')
        self.choices = []
        for i in self.dates:
            if not isinstance(i, Shift) and i != datetime(1, 1, 1):
                user = Request_leave.objects.get(
                    id=self.request_leave).giver_shift.owner
                a = Shift.objects.get(date=i, owner=user)
            else:
                a = i

            if i != datetime(1, 1, 1):
                depot = a.depot.name if a.depot else '-'
                data = f"{a.date}, {depot}, {a.shift_name}"
                self.choices.append((a.date, data))
            else:
                self.choices.append(('0001-01-01', 'Aucun congé souhaité en retour'))

        if not self.choices:
            self.choices.append(('no date', 'Veuillez contacter votre collègue'))

        super().__init__(*args, **kwargs)
        self.fields['form_id'].initial = self.form_id
        self.fields['date'].initial = self.date
        self.fields['request_leave'].initial = self.request_leave
        self.fields['return_date'].choices = self.choices

    form_id = forms.IntegerField(label="", widget=forms.HiddenInput())
    date = forms.DateField(label="",
                           widget=forms.HiddenInput())
    request_leave = forms.CharField(label="",
                                    widget=forms.HiddenInput())
    return_date = forms.ChoiceField(label="",
                                    choices=[],
                                    widget=forms.Select())
