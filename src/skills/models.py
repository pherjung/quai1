from django.db import models


class Route(models.Model):
    name = models.CharField(max_length=10)
    full_name = models.CharField(max_length=150)

    def __str__(self):
        return f'{self.name} - {self.full_name}'


class Vehicle(models.Model):
    name = models.CharField(max_length=50)

    def __str__(self):
        return self.name
