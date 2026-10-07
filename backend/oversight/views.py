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
from planning.models import AnnualPlan
from .models import ReportingWindow, Obligation, Extension, GovernmentDecision
from .serializers import (WindowInput, AssignmentInput, SupervisorGroupInput, DeliveryInput, TransitionInput,
                          ExtensionInput, ExtensionDecisionInput, GovernmentInput, ReportAccessInput)
from .services import (monitoring, visible_obligations, deadline, overdue, guard_new_work,
                       guard_version, guard_window, validate_report, transition, log_event, EDITABLE, submission_block_reason)


def require_admin(user):
    if not user.is_superuser:
        raise PermissionDenied('Esta operación está reservada al Superadmin.')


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


def window_data(window):
    return {'id': window.id, 'label': str(window), 'kind': window.kind, 'year': window.year,
            'quarter': window.quarter, 'opens_at': window.opens_at, 'closes_at': window.closes_at,
            'evaluation_date': window.evaluation_date, 'report_max_days': window.report_max_days,
            'enabled': window.enabled, 'version': window.version}


def assign_pat_workers(window, actor):
    """Al habilitar un PAT, fija el jefe vigente de cada trabajador una sola vez."""
    users = get_user_model().objects
    workers = list(users.filter(role='trabajador', is_active=True).select_related(
        'department', 'immediate_supervisor').order_by('pk'))
    existing = set(Obligation.objects.filter(window=window).values_list('owner_id', flat=True))
    pending = [worker for worker in workers if worker.pk not in existing]
    missing = []
    for worker in pending:
        if not worker.department_id or not worker.immediate_supervisor_id:
            missing.append(worker.username)
            continue
        try:
            worker.validate_immediate_supervisor()
        except ModelValidationError:
            missing.append(worker.username)
    if missing:
        raise ValidationError('Antes de habilitar el PAT, asigna departamento y jefe inmediato válido a: ' + ', '.join(missing))
    for worker in pending:
        item = Obligation.objects.create(window=window, owner=worker, department=worker.department,
                                         supervisor=worker.immediate_supervisor)
        log_event(actor, 'assigned', item, extra={
            'supervisor': item.supervisor_id, 'window': window.pk, 'owner': worker.pk})


def item_data(item, user):
    reviewer = item.owner_id != user.id and ((item.state == 'boss' and (item.supervisor_id == user.id or user.is_superuser)) or (item.state == 'planning' and user.is_superuser))
    history = list(item.events.select_related('actor').values('action', 'note', 'created_at', 'actor__username', 'snapshot'))
    sends = [{'at': h['snapshot'].get('submitted_at') or h['created_at'],
              'username': h['snapshot'].get('sender_username') or h['actor__username'],
              'name': h['snapshot'].get('sender_name') or h['actor__username'],
              'version': h['snapshot'].get('version')} for h in reversed(history) if h['action'] == 'submit']
    # Una correccion guardada no reemplaza lo efectivamente recibido por el jefe.
    last_send = next((h for h in history if h['action'] == 'submit'), None)
    received_entries = last_send['snapshot'].get('entries', []) if last_send else item.entries if item.submitted_at else []
    block_reason = submission_block_reason(item)
    return {'id': item.id, 'window': item.window_id, 'label': str(item.window), 'kind': item.window.kind,
            'year': item.window.year, 'quarter': item.window.quarter, 'owner': item.owner_id,
            'owner_name': item.owner.get_full_name() or item.owner.username,
            'department': item.department.name, 'supervisor': item.supervisor_id,
            'supervisor_name': item.supervisor.get_full_name() or item.supervisor.username,
            'plan': item.plan_id, 'plan_version': item.plan.version if item.plan_id else None,
            'state': item.state, 'state_label': item.get_state_display(), 'version': item.version,
            'entries': item.entries, 'submitted_at': item.submitted_at, 'late': item.late,
            'first_submitted_at': sends[0]['at'] if sends else item.submitted_at,
            'submissions': sends, 'government_candidate': any(e.get('government_candidate') for e in received_entries),
            'submission_block_reason': block_reason,
            'can_submit': item.owner_id == user.id and item.state in EDITABLE and not block_reason,
            'deadline': deadline(item), 'overdue': item.state in EDITABLE and timezone.now() > deadline(item),
            'can_edit': item.owner_id == user.id and item.state in EDITABLE, 'can_review': reviewer,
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
        people = people.select_related('department', 'immediate_supervisor')
        plans = AnnualPlan.objects.filter(owner=user).prefetch_related('actions__schedule')
        accepted_plan_ids = set(Obligation.objects.filter(owner=user, window__kind='pat', state='accepted').values_list('plan_id', flat=True))
        plan_choices = [{'id': p.id, 'year': p.year, 'version': p.version, 'name': p.responsible_name,
                         'accepted': p.id in accepted_plan_ids,
                         'actions': [{'id': a.id, 'description': a.description, 'unit': a.unit,
                                      'planned_quantity': a.planned_quantity, 'months': [m.month for m in a.schedule.all()]}
                                     for a in p.actions.all() if a.is_active]} for p in plans]
        extensions = list(Extension.objects.filter(obligation_id__in=ids).order_by('-id').values(
            'id', 'obligation', 'reason', 'requested_until', 'status', 'granted_until', 'decision_note', 'created_at'))
        government, action_metrics = [], []
        # No se suma ni promedia porcentajes de unidades diferentes. Los avances
        # son incrementales y solo cuentan informes aceptados del mismo PAT.
        totals = {}
        for item in obligations:
            if item.window.kind != 'report' or not item.submitted_at:
                continue
            last_send = item.events.filter(action='submit').first()
            entries = last_send.snapshot.get('entries', []) if last_send and item.state == 'correction' else item.entries
            for entry in entries:
                if entry.get('action') and item.state == 'accepted':
                    key = (str(item.plan_id), entry['action'])
                    totals[key] = totals.get(key, Decimal('0')) + Decimal(entry['realized'])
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
            for a in item.plan.actions.filter(is_active=True):
                realized = totals.get((str(item.plan_id), str(a.id)), Decimal('0'))
                percent = (realized / a.planned_quantity * 100).quantize(Decimal('.01')) if a.planned_quantity else None
                action_metrics.append({'owner': item.owner.username, 'department': item.department.name,
                                       'year': item.window.year, 'description': a.description, 'unit': a.unit,
                                       'planned': a.planned_quantity, 'realized': realized, 'percentage': percent})
        return Response({'windows': [window_data(w) for w in windows], 'obligations': [item_data(o, user) for o in obligations],
                         'people': UserSerializer(people, many=True).data, 'plans': plan_choices,
                         'extensions': extensions, 'government': government, 'action_metrics': action_metrics,
                         'blocked': bool(overdue(user)) and not user.is_superuser})

    @extend_schema(request=ReportAccessInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path=r'report-access/(?P<user_id>\d+)')
    @transaction.atomic
    def report_access(self, request, user_id=None):
        """Interruptor individual auditable sin desactivar cuenta ni alterar plazos."""
        require_admin(request.user)
        values = parsed(ReportAccessInput, request.data)
        person = get_object_or_404(get_user_model().objects.select_for_update(), pk=user_id)
        if person.is_superuser:
            raise ValidationError('El control individual aplica a cuentas operativas, no al Superadmin.')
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
                raise ValidationError('Ya existe ese periodo. Edítalo en el listado.')
            window = ReportingWindow.objects.create(**values)
        if window.kind == ReportingWindow.Kind.PAT and window.enabled:
            assign_pat_workers(window, request.user)
        log_event(request.user, 'window_saved', extra=window_data(window))
        return Response(window_data(window))

    @extend_schema(request=AssignmentInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'])
    @transaction.atomic
    def assign(self, request):
        require_admin(request.user)
        values = parsed(AssignmentInput, request.data)
        window = get_object_or_404(ReportingWindow.objects.select_for_update(), pk=values['window'])
        owner = get_object_or_404(get_user_model().objects.select_related('immediate_supervisor', 'department'), pk=values['owner'], is_active=True)
        if not owner.immediate_supervisor_id:
            raise ValidationError('Configura el jefe inmediato predeterminado en Administración → Usuarios antes de asignar la entrega.')
        try:
            owner.validate_immediate_supervisor()
        except ModelValidationError as error:
            raise ValidationError(error.message_dict) from error
        # Copia el jefe vigente; cambios futuros de la cuenta no reasignan el historial.
        boss = owner.immediate_supervisor
        item, created = Obligation.objects.get_or_create(window=window, owner=owner, defaults={'department': owner.department, 'supervisor': boss})
        if not created:
            raise ValidationError('La persona ya tiene una obligación en ese periodo.')
        log_event(request.user, 'assigned', item, extra={'supervisor': boss.pk, 'window': window.pk, 'owner': owner.pk})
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
            raise ValidationError('El director debe tener un departamento asignado.')
        workers = list(users.select_for_update().filter(role='trabajador', is_active=True,
                                                        department_id=director.department_id).order_by('pk'))
        current = {str(person.pk): person.immediate_supervisor_id for person in workers}
        if values['expected'] != current:
            from forms_app.views import Conflict
            raise Conflict('Las asignaciones cambiaron. Actualiza la lista antes de guardar.')
        selected = set(values['workers'])
        if len(selected) != len(values['workers']) or not selected.issubset({p.pk for p in workers}):
            raise ValidationError('Selecciona únicamente trabajadores activos del departamento del director, sin duplicados.')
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
        if changes:
            log_event(request.user, 'supervisor_group_changed', extra={
                'director': director.pk, 'department': str(director.department_id), 'changes': changes,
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
        if item.state != 'correction' and not (item.window.kind == 'report' and timezone.now() > deadline(item)):
            guard_new_work(request.user)
            guard_window(item)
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

    @extend_schema(request=TransitionInput, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path=r'transitions/(?P<item_id>\d+)')
    @transaction.atomic
    def change_state(self, request, item_id=None):
        values = parsed(TransitionInput, request.data)
        item = locked_item(request.user, item_id)
        guard_version(item, values['version'])
        transition(item, request.user, values['action'], values['note'])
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
