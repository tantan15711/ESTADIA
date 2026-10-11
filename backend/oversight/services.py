"""Reglas institucionales compartidas por API y capturas existentes.

Se bloquea por obligaciones explicitamente asignadas, nunca por inferir que todos
los usuarios deben entregar todos los formatos. Todos los cambios de flujo usan
version y bloqueos en PostgreSQL; la interfaz no es una frontera de seguridad.
"""
import json
from datetime import date
from decimal import Decimal
from django.core.serializers.json import DjangoJSONEncoder
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q, Max
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from forms_app.views import Conflict
from .models import Obligation, WorkflowEvent


EDITABLE = {'draft', 'correction'}


def monitoring(user):
    return user.is_superuser or (user.role == 'auxiliar' and user.planning_access)


def visible_obligations(user):
    qs = Obligation.objects.select_related('window', 'owner', 'department', 'supervisor', 'plan')
    if monitoring(user):
        return qs
    return qs.filter(Q(owner=user) | Q(supervisor=user))


def deadline(item):
    extended = item.extensions.filter(status='granted').aggregate(value=Max('granted_until'))['value']
    return max(item.window.closes_at, extended) if extended else item.window.closes_at


def overdue(user):
    """Una entrega en revision ya regulariza el pendiente; devolucion vuelve a exigirlo."""
    now = timezone.now()
    return [o for o in Obligation.objects.filter(owner=user, window__kind='report', state__in=EDITABLE).select_related('window')
            if now > deadline(o)]


def guard_new_work(user):
    if not user.is_superuser and overdue(user):
        raise PermissionDenied('Tienes informes vencidos. Entrégalos, corrige devoluciones o solicita una prórroga antes de iniciar trabajo nuevo.')


def guard_plan_edit(plan, user):
    """Llamar con el PAT bloqueado; evita cambiar lo que esta en revision/aceptado."""
    linked = plan.obligations.filter(window__kind='pat').select_related('window').first()
    if linked and linked.state not in EDITABLE:
        raise PermissionDenied('El PAT está en revisión o aceptado. Debe devolverse para corregirlo.')
    if linked and linked.state == 'correction':
        return
    guard_new_work(user)
    if linked:
        guard_window(linked)


def guard_window(item):
    now = timezone.now()
    if not item.window.enabled or now < item.window.opens_at or now > deadline(item):
        raise PermissionDenied('Periodo cerrado. Solicita una prórroga o la habilitación al Superadmin.')


def submission_block_reason(item):
    """Un cierre manual tiene prioridad incluso ante correcciones o regularizacion.

    Este permiso no impide guardar contenido, consultar o pedir prorroga.
    Habilitar a una persona tampoco reabre un calendario deshabilitado.
    """
    if item.window.kind == 'report' and not item.owner.report_submission_enabled:
        return 'El superadministrador deshabilitó tus envíos de informes. Solicita su habilitación.'
    if not item.window.enabled:
        return 'El superadministrador deshabilitó los envíos de este periodo.'
    return ''


def guard_version(item, version):
    if item.version != version:
        raise Conflict()


def log_event(actor, action, item=None, note='', extra=None):
    snapshot = extra if extra is not None else ({
        'version': item.version, 'state': item.state, 'plan': item.plan_id,
        'entries': item.entries, 'submitted_at': item.submitted_at, 'late': item.late,
    } if item else {})
    WorkflowEvent.objects.create(actor=actor, obligation=item, action=action, note=note,
                                 snapshot=json.loads(json.dumps(snapshot, cls=DjangoJSONEncoder)))


def validate_report(item, plan, entries):
    """Exige cubrir lo programado y admite recuperaciones de otros trimestres.

    Las cantidades son incrementales del trimestre. Una accion solo aparece una
    vez por informe. El porcentaje anual sumara solo informes aceptados.
    """
    if not Obligation.objects.filter(owner=item.owner, window__kind='pat', window__year=item.window.year,
                                     plan=plan, state='accepted').exists():
        raise ValidationError('El informe requiere el PAT aceptado de la misma persona y ejercicio.')
    actions = {str(a.id): a for a in plan.actions.filter(is_active=True).prefetch_related('schedule')}
    months = range(item.window.quarter * 3 - 2, item.window.quarter * 3 + 1)
    required = {key for key, a in actions.items() if any(m.month in months for m in a.schedule.all())}
    seen, keys = set(), set()
    today = timezone.localdate()
    for entry in entries:
        key, action_id = str(entry['id']), str(entry['action']) if entry['action'] else None
        if key in keys:
            raise ValidationError('Identificador de renglón repetido.')
        keys.add(key)
        if action_id:
            if action_id not in actions or action_id in seen:
                raise ValidationError('Acción ajena, archivada o repetida en el informe.')
            seen.add(action_id)
            # El texto institucional proviene del PAT aceptado, no de una copia editable.
            entry['description'], entry['unit'] = actions[action_id].description, actions[action_id].unit
        performed = entry['performed_on']
        if entry['realized'] > 0 and not performed:
            raise ValidationError('Indica cuándo se realizó cada actividad con avance.')
        if performed and (performed > today or performed.year != item.window.year or (performed.month - 1) // 3 + 1 != item.window.quarter):
            raise ValidationError('La fecha real debe pertenecer al trimestre reportado y no ser futura.')
        if entry['realized'] == 0 and not entry['explanation'].strip():
            raise ValidationError('Explica por qué no se realizó la actividad.')
    if not required.issubset(seen):
        raise ValidationError('Debes informar todas las acciones programadas para el trimestre, aun con realizado cero.')
    if not entries:
        raise ValidationError('Agrega al menos una actividad al informe.')
    return json.loads(json.dumps(entries, cls=DjangoJSONEncoder))


@transaction.atomic
def submit_saved_plan(plan, user, version):
    """Vincula y envía un PAT guardado desde su editor, en una sola transacción.

    El periodo PAT habilitado debe haber creado la entrega y fijado su jefe. No creamos obligaciones
    ni sustituimos otro PAT vinculado. El orden periodo -> obligación -> PAT
    coincide con el panel institucional; la versión impide enviar una edición
    distinta de la que está viendo el trabajador. transition conserva todas las
    reglas de fechas, correcciones, pendientes y auditoría del flujo existente.
    """
    from planning.models import AnnualPlan
    from .models import ReportingWindow

    if plan.owner_id != user.pk:
        raise PermissionDenied('Solo quien elabora puede enviar su PAT.')
    assigned = Obligation.objects.filter(owner=user, window__kind='pat', window__year=plan.year).first()
    if assigned is None:
        raise ValidationError('No tienes una entrega PAT para este ejercicio. Pide al Superadmin que habilite o vuelva a guardar el periodo y revise tu jefe inmediato.')
    window = ReportingWindow.objects.select_for_update().get(pk=assigned.window_id)
    item = Obligation.objects.select_for_update().get(pk=assigned.pk)
    item.window = window
    current = AnnualPlan.objects.select_for_update().get(pk=plan.pk)
    guard_version(current, version)
    if current.owner_id != user.pk or current.year != window.year or current.department_id != item.department_id:
        raise ValidationError('El PAT debe corresponder al responsable, ejercicio y departamento de la entrega asignada.')
    if item.plan_id and item.plan_id != current.pk:
        raise ValidationError('Esta entrega ya tiene otro PAT vinculado. Revísalo en Entregas antes de enviar.')
    if not item.supervisor.is_active or item.supervisor_id == user.pk:
        raise ValidationError('Solicita a Planeación un jefe inmediato activo y distinto de quien elabora.')
    item.plan = current
    transition(item, user, 'submit', '')
    return current


def transition(item, user, action, note):
    """El llamador mantiene bloqueados periodo, obligacion y PAT, en ese orden."""
    if action == 'submit':
        if item.owner_id != user.id or item.state not in EDITABLE:
            raise PermissionDenied('Solo quien elabora puede enviar su captura editable.')
        # Mismo bloqueo que el interruptor individual: no se usa una copia vieja
        # de request.user cuando una deshabilitacion compite con este envio.
        owners = get_user_model().objects
        if item.window.kind == 'report' and not user.is_superuser:
            owners = owners.select_for_update()
        item.owner = owners.get(pk=user.pk)
        reason = submission_block_reason(item)
        if reason:
            raise PermissionDenied(reason)
        if not item.plan_id:
            raise ValidationError('Guarda primero el PAT o el informe vinculado.')
        corrections = item.state == 'correction'
        pending = overdue(user)
        own_pending = any(o.pk == item.pk for o in pending)
        if not corrections and not own_pending:
            guard_new_work(user)
        # Los informes vencidos pueden regularizarse y quedan marcados tardios.
        # El PAT tardio necesita prorroga, excepto correcciones solicitadas.
        if not corrections and not (item.window.kind == 'report' and own_pending):
            guard_window(item)
        if item.window.kind == 'pat':
            actions = list(item.plan.actions.filter(is_active=True).prefetch_related('schedule'))
            if not actions or any(not a.description.strip() or not a.unit.strip() or a.planned_quantity is None or not a.schedule.exists() for a in actions):
                raise ValidationError('El PAT necesita acciones con descripción, unidad, meta y meses antes de enviarse.')
        else:
            # Revalidar fechas y cobertura al enviar, no solo al guardar.
            from .serializers import EntryInput
            content = EntryInput(data=item.entries, many=True)
            content.is_valid(raise_exception=True)
            validate_report(item, item.plan, content.validated_data)
        now = timezone.now()
        activity_late = any(e.get('performed_on') and (timezone.localdate() - date.fromisoformat(e['performed_on'])).days > item.window.report_max_days for e in item.entries)
        item.late = item.late or now > deadline(item) or activity_late
        item.submitted_at = now
        item.state = 'boss'
    elif action in {'approve', 'return'}:
        allowed = (item.state == 'boss' and (item.supervisor_id == user.id or user.is_superuser)) or (item.state == 'planning' and user.is_superuser)
        if not allowed or item.owner_id == user.id:
            raise PermissionDenied('No te corresponde revisar esta entrega o intentas revisar la propia.')
        if action == 'return':
            if not note.strip():
                raise ValidationError('Escribe el motivo de la devolución.')
            item.state = 'correction'
        else:
            item.state = 'planning' if item.state == 'boss' else 'accepted'
    elif action == 'reopen':
        if not user.is_superuser or item.state != 'accepted' or not note.strip():
            raise PermissionDenied('Solo el Superadmin puede reabrir un documento aceptado, indicando motivo.')
        if item.window.kind == 'pat' and Obligation.objects.filter(plan=item.plan, window__kind='report').exclude(state='draft').exists():
            raise ValidationError('Hay informes vinculados: no se puede reescribir su PAT base.')
        item.state = 'correction'
    item.version += 1
    item.save()
    # Guardar campos del PAT sin depender de request o campos derivados de permisos.
    extra = {'version': item.version, 'state': item.state, 'entries': item.entries, 'plan_id': str(item.plan_id), 'plan_version': item.plan.version,
             'submitted_at': item.submitted_at, 'late': item.late}
    if action == 'submit':
        extra.update(submitted_by=user.pk, sender_username=user.username,
                     sender_name=user.get_full_name() or user.username, deadline_at_submission=deadline(item))
    if item.window.kind == 'pat':
        extra['plan'] = {'year': item.plan.year, 'responsible_name': item.plan.responsible_name,
                         'affiliation': item.plan.affiliation, 'responsible_position': item.plan.responsible_position,
                         'supervisor_name': item.plan.supervisor_name, 'supervisor_position': item.plan.supervisor_position,
                         'planning_director_name': item.plan.planning_director_name,
                         'evaluation_achievements': item.plan.evaluation_achievements,
                         'evaluation_causes': item.plan.evaluation_causes, 'next_year_decisions': item.plan.next_year_decisions,
                         'actions': [dict(id=a.id, number=a.number, description=a.description, unit=a.unit,
                                          planned_quantity=a.planned_quantity, is_active=a.is_active,
                                          pide=a.pide_id, cacei=a.cacei_id, seaes=a.seaes_id,
                                          months=list(a.schedule.values_list('month', flat=True))) for a in item.plan.actions.all()]}
    log_event(user, action, item, note, extra)
