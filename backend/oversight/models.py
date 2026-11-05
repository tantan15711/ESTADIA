"""Obligaciones explicitas: el denominador incluye a quienes no han entregado.

El PAT conserva su agregado de captura. Una obligacion lo vincula al periodo
oficial y controla su revision. Los eventos guardan instantaneas para que una
correccion nunca borre lo que el jefe o Planeacion revisaron anteriormente.
"""
from django.conf import settings
from django.db import models


class ActiveWindowManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class ActiveWindowRelationManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(window__deleted_at__isnull=True)


class ReportingWindow(models.Model):
    class Kind(models.TextChoices):
        PAT = 'pat', 'PAT'
        REPORT = 'report', 'Informe Trimestral'
        EVALUATION = 'evaluation', 'Evaluación del PAT'

    kind = models.CharField('Formato', max_length=10, choices=Kind)
    year = models.PositiveSmallIntegerField('Año')
    quarter = models.PositiveSmallIntegerField('Trimestre', default=0)
    opens_at = models.DateTimeField('Fecha de apertura')
    closes_at = models.DateTimeField('Fecha de cierre')
    evaluation_date = models.DateField('Fecha de evaluación del PAT', null=True, blank=True)
    enabled = models.BooleanField('Habilitado', default=True)
    evaluation_open = models.BooleanField('Evaluación anual habilitada', default=False)
    version = models.PositiveIntegerField('Versión', default=1)
    deleted_at = models.DateTimeField('Fecha de anulación', null=True, blank=True, db_index=True)

    objects = ActiveWindowManager()
    all_objects = models.Manager()

    class Meta:
        verbose_name = 'periodo de entrega'
        verbose_name_plural = 'periodos de entrega'
        ordering = ['-year', 'quarter', 'kind']
        constraints = [
            models.UniqueConstraint(fields=['kind', 'year', 'quarter'], condition=models.Q(deleted_at__isnull=True), name='oversight_window_unique'),
            models.CheckConstraint(condition=models.Q(closes_at__gt=models.F('opens_at')), name='oversight_window_order'),
            models.CheckConstraint(condition=models.Q(year__gte=2000, year__lte=2100), name='oversight_window_year'),
            models.CheckConstraint(condition=models.Q(kind__in=['pat', 'evaluation'], quarter=0) | models.Q(kind='report', quarter__gte=1, quarter__lte=4), name='oversight_window_quarter'),
        ]

    def __str__(self):
        return f'{self.get_kind_display()} {self.year}' + (f' / T{self.quarter}' if self.quarter else '')


class EvaluationAssignment(models.Model):
    """Habilitación individual para evaluar el PAT, separada de las entregas revisables."""

    window = models.ForeignKey(ReportingWindow, verbose_name='Periodo de evaluación', on_delete=models.PROTECT, related_name='evaluation_assignments')
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Responsable', on_delete=models.PROTECT, related_name='pat_evaluation_assignments')
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Habilitado por', on_delete=models.PROTECT, related_name='granted_pat_evaluations')
    assigned_at = models.DateTimeField('Fecha de habilitación', auto_now_add=True)

    objects = ActiveWindowRelationManager()
    all_objects = models.Manager()

    class Meta:
        verbose_name = 'evaluación del PAT habilitada'
        verbose_name_plural = 'evaluaciones del PAT habilitadas'
        constraints = [models.UniqueConstraint(fields=['window', 'owner'], name='oversight_evaluation_assignment_unique')]


class Obligation(models.Model):
    """Una entrega esperada de una persona, asignada por el Titular de Planeación.

    department y supervisor son asignaciones explicitas, no nombres impresos
    en Word. entries guarda avances incrementales del trimestre, no acumulados.
    """
    class State(models.TextChoices):
        DRAFT = 'draft', 'Sin enviar'
        BOSS = 'boss', 'Revisión del jefe'
        PLANNING = 'planning', 'Revisión de Planeación'
        CORRECTION = 'correction', 'Corrección requerida'
        ACCEPTED = 'accepted', 'Aceptado'
        EXEMPT = 'exempt', 'Exento por resolución de Planeación'

    window = models.ForeignKey(ReportingWindow, verbose_name='Periodo de entrega', on_delete=models.PROTECT, related_name='obligations')
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Responsable', on_delete=models.PROTECT, related_name='obligations')
    department = models.ForeignKey('accounts.Department', verbose_name='Departamento', on_delete=models.PROTECT)
    supervisor = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Jefe inmediato', on_delete=models.PROTECT, related_name='supervised_obligations')
    plan = models.ForeignKey('planning.AnnualPlan', null=True, blank=True, verbose_name='PAT', on_delete=models.PROTECT, related_name='obligations')
    source_record = models.OneToOneField('forms_app.Record', null=True, blank=True, verbose_name='Informe DP-RG.02',
                                         on_delete=models.PROTECT, related_name='official_delivery')
    state = models.CharField('Estado', max_length=15, choices=State, default=State.DRAFT)
    review_index = models.PositiveSmallIntegerField('Etapa de jefatura actual', default=0)
    entries = models.JSONField('Actividades reportadas', default=list, blank=True)
    version = models.PositiveIntegerField('Versión', default=1)
    submitted_at = models.DateTimeField('Último envío', null=True, blank=True)
    late = models.BooleanField('Con retraso', default=False)
    exemption_reason = models.TextField('Motivo de exención', max_length=3000, blank=True)
    exemption_snapshot = models.JSONField('Datos fijos de la entrega exenta', default=dict, blank=True)
    exempted_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, verbose_name='Exentado por', on_delete=models.PROTECT, related_name='exempted_obligations')
    exempted_at = models.DateTimeField('Fecha de exención', null=True, blank=True)
    historical_access_until = models.DateTimeField('Acceso histórico hasta', null=True, blank=True)
    historical_access_reason = models.TextField('Motivo de acceso histórico', max_length=3000, blank=True)
    historical_access_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, verbose_name='Acceso histórico autorizado por', on_delete=models.PROTECT, related_name='historical_access_grants')
    updated_at = models.DateTimeField('Última actualización', auto_now=True)

    objects = ActiveWindowRelationManager()
    all_objects = models.Manager()

    class Meta:
        verbose_name = 'entrega asignada'
        verbose_name_plural = 'entregas asignadas'
        ordering = ['-window__year', '-window__quarter', 'owner__username']
        constraints = [models.UniqueConstraint(fields=['window', 'owner'], name='oversight_owner_window_unique')]

    def __str__(self):
        return f'Entrega {self.pk} · {self.get_state_display()}'

    def reviewers(self):
        """La aceptación final de Planeación no es otra etapa de jefatura."""
        steps = list(self.review_steps.select_related('reviewer').order_by('position'))
        return [step.reviewer for step in steps if not step.reviewer.is_superuser] if steps else (
            [] if self.supervisor.is_superuser else [self.supervisor]
        )

    def current_reviewer(self):
        chain = self.reviewers()
        return chain[self.review_index] if self.review_index < len(chain) else None


class ObligationReviewStep(models.Model):
    """Ruta congelada al abrir la entrega; cambiar perfiles no cambia el expediente."""

    obligation = models.ForeignKey(Obligation, on_delete=models.PROTECT, related_name='review_steps', verbose_name='Entrega')
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='review_assignments', verbose_name='Revisor')
    position = models.PositiveSmallIntegerField('Orden')

    class Meta:
        verbose_name = 'etapa de revisión'
        verbose_name_plural = 'etapas de revisión'
        ordering = ['position']
        constraints = [models.UniqueConstraint(fields=['obligation', 'position'], name='oversight_unique_review_position')]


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


class ExemptionRequest(models.Model):
    """Solicitud individual; solo la decisión del titular exime la entrega."""
    obligation = models.ForeignKey(Obligation, verbose_name='Entrega asignada', on_delete=models.PROTECT, related_name='exemption_requests')
    reason = models.TextField('Motivo', max_length=3000)
    status = models.CharField('Estado', max_length=10, choices=[('pending', 'Pendiente'), ('granted', 'Concedida'), ('denied', 'Denegada')], default='pending')
    decision_note = models.TextField('Motivo de la decisión', blank=True, max_length=3000)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, verbose_name='Resuelta por', on_delete=models.PROTECT)
    created_at = models.DateTimeField('Fecha de solicitud', auto_now_add=True)
    decided_at = models.DateTimeField('Fecha de resolución', null=True, blank=True)

    class Meta:
        verbose_name = 'solicitud de exención'
        verbose_name_plural = 'solicitudes de exención'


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


class ActionAssessment(models.Model):
    """Dictamen humano sobre una acción anual; el avance numérico no lo sustituye."""

    action = models.OneToOneField('planning.PlannedAction', verbose_name='Acción del PAT',
                                  on_delete=models.PROTECT, related_name='assessment')
    fulfilled = models.BooleanField('Cumplida')
    reason = models.TextField('Fundamento', max_length=3000)
    reviewed_realized = models.DecimalField('Realizado al dictaminar', max_digits=12, decimal_places=2)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Dictaminado por', on_delete=models.PROTECT)
    version = models.PositiveIntegerField('Versión', default=1)
    updated_at = models.DateTimeField('Fecha del dictamen', auto_now=True)

    class Meta:
        verbose_name = 'dictamen de cumplimiento anual'
        verbose_name_plural = 'dictámenes de cumplimiento anual'

    def __str__(self):
        return f'Acción {self.action_id}: {"Cumplida" if self.fulfilled else "No cumplida"}'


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
        ('window_deleted', 'Anulación del periodo'),
        ('report_access_changed', 'Cambio del permiso de envío'),
        ('extension_requested', 'Solicitud de prórroga'),
        ('extension_decided', 'Resolución de prórroga'),
        ('government_decided', 'Dictamen para gobierno'),
        ('action_assessed', 'Dictamen de cumplimiento anual'),
        ('supervisor_group_changed', 'Cambio de grupo de jefatura'),
        ('exempted', 'Exención'), ('exemption_revoked', 'Revocación de exención'),
        ('exemption_requested', 'Solicitud de exención'), ('exemption_decided', 'Resolución de exención'),
        ('historical_access_changed', 'Cambio de acceso histórico'),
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
