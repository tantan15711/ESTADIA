"""API operativa del panel. Permisos y transiciones se validan en el servidor.

Orden de bloqueos para escrituras: periodo, obligacion, PAT. El panel no permite
eliminar entregas ni historial. Los filtros nunca amplian el alcance del usuario.
"""
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as ModelValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from accounts.serializers import UserSerializer
from accounts.assignment import record_assignment
from accounts.models import AssignmentHistory
from forms_app.models import Record
from forms_app.views import Conflict
from planning.models import AnnualPlan, PlannedAction
from .models import ReportingWindow, EvaluationAssignment, Obligation, Extension, ExemptionRequest, GovernmentDecision, ActionAssessment
from .serializers import (WindowInput, WindowDeleteInput, AssignmentInput, BulkAssignmentInput, SupervisorGroupInput, DeliveryInput, EntryInput,
                          PrepareRecordInput, TransitionInput,
                          ExtensionInput, ExtensionDecisionInput, GovernmentInput, ActionAssessmentInput, ReportAccessInput,
                          ExemptionInput, ExemptionRequestInput, ExemptionDecisionInput, HistoricalAccessInput)
from .services import (monitoring, visible_obligations, reviewer_chain, create_review_steps, deadline, overdue, guard_new_work,
                       guard_version, guard_window, validate_report, transition, log_event, EDITABLE, submission_block_reason)
from .report_bridge import entries_from_record


def require_admin(user):
    if not user.is_superuser:
        raise PermissionDenied('Esta operación está reservada al Titular de Planeación.')


def parsed(serializer, data):
    obj = serializer(data=data)
    obj.is_valid(raise_exception=True)
    return obj.validated_data


def locked_item(user, pk):
    """Consultar alcance antes de bloquear, evitando filtrar identidad de terceros."""
    found = get_object_or_404(visible_obligations(user), pk=pk)
    window = ReportingWindow.objects.select_for_update().get(pk=found.window_id)
    item = Obligation.objects.select_for_update().get(pk=found.pk)
    item.window = window
    if item.plan_id:
        item.plan = AnnualPlan.objects.select_for_update().get(pk=item.plan_id)
    return item


def grant_exemption(item, actor, reason):
    """Congela una entrega nunca enviada sin atribuirle un cumplimiento ficticio."""
    if item.state != 'draft' or item.submitted_at:
        raise ValidationError('Solo se puede exentar una entrega pendiente que nunca se envió.')
    item.exemption_snapshot = {
        'title': 'PAT exento' if item.window.kind == 'pat' else 'Informe Trimestral exento',
        'owner_name': item.owner.get_full_name() or item.owner.username,
        'affiliation': item.owner.affiliation or (item.owner.department.name if item.owner.department_id else ''),
        'department': item.owner.department_text or item.department.name,
        'year': item.window.year, 'quarter': item.window.quarter,
    }
    item.state = 'exempt'
    item.entries = []
    item.exemption_reason = reason
    item.exempted_by = actor
    item.exempted_at = timezone.now()
    item.version += 1
    item.save()
    log_event(actor, 'exempted', item, reason, {
        'version': item.version, 'snapshot': item.exemption_snapshot,
        'exempted_at': item.exempted_at, 'exempted_by': actor.pk,
    })


def guard_delivery_capture(item, user):
    """An overdue report or a correction remains editable for regularization."""
    if item.state != 'correction' and not (item.window.kind == 'report' and timezone.now() > deadline(item)):
        guard_new_work(user)
        guard_window(item)


def accepted_realized(action):
    """Meses respaldados por informes trimestrales aceptados."""
    from planning.services import accepted_action_progress
    return Decimal(accepted_action_progress(action.plan).get(str(action.pk), {}).get('realized', 0))


def window_data(window):
    return {'id': window.id, 'label': str(window), 'kind': window.kind, 'year': window.year,
            'quarter': window.quarter, 'opens_at': window.opens_at, 'closes_at': window.closes_at,
            'evaluation_date': window.evaluation_date,
            'enabled': window.enabled, 'evaluation_open': window.evaluation_open, 'version': window.version}


def item_data(item, user):
    chain = item.reviewers()
    current_reviewer = item.current_reviewer() if item.state == 'boss' else None
    reviewer = item.owner_id != user.id and ((item.state == 'boss' and (current_reviewer and current_reviewer.pk == user.id or user.is_superuser)) or (item.state == 'planning' and monitoring(user)))
    approver = reviewer and (item.state == 'boss' or monitoring(user))
    history = list(item.events.select_related('actor').values(
        'action', 'note', 'created_at', 'actor__username', 'actor__role', 'actor__is_superuser', 'snapshot'))
    final_approval = next((event for event in history if event['action'] == 'approve'
                           and event['snapshot'].get('state') == 'accepted'), None) if item.state == 'accepted' else None
    approved_as = (final_approval['snapshot'].get('approved_as') or
                   ('superadmin' if final_approval['actor__is_superuser'] else
                    'auxiliar' if final_approval['actor__role'] == 'auxiliar' else None)) if final_approval else None
    sends = [{'at': h['snapshot'].get('submitted_at') or h['created_at'],
              'username': h['snapshot'].get('sender_username') or h['actor__username'],
              'name': h['snapshot'].get('sender_name') or h['actor__username'],
              'version': h['snapshot'].get('version')} for h in reversed(history) if h['action'] == 'submit']
    # Una correccion guardada no reemplaza lo efectivamente recibido por el jefe.
    last_send = next((h for h in history if h['action'] == 'submit'), None)
    received_entries = last_send['snapshot'].get('entries', []) if last_send else item.entries if item.submitted_at else []
    block_reason = submission_block_reason(item)
    return {'id': item.id, 'window': item.window_id,
            'label': (f'{item.exemption_snapshot.get("title")} {item.window.year}' +
                      (f' / T{item.window.quarter}' if item.window.quarter else '')) if item.state == 'exempt' and item.exemption_snapshot else str(item.window),
            'kind': item.window.kind,
            'year': item.window.year, 'quarter': item.window.quarter, 'owner': item.owner_id,
            'owner_name': item.owner.get_full_name() or item.owner.username,
            'department': item.department.name, 'supervisor': item.supervisor_id,
            'supervisor_name': item.supervisor.get_full_name() or item.supervisor.username,
            'reviewers': [person.get_full_name() or person.username for person in chain],
            'review_index': item.review_index,
            'current_reviewer_name': (current_reviewer.get_full_name() or current_reviewer.username) if current_reviewer else None,
            'plan': item.plan_id, 'plan_version': item.plan.version if item.plan_id else None,
            'source_record': item.source_record_id,
            'state': item.state, 'state_label': item.get_state_display(), 'version': item.version,
            'approved_by_role': {'superadmin': 'Titular de Planeación', 'auxiliar': 'Auxiliar de Planeación'}.get(approved_as),
            'entries': item.entries, 'submitted_at': item.submitted_at, 'late': item.late,
            'exemption_reason': item.exemption_reason, 'exemption_snapshot': item.exemption_snapshot, 'exempted_at': item.exempted_at,
            'exempted_by': item.exempted_by_id,
            'historical_access_until': item.historical_access_until,
            'historical_access_reason': item.historical_access_reason,
            'first_submitted_at': sends[0]['at'] if sends else item.submitted_at,
            'submissions': sends, 'government_candidate': any(e.get('government_candidate') for e in received_entries),
            'submission_block_reason': block_reason,
            'can_submit': item.owner_id == user.id and item.state in EDITABLE and not block_reason,
            'deadline': deadline(item), 'overdue': item.state in EDITABLE and timezone.now() > deadline(item),
            'can_edit': item.owner_id == user.id and item.state in EDITABLE, 'can_review': reviewer,
            'can_approve': approver,
            'plan_actions': [{'id': str(a.pk), 'number': a.number, 'description': a.description}
                             for a in item.plan.actions.filter(is_active=True)] if item.plan_id and item.window.kind == 'pat' and item.state != 'exempt' else [],
            'history': history}


class ControlViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = TransitionInput

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def list(self, request):
        """Lectura conjunta para panel y bandeja personal, sin valores simulados."""
        user = request.user
        obligations = list(visible_obligations(user))
        ids = [o.id for o in obligations]
        windows = ReportingWindow.objects.all() if monitoring(user) else ReportingWindow.objects.filter(obligations__id__in=ids).distinct()
        people = get_user_model().objects.filter(is_active=True) if monitoring(user) else get_user_model().objects.filter(pk=user.pk)
        people = list(people.select_related('department', 'immediate_supervisor'))
        people_data = UserSerializer(people, many=True).data
        if user.is_superuser:
            for person, person_data in zip(people, people_data):
                can_assign = (not person.is_superuser and person.role in {'trabajador', 'director'}
                              and bool(person.department_id and person.immediate_supervisor_id))
                if can_assign:
                    try:
                        reviewer_chain(person)
                    except (ModelValidationError, ValidationError):
                        can_assign = False
                person_data['can_assign'] = can_assign
        plans = AnnualPlan.objects.filter(owner=user).exclude(
            obligations__window__kind='pat', obligations__window__deleted_at__isnull=True,
            obligations__state='exempt').prefetch_related('actions__schedule')
        accepted_plan_ids = set(Obligation.objects.filter(owner=user, window__kind='pat', state='accepted').values_list('plan_id', flat=True))
        plan_choices = [{'id': p.id, 'year': p.year, 'version': p.version, 'name': p.responsible_name,
                         'accepted': p.id in accepted_plan_ids,
                         'actions': [{'id': a.id, 'description': a.description, 'unit': a.unit,
                                      'planned_quantity': len(a.schedule.all()), 'months': [m.month for m in a.schedule.all()]}
                                     for a in p.actions.all() if a.is_active]} for p in plans]
        extensions = list(Extension.objects.filter(obligation_id__in=ids).order_by('-id').values(
            'id', 'obligation', 'reason', 'requested_until', 'status', 'granted_until', 'decision_note', 'created_at'))
        exemptions = list(ExemptionRequest.objects.filter(obligation_id__in=ids).order_by('-id').values(
            'id', 'obligation', 'reason', 'status', 'decision_note', 'created_at', 'decided_at'))
        assignments = list(AssignmentHistory.objects.select_related('person', 'department', 'supervisor', 'actor')
                           .values('person_id', 'person__username', 'department__name', 'supervisor__username',
                                   'effective_from', 'effective_until', 'reason', 'actor__username')[:500]) if user.is_superuser else []
        government, action_metrics = [], []
        for item in obligations:
            if item.window.kind != 'report' or not item.submitted_at:
                continue
            last_send = item.events.filter(action='submit').first()
            entries = last_send.snapshot.get('entries', []) if last_send and item.state == 'correction' else item.entries
            for entry in entries:
                if entry.get('government_candidate'):
                    decision = item.government_decisions.filter(entry_id=entry['id'], version=item.version).first()
                    government.append({'obligation': item.id, 'version': item.version, 'entry_id': entry['id'],
                                       'owner': item.owner.username, 'department': item.department.name,
                                       'year': item.window.year, 'quarter': item.window.quarter,
                                       'state': item.state, 'state_label': item.get_state_display(),
                                       'submitted_at': item.submitted_at,
                                       'can_decide': user.is_superuser and item.state == 'accepted',
                                       **entry, 'decision': None if decision is None else decision.suitable,
                                       'decision_note': decision.reason if decision else ''})
        for item in obligations:
            if item.window.kind != 'pat' or item.state != 'accepted':
                continue
            for a in item.plan.actions.filter(is_active=True).select_related('assessment__actor').prefetch_related('schedule'):
                from planning.services import effective_planned_months
                planned = effective_planned_months(item.plan, a)
                realized = accepted_realized(a)
                percent = (Decimal(100) / planned * realized).quantize(Decimal('.01')) if planned else None
                assessment = getattr(a, 'assessment', None)
                action_metrics.append({'action': a.id, 'owner': item.owner.username, 'owner_id': item.owner_id,
                                       'owner_name': item.owner.get_full_name() or item.owner.username,
                                       'owner_role': item.owner.role, 'department': item.department.name,
                                       'year': item.window.year, 'description': a.description, 'unit': a.unit,
                                       'planned': planned, 'realized': realized, 'percentage': percent,
                                       'assessment': None if assessment is None else {
                                           'fulfilled': assessment.fulfilled, 'reason': assessment.reason,
                                           'version': assessment.version, 'actor': assessment.actor.username,
                                           'updated_at': assessment.updated_at,
                                           'stale': assessment.reviewed_realized != realized},
                                       'can_assess': user.is_superuser})
        evaluation_assignments = list(EvaluationAssignment.objects.values('window_id', 'owner_id')) if user.is_superuser else []
        return Response({'windows': [window_data(w) for w in windows], 'obligations': [item_data(o, user) for o in obligations],
                         'people': people_data, 'plans': plan_choices,
                         'assignments': assignments, 'evaluation_assignments': evaluation_assignments,
                         'extensions': extensions, 'exemptions': exemptions, 'government': government, 'action_metrics': action_metrics,
                         'blocked': bool(overdue(user)) and not user.is_superuser})

    @extend_schema(request=ActionAssessmentInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path=r'action-assessments/(?P<action_id>[0-9a-f-]+)')
    @transaction.atomic
    def assess_action(self, request, action_id=None):
        """Only the titular decides whether an annual PAT action counts as fulfilled."""
        require_admin(request.user)
        values = parsed(ActionAssessmentInput, request.data)
        reason = values['reason'].strip()
        if not reason:
            raise ValidationError('Escribe el fundamento del dictamen.')
        planned_action = get_object_or_404(PlannedAction.objects.select_for_update().select_related('plan'), pk=action_id, is_active=True)
        obligation = get_object_or_404(Obligation, plan=planned_action.plan, window__kind='pat', state='accepted')
        assessment = ActionAssessment.objects.select_for_update().filter(action=planned_action).first()
        if values['version'] != (assessment.version if assessment else 0):
            raise Conflict('El dictamen cambió. Recarga antes de volver a guardarlo.')
        realized = accepted_realized(planned_action)
        if assessment is None:
            assessment = ActionAssessment(action=planned_action, version=1)
        else:
            assessment.version += 1
        assessment.fulfilled = values['fulfilled']
        assessment.reason = reason
        assessment.reviewed_realized = realized
        assessment.actor = request.user
        assessment.save()
        log_event(request.user, 'action_assessed', obligation, reason, extra={
            'action_id': str(planned_action.pk), 'fulfilled': assessment.fulfilled,
            'realized': str(realized), 'version': assessment.version})
        return Response({'action': planned_action.pk, 'fulfilled': assessment.fulfilled,
                         'reason': reason, 'version': assessment.version, 'realized': realized})

    @extend_schema(request=ReportAccessInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path=r'report-access/(?P<user_id>\d+)')
    @transaction.atomic
    def report_access(self, request, user_id=None):
        """Interruptor individual auditable sin desactivar cuenta ni alterar plazos."""
        require_admin(request.user)
        values = parsed(ReportAccessInput, request.data)
        person = get_object_or_404(get_user_model().objects.select_for_update(), pk=user_id)
        if person.is_superuser:
            raise ValidationError('El control individual aplica a cuentas operativas, no al Titular de Planeación.')
        if person.report_access_version != values['version']:
            from forms_app.views import Conflict
            raise Conflict()
        before = person.report_submission_enabled
        person.report_submission_enabled = values['enabled']
        person.report_access_reason = values['reason']
        person.report_access_changed_at = timezone.now()
        person.report_access_version += 1
        person.save(update_fields=['report_submission_enabled', 'report_access_reason', 'report_access_changed_at', 'report_access_version'])
        log_event(request.user, 'report_access_changed', note=values['reason'], extra={
            'user': person.pk, 'username': person.username, 'before': before, 'enabled': values['enabled'],
            'version': person.report_access_version, 'changed_at': person.report_access_changed_at})
        return Response(UserSerializer(person).data)

    @extend_schema(request=WindowInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'])
    @transaction.atomic
    def windows(self, request):
        require_admin(request.user)
        values = parsed(WindowInput, request.data)
        pk, version = values.pop('id', None), values.pop('version', None)
        # Serializa altas del calendario sin convertir un conflicto unico en 500.
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        if pk:
            window = get_object_or_404(ReportingWindow.objects.select_for_update(), pk=pk)
            guard_version(window, version)
            if any(getattr(window, f) != values[f] for f in ['kind', 'year', 'quarter']):
                raise ValidationError('No cambies la identidad de un periodo existente.')
            for key, value in values.items():
                setattr(window, key, value)
            window.version += 1
            window.save()
        else:
            if ReportingWindow.objects.filter(kind=values['kind'], year=values['year'], quarter=values['quarter']).exists():
                raise ValidationError('Ya existe ese periodo.')
            window = ReportingWindow.objects.create(**values)
        log_event(request.user, 'window_saved', extra=window_data(window))
        return Response(window_data(window))

    @extend_schema(request=WindowDeleteInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path=r'windows/(?P<window_id>\d+)/delete')
    @transaction.atomic
    def delete_window(self, request, window_id=None):
        """Anula el calendario y sus pendientes sin perder expedientes ni auditoría."""
        require_admin(request.user)
        values = parsed(WindowDeleteInput, request.data)
        window = get_object_or_404(ReportingWindow.objects.select_for_update(), pk=window_id)
        guard_version(window, values['version'])
        obligations = Obligation.objects.filter(window=window).count()
        evaluations = EvaluationAssignment.objects.filter(window=window).count()
        if obligations + evaluations and not values['confirm_assigned']:
            raise ValidationError('Este periodo tiene entregas asignadas. Confirma que deseas anularlas antes de eliminarlo.')
        snapshot = window_data(window)
        window.deleted_at = timezone.now()
        window.version += 1
        window.save(update_fields=['deleted_at', 'version'])
        log_event(request.user, 'window_deleted', extra={**snapshot,
            'deleted_at': window.deleted_at, 'annulled_obligations': obligations,
            'annulled_evaluations': evaluations})
        return Response({'deleted': True, 'annulled_obligations': obligations,
                         'annulled_evaluations': evaluations})

    @extend_schema(request=BulkAssignmentInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path='assign-bulk')
    @transaction.atomic
    def assign_bulk(self, request):
        """Habilita las personas elegidas; la evaluación no crea una entrega revisable."""
        require_admin(request.user)
        values = parsed(BulkAssignmentInput, request.data)
        window = get_object_or_404(ReportingWindow.objects.select_for_update(), pk=values['window'])
        guard_version(window, values['version'])
        # Las relaciones opcionales usan LEFT JOIN; PostgreSQL solo puede bloquear la cuenta.
        owners = list(get_user_model().objects.select_for_update(of=('self',)).filter(pk__in=values['owners'])
                      .select_related('department', 'immediate_supervisor'))
        if len(owners) != len(values['owners']) or any(
            not owner.is_active or owner.is_superuser or owner.role not in {'trabajador', 'director'}
            for owner in owners
        ):
            raise ValidationError('Selecciona únicamente trabajadores o directores activos.')

        if window.kind == 'evaluation':
            existing = set(EvaluationAssignment.objects.filter(window=window, owner_id__in=values['owners'])
                           .values_list('owner_id', flat=True))
        else:
            existing = set(Obligation.objects.filter(window=window, owner_id__in=values['owners'])
                           .values_list('owner_id', flat=True))
        pending = [owner for owner in owners if owner.pk not in existing]
        invalid, routes = [], {}
        for owner in pending:
            if not owner.department_id or not owner.immediate_supervisor_id:
                invalid.append(owner.username)
                continue
            try:
                routes[owner.pk] = reviewer_chain(owner)
            except (ModelValidationError, ValidationError):
                invalid.append(owner.username)
        if invalid:
            raise ValidationError('Configura un área de adscripción y jefe inmediato válido para: ' + ', '.join(invalid))

        if not window.enabled:
            window.enabled = True
            window.version += 1
            window.save(update_fields=['enabled', 'version'])
            log_event(request.user, 'window_saved', extra=window_data(window))
        if window.kind == 'evaluation':
            for owner in pending:
                EvaluationAssignment.objects.create(window=window, owner=owner, assigned_by=request.user)
                log_event(request.user, 'evaluation_assigned', extra={'window': window.pk, 'owner': owner.pk})
            return Response({'window': window_data(window), 'created': len(pending),
                             'already_assigned': len(existing)})
        for owner in pending:
            item = Obligation.objects.create(window=window, owner=owner, department=owner.department,
                                             supervisor=owner.immediate_supervisor)
            create_review_steps(item, routes[owner.pk])
            log_event(request.user, 'assigned', item, extra={
                'supervisor': item.supervisor_id, 'reviewers': [person.pk for person in routes[owner.pk]],
                'window': window.pk, 'owner': owner.pk})
        return Response({'window': window_data(window), 'created': len(pending),
                         'already_assigned': len(existing)})

    @extend_schema(request=AssignmentInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'])
    @transaction.atomic
    def assign(self, request):
        require_admin(request.user)
        values = parsed(AssignmentInput, request.data)
        window = get_object_or_404(ReportingWindow.objects.select_for_update(), pk=values['window'])
        if window.kind == 'evaluation':
            raise ValidationError('Habilita la evaluación del PAT desde Calendario → Habilitar entregas.')
        owner = get_object_or_404(get_user_model().objects.select_related('immediate_supervisor', 'department'), pk=values['owner'], is_active=True)
        if not owner.immediate_supervisor_id:
            raise ValidationError('Configura el jefe inmediato predeterminado en Administración → Usuarios antes de asignar la entrega.')
        route = reviewer_chain(owner)
        # Copia el jefe vigente; cambios futuros de la cuenta no reasignan el historial.
        boss = owner.immediate_supervisor
        item, created = Obligation.objects.get_or_create(window=window, owner=owner, defaults={'department': owner.department, 'supervisor': boss})
        if not created:
            raise ValidationError('La persona ya tiene una obligación en ese periodo.')
        create_review_steps(item, route)
        log_event(request.user, 'assigned', item, extra={'supervisor': boss.pk,
                  'reviewers': [person.pk for person in route], 'window': window.pk, 'owner': owner.pk})
        return Response(item_data(item, request.user), status=201)

    @extend_schema(request=SupervisorGroupInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path='supervisor-group')
    @transaction.atomic
    def supervisor_group(self, request):
        """Asigna trabajadores activos del área y conserva jefes de entregas previas."""
        require_admin(request.user)
        values = parsed(SupervisorGroupInput, request.data)
        users = get_user_model().objects
        director = get_object_or_404(users.select_for_update(), pk=values['director'],
                                     role='director', is_active=True)
        if not director.department_id:
            raise ValidationError('El director debe tener un área de adscripción asignada.')
        workers = list(users.select_for_update().filter(role='trabajador', is_active=True,
                                                        department_id=director.department_id).order_by('pk'))
        current = {str(person.pk): person.immediate_supervisor_id for person in workers}
        if values['expected'] != current:
            from forms_app.views import Conflict
            raise Conflict('Las asignaciones cambiaron. Actualiza la lista antes de guardar.')
        selected = set(values['workers'])
        if len(selected) != len(values['workers']) or not selected.issubset({p.pk for p in workers}):
            raise ValidationError('Selecciona únicamente trabajadores activos del área del director, sin duplicados.')
        changes = []
        for person in workers:
            next_supervisor = director.pk if person.pk in selected else (
                None if person.immediate_supervisor_id == director.pk else person.immediate_supervisor_id
            )
            if person.immediate_supervisor_id != next_supervisor:
                changes.append({'worker': person.pk, 'before': person.immediate_supervisor_id,
                                'after': next_supervisor})
                person.immediate_supervisor_id = next_supervisor
                person.validate_immediate_supervisor()
                person.save(update_fields=['immediate_supervisor'])
                try:
                    record_assignment(person, person.department_id, changes[-1]['before'], request.user,
                                      values['effective_from'], values['reason'])
                except ModelValidationError as error:
                    raise ValidationError(error.messages) from error
        if changes:
            log_event(request.user, 'supervisor_group_changed', extra={
                'director': director.pk, 'department': str(director.department_id), 'changes': changes,
                'effective_from': values['effective_from'], 'reason': values['reason'],
            })
        return Response({'director': director.pk, 'workers': sorted(selected), 'changed': len(changes)})

    @extend_schema(request=DeliveryInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path=r'deliveries/(?P<item_id>\d+)')
    @transaction.atomic
    def delivery(self, request, item_id=None):
        values = parsed(DeliveryInput, request.data)
        item = locked_item(request.user, item_id)
        guard_version(item, values['version'])
        if item.owner_id != request.user.pk or item.state not in EDITABLE:
            raise PermissionDenied('Solo quien elabora puede guardar su entrega editable.')
        if item.window.kind == 'report' and item.source_record_id:
            raise ValidationError('Esta entrega se captura en el informe DP-RG.02 vinculado. Corrige ese informe y prepara de nuevo el envío.')
        guard_delivery_capture(item, request.user)
        plan = get_object_or_404(AnnualPlan.objects.select_for_update(), pk=values['plan'], owner=request.user, year=item.window.year)
        guard_version(plan, values['plan_version'])
        if plan.department_id != item.department_id:
            raise ValidationError('El PAT debe pertenecer al área de la obligación.')
        if item.window.kind == 'report':
            item.entries = validate_report(item, plan, values.get('entries', []))
        elif values.get('entries'):
            raise ValidationError('Un PAT no acepta avances trimestrales.')
        item.plan = plan
        item.version += 1
        item.save()
        log_event(request.user, 'saved', item)
        return Response(item_data(item, request.user))

    @extend_schema(request=PrepareRecordInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path=r'prepare-record/(?P<record_id>[0-9a-f-]+)')
    @transaction.atomic
    def prepare_record(self, request, record_id=None):
        """Copy a saved DP-RG.02 into its assigned delivery, preserving the source."""
        values = parsed(PrepareRecordInput, request.data)
        reference = get_object_or_404(Record.objects.filter(owner=request.user, form_id='informe-trimestral'), pk=record_id)
        assigned = get_object_or_404(Obligation, owner=request.user, window__kind='report',
                                     window__year=reference.year, window__quarter=reference.period)
        item = locked_item(request.user, assigned.pk)
        guard_version(item, values['obligation_version'])
        if item.state not in EDITABLE:
            raise PermissionDenied('La entrega está en revisión o aceptada; espera una devolución para corregirla.')
        reason = submission_block_reason(item)
        if reason:
            raise PermissionDenied(reason)
        guard_delivery_capture(item, request.user)
        record = Record.objects.select_for_update().select_related('form').get(pk=reference.pk)
        if record.version != values['record_version']:
            raise Conflict('El informe cambió. Recarga su versión antes de prepararlo.')
        if record.schema_version != record.form.schema_version:
            raise ValidationError('El contrato del informe cambió; actualiza el borrador antes de presentarlo.')
        if record.department_id != item.department_id:
            raise ValidationError('El informe pertenece a otra área de adscripción.')
        if item.submitted_at and item.source_record_id != record.pk:
            raise ValidationError('La entrega ya fue enviada desde otro registro. Conserva su origen para corregirla.')
        missing_signatures = [label for key, label in [
            ('prepared_by', 'nombre de quien elaboró'), ('report_date', 'fecha de elaboración'),
            ('approved_by', 'nombre del jefe inmediato')] if not record.data.get(key)]
        if missing_signatures:
            raise ValidationError('No se puede preparar el informe: falta ' + ', '.join(missing_signatures) +
                                  '. Pide al Titular de Planeación que configure el perfil y vuelve a guardar.')
        pat_id = record.data.get('pat_plan_id')
        if not pat_id and not Obligation.objects.filter(owner=request.user, window__kind='pat',
                                                        window__year=item.window.year, state='exempt').exists():
            raise ValidationError('Selecciona y guarda el PAT de origen en el informe.')
        plan = get_object_or_404(AnnualPlan.objects.select_for_update(), pk=pat_id,
                                 owner=request.user, department=item.department, year=item.window.year) if pat_id else None
        if item.submitted_at and item.plan_id != (plan.pk if plan else None):
            raise ValidationError('Un informe enviado no puede cambiar de PAT de origen.')
        entries = EntryInput(data=entries_from_record(record), many=True)
        entries.is_valid(raise_exception=True)
        item.entries = validate_report(item, plan, entries.validated_data,
                                       monthly=record.data.get('reporting_mode') == 'monthly')
        item.plan = plan
        item.source_record = record
        item.version += 1
        item.save()
        log_event(request.user, 'saved', item, extra={
            'version': item.version, 'record_id': str(record.pk), 'record_version': record.version,
            'plan_id': str(plan.pk) if plan else None, 'entries': item.entries,
        })
        return Response(item_data(item, request.user))

    @extend_schema(request=TransitionInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path=r'transitions/(?P<item_id>\d+)')
    @transaction.atomic
    def change_state(self, request, item_id=None):
        values = parsed(TransitionInput, request.data)
        item = locked_item(request.user, item_id)
        guard_version(item, values['version'])
        transition(item, request.user, values['action'], values['note'], values['issues'])
        return Response(item_data(item, request.user))

    @extend_schema(request=ExemptionInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path=r'exemptions/(?P<item_id>\d+)')
    @transaction.atomic
    def exemption(self, request, item_id=None):
        """Compatibilidad con decisiones históricas del titular."""
        require_admin(request.user)
        values = parsed(ExemptionInput, request.data)
        item = locked_item(request.user, item_id)
        guard_version(item, values['version'])
        if item.submitted_at:
            raise ValidationError('Solo puede exentarse una entrega que nunca se envió.')
        if values['revoke']:
            if item.state != 'exempt':
                raise ValidationError('La entrega no tiene una exención vigente.')
            item.state = 'draft'
            action = 'exemption_revoked'
        else:
            grant_exemption(item, request.user, values['reason'])
            return Response(item_data(item, request.user))
        item.version += 1
        item.save()
        log_event(request.user, action, item, values['reason'], {
            'version': item.version, 'state': item.state, 'exemption_reason': item.exemption_reason,
            'exempted_at': item.exempted_at, 'exempted_by': item.exempted_by_id,
        })
        return Response(item_data(item, request.user))

    @extend_schema(request=ExemptionRequestInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path='exemption-requests')
    @transaction.atomic
    def request_exemption(self, request):
        values = parsed(ExemptionRequestInput, request.data)
        item = locked_item(request.user, values['obligation'])
        if item.owner_id != request.user.pk or item.state != 'draft' or item.submitted_at:
            raise PermissionDenied('Solicita la exención de una entrega propia pendiente y nunca enviada.')
        if item.exemption_requests.filter(status='pending').exists():
            raise ValidationError('Ya tienes una solicitud de exención pendiente para esta entrega.')
        application = ExemptionRequest.objects.create(obligation=item, reason=values['reason'])
        log_event(request.user, 'exemption_requested', item, values['reason'], {'request': application.pk})
        return Response({'id': application.pk, 'status': application.status}, status=201)

    @extend_schema(request=ExemptionDecisionInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path=r'exemption-requests/(?P<request_id>\d+)/decide')
    @transaction.atomic
    def decide_exemption(self, request, request_id=None):
        require_admin(request.user)
        values = parsed(ExemptionDecisionInput, request.data)
        initial = get_object_or_404(ExemptionRequest, pk=request_id)
        item = locked_item(request.user, initial.obligation_id)
        application = ExemptionRequest.objects.select_for_update().get(pk=initial.pk)
        if application.status != 'pending':
            raise ValidationError('La solicitud ya fue resuelta.')
        if values['granted']:
            grant_exemption(item, request.user, application.reason)
        application.status = 'granted' if values['granted'] else 'denied'
        application.decision_note = values['note']
        application.decided_by = request.user
        application.decided_at = timezone.now()
        application.save()
        log_event(request.user, 'exemption_decided', item, values['note'],
                  {'request': application.pk, 'status': application.status, 'version': item.version})
        return Response({'id': application.pk, 'status': application.status})

    @extend_schema(request=HistoricalAccessInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path=r'historical-access/(?P<item_id>\d+)')
    @transaction.atomic
    def historical_access(self, request, item_id=None):
        """Reabre a una persona sin cambiar el calendario de los demás."""
        require_admin(request.user)
        values = parsed(HistoricalAccessInput, request.data)
        item = locked_item(request.user, item_id)
        guard_version(item, values['version'])
        if item.window.kind != 'report' or item.window.year >= timezone.localdate().year or item.state not in EDITABLE:
            raise ValidationError('Solo se reabre un informe pendiente de un ejercicio anterior.')
        until = values['until']
        if until and until <= timezone.now():
            raise ValidationError('La fecha límite de reapertura debe ser futura.')
        item.historical_access_until = until
        item.historical_access_reason = values['reason']
        item.historical_access_by = request.user
        item.version += 1
        item.save()
        log_event(request.user, 'historical_access_changed', item, values['reason'], {
            'version': item.version, 'until': until, 'owner': item.owner_id,
        })
        return Response(item_data(item, request.user))

    @extend_schema(request=ExtensionInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'])
    @transaction.atomic
    def extensions(self, request):
        values = parsed(ExtensionInput, request.data)
        item = locked_item(request.user, values['obligation'])
        if item.owner_id != request.user.pk or item.state not in EDITABLE:
            raise PermissionDenied('Solicita prórroga para una entrega propia pendiente.')
        if values['requested_until'] <= max(timezone.now(), deadline(item)):
            raise ValidationError('La fecha solicitada debe ampliar el plazo vigente y ser futura.')
        if item.extensions.filter(status='pending').exists():
            raise ValidationError('Ya tienes una solicitud pendiente para esta entrega.')
        extension = Extension.objects.create(
            obligation=item, reason=values['reason'], requested_until=values['requested_until'])
        log_event(request.user, 'extension_requested', item, values['reason'], {'extension': extension.pk, 'requested_until': extension.requested_until})
        return Response({'id': extension.pk}, status=201)

    @extend_schema(request=ExtensionDecisionInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path=r'extensions/(?P<extension_id>\d+)/decide')
    @transaction.atomic
    def decide_extension(self, request, extension_id=None):
        require_admin(request.user)
        values = parsed(ExtensionDecisionInput, request.data)
        initial = get_object_or_404(Extension, pk=extension_id)
        item = locked_item(request.user, initial.obligation_id)
        extension = Extension.objects.select_for_update().get(pk=initial.pk)
        if extension.status != 'pending':
            raise ValidationError('La solicitud ya fue resuelta.')
        if values['granted'] and (not values['until'] or values['until'] <= max(timezone.now(), deadline(item))):
            raise ValidationError('La prórroga debe ampliar el plazo vigente y ser futura.')
        extension.status = 'granted' if values['granted'] else 'denied'
        extension.granted_until = values['until'] if values['granted'] else None
        extension.decision_note, extension.decided_by, extension.decided_at = values['note'], request.user, timezone.now()
        extension.save()
        log_event(request.user, 'extension_decided', item, values['note'], {'extension': extension.pk, 'status': extension.status, 'until': extension.granted_until})
        return Response({'id': extension.pk, 'status': extension.status})

    @extend_schema(request=GovernmentInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'])
    @transaction.atomic
    def government(self, request):
        require_admin(request.user)
        values = parsed(GovernmentInput, request.data)
        item = locked_item(request.user, values['obligation'])
        guard_version(item, values['version'])
        entry_id = str(values['entry_id'])
        if item.state != 'accepted' or item.window.kind != 'report' or not any(e['id'] == entry_id and e['government_candidate'] for e in item.entries):
            raise ValidationError('Solo se dictaminan propuestas de informes aceptados.')
        decision = GovernmentDecision.objects.create(obligation=item, entry_id=entry_id, version=item.version,
                    suitable=values['suitable'], reason=values['reason'], actor=request.user)
        log_event(request.user, 'government_decided', item, values['reason'], {'entry': entry_id, 'suitable': decision.suitable})
        return Response({'id': decision.pk})
