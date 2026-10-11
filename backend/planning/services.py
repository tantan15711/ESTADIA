"""Escrituras atomicas de PAT, acciones y meses, sin borrados fisicos.

No llamar save() de acciones desde nuevas vistas sin mantener la version del
PAT: ese contador protege todo el agregado de ediciones concurrentes.
"""

from django.db import transaction
from django.db.models import F, Max
from django.utils import timezone
from forms_app.views import Conflict
from .models import AnnualPlan, PlannedAction, ActionMonth, PlanEvent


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
    plan.actions.exclude(pk__in=kept).update(is_active=False)


@transaction.atomic
def create_plan(validated, user):
    """La vista exige departamento; solo datos validados entran en esta funcion."""
    from oversight.services import guard_new_work, guard_window
    from oversight.models import Obligation
    guard_new_work(user)
    obligation = Obligation.objects.filter(owner=user, window__kind='pat', window__year=validated['year']).select_related('window').first()
    if obligation:
        guard_window(obligation)
    fields = dict(validated)
    actions = fields.pop('actions', [])
    fields.setdefault('responsible_name', user.get_full_name() or user.username)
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
