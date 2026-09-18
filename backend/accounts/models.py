import uuid
from django.contrib.auth.models import AbstractUser, UserManager as DjangoUserManager
from django.db import models


class Department(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150, unique=True)

    def __str__(self):
        return self.name


class UserManager(DjangoUserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields['role'] = 'superadmin'
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        SUPERADMIN = 'superadmin', 'Superadministrador'
        DIRECTOR = 'director', 'Director'
        ASSISTANT = 'auxiliar', 'Auxiliar'
        WORKER = 'trabajador', 'Trabajador'

    role = models.CharField(max_length=20, choices=Role, default=Role.WORKER)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.PROTECT)
    objects = UserManager()
