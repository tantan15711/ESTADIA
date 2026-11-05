"""Elimina únicamente capturas propias que nunca llegaron a revisión.

Una entrega asignada permanece en el sistema: al quitar su borrador preparado
vuelve a estar pendiente de captura. Los envíos y sus evidencias no se tocan.
"""

from django.db import transaction
from rest_framework.exceptions import PermissionDenied

from .models import AuditEvent, Record


def deletion_block_reason(document, user):
    """Devuelve el motivo de bloqueo, compartido por API y botones de listado."""
    from oversight.models import ActionAssessment
    from oversight.models import Obligation
    from planning.models import AnnualPlan

    if document.owner_id != user.pk:
        return 'Solo puedes eliminar los borradores que creaste.'
    if document.status != 'draft':
        return 'Solo se pueden eliminar borradores.'
    if (Obligation.all_objects.filter(plan=document, window__deleted_at__isnull=False).exists()
            if isinstance(document, AnnualPlan) else
            Obligation.all_objects.filter(source_record=document, window__deleted_at__isnull=False).exists()):
        return 'El documento pertenece a un periodo anulado y debe conservarse como historial.'
    if isinstance(document, Record):
        if document.form_id != 'informe-trimestral':
            return 'Solo se pueden eliminar borradores del Informe Trimestral.'
        deliveries = [document.official_delivery] if hasattr(document, 'official_delivery') else []
    elif isinstance(document, AnnualPlan):
        if ActionAssessment.objects.filter(action__plan=document).exists():
            return 'Este PAT ya tiene un dictamen de Planeación.'
        if Record.objects.filter(data__pat_plan_id=str(document.pk)).exists():
            return 'Este PAT está vinculado a un informe. Elimina primero ese borrador, si aún no se envió.'
        deliveries = list(document.obligations.select_related('window'))
        if any(item.window.kind != 'pat' for item in deliveries):
            return 'Este PAT está vinculado a un informe trimestral.'
    else:
        return 'Este documento no admite eliminación.'

    for item in deliveries:
        if (item.state != 'draft' or item.submitted_at is not None
                or item.events.filter(action__in=['submit', 'approve', 'return', 'reopen']).exists()):
            return 'La entrega ya fue enviada o revisada y debe conservarse.'
    return None


@transaction.atomic
def delete_draft(document, user, expected_version):
    """Revalida con bloqueos y borra el agregado sin perder una entrega oficial."""
    from forms_app.views import Conflict
    from oversight.models import Obligation
    from planning.models import AnnualPlan, PlanEvent, PlannedAction

    # El flujo de envío bloquea primero la entrega y después el documento.
    if isinstance(document, AnnualPlan):
        deliveries = list(Obligation.objects.select_for_update().filter(plan_id=document.pk))
    else:
        deliveries = list(Obligation.objects.select_for_update().filter(source_record_id=document.pk))
    current = type(document).objects.select_for_update().get(pk=document.pk)
    reason = deletion_block_reason(current, user)
    if reason:
        raise PermissionDenied(reason)
    if current.version != expected_version:
        raise Conflict()

    for item in deliveries:
        if isinstance(current, AnnualPlan):
            item.plan = None
            item.version += 1
            item.save(update_fields=['plan', 'version', 'updated_at'])
        else:
            item.source_record = None
            item.plan = None
            item.entries = []
            item.version += 1
            item.save(update_fields=['source_record', 'plan', 'entries', 'version', 'updated_at'])

    if isinstance(current, AnnualPlan):
        PlanEvent.objects.filter(plan=current).delete()
        PlannedAction.objects.filter(plan=current).delete()
    else:
        AuditEvent.objects.filter(record=current).delete()
    current.delete()
