from django.contrib.auth.forms import AuthenticationForm, UserCreationForm, UserChangeForm
from django.utils.translation import gettext_lazy as _
from django import forms
from .models import CustomUser, Depot


class User(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({'placeholder': _('username')})
        self.fields['password'].widget.attrs.update({'placeholder': _('password')})

    class Meta:
        model = AuthenticationForm
        fields = ('username', 'password')


class CustomUserCreationForm(UserCreationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({'placeholder': _('username')})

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
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({'placeholder': _('username')})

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
