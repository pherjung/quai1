from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.validators import ASCIIUsernameValidator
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
        self.fields['username'].widget.attrs.update({
            'placeholder': _('username'),
            'autocorrect': "off",
            'autocapitalize': "none",
        })
        self.fields['username'].help_text=_("150 caractères maximum et uniquement des lettres, nombres et les caractères « @ », « . », « + », « - » et « \_ »")
        self.fields['username'].validators=[ASCIIUsernameValidator()]
        self.fields['first_name'].required = True
        self.fields['last_name'].required = True
        self.fields['email'].required = True

    depot = forms.ModelMultipleChoiceField(
        queryset=Depot.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        label=_('Dépôt'),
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


class CustomUserChangeForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    depot = forms.ModelMultipleChoiceField(
        queryset=Depot.objects.all(),
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = CustomUser
        fields = ('username',
                  'first_name',
                  'last_name',
                  'language',
                  'depot',
                  'email',
                  'phone_nb',
                  'url',)
