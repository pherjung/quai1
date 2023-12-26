from datetime import datetime


from django import forms
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError
from calendrier.models import Shift
from exchange.models import Request_leave
import re


class AcceptDeclineDateForm(forms.Form):
    def __init__(self, *args, **kwargs):
        self.dates = kwargs.pop('dates')
        super().__init__(*args, **kwargs)
        self.fields['accept_decline_date'].choices = self.dates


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

    accept_decline_date = forms.ChoiceField(label="",
                                            required=False,
                                            choices=[],
                                            widget=forms.Select(
                                                attrs={'onchange':
                                                       'toggle_datepicker(this)'}
                                            ))
    datepicker = forms.CharField(label="",
                                 required=False,
                                 widget=forms.TextInput(attrs={
                                     'id': 'dates',
                                     'class': 'form-control',
                                     'placeholder': _('Date(s) à sélectionner')
                                 }))


class DeleteForm(forms.Form):
    def __init__(self, *args, **kwargs):
        self.leave_id = kwargs.pop('leave_id')
        super().__init__(*args, **kwargs)
        self.fields['leave'].initial = self.leave_id

    leave = forms.CharField(label="",
                            widget=forms.HiddenInput())


class AcceptDeclineShiftForm(forms.Form):
    def __init__(self, *args, **kwargs):
        self.shift_id = kwargs.pop('shift_id')
        self.kind_id = kwargs.pop('kind_id')
        super().__init__(*args, **kwargs)
        self.fields['shift'].initial = self.shift_id
        self.fields['kind'].initial = self.kind_id

    shift = forms.CharField(label="",
                            widget=forms.HiddenInput())
    kind = forms.CharField(label="", widget=forms.HiddenInput())


class AcceptDeclineTendencyForm(forms.Form):
    def __init__(self, *args, **kwargs):
        self.shift_id = kwargs.pop('shift_id')
        self.kind_id = kwargs.pop('kind_id')
        self.flexibility_id = kwargs.pop('flexibility_id')
        super().__init__(*args, **kwargs)
        self.fields['shift'].initial = self.shift_id
        self.fields['kind'].initial = self.kind_id
        self.fields['flexibility'].initial = self.flexibility_id

    flexibility = forms.BooleanField(label="Échange en un seul bloc",
                                     help_text="Échanger uniquement du début à la fin. Réduit considérablement les chances d'échange",
                                     required=False)
    shift = forms.CharField(label="",
                            widget=forms.HiddenInput())
    kind = forms.CharField(label="", widget=forms.HiddenInput())


class ValidateForm(forms.Form):
    """Validated shift or leave"""
    def __init__(self, *args, **kwargs):
        self.request_leave = kwargs.pop('request_leave')
        self.exchange = kwargs.pop('exchange')
        super().__init__(*args, **kwargs)
        self.fields['request_leave'].initial = self.request_leave
        self.fields['exchange'].initial = self.exchange

    request_leave = forms.CharField(label="",
                                    widget=forms.HiddenInput())
    exchange = forms.CharField(label="",
                               widget=forms.HiddenInput())


class ValidateLeaveForm(forms.Form):
    """Validated leave"""
    def __init__(self, *args, **kwargs):
        self.request_leave = kwargs.pop('request_leave')
        self.dates = kwargs.pop('dates')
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
        self.fields['request_leave'].initial = self.request_leave
        self.fields['return_date'].choices = self.choices

    request_leave = forms.CharField(label="",
                                    widget=forms.HiddenInput())
    return_date = forms.ChoiceField(label="",
                                    choices=[],
                                    widget=forms.Select())
