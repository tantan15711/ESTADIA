"""Escrituras atomicas de PAT, acciones y meses, sin borrados fisicos.

No llamar save() de acciones desde nuevas vistas sin mantener la version del
PAT: ese contador protege todo el agregado de ediciones concurrentes.
"""

from django.db import transaction
from django.db.models import F, Max
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied
from rest_framework.exceptions import ValidationError
from decimal import Decimal
from forms_app.views import Conflict
from .models import AnnualPlan, PlannedAction, ActionMonth, PlanEvent


def static_plan_fields(user, supervisor=None):
    """Identidad institucional del PAT; el navegador no decide estos datos."""
    from django.contrib.auth import get_user_model
    boss = supervisor or user.immediate_supervisor
    heads = list(get_user_model().objects.filter(is_active=True, is_superuser=True,
                                                  role='superadmin')[:2])
    return {
        'responsible_name': user.get_full_name().strip(),
        'affiliation': user.department.name if user.department_id else '',
        'department_text': user.department_text.strip() or (user.department.name if user.department_id else ''),
        'responsible_position': user.position.strip(),
        'supervisor_name': boss.get_full_name().strip() if boss else '',
        'supervisor_position': boss.position.strip() if boss else '',
        'planning_director_name': heads[0].get_full_name().strip() if len(heads) == 1 else '',
    }


def evaluation_status(plan, user):
    """Solo el PAT oficial más reciente se evalúa dentro del plazo abierto por Planeación."""
    from oversight.models import EvaluationAssignment, Obligation, ReportingWindow
    from oversight.services import prior_report_block_reason
    if plan.owner_id != user.pk:
        return False, 'Solo quien elaboró el PAT captura su evaluación.'
    latest = Obligation.objects.filter(owner=plan.owner, window__kind='pat', state='accepted',
                                       plan__isnull=False).select_related('window').order_by('-window__year', '-updated_at', '-pk').first()
    if latest and latest.plan_id != plan.pk:
        return False, 'La evaluación solo se captura en tu PAT aceptado más reciente.'
    pat = Obligation.objects.filter(plan=plan, owner=plan.owner, window__kind='pat',
                                    window__year=plan.year, state='accepted').select_related('window').first()
    if not pat:
        return False, 'El PAT debe estar aceptado antes de evaluarse.'
    now = timezone.now()
    period = ReportingWindow.objects.filter(kind='evaluation', year=plan.year, quarter=0).first()
    if not period or not period.enabled or now < period.opens_at or now > period.closes_at:
        return False, 'Planeación debe habilitar el periodo de evaluación del PAT; verifica su plazo de cierre.'
    if not EvaluationAssignment.objects.filter(window=period, owner=plan.owner).exists():
        return False, 'Planeación aún no te ha habilitado la evaluación del PAT.'
    final_report = Obligation.objects.filter(owner=plan.owner, plan=plan, window__kind='report',
                                              window__year=plan.year, window__quarter=4, state='accepted').exists()
    if not final_report:
        return False, f'La evaluación se habilitará cuando Planeación acepte tu Informe Trimestral {plan.year} / T4.'
    if plan.year > 2026:
        reason = prior_report_block_reason(plan.owner, plan.year, 4)
        if reason:
            return False, reason
    return True, ''


def accepted_action_progress(plan):
    """Cumplimientos de meses programados respaldados por informes aceptados."""
    from oversight.models import Obligation
    actions = {str(action.pk): action for action in plan.actions.filter(is_active=True).prefetch_related('schedule')}
    credited = {key: set() for key in actions}
    performed = {key: set() for key in actions}
    reports = Obligation.objects.filter(plan=plan, owner=plan.owner, window__kind='report',
                                        window__year=plan.year, state='accepted').select_related('window').order_by('window__quarter')
    for report in reports:
        for entry in report.entries:
            key = str(entry.get('action') or '')
            action = actions.get(key)
            if not action:
                continue
            try:
                amount = int(Decimal(str(entry.get('realized', 0))))
            except (ValueError, TypeError, ArithmeticError):
                continue
            if amount <= 0:
                continue
            scheduled = entry.get('scheduled_month')
            if scheduled:
                try:
                    scheduled = int(scheduled)
                except (ValueError, TypeError):
                    continue
                if scheduled in {m.month for m in action.schedule.all()}:
                    credited[key].add(scheduled)
            else:
                # La cifra histórica medía unidades, no meses. Una sola fecha
                # permite inferir como máximo un cumplimiento por informe.
                available = [m.month for m in action.schedule.all()
                             if (m.month - 1) // 3 + 1 == report.window.quarter and m.month not in credited[key]]
                credited[key].update(available[:1])
            date = entry.get('performed_on')
            if date and str(date)[:4] == str(plan.year):
                try:
                    performed[key].add(int(str(date)[5:7]))
                except ValueError:
                    pass
    return {key: {'realized': len(credited[key]), 'realized_months': sorted(performed[key])} for key in actions}


def effective_planned_months(plan, action):
    """No exige los meses de informes exentos al medir el cumplimiento anual."""
    from oversight.models import Obligation
    exempt_quarters = set(Obligation.objects.filter(
        owner=plan.owner, window__kind='report', window__year=plan.year,
        state='exempt').values_list('window__quarter', flat=True))
    return sum((month.month - 1) // 3 + 1 not in exempt_quarters for month in action.schedule.all())


def evaluation_progress(plan):
    """Avance del PAT por meses: (100 / meses programados) * meses realizados."""
    result = []
    accepted = accepted_action_progress(plan)
    for action in plan.actions.filter(is_active=True).prefetch_related('schedule').order_by('number'):
        planned = effective_planned_months(plan, action)
        progress = accepted.get(str(action.pk), {'realized': 0, 'realized_months': []})
        realized, realized_months = progress['realized'], progress['realized_months']
        percent = (Decimal(100) / planned * realized).quantize(Decimal('.01')) if planned else None
        result.append({'number': action.number, 'description': action.description, 'unit': action.unit,
                       'planned': planned, 'realized': realized, 'realized_months': realized_months,
                       'percentage': percent})
    return result


@transaction.atomic
def evaluate_plan(plan, validated, user):
    """Guarda narrativas; los meses realizados vienen de informes aceptados."""
    current = AnnualPlan.objects.select_for_update().get(pk=plan.pk)
    allowed, reason = evaluation_status(current, user)
    if not allowed:
        raise PermissionDenied(reason)
    expected = validated.pop('version')
    updated = AnnualPlan.objects.filter(pk=current.pk, version=expected).update(
        **validated, version=F('version') + 1, updated_at=timezone.now())
    if not updated:
        raise Conflict()
    current.refresh_from_db()
    PlanEvent.objects.create(plan=current, actor=user, action='evaluated', version=current.version)
    return current


def sync_actions(plan, entries):
    """Sincroniza una lista completa dentro de la transaccion del llamador.

    Las acciones omitidas quedan archivadas, no borradas. Numeros archivados
    nunca se reutilizan. Un UUID existente conserva su identidad al restaurarse.
    """
    existing = {item.id: item for item in plan.actions.all()}
    number = plan.actions.aggregate(value=Max('number'))['value'] or 0
    kept = []
    for entry in entries:
        fields = dict(entry)
        action_id = fields.pop('id', None)
        months = fields.pop('months', None)
        if action_id:
            item = existing[action_id]
            for key, value in fields.items():
                setattr(item, key, value)
            item.save()
        else:
            number += 1
            item = PlannedAction.objects.create(plan=plan, number=number, **fields)
        kept.append(item.pk)
        if months is not None:
            # Solo filas de calendario; no se destruye la accion referenciable por informes.
            item.schedule.exclude(month__in=months).delete()
            present = set(item.schedule.values_list('month', flat=True))
            ActionMonth.objects.bulk_create([ActionMonth(action=item, month=m) for m in months if m not in present])
            item.planned_quantity = len(months)
            item.save(update_fields=['planned_quantity'])
    plan.actions.exclude(pk__in=kept).update(is_active=False)


@transaction.atomic
def create_plan(validated, user):
    """La vista exige departamento; solo datos validados entran en esta funcion."""
    from oversight.services import guard_new_work, guard_window
    from oversight.models import Obligation
    guard_new_work(user)
    obligation = Obligation.objects.filter(owner=user, window__kind='pat', window__year=validated['year']).select_related('window').first()
    if obligation:
        if obligation.state == 'accepted':
            raise ValidationError('Ya tienes un PAT aceptado para este ejercicio.')
        guard_window(obligation)
    fields = dict(validated)
    actions = fields.pop('actions', [])
    fields.update(static_plan_fields(user, obligation.supervisor if obligation else None))
    plan = AnnualPlan.objects.create(owner=user, department=user.department, **fields)
    sync_actions(plan, actions)
    PlanEvent.objects.create(plan=plan, actor=user, action='created', version=plan.version)
    return plan


@transaction.atomic
def update_plan(plan, validated, user):
    """Compare-and-swap antes de escribir hijos: fallo 409 no deja cambios parciales."""
    from oversight.services import guard_plan_edit
    plan = AnnualPlan.objects.select_for_update().get(pk=plan.pk)
    guard_plan_edit(plan, user)
    fields = dict(validated)
    expected = fields.pop('version')
    actions = fields.pop('actions', None)
    assigned = plan.obligations.filter(window__kind='pat').select_related('supervisor').first()
    fields.update(static_plan_fields(user, assigned.supervisor if assigned else None))
    updated = AnnualPlan.objects.filter(pk=plan.pk, version=expected).update(
        **fields, version=F('version') + 1, updated_at=timezone.now(),
    )
    if not updated:
        raise Conflict()
    plan.refresh_from_db()
    if actions is not None:
        sync_actions(plan, actions)
    PlanEvent.objects.create(plan=plan, actor=user, action='updated', version=plan.version)
    return plan
