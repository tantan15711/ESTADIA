"""Obligaciones explicitas: el denominador incluye a quienes no han entregado.

El PAT conserva su agregado de captura. Una obligacion lo vincula al periodo
oficial y controla su revision. Los eventos guardan instantaneas para que una
correccion nunca borre lo que el jefe o Planeacion revisaron anteriormente.
"""
from django.conf import settings
from django.db import models


class ReportingWindow(models.Model):
    class Kind(models.TextChoices):
        PAT = 'pat', 'PAT'
        REPORT = 'report', 'Informe Trimestral'

    kind = models.CharField('Formato', max_length=10, choices=Kind)
    year = models.PositiveSmallIntegerField('Año')
    quarter = models.PositiveSmallIntegerField('Trimestre', default=0)
    opens_at = models.DateTimeField('Fecha de apertura')
    closes_at = models.DateTimeField('Fecha de cierre')
    evaluation_date = models.DateField('Fecha de evaluación')
    report_max_days = models.PositiveSmallIntegerField('Plazo por actividad (días)', default=30)
    enabled = models.BooleanField('Habilitado', default=True)
    version = models.PositiveIntegerField('Versión', default=1)

    class Meta:
        verbose_name = 'periodo de entrega'
        verbose_name_plural = 'periodos de entrega'
        ordering = ['-year', 'quarter', 'kind']
        constraints = [
            models.UniqueConstraint(fields=['kind', 'year', 'quarter'], name='oversight_window_unique'),
            models.CheckConstraint(condition=models.Q(closes_at__gt=models.F('opens_at')), name='oversight_window_order'),
            models.CheckConstraint(condition=models.Q(year__gte=2000, year__lte=2100), name='oversight_window_year'),
            models.CheckConstraint(condition=models.Q(kind='pat', quarter=0) | models.Q(kind='report', quarter__gte=1, quarter__lte=4), name='oversight_window_quarter'),
        ]

    def __str__(self):
        return f'{self.get_kind_display()} {self.year}' + (f' / T{self.quarter}' if self.quarter else '')


class Obligation(models.Model):
    """Una entrega esperada de una persona, asignada por el Superadmin.

    department y supervisor son asignaciones explicitas, no nombres impresos
    en Word. entries guarda avances incrementales del trimestre, no acumulados.
    """
    class State(models.TextChoices):
        DRAFT = 'draft', 'Sin enviar'
        BOSS = 'boss', 'Revisión del jefe'
        PLANNING = 'planning', 'Revisión de Planeación'
        CORRECTION = 'correction', 'Corrección requerida'
        ACCEPTED = 'accepted', 'Aceptado'

    window = models.ForeignKey(ReportingWindow, verbose_name='Periodo de entrega', on_delete=models.PROTECT, related_name='obligations')
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Responsable', on_delete=models.PROTECT, related_name='obligations')
    department = models.ForeignKey('accounts.Department', verbose_name='Departamento', on_delete=models.PROTECT)
    supervisor = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Jefe inmediato', on_delete=models.PROTECT, related_name='supervised_obligations')
    plan = models.ForeignKey('planning.AnnualPlan', null=True, blank=True, verbose_name='PAT', on_delete=models.PROTECT, related_name='obligations')
    state = models.CharField('Estado', max_length=15, choices=State, default=State.DRAFT)
    entries = models.JSONField('Actividades reportadas', default=list, blank=True)
    version = models.PositiveIntegerField('Versión', default=1)
    submitted_at = models.DateTimeField('Último envío', null=True, blank=True)
    late = models.BooleanField('Con retraso', default=False)
    updated_at = models.DateTimeField('Última actualización', auto_now=True)

    class Meta:
        verbose_name = 'entrega asignada'
        verbose_name_plural = 'entregas asignadas'
        ordering = ['-window__year', '-window__quarter', 'owner__username']
        constraints = [models.UniqueConstraint(fields=['window', 'owner'], name='oversight_owner_window_unique')]

    def __str__(self):
        return f'Entrega {self.pk} · {self.get_state_display()}'


class Extension(models.Model):
    """Prorroga individual; solicitar no equivale a autorizar ni desbloquear."""
    obligation = models.ForeignKey(Obligation, verbose_name='Entrega asignada', on_delete=models.PROTECT, related_name='extensions')
    reason = models.TextField('Motivo', max_length=3000)
    requested_until = models.DateTimeField('Fecha solicitada')
    status = models.CharField('Estado', max_length=10, choices=[('pending', 'Pendiente'), ('granted', 'Concedida'), ('denied', 'Denegada')], default='pending')
    granted_until = models.DateTimeField('Fecha autorizada', null=True, blank=True)
    decision_note = models.TextField('Motivo de la decisión', blank=True, max_length=3000)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, verbose_name='Autorizado por', on_delete=models.PROTECT)
    created_at = models.DateTimeField('Fecha de creación', auto_now_add=True)
    decided_at = models.DateTimeField('Fecha de resolución', null=True, blank=True)

    class Meta:
        verbose_name = 'prórroga'
        verbose_name_plural = 'prórrogas'

    def __str__(self):
        return f'Prórroga {self.pk} · {self.get_status_display()}'


class GovernmentDecision(models.Model):
    """Dictamen del titular sobre una propuesta, ligado a la version revisada."""
    obligation = models.ForeignKey(Obligation, verbose_name='Entrega asignada', on_delete=models.PROTECT, related_name='government_decisions')
    entry_id = models.CharField('Identificador de actividad', max_length=36)
    version = models.PositiveIntegerField('Versión')
    suitable = models.BooleanField('Apto para reportar al gobierno')
    reason = models.TextField('Motivo', max_length=3000)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Usuario responsable', on_delete=models.PROTECT)
    created_at = models.DateTimeField('Fecha de creación', auto_now_add=True)

    class Meta:
        verbose_name = 'dictamen para gobierno'
        verbose_name_plural = 'dictámenes para gobierno'
        ordering = ['-id']

    def __str__(self):
        return f'Dictamen {self.pk} · {"Apto" if self.suitable else "No apto"}'


class WorkflowEvent(models.Model):
    """Bitacora append-only desde servicios, tambien para calendario y prorrogas."""
    obligation = models.ForeignKey(Obligation, null=True, blank=True, verbose_name='Entrega asignada', on_delete=models.PROTECT, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Usuario responsable', on_delete=models.PROTECT)
    # Las claves se conservan para la auditoría y los clientes existentes.
    action = models.CharField('Acción', max_length=40, choices=[
        ('assigned', 'Asignación de entrega'), ('saved', 'Guardado'),
        ('submit', 'Envío'), ('approve', 'Aprobación'),
        ('return', 'Devolución'), ('reopen', 'Reapertura'),
        ('window_saved', 'Configuración del periodo'),
        ('report_access_changed', 'Cambio del permiso de envío'),
        ('extension_requested', 'Solicitud de prórroga'),
        ('extension_decided', 'Resolución de prórroga'),
        ('government_decided', 'Dictamen para gobierno'),
        ('supervisor_group_changed', 'Cambio de grupo de jefatura'),
    ])
    note = models.TextField('Observación', blank=True)
    snapshot = models.JSONField('Datos de la versión registrada', default=dict)
    created_at = models.DateTimeField('Fecha de creación', auto_now_add=True)

    class Meta:
        verbose_name = 'evento de seguimiento'
        verbose_name_plural = 'eventos de seguimiento'
        ordering = ['-id']

    def __str__(self):
        return f'{self.get_action_display()} · evento {self.pk}'
