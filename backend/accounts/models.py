"""Identidad institucional: áreas, departamentos impresos y roles de negocio."""

import uuid
from django.contrib.auth.models import AbstractUser, UserManager as DjangoUserManager
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from .validators import SpacedUsernameValidator


class Department(models.Model):
    """Área del catálogo que delimita permisos y jefaturas; su nombre es único."""

    id = models.UUIDField('Identificador', primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField('Nombre', max_length=150, unique=True)
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.PROTECT,
                               related_name='subdepartments', verbose_name='Área superior')

    def ancestor_ids(self):
        """Incluye el área propia y sus superiores; detecta organigramas circulares."""
        current, seen = self, set()
        while current:
            if current.pk in seen:
                raise ValidationError({'parent': 'El organigrama no puede contener ciclos.'})
            seen.add(current.pk)
            current = current.parent
        return seen

    def clean(self):
        super().clean()
        self.ancestor_ids()

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'área de adscripción'
        verbose_name_plural = 'áreas de adscripción'


class UserManager(DjangoUserManager):
    """Conserva el alta segura de Django y alinea el rol del superusuario."""

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        """Asigna el rol técnico del titular; Django valida privilegios y genera el hash."""
        extra_fields['role'] = 'superadmin'
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    """Cuenta con área opcional y rol distinto de is_staff/is_superuser.

    Sin área se permite iniciar sesión, pero no crear borradores.
    Cambiar solo el valor técnico de role no concede privilegios administrativos.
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
        """Un jefe superior valida sin obligación de entregar formatos propios."""

        SUPERADMIN = 'superadmin', 'Titular de Planeación'
        DIRECTOR = 'director', 'Director'
        SENIOR = 'jefe_superior', 'Jefe superior'
        ASSISTANT = 'auxiliar', 'Auxiliar'
        WORKER = 'trabajador', 'Trabajador'

    role = models.CharField('Perfil', max_length=20, choices=Role, default=Role.WORKER)
    department = models.ForeignKey(Department, null=True, blank=True, verbose_name='Área de adscripción', on_delete=models.PROTECT)
    department_text = models.CharField('Departamento', max_length=150, blank=True,
        help_text='Escribe el departamento tal como debe aparecer en los formularios.')
    affiliation = models.CharField('Área de adscripción', max_length=150, blank=True,
        help_text='Dato histórico; las nuevas capturas toman el área del catálogo.')
    position = models.CharField('Cargo institucional', max_length=150, blank=True)
    immediate_supervisor = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.PROTECT,
        related_name='assigned_workers', verbose_name='Jefe inmediato predeterminado',
        help_text='Se utiliza en nuevas entregas de PAT e informes. No modifica entregas existentes.',
    )
    employment_started_on = models.DateField('Inicio de funciones', null=True, blank=True,
        help_text='Fecha real de incorporación. No la cambies para reutilizar una cuenta de otra persona.')
    # Solo el titular concede al auxiliar monitoreo y aprobación final.
    planning_access = models.BooleanField(default=False, verbose_name='Monitoreo de Planeación')
    # Control de envios, independiente de is_active (acceso a la cuenta).
    # Solo la API del titular lo cambia con version y bitacora.
    report_submission_enabled = models.BooleanField('Envíos de informes habilitados', default=True)
    report_access_version = models.PositiveIntegerField('Versión del permiso de envío', default=1)
    report_access_reason = models.CharField('Motivo del permiso de envío', max_length=1000, blank=True)
    report_access_changed_at = models.DateTimeField('Último cambio del permiso de envío', null=True, blank=True)
    objects = UserManager()

    def validate_immediate_supervisor(self):
        """Valida la relación persistente tanto en el admin como al crear entregas.

        Se vuelve a comprobar al asignar: el jefe puede haber cambiado de perfil,
        área o estado desde que el titular de Planeación lo seleccionó.
        No exige jefe a cuentas recién creadas ni reescribe revisores históricos.
        """
        if not self.immediate_supervisor_id:
            return
        boss = self.immediate_supervisor
        valid_area = bool(self.department_id and boss.department_id and
                          boss.department_id in self.department.ancestor_ids())
        if boss.pk == self.pk or not boss.is_active or not (
            boss.is_superuser or (boss.role in {self.Role.DIRECTOR, self.Role.SENIOR} and valid_area)
        ):
            raise ValidationError({'immediate_supervisor': (
                'Selecciona una cuenta activa de un director o jefe superior del área propia '
                'o de un área superior, o al titular de Planeación.'
            )})
        seen = {self.pk}
        current = boss
        while current:
            if current.pk in seen:
                raise ValidationError({'immediate_supervisor': 'La cadena de jefaturas no puede contener ciclos.'})
            seen.add(current.pk)
            current = current.immediate_supervisor

    def clean(self):
        super().clean()
        self.validate_immediate_supervisor()


class AssignmentHistory(models.Model):
    """Vigencia de área y jefatura; una entrega conserva su propia instantánea."""

    person = models.ForeignKey(User, verbose_name='Persona', on_delete=models.PROTECT, related_name='assignment_history')
    department = models.ForeignKey(Department, null=True, blank=True, verbose_name='Área de adscripción', on_delete=models.PROTECT)
    supervisor = models.ForeignKey(User, null=True, blank=True, verbose_name='Jefe inmediato', on_delete=models.PROTECT, related_name='historical_team')
    effective_from = models.DateField('Vigente desde', null=True, blank=True)
    effective_until = models.DateField('Vigente hasta (exclusivo)', null=True, blank=True)
    actor = models.ForeignKey(User, null=True, blank=True, verbose_name='Registrado por', on_delete=models.PROTECT, related_name='assignment_changes')
    reason = models.CharField('Motivo', max_length=500)
    recorded_at = models.DateTimeField('Registrado el', auto_now_add=True)

    class Meta:
        verbose_name = 'vigencia de adscripción y jefatura'
        verbose_name_plural = 'vigencias de adscripción y jefatura'
        ordering = ['-recorded_at', '-id']
        constraints = [models.UniqueConstraint(fields=['person'], condition=models.Q(effective_until__isnull=True), name='one_current_assignment_per_person')]

    def __str__(self):
        return f'{self.person} / {self.department or "Sin área"} / {self.supervisor or "Sin jefe"}'
