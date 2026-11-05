"""Contrato PAT: validacion de borradores y salida utilizable por React/Informes.

Los campos de servidor se rechazan si se envian, incluso aunque DRF normalmente
los ignoraria. La autorizacion real sigue en la vista; can_edit solo orienta UI.
"""

from rest_framework import serializers
from forms_app.permissions import can_edit
from .models import AlignmentReference, AnnualPlan, PlannedAction
from .services import evaluation_status, evaluation_progress


class StrictInputMixin:
    """Evita aceptar silenciosamente campos inventados, calculados o protegidos."""

    def to_internal_value(self, data):
        if isinstance(data, dict):
            writable = {name for name, field in self.fields.items() if not field.read_only}
            invalid = set(data) - writable
            if invalid:
                raise serializers.ValidationError({name: 'Campo desconocido o asignado por el servidor.' for name in invalid})
        return super().to_internal_value(data)


class AlignmentSerializer(serializers.ModelSerializer):
    """Incluye referencias inactivas para poder mostrar una seleccion historica."""

    class Meta:
        model = AlignmentReference
        fields = ['id', 'framework', 'code', 'label', 'edition', 'is_active']


class SubmitPlanSerializer(StrictInputMixin, serializers.Serializer):
    """El envío usa la versión guardada; no acepta contenido ni un jefe del cliente."""

    version = serializers.IntegerField(min_value=1)


class PlannedActionSerializer(StrictInputMixin, serializers.ModelSerializer):
    """UUID opcional solo para actualizar acciones del mismo PAT; numero de servidor.

    months es una lista completa si se envia, no una operacion de anadir meses.
    La fila de meses realizados solo se modifica mediante la evaluación anual.
    """

    id = serializers.UUIDField(required=False)
    months = serializers.ListField(child=serializers.IntegerField(min_value=1, max_value=12), max_length=12, required=False)

    class Meta:
        model = PlannedAction
        fields = ['id', 'number', 'description', 'unit', 'planned_quantity', 'realized_months', 'pide', 'cacei', 'seaes', 'months', 'is_active']
        read_only_fields = ['number', 'planned_quantity', 'realized_months']

    def validate_months(self, value):
        """No confundir dos selecciones del mismo mes con dos actividades."""
        if len(value) != len(set(value)):
            raise serializers.ValidationError('No repitas meses.')
        return sorted(value)

    def to_representation(self, instance):
        result = super().to_representation(instance)
        result['months'] = [item.month for item in instance.schedule.all()]
        result['planned_quantity'] = str(len(result['months']))
        return result


class AnnualPlanSerializer(StrictInputMixin, serializers.ModelSerializer):
    """Payload agregado: omitir actions conserva; enviarlo sincroniza y archiva ausentes."""

    actions = PlannedActionSerializer(many=True, required=False, max_length=200)
    version = serializers.IntegerField(min_value=1, required=False)
    evaluation_year = serializers.IntegerField(read_only=True)
    document_code = serializers.SerializerMethodField()
    owner_name = serializers.CharField(source='owner.username', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)
    can_edit = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()
    workflow_state = serializers.SerializerMethodField()
    can_evaluate = serializers.SerializerMethodField()
    evaluation_block_reason = serializers.SerializerMethodField()
    evaluation_progress = serializers.SerializerMethodField()
    review_feedback = serializers.SerializerMethodField()

    class Meta:
        model = AnnualPlan
        fields = ['id', 'document_code', 'owner', 'owner_name', 'department', 'department_name',
                  'department_text', 'year', 'evaluation_year', 'responsible_name', 'affiliation', 'evaluation_achievements',
                  'responsible_position', 'supervisor_name', 'supervisor_position', 'planning_director_name',
                  'evaluation_causes', 'next_year_decisions', 'status', 'version', 'actions',
                  'legacy_prior_year_evaluation', 'created_at', 'updated_at', 'can_edit', 'can_delete', 'workflow_state', 'can_evaluate',
                  'evaluation_block_reason', 'evaluation_progress', 'review_feedback']
        read_only_fields = ['id', 'owner', 'department', 'department_text', 'status', 'created_at', 'updated_at',
                            'evaluation_achievements', 'evaluation_causes', 'next_year_decisions',
                            'legacy_prior_year_evaluation']

    def get_document_code(self, obj) -> str:
        return 'DP-RG.01'

    def get_can_edit(self, obj) -> bool:
        from oversight.models import Obligation
        return (can_edit(obj, self.context['request'].user)
                and not Obligation.all_objects.filter(plan=obj, window__kind='pat', window__deleted_at__isnull=False).exists()
                and not obj.obligations.filter(window__kind='pat').exclude(state__in=['draft', 'correction']).exists())

    def get_can_delete(self, obj) -> bool:
        from forms_app.deletion import deletion_block_reason
        return deletion_block_reason(obj, self.context['request'].user) is None

    def get_workflow_state(self, obj) -> str:
        item = obj.obligations.filter(window__kind='pat').first()
        return item.get_state_display() if item else 'Borrador'

    def get_can_evaluate(self, obj) -> bool:
        return evaluation_status(obj, self.context['request'].user)[0]

    def get_evaluation_block_reason(self, obj) -> str:
        return evaluation_status(obj, self.context['request'].user)[1]

    def get_evaluation_progress(self, obj) -> list:
        return evaluation_progress(obj) if self.context['view'].action in {'retrieve', 'evaluation'} else []

    def to_representation(self, instance):
        result = super().to_representation(instance)
        exempt = instance.obligations.filter(window__kind='pat', state='exempt').first()
        if exempt:
            snapshot = exempt.exemption_snapshot
            result.update(workflow_state='PAT exento', actions=[],
                          responsible_name=snapshot.get('owner_name', ''),
                          affiliation=snapshot.get('affiliation', ''),
                          department_text=snapshot.get('department', ''),
                          evaluation_achievements=[], evaluation_causes='', next_year_decisions='',
                          evaluation_progress=[])
            return result
        if self.context['view'].action in {'retrieve', 'evaluation'}:
            from .services import accepted_action_progress
            from oversight.models import Obligation
            progress = accepted_action_progress(instance)
            exempt_quarters = set(Obligation.objects.filter(owner=instance.owner, window__kind='report',
                window__year=instance.year, state='exempt').values_list('window__quarter', flat=True))
            for action in result['actions']:
                values = progress.get(str(action['id']), {'realized': 0, 'realized_months': []})
                action['realized_months'] = values['realized_months']
                action['realized_count'] = values['realized']
                action['exempt_months'] = [month for month in action['months'] if (month - 1) // 3 + 1 in exempt_quarters]
        return result

    def get_review_feedback(self, obj) -> dict | None:
        item = obj.obligations.filter(window__kind='pat', state='correction').first()
        if not item:
            return None
        event = item.events.filter(action='return').select_related('actor').first()
        if not event:
            return None
        return {'note': event.note, 'actor': event.actor.get_full_name() or event.actor.username,
                'issues': event.snapshot.get('issues', [])}


    def validate(self, attrs):
        """Comprueba version, pertenencia de UUID y correspondencia de cada marco.

        Se conserva una referencia inactiva ya usada, pero no puede asignarse
        a otra accion. Esta excepcion permite editar sin reescribir historicos.
        """
        if self.instance and 'version' not in attrs:
            raise serializers.ValidationError({'version': 'Incluye la versión que estás editando.'})
        if not self.instance and 'version' in attrs:
            raise serializers.ValidationError({'version': 'La versión inicial la asigna el servidor.'})
        if self.instance and 'year' in attrs and attrs['year'] != self.instance.year:
            raise serializers.ValidationError({'year': 'El año de un PAT guardado no se puede cambiar.'})
        if not self.instance and attrs.get('year', 0) < 2026:
            raise serializers.ValidationError({'year': 'El primer ejercicio del sistema es 2026.'})
        existing = {a.id: a for a in self.instance.actions.all()} if self.instance else {}
        seen = set()
        errors = []
        for data in attrs.get('actions', []):
            error = {}
            action_id = data.get('id')
            old = existing.get(action_id)
            if action_id and (old is None or action_id in seen):
                error['id'] = 'Acción ajena al PAT o UUID repetido.'
            seen.add(action_id) if action_id else None
            for key in ['pide', 'cacei', 'seaes']:
                ref = data.get(key)
                if ref and (ref.framework != key.upper() or (not ref.is_active and (not old or getattr(old, f'{key}_id') != ref.pk))):
                    error[key] = 'Elige una referencia activa del marco correspondiente.'
            errors.append(error)
        if any(errors):
            raise serializers.ValidationError({'actions': errors})
        return attrs


class EvaluationInput(StrictInputMixin, serializers.Serializer):
    """Edición independiente, disponible solo al cerrar el ciclo anual."""

    version = serializers.IntegerField(min_value=1)
    evaluation_achievements = serializers.ListField(
        child=serializers.CharField(max_length=2000, allow_blank=True), max_length=100)
    evaluation_causes = serializers.CharField(max_length=10000, allow_blank=True)
    next_year_decisions = serializers.CharField(max_length=10000, allow_blank=True)
    def validate_evaluation_achievements(self, value):
        for index, paragraph in enumerate(value, 1):
            if len(paragraph.split()) > 100:
                raise serializers.ValidationError(f'El logro {index} excede 100 palabras.')
        return [paragraph for paragraph in value if paragraph.strip()]


class QuarterlySourceSerializer(serializers.Serializer):
    """Contrato de precarga, NO un informe ni una escritura de avances."""

    plan_id = serializers.UUIDField()
    year = serializers.IntegerField()
    plan_version = serializers.IntegerField()
    quarter = serializers.IntegerField()
    months = serializers.ListField(child=serializers.IntegerField())
    actions = PlannedActionSerializer(many=True)
    tracking_available = serializers.BooleanField()
    quarterly_target = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True)


class PriorPlanSerializer(serializers.Serializer):
    """Identifica cada borrador anterior por separado; no los suma como planes oficiales."""

    id = serializers.UUIDField()
    year = serializers.IntegerField()
    responsible_name = serializers.CharField()
    actions = PlannedActionSerializer(many=True)


class PriorYearSerializer(serializers.Serializer):
    """Ausencia de seguimiento es null, nunca 0% de cumplimiento inventado."""

    evaluation_year = serializers.IntegerField()
    plans = PriorPlanSerializer(many=True)
    tracking_available = serializers.BooleanField()
    fulfillment_percentage = serializers.FloatField(allow_null=True)
