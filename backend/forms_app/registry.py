"""Schemas iniciales de borradores, no plantillas institucionales aprobadas.

seed_catalogs los copia solo al crear cada codigo. Cambiar este archivo no
actualiza bases existentes: elevar schema_version y preparar una migracion
de datos para el catalogo y sus borradores. Sin required se acepta data parcial;
additionalProperties=False rechaza campos no acordados con backend.
"""

NOTES = {'type': 'string', 'maxLength': 5000, 'title': 'Observaciones'}
FORM_DEFINITIONS = [
    {
        'code': 'planeacion-cuatrimestral', 'name': 'Planeacion Cuatrimestral',
        'periods_per_year': 3, 'schema_version': 1,
        'data_schema': {'type': 'object', 'properties': {'observaciones': NOTES}, 'additionalProperties': False},
    },
    {
        'code': 'capacitacion-anual', 'name': 'Capacitacion para el Trabajo Anual',
        'periods_per_year': 1, 'schema_version': 1,
        'data_schema': {'type': 'object', 'properties': {'observaciones': NOTES}, 'additionalProperties': False},
    },
    {
        'code': 'informe-trimestral', 'name': 'Informe Trimestral',
        'periods_per_year': 4, 'schema_version': 1,
        'data_schema': {'type': 'object', 'properties': {
            'area_trabajo': {'type': 'string', 'maxLength': 150, 'title': 'Area de trabajo'},
            'descripcion_actividades': {'type': 'string', 'maxLength': 10000, 'title': 'Descripcion de actividades'},
            'observaciones': NOTES,
        }, 'additionalProperties': False},
    },
]
