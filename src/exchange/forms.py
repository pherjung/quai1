from django import forms
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError


class LeaveForms(forms.Form):
    # forms related to leave
    OPTIONS = [
        ('give_leave', _('Mettre le congé en concours')),
    ]
    give_leave = forms.ChoiceField(label=_('Souhait'),
                                   choices=OPTIONS,
                                   required=True)
    public = forms.BooleanField(label="Rendre le souhait public",
                                # initial will be removed once there are more users
                                initial=True,
                                required=False)
    date = forms.CharField(widget=forms.HiddenInput())


class RequestForms(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if args and 'date_tendency' in args[0]:
            self.tendency = args[0]['date_tendency']
        else:
            self.tendency = None

        if isinstance(self.tendency, str):
            self.date = [(self.tendency, self.tendency)]
        else:
            self.date = [('', '')]

        self.fields['date_tendency'].choices = self.date

    OPTIONS = [
        ('request_leave', _('Demander un congé')),
        ('schedule', _("Modifier l'horaire")),
        ('tendency', _("Basculer la tendance")),
    ]
    date = forms.CharField(widget=forms.HiddenInput())
    request_leave = forms.ChoiceField(label=_('Souhait'),
                                      choices=OPTIONS,
                                      required=True,
                                      widget=forms.Select(
                                          attrs={'onchange': 'displayRelevantForm(this)'})
                                      )
    start = forms.BooleanField(label=_("Entrée de service"),
                               label_suffix="",
                               required=False,
                               widget=forms.CheckboxInput(
                                   attrs={'onchange': "start_now('start')"})
                               )
    start_hour_1 = forms.TimeField(label="",
                                   required=False,
                                   widget=forms.TimeInput(
                                       attrs={
                                           'type': 'time',
                                           'onchange': "from_between('start')",
                                       })
                                   )
    start_hour_2 = forms.TimeField(label="",
                                   required=False,
                                   widget=forms.TimeInput(
                                       attrs={
                                           'type': 'time',
                                           'onchange': "from_between('start')",
                                       })
                                   )
    tolerance_start = forms.DurationField(label=_("Tolérance +/-"),
                                          initial='PT30M',
                                          required=False,
                                          widget=forms.HiddenInput(),
                                          )
    end = forms.BooleanField(label=_("Fin de service"),
                             label_suffix="",
                             required=False,
                             widget=forms.CheckboxInput(
                                 attrs={'onchange': "start_now('end')"})
                             )
    end_hour_1 = forms.TimeField(label="",
                                 required=False,
                                 widget=forms.TimeInput(
                                     attrs={
                                         'type': 'time',
                                         'onchange': "from_between('end')",
                                       }),
                                 )
    end_hour_2 = forms.TimeField(label="",
                                 required=False,
                                 widget=forms.TimeInput(
                                     attrs={
                                         'type': 'time',
                                         'onchange': "from_between('end')",
                                     }),
                                 )
    tolerance_end = forms.DurationField(label=_("Tolérance +/-"),
                                        initial='PT30M',
                                        required=False,
                                        widget=forms.HiddenInput(),
                                        )
    date_tendency = forms.ChoiceField(label=_("Jusqu'au"),
                                      choices=[],
                                      required=False)
    tendency = forms.ChoiceField(label=_('Type de tendance :'),
                                 choices=[(False, _('Matin')),
                                          (True, _('Soir'))],
                                 required=False)
    note = forms.CharField(label=_('Remarque'),
                           required=False,
                           widget=forms.Textarea(attrs={
                               'cols': 20,
                               'rows': 3}))
    public = forms.BooleanField(label="Rendre le souhait public",
                                # initial will be removed once there are more users
                                initial=True,
                                required=False,
    )

    def clean(self):
        cleaned_data = super().clean()
        start1 = cleaned_data['start_hour_1']
        start2 = cleaned_data['start_hour_2']
        if (start2 and start1) and start2 < start1:
            raise ValidationError(_("L'heure ne suit pas"), code='invalid')
