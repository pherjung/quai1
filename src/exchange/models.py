from django.db import models
from calendrier.models import Shift
from login.models import CustomUser


class Give_leave(models.Model):
    created_at = models.DateTimeField(auto_now=True)
    shift = models.OneToOneField(Shift,
                                 on_delete=models.CASCADE)
    note = models.TextField(null=True)
    given = models.BooleanField(default=False)
    public = models.BooleanField(default=False)
    who = models.ForeignKey(CustomUser,
                            null=True,
                            on_delete=models.CASCADE)


class TakeLeave(models.Model):
    taken = models.BooleanField(default=None, null=True)
    shift = models.ForeignKey(Shift,
                              on_delete=models.CASCADE)
    receiver = models.ForeignKey(CustomUser,
                                 on_delete=models.CASCADE)
    request = models.ForeignKey(Give_leave,
                                on_delete=models.CASCADE)


class Request_tendency_log(models.Model):
    created_at = models.DateTimeField(auto_now=True)
    user = models.ForeignKey(CustomUser,
                             on_delete=models.CASCADE)
    user_shifts = models.ManyToManyField(Shift, related_name='user_shifts_log')
    start_date = models.DateField()
    end_date = models.DateField()
    # 0 is morning, 1 is night
    tendency = models.BooleanField()
    note = models.TextField(null=True)
    public = models.BooleanField(default=False)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'start_date', 'end_date'],
                                    name='unique_tendency_log')
        ]


class Request_tendency(models.Model):
    user_shifts = models.ManyToManyField(Shift, related_name='user_shifts')
    giver_shifts = models.ManyToManyField(Shift, related_name='giver_shifts')
    start_date = models.DateField()
    end_date = models.DateField()
    accepted = models.BooleanField(null=True)
    not_flexible = models.BooleanField(null=False, default=False)
    confirmed = models.BooleanField(null=True)
    donor = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    request = models.ForeignKey(Request_tendency_log, on_delete=models.CASCADE)


class Request_tendency_possibility(models.Model):
    given_shifts = models.ManyToManyField(Shift, related_name='given_shifts')
    legal = models.BooleanField()
    choosen = models.BooleanField(null=True)
    #base = models.ManyToManyField(Request_tendency)
    request = models.ForeignKey(Request_tendency_log,
                                on_delete=models.CASCADE)


class Request_shift_log(models.Model):
    created_at = models.DateTimeField(auto_now=True)
    user = models.ForeignKey(CustomUser,
                             on_delete=models.CASCADE)
    user_shift = models.ForeignKey(Shift,
                                   related_name='requester_shift',
                                   on_delete=models.CASCADE)
    date = models.DateField()
    start_hour1 = models.TimeField(null=True)
    start_hour2 = models.TimeField(null=True)
    tolerance_start = models.DurationField(null=True)
    end_hour1 = models.TimeField(null=True)
    end_hour2 = models.TimeField(null=True)
    tolerance_end = models.DurationField(null=True)
    shift_content = models.TextField()
    note = models.TextField(null=True)
    public = models.BooleanField(default=False)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'date'],
                                               name='unique_shift_log')]


class Request_leave_log(models.Model):
    created_at = models.DateTimeField(auto_now=True)
    user = models.ForeignKey(CustomUser,
                             on_delete=models.CASCADE)
    user_shift = models.ForeignKey(Shift,
                                   related_name='requester_leave',
                                   on_delete=models.CASCADE)
    date = models.DateField()
    note = models.TextField(null=True)
    shift_content = models.TextField()
    public = models.BooleanField(default=False)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'date'],
                                               name='unique_leave_log')]


class Request_leave(models.Model):
    giver_shift = models.ForeignKey(Shift,
                                    related_name='giver_leave',
                                    on_delete=models.CASCADE)
    accepted = models.BooleanField(null=True)
    validated = models.BooleanField(default=False)
    wished_dates = models.ManyToManyField(Shift,
                                          related_name='wished_dates')
    no_wished_dates = models.BooleanField(default=False)
    # Given_shift is only used once the swap is confirmed
    given_shift = models.ForeignKey(Shift,
                                    null=True,
                                    on_delete=models.CASCADE)
    request = models.ForeignKey(Request_leave_log,
                                on_delete=models.CASCADE)


class Request_shift(models.Model):
    giver_shift = models.ForeignKey(Shift,
                                    related_name='request_shift',
                                    on_delete=models.CASCADE)
    accepted = models.BooleanField(null=True)
    confirmed = models.BooleanField(default=False)
    request = models.ForeignKey(Request_shift_log,
                                on_delete=models.CASCADE)
