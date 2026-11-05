"""Validacion de entradas REST y adaptacion de modelos a respuestas JSON."""

import json
from django.utils import timezone
from jsonschema import Draft202012Validator
from rest_framework import serializers
from .models import FormDefinition, Record
from .permissions import can_edit


def quarterly_static_fields(owner, department, year, period, created_at=None, record_id=None):
    from oversight.models import Obligation
    delivery = Obligation.objects.filter(owner=owner, window__kind='report', window__year=year,
                                         window__quarter=period).select_related('supervisor').first()
    boss = delivery.supervisor if delivery else owner.immediate_supervisor
    approval = (delivery.events.filter(action='approve', snapshot__state='accepted').order_by('-id').first()
                if delivery and delivery.state == 'accepted' and delivery.source_record_id == record_id else None)
    elaborated_on = timezone.localdate(created_at).isoformat()
    work_area = department.name if department else ''
    return {
        'area_trabajo': work_area,
        'work_area': work_area,
        'month_year': elaborated_on[:7],
        'prepared_by': owner.get_full_name().strip(),
        'report_date': elaborated_on,
        'approved_by': boss.get_full_name().strip() if boss else '',
        'received_date': timezone.localdate(approval.created_at).isoformat() if approval else '',
    }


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
    can_delete = serializers.SerializerMethodField()
    workflow_state = serializers.SerializerMethodField()
    review_issues = serializers.SerializerMethodField()
    version = serializers.IntegerField(min_value=1, required=False)

    class Meta:
        model = Record
        fields = ['id', 'form', 'form_name', 'owner', 'owner_name', 'department', 'department_name', 'department_text',
                  'title', 'year', 'period', 'status', 'data', 'schema_version', 'version',
                  'created_at', 'updated_at', 'can_edit', 'can_delete', 'workflow_state', 'review_issues']
        read_only_fields = ['id', 'owner', 'department', 'department_text', 'status', 'schema_version', 'created_at', 'updated_at']

    def to_representation(self, instance):
        result = super().to_representation(instance)
        delivery = getattr(instance, 'official_delivery', None)
        if delivery and delivery.state == 'exempt':
            snapshot = delivery.exemption_snapshot
            result['title'] = snapshot.get('title', 'Informe Trimestral exento')
            result['data'] = {
                'work_area': snapshot.get('affiliation', ''),
                'area_trabajo': snapshot.get('affiliation', ''),
                'prepared_by': snapshot.get('owner_name', ''),
                'month_year': timezone.localdate(delivery.exempted_at).strftime('%Y-%m') if delivery.exempted_at else '',
                'report_date': timezone.localdate(delivery.exempted_at).isoformat() if delivery.exempted_at else '',
                'actions': [], 'pat_plan_id': '',
            }
            result['department_text'] = snapshot.get('department', '')
        return result

    def get_can_edit(self, obj) -> bool:
        """Orienta la interfaz; no sustituye la comprobacion de permisos del servidor."""
        return can_edit(obj, self.context['request'].user)

    def get_can_delete(self, obj) -> bool:
        from .deletion import deletion_block_reason
        return deletion_block_reason(obj, self.context['request'].user) is None

    def get_workflow_state(self, obj) -> str:
        delivery = getattr(obj, 'official_delivery', None)
        return delivery.get_state_display() if delivery else 'Borrador sin entrega oficial'

    def get_review_issues(self, obj) -> list:
        delivery = getattr(obj, 'official_delivery', None)
        if not delivery or delivery.state != 'correction':
            return []
        event = delivery.events.filter(action='return').select_related('actor').first()
        return [{'target_id': issue['target_id'], 'comment': issue['comment'],
                 'actor': event.actor.get_full_name() or event.actor.username}
                for issue in event.snapshot.get('issues', [])] if event else []

    def validate(self, attrs):
        """Rechaza entradas incompatibles con estado, calendario, version o schema.

        En PATCH, omitir data conserva el objeto; enviarlo lo reemplaza completo.
        El limite de contenido es de 100000 bytes JSON UTF-8. Se muestran hasta
        diez errores de schema para evitar respuestas excesivamente extensas.
        """
        # DRF omite campos read-only: aqui se rechaza explicitamente su manipulacion.
        protected = {'owner', 'department', 'department_text', 'status', 'schema_version', 'workflow_state', 'review_issues', 'can_delete'} & self.initial_data.keys()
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
        if form.pk == 'informe-trimestral' and not self.instance:
            if attrs.get('year', 0) < 2026:
                raise serializers.ValidationError({'year': 'El primer ejercicio del sistema es 2026.'})
            # El ejercicio y trimestre identifican el periodo abierto; la fecha de elaboración
            # se sigue fijando en quarterly_static_fields usando la fecha del servidor.
        if form.pk == 'informe-trimestral' and self.instance and attrs.get('year', self.instance.year) != self.instance.year:
            raise serializers.ValidationError({'year': 'El año de un informe guardado no se puede cambiar.'})
        if form.pk == 'informe-trimestral' and self.instance and period != self.instance.period:
            raise serializers.ValidationError({'period': 'El trimestre de un informe guardado no se puede cambiar.'})
        payload = attrs.get('data', self.instance.data if self.instance else {})
        if form.pk == 'informe-trimestral' and isinstance(payload, dict):
            owner = self.instance.owner if self.instance else self.context['request'].user
            department = self.instance.department if self.instance else owner.department
            year = attrs.get('year', self.instance.year if self.instance else None)
            payload = {**payload, **quarterly_static_fields(owner, department, year, period,
                                                              self.instance.created_at if self.instance else None,
                                                              self.instance.pk if self.instance else None)}
            attrs['data'] = payload
        if len(json.dumps(payload, ensure_ascii=False).encode('utf-8')) > 100_000:
            raise serializers.ValidationError({'data': 'El borrador excede 100 KB.'})
        errors = list(Draft202012Validator(form.data_schema).iter_errors(payload))
        if errors:
            raise serializers.ValidationError({'data': [
                schema_error_message(error) for error in errors[:10]
            ]})
        if form.pk == 'informe-trimestral' and payload.get('pat_plan_id'):
            from planning.models import AnnualPlan
            plan_id = serializers.UUIDField().run_validation(payload['pat_plan_id'])
            owner = self.instance.owner if self.instance else self.context['request'].user
            department = self.instance.department if self.instance else owner.department
            year = attrs.get('year', self.instance.year if self.instance else None)
            plan = AnnualPlan.objects.filter(pk=plan_id, owner=owner, department=department, year=year).first()
            if not plan:
                raise serializers.ValidationError({'data': 'El PAT seleccionado no pertenece al responsable, área y año del informe.'})
            action_ids = {str(action.pk) for action in plan.actions.filter(is_active=True)}
            if any(action.get('pat_action_id') and action['pat_action_id'] not in action_ids
                   for action in payload.get('actions', [])):
                raise serializers.ValidationError({'data': 'Hay acciones vinculadas a otro PAT o ya archivadas.'})
        elif form.pk == 'informe-trimestral' and any(action.get('pat_action_id') for action in payload.get('actions', [])):
            raise serializers.ValidationError({'data': 'Selecciona el PAT de origen antes de guardar acciones vinculadas.'})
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
