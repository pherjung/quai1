from datetime import datetime

from django import forms
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError


class LeaveForms(forms.Form):
    # forms related to leave
    OPTIONS = [('give_leave', _('Échanger son congé'))]
    give_leave = forms.ChoiceField(label=_('Souhait'),
                                   choices=OPTIONS,
                                   required=True)
    public = forms.BooleanField(label="Rendre l'échange public",
                                # initial will be removed once there are more users
                                initial=True,
                                required=False)
    note = forms.CharField(label=_('Note'),
                           required=False,
                           widget=forms.Textarea(attrs={'cols': 20, 'rows': 3}))
    date = forms.DateField(widget=forms.HiddenInput())


class ModifyLeaveForm(forms.Form):
    date = forms.DateField(widget=forms.HiddenInput())
    leave = forms.IntegerField(label="", widget=forms.HiddenInput())


class DeleteForm(forms.Form):
    date = forms.DateField(label="", widget=forms.HiddenInput())
    leave = forms.CharField(label="", widget=forms.HiddenInput())


class RequestLeaveForm(forms.Form):
    date = forms.DateField(label="", widget=forms.HiddenInput())
    leave = forms.IntegerField(label="", widget=forms.HiddenInput())
    public = forms.BooleanField(
        label="Rendre le souhait public",
        # initial will be removed once there are more users
        initial=True,
        required=False,
    )
    shift_content = forms.CharField(
        label=_('Contenu du tour'),
        widget=forms.Textarea(attrs={
            'placeholder':_('Particularités du tour (champs obligatoire)'),
            'cols': 20,
            'rows': 3}
        )
    )
    note = forms.CharField(
        label=_('Note'),
        required=False,
        widget=forms.Textarea(attrs={'cols': 20, 'rows': 3})
    )


class RequestShiftForm(forms.Form):
    date = forms.DateField(label="", widget=forms.HiddenInput())
    leave = forms.IntegerField(label="", widget=forms.HiddenInput())
    start_modify = forms.BooleanField(
        label=_("Entrée en service"),
        label_suffix="",
        required=False,
        widget=forms.CheckboxInput(
            attrs={'onchange': "start_now('start_modify')"}
        )
    )
    start_modify_hour_1 = forms.TimeField(
        label="",
        required=False,
        widget=forms.TimeInput(
            format='%H:%M',
            attrs={
                'type': 'time',
                'onchange': "from_between('start_modify')",
            }
        )
    )
    start_modify_hour_2 = forms.TimeField(
        label="",
        required=False,
        widget=forms.TimeInput(
            format='%H:%M',
            attrs={
                'type': 'time',
                'onchange': "from_between('start_modify')",
            }
        )
    )
    tolerance_start = forms.DurationField(
        label=_("Tolérance +/-"),
        initial='PT30M',
        required=False,
        widget=forms.HiddenInput(),
    )
    end_modify = forms.BooleanField(
        label=_("Fin de service"),
        label_suffix="",
        required=False,
        widget=forms.CheckboxInput(
            attrs={'onchange': "start_now('end_modify')"}
        )
    )
    end_modify_hour_1 = forms.TimeField(
        label="",
        required=False,
        widget=forms.TimeInput(
            format='%H:%M',
            attrs={
                'type': 'time',
                'onchange': "from_between('end_modify')",
            }
        ),
    )
    end_modify_hour_2 = forms.TimeField(
        label="",
        required=False,
        widget=forms.TimeInput(
            format='%H:%M',
            attrs={
                'type': 'time',
                'onchange': "from_between('end_modify')",
            }
        ),
    )
    tolerance_end = forms.DurationField(
        label=_("Tolérance +/-"),
        initial='PT30M',
        required=False,
        widget=forms.HiddenInput(),
    )
    shift_content = forms.CharField(
        label=_('Contenu du tour'),
        widget=forms.Textarea(attrs={
            'placeholder':_('Particularités du tour (champs obligatoire)'),
            'cols': 20,
            'rows': 3}
        )
    )
    note = forms.CharField(
        label=_('Note'),
        required=False,
        widget=forms.Textarea(attrs={'cols': 20, 'rows': 3})
    )
    public = forms.BooleanField(
        label="Rendre le souhait public",
        # initial will be removed once there are more users
        initial=True,
        required=False,
    )


    def clean(self):
        cleaned_data = super().clean()
        start1 = cleaned_data['start_modify_hour_1']
        start2 = cleaned_data['start_modify_hour_2']
        # I can't check the end without a date. 00:00 is later than 22:00
        if (start2 and start1) and start2 < start1:
            raise ValidationError(_("L'heure ne suit pas"), code='invalid')


class RequestTendencyForm(forms.Form):
    date = forms.DateField(widget=forms.HiddenInput())
    leave = forms.IntegerField(label="", widget=forms.HiddenInput())
    date_tendency = forms.ChoiceField(
        label=_("Jusqu'au"),
        required=False
    )
    tendency = forms.ChoiceField(
        label=_('Type de tendance :'),
        choices=[(False, _('Matin')), (True, _('Soir'))],
        required=False
    )
    public = forms.BooleanField(
        label="Rendre le souhait public",
        # initial will be removed once there are more users
        initial=True,
        required=False,
    )
    note = forms.CharField(
        label=_('Note'),
        required=False,
        widget=forms.Textarea(attrs={'cols': 20, 'rows': 3})
    )

    def clean(self):
        cleaned_data = super().clean()
        date_tendency_raw = cleaned_data['date_tendency']
        date_tendency = datetime.strptime(date_tendency_raw, '%Y-%m-%d')
        if date_tendency.date() < cleaned_data['date']:
            raise ValidationError(
                _("La fin d'une tendence ne peut être avant le début"),
                code='invalid'
            )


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
        ('schedule_content', _("Modifier le contenu")),
        ('tendency', _("Basculer la tendance")),
    ]
    OPTIONS_CONTENT = [
        ('keep_horary', _('Garder mes horaires')),
        ('free_horary', _('Horaire libre')),
    ]
    date = forms.CharField(widget=forms.HiddenInput())
    request_leave = forms.ChoiceField(label=_('Souhait'),
                                      choices=OPTIONS,
                                      required=True,
                                      widget=forms.Select(
                                          attrs={'onchange': 'displayRelevantForm(this)'})
                                      )
    content_hour = forms.ChoiceField(label=_('Horaire :'),
                                     choices=OPTIONS_CONTENT,
                                     required=False,
                                     widget=forms.Select())
    start = forms.BooleanField(label=_("Entrée en service"),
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
    shift_content = forms.CharField(label=_('Contenu du tour'),
                                    widget=forms.Textarea(attrs={
                                        'placeholder':_('Particularités du tour (champs obligatoire)'),
                                        'cols': 20,
                                        'rows': 3}))
    note = forms.CharField(label=_('Note'),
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
