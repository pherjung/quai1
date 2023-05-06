from django import forms
from .models import Route, Vehicle


class SkillForm(forms.Form):
    def __init__(self, *args, **kwargs):
        if 'selected' in kwargs:
            self.selected = kwargs.pop('selected')
            self.routes = self.selected.values_list('route', flat=True).order_by().distinct()
            self.vehicles = self.selected.values_list('vehicle', flat=True).order_by().distinct()
        else:
            self.user = kwargs.pop('instance')
            self.routes = self.user.route.all()
            self.vehicles = self.user.vehicle.all()

        super().__init__(*args, **kwargs)
        self.fields['route'].initial = [route for route in self.routes]
        self.fields['vehicle'].initial = [vehicle for vehicle in self.vehicles]


    route = forms.ModelMultipleChoiceField(
            Route.objects.all(),
            widget=forms.CheckboxSelectMultiple)
    vehicle = forms.ModelMultipleChoiceField(
            Vehicle.objects.all(),
            widget=forms.CheckboxSelectMultiple)
