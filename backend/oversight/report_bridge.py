"""Translate a saved DP-RG.02 into the official delivery without dropping its source."""

from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse
from uuid import UUID

from rest_framework.exceptions import ValidationError


def entries_from_record(record):
    """Keep stable row IDs so a returned observation still identifies its action."""
    source = record.data.get('actions') or []
    if not isinstance(source, list) or not source:
        raise ValidationError('El informe no contiene actividades para presentar.')
    entries = []
    for number, action in enumerate(source, 1):
        label = f'Acción {number}'
        if not isinstance(action, dict):
            raise ValidationError(f'{label}: el contenido no es válido.')
        try:
            entry_id = str(UUID(action.get('entry_id', '')))
            realized = Decimal(action.get('done', ''))
        except (ValueError, TypeError, InvalidOperation):
            raise ValidationError(f'{label}: guarda nuevamente el borrador y captura un Realizado (R) válido.')
        if not realized.is_finite() or realized < 0:
            raise ValidationError(f'{label}: Realizado (R) no puede ser negativo.')
        if action.get('in_pat') == 'si' and not action.get('pat_action_id'):
            raise ValidationError(f'{label}: falta el vínculo con la acción del PAT.')
        if action.get('in_pat') != 'si' and not (action.get('pat_action') or '').strip():
            raise ValidationError(f'{label}: describe la actividad no prevista en el PAT.')
        if not (action.get('description') or '').strip():
            raise ValidationError(f'{label}: describe las actividades desarrolladas.')
        if realized == 0 and not (action.get('shortfall_reason') or '').strip():
            raise ValidationError(f'{label}: explica por qué no se realizó.')
        if realized > 0 and not action.get('done_date'):
            raise ValidationError(f'{label}: indica la fecha de realización.')
        evidence = (action.get('evidence_url') or '').strip()
        if evidence:
            url = urlparse(evidence)
            if url.scheme != 'https' or url.hostname not in {'drive.google.com', 'docs.google.com'}:
                raise ValidationError(f'{label}: la evidencia debe ser un enlace HTTPS de Google Drive.')
        entries.append({
            'id': entry_id, 'action': action.get('pat_action_id') or None,
            'description': (action.get('pat_action') or action['description']).strip(),
            'unit': (action.get('unit') or '').strip(), 'realized': str(realized),
            'performed_on': action.get('done_date') or None,
            'explanation': (action.get('shortfall_reason') if realized == 0 else action['description']).strip(),
            'government_candidate': action.get('highlight') == 'si',
            'planned': action.get('planned') or None, 'details': action['description'].strip(),
            'shortfall_reason': (action.get('shortfall_reason') or '').strip(),
            'impact': (action.get('impact') or '').strip(), 'evidence_url': evidence,
        })
    return entries
