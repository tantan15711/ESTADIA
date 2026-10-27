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

    id = models.UUIDField('Identificador', primary_key=True, default=uuid.uuid4, editable=False)
    framework = models.CharField('Marco de referencia', max_length=5, choices=Framework)
    code = models.CharField('Código', max_length=80)
    label = models.CharField('Descripción', max_length=250)
    edition = models.CharField('Edición', max_length=100, default='Pendiente de validar')
    is_active = models.BooleanField('Activo', default=True)

    class Meta:
        verbose_name = 'referencia de alineación'
        verbose_name_plural = 'referencias de alineación'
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
                raise ValidationError('Referencia utilizada: desactívala y crea una nueva versión.')


class AnnualPlan(models.Model):
    """Borrador anual con identidad de servidor y evaluación posterior del mismo año.

    Se permiten varios borradores por persona/area/ano: aun no se ha definido
    cual se convierte en el PAT oficial. La evaluacion no agrega esos borradores
    ni calcula porcentajes que el responsable institucional no ha acordado.
    """

    id = models.UUIDField('Identificador', primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Responsable', on_delete=models.PROTECT)
    department = models.ForeignKey('accounts.Department', verbose_name='Departamento', on_delete=models.PROTECT)
    department_text = models.CharField('Departamento impreso', max_length=150, blank=True)
    year = models.PositiveSmallIntegerField('Año', validators=[MinValueValidator(2000), MaxValueValidator(2100)])
    responsible_name = models.CharField('Nombre del responsable', max_length=150, blank=True)
    affiliation = models.CharField('Área de adscripción', max_length=150, blank=True)
    # Nombres impresos en la plantilla; no conceden permisos ni autorizan el PAT.
    responsible_position = models.CharField('Cargo del responsable', max_length=150, blank=True)
    supervisor_name = models.CharField('Nombre del jefe inmediato', max_length=150, blank=True)
    supervisor_position = models.CharField('Cargo del jefe inmediato', max_length=150, blank=True)
    planning_director_name = models.CharField('Nombre del titular de Planeación', max_length=150, blank=True)
    evaluation_achievements = models.JSONField('Logros del año evaluado', default=list, blank=True)
    evaluation_causes = models.TextField('Causas de metas no logradas', blank=True, max_length=10000)
    next_year_decisions = models.TextField('Decisiones para el siguiente año', blank=True, max_length=10000)
    legacy_prior_year_evaluation = models.JSONField('Evaluación anterior archivada', default=dict, blank=True, editable=False)
    status = models.CharField('Estado', max_length=20, choices=[('draft', 'Borrador')], default='draft', editable=False)
    version = models.PositiveIntegerField('Versión', default=1, editable=False)
    created_at = models.DateTimeField('Fecha de creación', auto_now_add=True)
    updated_at = models.DateTimeField('Última actualización', auto_now=True)

    class Meta:
        verbose_name = 'programa anual de trabajo'
        verbose_name_plural = 'programas anuales de trabajo'
        ordering = ['-updated_at', '-id']
        indexes = [models.Index(fields=['owner', 'department', 'year'])]
        constraints = [
            models.CheckConstraint(condition=models.Q(year__gte=2000, year__lte=2100), name='pat_year_range'),
            models.CheckConstraint(condition=models.Q(status='draft'), name='pat_draft_only'),
        ]

    @property
    def evaluation_year(self):
        """El PAT 2027 se evalúa tras los informes del ejercicio 2027."""
        return self.year

    def __str__(self):
        return f'PAT {self.year} - {self.responsible_name or self.owner.username}'


class PlannedAction(models.Model):
    """Acción estable: meses programados y meses realizados en evaluación anual."""

    id = models.UUIDField('Identificador', primary_key=True, default=uuid.uuid4, editable=False)
    plan = models.ForeignKey(AnnualPlan, verbose_name='PAT', on_delete=models.PROTECT, related_name='actions')
    number = models.PositiveIntegerField('Número de acción')
    description = models.TextField('Descripción', blank=True, max_length=5000)
    unit = models.CharField('Unidad de medida', max_length=150, blank=True)
    planned_quantity = models.DecimalField('Cantidad programada', max_digits=12, decimal_places=2, null=True, blank=True,
                                          validators=[MinValueValidator(0)])
    realized_months = models.JSONField('Meses realizados en la evaluación', default=list, blank=True)
    pide = models.ForeignKey(AlignmentReference, null=True, blank=True, verbose_name='PIDE', on_delete=models.PROTECT, related_name='pide_actions')
    cacei = models.ForeignKey(AlignmentReference, null=True, blank=True, verbose_name='CACEI', on_delete=models.PROTECT, related_name='cacei_actions')
    seaes = models.ForeignKey(AlignmentReference, null=True, blank=True, verbose_name='SEAES', on_delete=models.PROTECT, related_name='seaes_actions')
    is_active = models.BooleanField('Activo', default=True)

    class Meta:
        verbose_name = 'acción del PAT'
        verbose_name_plural = 'acciones del PAT'
        ordering = ['number']
        constraints = [
            models.UniqueConstraint(fields=['plan', 'number'], name='pat_action_number_unique'),
            models.CheckConstraint(condition=models.Q(number__gte=1), name='pat_action_number_positive'),
            models.CheckConstraint(condition=models.Q(planned_quantity__gte=0) | models.Q(planned_quantity__isnull=True), name='pat_quantity_nonnegative'),
        ]

    def __str__(self):
        return f'{self.plan_id} / acción {self.number}'


class ActionMonth(models.Model):
    """Mes programado (1..12). El trimestre se deriva, no se captura por duplicado."""

    action = models.ForeignKey(PlannedAction, verbose_name='Acción del PAT', on_delete=models.CASCADE, related_name='schedule')
    month = models.PositiveSmallIntegerField('Mes', validators=[MinValueValidator(1), MaxValueValidator(12)])

    class Meta:
        verbose_name = 'mes programado'
        verbose_name_plural = 'meses programados'
        ordering = ['month']
        constraints = [
            models.UniqueConstraint(fields=['action', 'month'], name='pat_action_month_unique'),
            models.CheckConstraint(condition=models.Q(month__gte=1, month__lte=12), name='pat_month_range'),
        ]

    def __str__(self):
        return f'Mes {self.month} · acción {self.action_id}'


class PlanEvent(models.Model):
    """Auditoria basica del agregado; no equivale a autorizacion ni a firma."""

    plan = models.ForeignKey(AnnualPlan, verbose_name='PAT', on_delete=models.PROTECT, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Usuario responsable', on_delete=models.PROTECT)
    action = models.CharField('Acción', max_length=20, choices=[('created', 'Creación'), ('updated', 'Actualización'), ('evaluated', 'Evaluación')])
    version = models.PositiveIntegerField('Versión')
    created_at = models.DateTimeField('Fecha de creación', auto_now_add=True)

    class Meta:
        verbose_name = 'evento del PAT'
        verbose_name_plural = 'eventos del PAT'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_action_display()} del PAT · versión {self.version}'
