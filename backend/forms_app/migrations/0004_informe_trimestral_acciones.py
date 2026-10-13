"""Informe Trimestral, esquema 2: acciones repetibles del registro DP-RG.02.

El esquema se copia aquí a propósito y no se importa de registry.py: una migración
debe describir el estado de un momento, aunque registry.py cambie después.
Es un cambio aditivo (conserva area_trabajo y descripcion_actividades), por eso los
borradores existentes siguen siendo válidos y solo avanzan de versión de contrato.
No es reversible: volver al esquema 1 dejaría borradores con campos que ese esquema rechaza.
"""

from django.db import migrations

FORM_CODE = 'informe-trimestral'


def _text(limit, title):
    return {'type': 'string', 'maxLength': limit, 'title': title}


_YES_NO = {'type': 'string', 'enum': ['', 'si', 'no']}

_ACTION = {
    'type': 'object', 'title': 'Acción',
    'properties': {
        'number': _text(30, 'Número de acción'),
        'pide': _text(150, 'PIDE'), 'cacei': _text(150, 'CACEI'), 'seaes': _text(150, 'SEAES'),
        'pide_code': _text(150, 'Código PIDE'), 'cacei_code': _text(150, 'Código CACEI'),
        'seaes_code': _text(150, 'Código SEAES'),
        'in_pat': {**_YES_NO, 'title': 'Acción especificada en el PAT'},
        'pat_action': _text(5000, 'Texto de la acción especificada en el PAT'),
        # Vínculo con la acción del PAT: permite comparar lo planeado contra lo realizado en el año.
        'pat_action_id': _text(64, 'Identificador de la acción del PAT'),
        'unit': _text(150, 'Unidad de medida'), 'pat_annual': _text(30, 'Meta anual del PAT'),
        'description': _text(10000, 'Descripción de actividades'),
        'planned': _text(20, 'Programado'), 'done': _text(20, 'Realizado'),
        'shortfall_reason': _text(5000, 'Justificación de incumplimiento'),
        'impact': _text(5000, 'Impacto de la actividad'),
        'highlight': {**_YES_NO, 'title': 'Destacar para informe de Gobierno'},
        'done_date': _text(10, 'Fecha de realización'),
        'evidence_url': _text(500, 'Enlace de evidencia'),
    },
    'additionalProperties': False,
}

SCHEMA_V2 = {'type': 'object', 'properties': {
    'area_trabajo': {'type': 'string', 'maxLength': 150, 'title': 'Área de trabajo'},
    'descripcion_actividades': {'type': 'string', 'maxLength': 100000, 'title': 'Descripción de actividades'},
    'work_area': _text(150, 'Área de trabajo'),
    'month_year': _text(20, 'Mes y año'),
    'prepared_by': _text(150, 'Elaboró'),
    'report_date': _text(10, 'Fecha del informe'),
    'approved_by': _text(150, 'Vo.Bo.'),
    'received_date': _text(10, 'Fecha de recepción'),
    'pat_plan_id': _text(64, 'PAT del que se cargaron las acciones'),
    'actions': {'type': 'array', 'maxItems': 50, 'title': 'Acciones', 'items': _ACTION},
    'observaciones': {'type': 'string', 'maxLength': 5000, 'title': 'Observaciones'},
}, 'additionalProperties': False}


def upgrade(apps, schema_editor):
    """Actualiza el catálogo y marca los borradores existentes con el contrato nuevo."""
    alias = schema_editor.connection.alias
    FormDefinition = apps.get_model('forms_app', 'FormDefinition')
    Record = apps.get_model('forms_app', 'Record')
    form = FormDefinition.objects.using(alias).filter(pk=FORM_CODE).first()
    # Base nueva: seed_catalogs crea el formato ya en su versión 2 desde registry.py.
    if form is None or form.schema_version >= 2:
        return
    form.data_schema = SCHEMA_V2
    form.schema_version = 2
    form.save(update_fields=['data_schema', 'schema_version'])
    Record.objects.using(alias).filter(form_id=FORM_CODE, schema_version=1).update(schema_version=2)


class Migration(migrations.Migration):

    dependencies = [('forms_app', '0003_translate_seeded_labels')]

    # Sin reverse_code: Django la trata como irreversible (ver el docstring del módulo).
    operations = [migrations.RunPython(upgrade)]
