from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from django import forms
from .models import CustomUser, Depot


class CustomUserCreationForm(UserCreationForm):
    depot = forms.ModelMultipleChoiceField(
        queryset=Depot.objects.all(),
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = CustomUser
        fields = ('username',
                  'first_name',
                  'last_name',
                  'depot',
                  'email',
                  'phone_nb',
                  'url',)


class CustomUserChangeForm(UserChangeForm):
    depot = forms.ModelMultipleChoiceField(
        queryset=Depot.objects.all(),
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = CustomUser
        fields = ('username',
                  'first_name',
                  'last_name',
                  'depot',
                  'email',
                  'phone_nb',
                  'url',)
