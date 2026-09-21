"""Identidad institucional: departamentos, usuarios y roles de negocio."""

import uuid
from django.contrib.auth.models import AbstractUser, UserManager as DjangoUserManager
from django.db import models


class Department(models.Model):
    """Area que delimita la lectura departamental; su nombre es unico."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150, unique=True)

    def __str__(self):
        return self.name


class UserManager(DjangoUserManager):
    """Conserva el alta segura de Django y alinea el rol del superusuario."""

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        """Asigna superadmin; Django valida privilegios y genera el hash."""
        extra_fields['role'] = 'superadmin'
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    """Cuenta con departamento opcional y rol distinto de is_staff/is_superuser.

    Sin departamento se permite iniciar sesion, pero no crear borradores.
    Cambiar role a superadmin no concede privilegios administrativos.
    """

    class Role(models.TextChoices):
        """Valores persistidos y etiquetas visibles de los cuatro perfiles."""

        SUPERADMIN = 'superadmin', 'Superadministrador'
        DIRECTOR = 'director', 'Director'
        ASSISTANT = 'auxiliar', 'Auxiliar'
        WORKER = 'trabajador', 'Trabajador'

    role = models.CharField(max_length=20, choices=Role, default=Role.WORKER)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.PROTECT)
    objects = UserManager()
