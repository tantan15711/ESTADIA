"""Entidades del DP-RG.01, sin firma ni circuito de autorizacion todavia.

El PAT es la raiz de escritura: acciones y meses se guardan en su misma
transaccion. Los UUID y numeros de accion permanecen al archivar/restaurar,
para que un futuro informe apunte a la accion real y no a una copia de texto.
"""

import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models


class AlignmentReference(models.Model):
    """Entrada versionada PIDE/CACEI/SEAES administrable sin cambiar codigo.

    code admite codigos compuestos (por ejemplo 5/19/1-7). edition identifica
    la fuente/vigencia; no se inventan los catalogos institucionales faltantes.
    Una referencia utilizada no se reescribe: se desactiva y se crea otra.
    """

    class Framework(models.TextChoices):
        PIDE = 'PIDE', 'PIDE'
        CACEI = 'CACEI', 'CACEI'
        SEAES = 'SEAES', 'SEAES'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    framework = models.CharField(max_length=5, choices=Framework)
    code = models.CharField(max_length=80)
    label = models.CharField(max_length=250)
    edition = models.CharField(max_length=100, default='Pendiente de validar')
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['framework', 'code', 'edition']
        constraints = [models.UniqueConstraint(fields=['framework', 'code', 'edition'], name='alignment_edition_unique')]

    def __str__(self):
        return f'{self.framework} {self.code} - {self.label} ({self.edition})'

    def clean(self):
        """El admin valida aqui para no cambiar el significado de planes existentes."""
        super().clean()
        old = type(self).objects.filter(pk=self.pk).first()
        if old and (self.pide_actions.exists() or self.cacei_actions.exists() or self.seaes_actions.exists()):
            if any(getattr(old, field) != getattr(self, field) for field in ['framework', 'code', 'label', 'edition']):
                raise ValidationError('Referencia utilizada: desactivala y crea una nueva version.')


class AnnualPlan(models.Model):
    """Borrador anual con identidad de servidor y evaluacion narrativa del ano anterior.

    Se permiten varios borradores por persona/area/ano: aun no se ha definido
    cual se convierte en el PAT oficial. La evaluacion no agrega esos borradores
    ni calcula porcentajes que el responsable institucional no ha acordado.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    department = models.ForeignKey('accounts.Department', on_delete=models.PROTECT)
    year = models.PositiveSmallIntegerField(validators=[MinValueValidator(2000), MaxValueValidator(2100)])
    responsible_name = models.CharField(max_length=150, blank=True)
    affiliation = models.CharField(max_length=150, blank=True)
    # Nombres impresos en la plantilla; no conceden permisos ni autorizan el PAT.
    responsible_position = models.CharField(max_length=150, blank=True)
    supervisor_name = models.CharField(max_length=150, blank=True)
    supervisor_position = models.CharField(max_length=150, blank=True)
    planning_director_name = models.CharField(max_length=150, blank=True)
    evaluation_achievements = models.JSONField(default=list, blank=True)
    evaluation_causes = models.TextField(blank=True, max_length=10000)
    next_year_decisions = models.TextField(blank=True, max_length=10000)
    status = models.CharField(max_length=20, default='draft', editable=False)
    version = models.PositiveIntegerField(default=1, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at', '-id']
        indexes = [models.Index(fields=['owner', 'department', 'year'])]
        constraints = [
            models.CheckConstraint(condition=models.Q(year__gte=2000, year__lte=2100), name='pat_year_range'),
            models.CheckConstraint(condition=models.Q(status='draft'), name='pat_draft_only'),
        ]

    @property
    def evaluation_year(self):
        """Nunca persistir un 2025 fijo: PAT 2027 evalua 2026, por ejemplo."""
        return self.year - 1

    def __str__(self):
        return f'PAT {self.year} - {self.responsible_name or self.owner.username}'


class PlannedAction(models.Model):
    """Accion estable con meta ANUAL; no se reparte entre meses automaticamente."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan = models.ForeignKey(AnnualPlan, on_delete=models.PROTECT, related_name='actions')
    number = models.PositiveIntegerField()
    description = models.TextField(blank=True, max_length=5000)
    unit = models.CharField(max_length=150, blank=True)
    planned_quantity = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                          validators=[MinValueValidator(0)])
    pide = models.ForeignKey(AlignmentReference, null=True, blank=True, on_delete=models.PROTECT, related_name='pide_actions')
    cacei = models.ForeignKey(AlignmentReference, null=True, blank=True, on_delete=models.PROTECT, related_name='cacei_actions')
    seaes = models.ForeignKey(AlignmentReference, null=True, blank=True, on_delete=models.PROTECT, related_name='seaes_actions')
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['number']
        constraints = [
            models.UniqueConstraint(fields=['plan', 'number'], name='pat_action_number_unique'),
            models.CheckConstraint(condition=models.Q(number__gte=1), name='pat_action_number_positive'),
            models.CheckConstraint(condition=models.Q(planned_quantity__gte=0) | models.Q(planned_quantity__isnull=True), name='pat_quantity_nonnegative'),
        ]

    def __str__(self):
        return f'{self.plan_id} / accion {self.number}'


class ActionMonth(models.Model):
    """Mes programado (1..12). El trimestre se deriva, no se captura por duplicado."""

    action = models.ForeignKey(PlannedAction, on_delete=models.CASCADE, related_name='schedule')
    month = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)])

    class Meta:
        ordering = ['month']
        constraints = [
            models.UniqueConstraint(fields=['action', 'month'], name='pat_action_month_unique'),
            models.CheckConstraint(condition=models.Q(month__gte=1, month__lte=12), name='pat_month_range'),
        ]


class PlanEvent(models.Model):
    """Auditoria basica del agregado; no equivale a autorizacion ni a firma."""

    plan = models.ForeignKey(AnnualPlan, on_delete=models.PROTECT, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=20)
    version = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
