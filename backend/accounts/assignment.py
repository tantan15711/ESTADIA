"""Mantiene una línea temporal de jefaturas sin alterar entregas anteriores."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import AssignmentHistory


@transaction.atomic
def record_assignment(person, before_department_id, before_supervisor_id, actor, effective_from, reason):
    """Cierra la vigencia anterior y registra la nueva en una sola transacción.

    Las relaciones preexistentes sin fecha conocida se identifican como legado;
    nunca se les atribuye retroactivamente la fecha de alta en el sistema.
    """
    if (before_department_id, before_supervisor_id) == (person.department_id, person.immediate_supervisor_id):
        return
    if not effective_from or effective_from > timezone.localdate() or not reason.strip():
        raise ValidationError('Indica una fecha de vigencia no futura y un motivo para cambiar área o jefe.')
    current = AssignmentHistory.objects.select_for_update().filter(person=person, effective_until__isnull=True).first()
    if current is None and (before_department_id or before_supervisor_id):
        current = AssignmentHistory.objects.create(
            person=person, department_id=before_department_id, supervisor_id=before_supervisor_id,
            reason='Relación existente antes de registrar vigencias',
        )
    if current:
        if current.effective_from and effective_from < current.effective_from:
            raise ValidationError('La nueva vigencia no puede comenzar antes de la asignación vigente.')
        current.effective_until = effective_from
        current.save(update_fields=['effective_until'])
    AssignmentHistory.objects.create(
        person=person, department_id=person.department_id,
        supervisor_id=person.immediate_supervisor_id, effective_from=effective_from,
        actor=actor, reason=reason.strip(),
    )
