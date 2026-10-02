"""Identidad institucional: departamentos, usuarios y roles de negocio."""

import uuid
from django.contrib.auth.models import AbstractUser, UserManager as DjangoUserManager
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from .validators import SpacedUsernameValidator


class Department(models.Model):
    """Area que delimita la lectura departamental; su nombre es unico."""

    id = models.UUIDField('Identificador', primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField('Nombre', max_length=150, unique=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'departamento'
        verbose_name_plural = 'departamentos'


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

    # Sobrescribir el campo, no solo el atributo del validador de AbstractUser:
    # los formularios del admin obtienen sus validadores desde este campo.
    username_validator = SpacedUsernameValidator()
    username = models.CharField(
        _('username'), max_length=150, unique=True,
        help_text=(
            'Obligatorio. Máximo 150 caracteres. Letras, números, @/./+/-/_ '
            'y espacios entre palabras. Ejemplo: Servicios Escolares.'
        ),
        validators=[username_validator],
        error_messages={'unique': 'Ya existe un usuario con ese nombre.'},
    )

    class Role(models.TextChoices):
        """Valores persistidos y etiquetas visibles de los cuatro perfiles."""

        SUPERADMIN = 'superadmin', 'Superadministrador'
        DIRECTOR = 'director', 'Director'
        ASSISTANT = 'auxiliar', 'Auxiliar'
        WORKER = 'trabajador', 'Trabajador'

    role = models.CharField('Perfil', max_length=20, choices=Role, default=Role.WORKER)
    department = models.ForeignKey(Department, null=True, blank=True, verbose_name='Departamento', on_delete=models.PROTECT)
    immediate_supervisor = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.PROTECT,
        related_name='assigned_workers', verbose_name='Jefe inmediato predeterminado',
        help_text='Se utiliza en nuevas entregas de PAT e informes. No modifica entregas existentes.',
    )
    # Solo el Superadmin concede al auxiliar acceso institucional de lectura.
    planning_access = models.BooleanField(default=False, verbose_name='Monitoreo de Planeación')
    # Control de envios, independiente de is_active (acceso a la cuenta).
    # Solo la API del Superadmin lo cambia con version y bitacora.
    report_submission_enabled = models.BooleanField('Envíos de informes habilitados', default=True)
    report_access_version = models.PositiveIntegerField('Versión del permiso de envío', default=1)
    report_access_reason = models.CharField('Motivo del permiso de envío', max_length=1000, blank=True)
    report_access_changed_at = models.DateTimeField('Último cambio del permiso de envío', null=True, blank=True)
    objects = UserManager()

    def validate_immediate_supervisor(self):
        """Valida la relación persistente tanto en el admin como al crear entregas.

        Se vuelve a comprobar al asignar: el jefe puede haber cambiado de perfil,
        departamento o estado desde que el superadministrador lo seleccionó.
        No exige jefe a cuentas recién creadas ni reescribe revisores históricos.
        """
        if not self.immediate_supervisor_id:
            return
        boss = self.immediate_supervisor
        if not self.department_id or boss.pk == self.pk or not boss.is_active or not (
            boss.is_superuser or (boss.role == self.Role.DIRECTOR and boss.department_id == self.department_id)
        ):
            raise ValidationError({'immediate_supervisor': (
                'Selecciona otra cuenta activa: un director del mismo departamento '
                'o un superadministrador. El trabajador debe tener departamento.'
            )})

    def clean(self):
        super().clean()
        self.validate_immediate_supervisor()
