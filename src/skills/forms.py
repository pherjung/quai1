from django import forms
from .models import Route, Vehicle


from django.core.exceptions import ValidationError


class SkillForm(forms.Form):
    def __init__(self, *args, **kwargs):
        self.selected = kwargs.pop('selected')
        super().__init__(*args, **kwargs)
        self.fields['route'].initial = [route['route'] for route in self.selected]
        self.fields['vehicle'].initial = [vehicle['vehicle'] for vehicle in self.selected]

    route = forms.ModelMultipleChoiceField(
            Route.objects.all(),
            widget=forms.CheckboxSelectMultiple)
    vehicle = forms.ModelMultipleChoiceField(
            Vehicle.objects.all(),
            widget=forms.CheckboxSelectMultiple)
