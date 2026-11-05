"""Reglas institucionales compartidas por API y capturas existentes.

Se bloquea por obligaciones explicitamente asignadas, nunca por inferir que todos
los usuarios deben entregar todos los formatos. Todos los cambios de flujo usan
version y bloqueos en PostgreSQL; la interfaz no es una frontera de seguridad.
"""
import json
from decimal import Decimal
from django.core.serializers.json import DjangoJSONEncoder
from django.core.exceptions import ValidationError as ModelValidationError
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q, Max
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from forms_app.views import Conflict
from .models import Obligation, ReportingWindow, WorkflowEvent


EDITABLE = {'draft', 'correction'}


def monitoring(user):
    return user.is_superuser or (user.role == 'auxiliar' and user.planning_access)


def visible_obligations(user):
    qs = Obligation.objects.select_related('window', 'owner', 'department', 'supervisor', 'plan').prefetch_related('review_steps__reviewer')
    if monitoring(user):
        return qs
    return qs.filter(Q(owner=user) | Q(supervisor=user) | Q(review_steps__reviewer=user)).distinct()


def reviewer_chain(owner):
    """Resuelve y valida toda la jefatura antes de congelarla en la entrega."""
    if not owner.immediate_supervisor_id:
        raise ValidationError('Configura un jefe inmediato antes de habilitar la entrega.')
    chain, seen, current = [], {owner.pk}, owner
    while current.immediate_supervisor_id:
        try:
            current.validate_immediate_supervisor()
        except ModelValidationError as error:
            raise ValidationError('Revisa la jefatura de ' + current.username + ': ' + str(error)) from error
        boss = current.immediate_supervisor
        if boss.pk in seen:
            raise ValidationError('La cadena de jefaturas contiene un ciclo.')
        seen.add(boss.pk)
        if boss.is_superuser:
            break
        chain.append(boss)
        current = boss
    return chain


def create_review_steps(item, chain):
    from .models import ObligationReviewStep
    ObligationReviewStep.objects.bulk_create([
        ObligationReviewStep(obligation=item, reviewer=reviewer, position=index)
        for index, reviewer in enumerate(chain)
    ])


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
    """Un borrador o una corrección siguen editables aunque venza el plazo de envío."""
    if Obligation.all_objects.filter(plan=plan, window__kind='pat', window__deleted_at__isnull=False).exists():
        raise PermissionDenied('Este PAT pertenecía a un periodo anulado y ya no puede modificarse.')
    if plan.obligations.filter(window__kind='pat').exclude(state__in=EDITABLE).exists():
        raise PermissionDenied('El PAT está en revisión o aceptado. Debe devolverse para corregirlo.')


def guard_window(item):
    now = timezone.now()
    if not item.window.enabled or now < item.window.opens_at or now > deadline(item):
        raise PermissionDenied('Periodo cerrado. Solicita una prórroga o la habilitación al Titular de Planeación.')


def prior_report_block_reason(owner, year, quarter):
    """Desde 2027, cada trimestre exige el envío previo de todos los anteriores.

    El sistema inicia con 2026/T4. Una exención vigente sustituye legítimamente
    el envío; un borrador o un estado de revisión sin fecha de envío no lo hacen.
    Los periodos heredados de 2026/T1-T3 solo bloquean si fueron asignados.
    """
    if quarter <= 1:
        return ''
    previous = {row.window.quarter: row for row in Obligation.objects.filter(
        owner=owner, window__kind='report', window__year=year,
        window__quarter__lt=quarter,
    ).select_related('window')}
    # El arranque de 2026/T4 no exige trimestres que nunca se asignaron.
    if year == 2026 and quarter == 4 and not previous:
        return ''
    for number in range(1, quarter):
        row = previous.get(number)
        if not row and year == 2026:
            continue
        if not row and ReportingWindow.all_objects.filter(
            kind='report', year=year, quarter=number, deleted_at__isnull=False,
        ).exists() and not ReportingWindow.objects.filter(kind='report', year=year, quarter=number).exists():
            continue
        if not row:
            return (f'Planeación debe asignarte el informe T{number} de {year} antes de que puedas '
                    f'crear o enviar el T{quarter}. Solicita la asignación o una exención justificada.')
        if not row.submitted_at and row.state != 'exempt':
            return (f'Antes del informe T{quarter} de {year}, envía el informe T{number} '
                    'o solicita a Planeación una exención justificada. '
                    'Si el periodo venció, solicita una prórroga para entregarlo como tardío.')
    return ''


def submission_block_reason(item):
    """Un cierre manual tiene prioridad incluso ante correcciones o regularizacion.

    Este permiso no impide guardar contenido, consultar o pedir prorroga.
    Habilitar a una persona tampoco reabre un calendario deshabilitado.
    """
    if item.window.kind == 'report' and not item.owner.report_submission_enabled:
        return 'El Titular de Planeación deshabilitó tus envíos de informes. Solicita su habilitación.'
    historical = item.window.kind == 'report' and item.window.year < timezone.localdate().year
    historical_allowed = bool(item.historical_access_until and item.historical_access_until > timezone.now())
    if historical and item.state != 'correction' and not historical_allowed:
        return 'El ejercicio ya cerró. Solicita al Titular de Planeación una reapertura individual con fecha límite.'
    if not item.window.enabled and not (historical and historical_allowed):
        return 'El Titular de Planeación deshabilitó los envíos de este periodo.'
    if item.window.kind == 'report':
        reason = prior_report_block_reason(item.owner, item.window.year, item.window.quarter)
        if reason:
            return reason
    return ''


def guard_version(item, version):
    if item.version != version:
        raise Conflict()


def log_event(actor, action, item=None, note='', extra=None):
    snapshot = extra if extra is not None else ({
        'version': item.version, 'state': item.state, 'plan': item.plan_id,
        'entries': item.entries, 'submitted_at': item.submitted_at, 'late': item.late,
    } if item else {})
    return WorkflowEvent.objects.create(actor=actor, obligation=item, action=action, note=note,
                                        snapshot=json.loads(json.dumps(snapshot, cls=DjangoJSONEncoder)))


def required_monthly_occurrences(item, plan):
    """Meses del trimestre y rezagos de informes anteriores ya enviados."""
    actions = {str(a.pk): a for a in plan.actions.filter(is_active=True).prefetch_related('schedule')}
    quarter = item.window.quarter
    required = {(key, month.month) for key, action in actions.items() for month in action.schedule.all()
                if (month.month - 1) // 3 + 1 == quarter}
    prior = Obligation.objects.filter(owner=item.owner, plan=plan, window__kind='report',
                                      window__year=item.window.year, window__quarter__lt=quarter,
                                      submitted_at__isnull=False).select_related('window').order_by('window__quarter')
    pending = set()
    for report in prior:
        for entry in report.entries:
            action_id = str(entry.get('action') or '')
            action = actions.get(action_id)
            if not action:
                continue
            month = entry.get('scheduled_month')
            months = [month] if month else ([m.month for m in action.schedule.all()
                if (m.month - 1) // 3 + 1 == report.window.quarter] if Decimal(str(entry.get('realized', 0))) == 0 else [])
            for scheduled in months:
                key = (action_id, int(scheduled))
                if Decimal(str(entry.get('realized', 0))) > 0:
                    pending.discard(key)
                else:
                    pending.add(key)
    exempt_quarters = set(Obligation.objects.filter(
        owner=item.owner, window__kind='report', window__year=item.window.year,
        window__quarter__lt=quarter, state='exempt').values_list('window__quarter', flat=True))
    pending = {key for key in pending if (key[1] - 1) // 3 + 1 not in exempt_quarters}
    return required | pending


def validate_report(item, plan, entries, monthly=False):
    """Exige cubrir lo programado y admite recuperaciones de otros trimestres.

    En modo mensual se informa cada mes programado por separado. El porcentaje
    anual suma únicamente informes aceptados por Planeación.
    """
    if plan is None:
        if not Obligation.objects.filter(owner=item.owner, window__kind='pat',
                                         window__year=item.window.year, state='exempt').exists():
            raise ValidationError('El informe requiere un PAT aceptado o una exención del PAT aprobada.')
        actions = {}
    else:
        if not Obligation.objects.filter(owner=item.owner, window__kind='pat', window__year=item.window.year,
                                         plan=plan, state='accepted').exists():
            raise ValidationError('El informe requiere el PAT aceptado de la misma persona y ejercicio.')
        actions = {str(a.id): a for a in plan.actions.filter(is_active=True).prefetch_related('schedule')}
    months = range(item.window.quarter * 3 - 2, item.window.quarter * 3 + 1)
    required = {key for key, a in actions.items() if any(m.month in months for m in a.schedule.all())}
    seen, keys = set(), set()
    required_occurrences = required_monthly_occurrences(item, plan) if monthly and plan else set()
    seen_occurrences = set()
    today = timezone.localdate()
    for entry in entries:
        key, action_id = str(entry['id']), str(entry['action']) if entry['action'] else None
        if key in keys:
            raise ValidationError('Identificador de renglón repetido.')
        keys.add(key)
        if action_id:
            if action_id not in actions or (not monthly and action_id in seen):
                raise ValidationError('Acción ajena, archivada o repetida en el informe.')
            seen.add(action_id)
            # El texto institucional proviene del PAT aceptado, no de una copia editable.
            entry['description'], entry['unit'] = actions[action_id].description, actions[action_id].unit
            if monthly:
                occurrence = (action_id, entry.get('scheduled_month'))
                if occurrence not in required_occurrences or occurrence in seen_occurrences:
                    raise ValidationError('Mes programado ajeno, ya informado o repetido en este informe.')
                seen_occurrences.add(occurrence)
        elif monthly and entry.get('scheduled_month') is not None:
            raise ValidationError('Una actividad fuera del PAT no puede usar un mes programado del PAT.')
        if monthly and entry['realized'] not in {Decimal(0), Decimal(1)}:
            raise ValidationError('El estado de cada actividad debe ser cumplido o incumplido.')
        performed = entry['performed_on']
        if entry['realized'] > 0 and not performed:
            raise ValidationError('Indica cuándo se realizó cada actividad con avance.')
        if performed and (performed > today or performed.year != item.window.year or (performed.month - 1) // 3 + 1 != item.window.quarter):
            raise ValidationError('La fecha real debe pertenecer al trimestre reportado y no ser futura.')
        if entry['realized'] == 0 and not entry['explanation'].strip():
            raise ValidationError('Explica por qué no se realizó la actividad.')
    if monthly and not required_occurrences.issubset(seen_occurrences):
        raise ValidationError('Debes informar cada mes programado y cada actividad incumplida pendiente.')
    if not monthly and not required.issubset(seen):
        raise ValidationError('Debes informar todas las acciones programadas para el trimestre, aun con realizado cero.')
    if not entries:
        raise ValidationError('Agrega al menos una actividad al informe.')
    return json.loads(json.dumps(entries, cls=DjangoJSONEncoder))


@transaction.atomic
def submit_saved_plan(plan, user, version):
    """Vincula y envía un PAT guardado desde su editor, en una sola transacción.

    El Titular de Planeación debe haber incluido a la persona en el periodo PAT. No creamos obligaciones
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
        raise ValidationError('No tienes una entrega PAT para este ejercicio. Pide al Titular de Planeación que te incluya en el periodo y revise tu jefe inmediato.')
    window = ReportingWindow.objects.select_for_update().get(pk=assigned.window_id)
    item = Obligation.objects.select_for_update().get(pk=assigned.pk)
    item.window = window
    current = AnnualPlan.objects.select_for_update().get(pk=plan.pk)
    guard_version(current, version)
    if current.owner_id != user.pk or current.year != window.year or current.department_id != item.department_id:
        raise ValidationError('El PAT debe corresponder al responsable, ejercicio y área de adscripción de la entrega asignada.')
    from planning.services import static_plan_fields
    expected = static_plan_fields(user, item.supervisor)
    missing = [label for key, label in [('responsible_name', 'nombre del responsable'),
        ('affiliation', 'área de adscripción'), ('responsible_position', 'cargo del responsable'),
        ('supervisor_name', 'nombre del jefe inmediato'), ('supervisor_position', 'cargo del jefe inmediato'),
        ('planning_director_name', 'nombre del titular de Planeación')] if not expected[key]]
    if missing:
        raise ValidationError('No se puede enviar: ' + ', '.join(missing) + '. Pide al Titular de Planeación que configure el perfil.')
    changed = [key for key, value in expected.items() if getattr(current, key) != value]
    if changed:
        for key in changed:
            setattr(current, key, expected[key])
        current.version += 1
        current.save(update_fields=[*changed, 'version', 'updated_at'])
    if item.plan_id and item.plan_id != current.pk:
        raise ValidationError('Esta entrega ya tiene otro PAT vinculado. Revísalo en Entregas antes de enviar.')
    if not item.supervisor.is_active or item.supervisor_id == user.pk:
        raise ValidationError('Solicita a Planeación un jefe inmediato activo y distinto de quien elabora.')
    item.plan = current
    transition(item, user, 'submit', '')
    return current


def transition(item, user, action, note, issues=None):
    """El llamador mantiene bloqueados periodo, obligacion y PAT, en ese orden."""
    issues = issues or []
    if issues and action != 'return':
        raise ValidationError('Las observaciones por actividad solo se envían al devolver.')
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
        exempt_pat = item.window.kind == 'report' and Obligation.objects.filter(
            owner=item.owner, window__kind='pat', window__year=item.window.year, state='exempt').exists()
        if not item.plan_id and not exempt_pat:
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
            validate_report(item, item.plan, content.validated_data,
                            monthly=bool(item.source_record_id and item.source_record.data.get('reporting_mode') == 'monthly'))
        now = timezone.now()
        if item.window.kind == 'report':
            # El informe conserva la puntualidad del primer envio; una prorroga
            # permite entregar despues del cierre, pero no lo vuelve puntual.
            if not item.submitted_at:
                item.late = now > item.window.closes_at
        else:
            item.late = item.late or now > item.window.closes_at
        item.submitted_at = now
        item.state = 'boss' if item.reviewers() else 'planning'
        item.review_index = 0
    elif action in {'approve', 'return'}:
        current_reviewer = item.current_reviewer() if item.state == 'boss' else None
        allowed = (item.state == 'boss' and (current_reviewer and current_reviewer.pk == user.id or user.is_superuser)) or (
            item.state == 'planning' and monitoring(user))
        if not allowed or item.owner_id == user.id:
            raise PermissionDenied('No te corresponde revisar esta entrega o intentas revisar la propia.')
        if action == 'return':
            if not note.strip() and not issues:
                raise ValidationError('Escribe el motivo general o marca actividades para corregir.')
            valid_ids = {str(a.pk) for a in item.plan.actions.filter(is_active=True)} if item.window.kind == 'pat' else {
                str(entry['id']) for entry in item.entries}
            if any(issue['target_id'] not in valid_ids for issue in issues):
                raise ValidationError('Una observación señala una actividad ajena a esta entrega.')
            item.state = 'correction'
        else:
            if item.state == 'boss':
                item.review_index += 1
                if item.review_index >= len(item.reviewers()):
                    item.state = 'planning'
            else:
                item.state = 'accepted'
    elif action == 'reopen':
        if not user.is_superuser or item.state != 'accepted' or not note.strip():
            raise PermissionDenied('Solo el Titular de Planeación puede reabrir un documento aceptado, indicando motivo.')
        if item.window.kind == 'pat' and Obligation.objects.filter(plan=item.plan, window__kind='report').exclude(state='draft').exists():
            raise ValidationError('Hay informes vinculados: no se puede reescribir su PAT base.')
        item.state = 'correction'
    item.version += 1
    item.save()
    # Guardar campos del PAT sin depender de request o campos derivados de permisos.
    extra = {'version': item.version, 'state': item.state, 'review_index': item.review_index,
             'reviewers': [reviewer.pk for reviewer in item.reviewers()],
             'entries': item.entries, 'plan_id': str(item.plan_id) if item.plan_id else None,
             'plan_version': item.plan.version if item.plan_id else None,
             'submitted_at': item.submitted_at, 'late': item.late}
    if action == 'submit':
        extra.update(submitted_by=user.pk, sender_username=user.username,
                     sender_name=user.get_full_name() or user.username, deadline_at_submission=deadline(item))
    if action == 'approve' and item.state == 'accepted':
        # Conservar el rol usado al aceptar, aunque después cambie el perfil.
        extra['approved_as'] = 'superadmin' if user.is_superuser else 'auxiliar'
    if issues:
        extra['issues'] = issues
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
    elif item.source_record_id and action == 'submit':
        # Preserve the exact DP-RG.02 received; a returned draft can change later.
        extra['record'] = {'id': str(item.source_record_id), 'version': item.source_record.version,
                           'data': item.source_record.data}
    event = log_event(user, action, item, note, extra)
    if item.window.kind == 'report' and item.source_record_id and (
            action == 'approve' and item.state == 'accepted' or action == 'reopen'):
        from forms_app.models import AuditEvent, Record
        record = Record.objects.select_for_update().get(pk=item.source_record_id)
        received_date = timezone.localdate(event.created_at).isoformat() if item.state == 'accepted' else ''
        if record.data.get('received_date') != received_date:
            record.data = {**record.data, 'received_date': received_date}
            record.version += 1
            record.save(update_fields=['data', 'version', 'updated_at'])
            AuditEvent.objects.create(record=record, actor=user, action='updated', version=record.version)
