"""Validacion de entradas REST y adaptacion de modelos a respuestas JSON."""

import json
from jsonschema import Draft202012Validator
from rest_framework import serializers
from .models import FormDefinition, Record
from .permissions import can_edit


class FormDefinitionSerializer(serializers.ModelSerializer):
    """Expone el contrato y calendario de formatos activos, sin operaciones de alta."""

    class Meta:
        model = FormDefinition
        fields = ['code', 'name', 'periods_per_year', 'schema_version', 'data_schema']


class RecordSerializer(serializers.ModelSerializer):
    """Valida borradores parciales contra el JSON Schema almacenado en el catalogo.

    Los campos comunes viven en Record; los propios de cada formato en data.
    La vista asigna propietario/departamento y realiza el control concurrente.
    """

    form_name = serializers.CharField(source='form.name', read_only=True)
    owner_name = serializers.CharField(source='owner.username', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)
    can_edit = serializers.SerializerMethodField()
    version = serializers.IntegerField(min_value=1, required=False)

    class Meta:
        model = Record
        fields = ['id', 'form', 'form_name', 'owner', 'owner_name', 'department', 'department_name',
                  'title', 'year', 'period', 'status', 'data', 'schema_version', 'version',
                  'created_at', 'updated_at', 'can_edit']
        read_only_fields = ['id', 'owner', 'department', 'status', 'schema_version', 'created_at', 'updated_at']

    def get_can_edit(self, obj) -> bool:
        """Orienta la interfaz; no sustituye la comprobacion de permisos del servidor."""
        return can_edit(obj, self.context['request'].user)

    def validate(self, attrs):
        """Rechaza entradas incompatibles con estado, calendario, version o schema.

        En PATCH, omitir data conserva el objeto; enviarlo lo reemplaza completo.
        El limite de contenido es de 100000 bytes JSON UTF-8. Se muestran hasta
        diez errores de schema para evitar respuestas excesivamente extensas.
        """
        # DRF omite campos read-only: aqui se rechaza explicitamente su manipulacion.
        protected = {'owner', 'department', 'status', 'schema_version'} & self.initial_data.keys()
        if protected:
            raise serializers.ValidationError({key: 'Campo asignado por el servidor.' for key in protected})
        unknown = set(self.initial_data) - set(self.fields)
        if unknown:
            raise serializers.ValidationError({key: 'Campo desconocido.' for key in unknown})
        form = attrs.get('form', self.instance.form if self.instance else None)
        if not form or not form.is_active:
            raise serializers.ValidationError({'form': 'El formato no está disponible para captura.'})
        # La version del contenido puede avanzar solo mediante migracion explicita.
        if self.instance:
            if form.pk != self.instance.form_id:
                raise serializers.ValidationError({'form': 'No se puede cambiar el formato de un registro.'})
            if 'version' not in attrs:
                raise serializers.ValidationError({'version': 'Incluye la versión que estás editando.'})
            if self.instance.schema_version != form.schema_version:
                raise serializers.ValidationError({'data': 'El contrato cambió; se requiere una migración del borrador.'})
        elif 'version' in attrs:
            raise serializers.ValidationError({'version': 'La versión inicial la asigna el servidor.'})
        period = attrs.get('period', self.instance.period if self.instance else 1)
        if period > form.periods_per_year:
            raise serializers.ValidationError({'period': 'Periodo fuera del calendario de este formato.'})
        payload = attrs.get('data', self.instance.data if self.instance else {})
        if len(json.dumps(payload, ensure_ascii=False).encode('utf-8')) > 100_000:
            raise serializers.ValidationError({'data': 'El borrador excede 100 KB.'})
        errors = list(Draft202012Validator(form.data_schema).iter_errors(payload))
        if errors:
            raise serializers.ValidationError({'data': [
                schema_error_message(error) for error in errors[:10]
            ]})
        return attrs


def schema_error_message(error):
    """Mensajes españoles sin copiar texto inglés ni datos del usuario al error."""
    title = error.schema.get('title', 'Contenido')
    limits = {
        'maxLength': f'Use como máximo {error.validator_value} caracteres.',
        'minLength': f'Use al menos {error.validator_value} caracteres.',
        'required': 'Complete los campos obligatorios.',
        'additionalProperties': 'El contenido incluye campos no admitidos.',
        'type': 'El tipo de dato no es válido para este campo.',
        'enum': 'Seleccione una de las opciones disponibles.',
        'minimum': f'El valor mínimo es {error.validator_value}.',
        'maximum': f'El valor máximo es {error.validator_value}.',
    }
    return f'{title}: {limits.get(error.validator, "Revise el valor de este campo.")}'
