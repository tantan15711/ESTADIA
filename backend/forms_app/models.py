"""Catalogos versionados, borradores persistentes y auditoria de escrituras."""

import uuid
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class FormDefinition(models.Model):
    """Contrato JSON vigente de un formato, identificado por un codigo estable."""

    code = models.SlugField('Código', primary_key=True, max_length=60)
    name = models.CharField('Nombre', max_length=150)
    periods_per_year = models.PositiveSmallIntegerField('Periodos por año', default=1)
    schema_version = models.PositiveIntegerField('Versión del esquema', default=1)
    data_schema = models.JSONField('Esquema de datos', default=dict)
    is_active = models.BooleanField('Activo', default=True)

    class Meta:
        verbose_name = 'formato'
        verbose_name_plural = 'formatos'
        ordering = ['name']

    def __str__(self):
        return self.name


class Record(models.Model):
    """Borrador con propietario y departamento asignados por el servidor.

    schema_version identifica el contrato del contenido; version cuenta
    escrituras para detectar ediciones concurrentes. No son intercambiables.
    Las relaciones PROTECT evitan eliminar catalogos o cuentas referenciados.
    """

    id = models.UUIDField('Identificador', primary_key=True, default=uuid.uuid4, editable=False)
    form = models.ForeignKey(FormDefinition, verbose_name='Formato', on_delete=models.PROTECT)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Responsable', on_delete=models.PROTECT)
    department = models.ForeignKey('accounts.Department', verbose_name='Departamento', on_delete=models.PROTECT)
    department_text = models.CharField('Departamento impreso', max_length=150, blank=True)
    title = models.CharField('Título', max_length=180)
    year = models.PositiveSmallIntegerField('Año', validators=[MinValueValidator(2000), MaxValueValidator(2100)])
    period = models.PositiveSmallIntegerField('Periodo', validators=[MinValueValidator(1), MaxValueValidator(4)])
    status = models.CharField('Estado', max_length=20, choices=[('draft', 'Borrador')], default='draft', editable=False)
    data = models.JSONField('Contenido', default=dict, blank=True)
    schema_version = models.PositiveIntegerField('Versión del esquema', default=1, editable=False)
    version = models.PositiveIntegerField('Versión', default=1, editable=False)
    created_at = models.DateTimeField('Fecha de creación', auto_now_add=True)
    updated_at = models.DateTimeField('Última actualización', auto_now=True)

    class Meta:
        verbose_name = 'registro'
        verbose_name_plural = 'registros'
        ordering = ['-updated_at', '-id']
        # La BD impone limites generales; el serializer valida el calendario del formato.
        indexes = [models.Index(fields=['owner', 'form', 'year']), models.Index(fields=['department', 'year'])]
        constraints = [
            models.CheckConstraint(condition=models.Q(year__gte=2000, year__lte=2100), name='record_year_range'),
            models.CheckConstraint(condition=models.Q(period__gte=1, period__lte=4), name='record_period_range'),
            models.CheckConstraint(condition=models.Q(status='draft'), name='record_draft_only'),
        ]

    def __str__(self):
        return self.title


class AuditEvent(models.Model):
    """Registra actor, accion y version, pero no copias historicas del contenido.

    Se crea en la misma transaccion que el borrador. El admin es de solo
    lectura; no existe una garantia de inmutabilidad a nivel de base de datos.
    """

    record = models.ForeignKey(Record, verbose_name='Registro', on_delete=models.PROTECT, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Usuario responsable', on_delete=models.PROTECT)
    action = models.CharField('Acción', max_length=30, choices=[('created', 'Creación'), ('updated', 'Actualización')])
    version = models.PositiveIntegerField('Versión')
    created_at = models.DateTimeField('Fecha de creación', auto_now_add=True)

    class Meta:
        verbose_name = 'evento de auditoría'
        verbose_name_plural = 'eventos de auditoría'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_action_display()} del registro · versión {self.version}'
