"""Catalogos versionados, borradores persistentes y auditoria de escrituras."""

import uuid
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class FormDefinition(models.Model):
    """Contrato JSON vigente de un formato, identificado por un codigo estable."""

    code = models.SlugField(primary_key=True, max_length=60)
    name = models.CharField(max_length=150)
    periods_per_year = models.PositiveSmallIntegerField(default=1)
    schema_version = models.PositiveIntegerField(default=1)
    data_schema = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Record(models.Model):
    """Borrador con propietario y departamento asignados por el servidor.

    schema_version identifica el contrato del contenido; version cuenta
    escrituras para detectar ediciones concurrentes. No son intercambiables.
    Las relaciones PROTECT evitan eliminar catalogos o cuentas referenciados.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    form = models.ForeignKey(FormDefinition, on_delete=models.PROTECT)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    department = models.ForeignKey('accounts.Department', on_delete=models.PROTECT)
    title = models.CharField(max_length=180)
    year = models.PositiveSmallIntegerField(validators=[MinValueValidator(2000), MaxValueValidator(2100)])
    period = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(4)])
    status = models.CharField(max_length=20, default='draft', editable=False)
    data = models.JSONField(default=dict, blank=True)
    schema_version = models.PositiveIntegerField(default=1, editable=False)
    version = models.PositiveIntegerField(default=1, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at', '-id']
        # La BD impone limites generales; el serializer valida el calendario del formato.
        indexes = [models.Index(fields=['owner', 'form', 'year']), models.Index(fields=['department', 'year'])]
        constraints = [
            models.CheckConstraint(condition=models.Q(year__gte=2000, year__lte=2100), name='record_year_range'),
            models.CheckConstraint(condition=models.Q(period__gte=1, period__lte=4), name='record_period_range'),
            models.CheckConstraint(condition=models.Q(status='draft'), name='record_draft_only'),
        ]


class AuditEvent(models.Model):
    """Registra actor, accion y version, pero no copias historicas del contenido.

    Se crea en la misma transaccion que el borrador. El admin es de solo
    lectura; no existe una garantia de inmutabilidad a nivel de base de datos.
    """

    record = models.ForeignKey(Record, on_delete=models.PROTECT, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=30)
    version = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
