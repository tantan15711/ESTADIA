"""Schemas iniciales de borradores, no plantillas institucionales aprobadas.

seed_catalogs los copia solo al crear cada codigo. Cambiar este archivo no
actualiza bases existentes: elevar schema_version y preparar una migracion
de datos para el catalogo y sus borradores. Sin required se acepta data parcial;
additionalProperties=False rechaza campos no acordados con backend.
"""

NOTES = {'type': 'string', 'maxLength': 5000, 'title': 'Observaciones'}


def _text(limit, title):
    return {'type': 'string', 'maxLength': limit, 'title': title}


YES_NO = {'type': 'string', 'enum': ['', 'si', 'no']}

# Una acción reportada en el Informe Trimestral (DP-RG.02). Todo viaja como texto,
# igual que en el formulario; vacío significa "sin capturar".
INFORME_ACTION = {
    'type': 'object', 'title': 'Acción',
    'properties': {
        'entry_id': _text(36, 'Identificador estable de la acción'),
        'number': _text(30, 'Número de acción'),
        'pide': _text(150, 'PIDE'), 'cacei': _text(150, 'CACEI'), 'seaes': _text(150, 'SEAES'),
        'pide_code': _text(150, 'Código PIDE'), 'cacei_code': _text(150, 'Código CACEI'),
        'seaes_code': _text(150, 'Código SEAES'),
        'in_pat': {**YES_NO, 'title': 'Acción especificada en el PAT'},
        'pat_action': _text(5000, 'Texto de la acción especificada en el PAT'),
        # Vínculo con la acción del PAT: permite comparar lo planeado contra lo realizado en el año.
        'pat_action_id': _text(64, 'Identificador de la acción del PAT'),
        'unit': _text(150, 'Unidad de medida'), 'pat_annual': _text(30, 'Meta anual del PAT'),
        'scheduled_month': _text(2, 'Mes programado de la actividad'),
        'completion': {**YES_NO, 'title': 'Cumplido o incumplido'},
        'description': _text(10000, 'Descripción de actividades'),
        'planned': _text(20, 'Programado'), 'done': _text(20, 'Realizado'),
        'shortfall_reason': _text(5000, 'Justificación de incumplimiento'),
        'impact': _text(5000, 'Impacto de la actividad'),
        'highlight': {**YES_NO, 'title': 'Destacar para informe de Gobierno'},
        'done_date': _text(10, 'Fecha de realización'),
        'evidence_url': _text(500, 'Enlace de evidencia'),
    },
    'additionalProperties': False,
}

FORM_DEFINITIONS = [
    {
        'code': 'planeacion-cuatrimestral', 'name': 'Planeación Cuatrimestral',
        'periods_per_year': 3, 'schema_version': 1,
        'data_schema': {'type': 'object', 'properties': {'observaciones': NOTES}, 'additionalProperties': False},
    },
    {
        'code': 'capacitacion-anual', 'name': 'Capacitación para el Trabajo Anual',
        'periods_per_year': 1, 'schema_version': 1,
        'data_schema': {'type': 'object', 'properties': {'observaciones': NOTES}, 'additionalProperties': False},
    },
    {
        # Esquema 3: identificadores estables para enlazar acciones con la revisión oficial.
        'code': 'informe-trimestral', 'name': 'Informe Trimestral',
        'periods_per_year': 4, 'schema_version': 4,
        'data_schema': {'type': 'object', 'properties': {
            # Claves del esquema 1: se conservan porque seguimiento/ y los borradores previos las usan.
            'area_trabajo': {'type': 'string', 'maxLength': 150, 'title': 'Área de trabajo'},
            # Resumen que el formulario arma uniendo las descripciones de todas las acciones.
            'descripcion_actividades': {'type': 'string', 'maxLength': 100000, 'title': 'Descripción de actividades'},
            # Claves nuevas del esquema 2.
            'work_area': _text(150, 'Área de trabajo'),
            'month_year': _text(20, 'Mes y año'),
            'prepared_by': _text(150, 'Elaboró'),
            'report_date': _text(10, 'Fecha del informe'),
            'approved_by': _text(150, 'Vo.Bo.'),
            'received_date': _text(10, 'Fecha de recepción'),
            'pat_plan_id': _text(64, 'PAT del que se cargaron las acciones'),
            'reporting_mode': {'type': 'string', 'enum': ['monthly'], 'title': 'Seguimiento por mes programado'},
            'actions': {'type': 'array', 'maxItems': 1000, 'title': 'Acciones', 'items': INFORME_ACTION},
            'observaciones': NOTES,
        }, 'additionalProperties': False},
    },
]
