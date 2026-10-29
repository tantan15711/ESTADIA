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
    monthly = record.data.get('reporting_mode') == 'monthly'
    for number, action in enumerate(source, 1):
        label = f'Acción {number}'
        if not isinstance(action, dict):
            raise ValidationError(f'{label}: el contenido no es válido.')
        try:
            entry_id = str(UUID(action.get('entry_id', '')))
            if monthly and action.get('completion') not in {'si', 'no'}:
                raise ValueError('Estado de cumplimiento ausente')
            realized = Decimal(1 if action.get('completion') == 'si' else 0) if monthly else Decimal(action.get('done', ''))
            scheduled_month = int(action['scheduled_month']) if monthly and action.get('scheduled_month') else None
        except (ValueError, TypeError, InvalidOperation):
            raise ValidationError(f'{label}: guarda nuevamente el borrador y captura un Realizado (R) válido.')
        if not realized.is_finite() or realized < 0:
            raise ValidationError(f'{label}: Realizado (R) no puede ser negativo.')
        if action.get('in_pat') == 'si' and not action.get('pat_action_id'):
            raise ValidationError(f'{label}: falta el vínculo con la acción del PAT.')
        if action.get('in_pat') != 'si' and not (action.get('pat_action') or '').strip():
            raise ValidationError(f'{label}: describe la actividad no prevista en el PAT.')
        if (not monthly or realized > 0) and not (action.get('description') or '').strip():
            raise ValidationError(f'{label}: describe las actividades desarrolladas.')
        if realized == 0 and not (action.get('shortfall_reason') or '').strip():
            raise ValidationError(f'{label}: explica por qué no se realizó.')
        if realized > 0 and not action.get('done_date'):
            raise ValidationError(f'{label}: indica la fecha de realización.')
        evidence = (action.get('evidence_url') or '').strip() if realized > 0 else ''
        if evidence:
            url = urlparse(evidence)
            if url.scheme != 'https' or url.hostname not in {'drive.google.com', 'docs.google.com'}:
                raise ValidationError(f'{label}: la evidencia debe ser un enlace HTTPS de Google Drive.')
        entries.append({
            'id': entry_id, 'action': action.get('pat_action_id') or None,
            'scheduled_month': scheduled_month,
            'description': (action.get('pat_action') or action['description']).strip(),
            'unit': (action.get('unit') or '').strip(), 'realized': str(realized),
            'performed_on': (action.get('done_date') or None) if realized > 0 else None,
            'explanation': (action.get('shortfall_reason') if realized == 0 else action['description']).strip(),
            'government_candidate': realized > 0 and action.get('highlight') == 'si',
            'planned': str(1 if action.get('pat_action_id') else 0) if monthly else action.get('planned') or None,
            'details': (action.get('description') or '').strip(),
            'shortfall_reason': (action.get('shortfall_reason') or '').strip(),
            'impact': (action.get('impact') or '').strip() if realized > 0 else '', 'evidence_url': evidence,
        })
    return entries
