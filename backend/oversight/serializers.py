"""Entradas estrictas: el cliente nunca asigna estados, identidad o porcentajes."""
from rest_framework import serializers
from planning.serializers import StrictInputMixin
from .models import ReportingWindow


class WindowInput(StrictInputMixin, serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    version = serializers.IntegerField(required=False, min_value=1)

    class Meta:
        model = ReportingWindow
        fields = ['id', 'version', 'kind', 'year', 'quarter', 'opens_at', 'closes_at', 'evaluation_date', 'enabled', 'evaluation_open']
        validators = []
        extra_kwargs = {key: {'required': True} for key in ['kind', 'year', 'quarter', 'opens_at', 'closes_at']}

    def validate(self, data):
        data['enabled'] = True
        if not 2026 <= data['year'] <= 2100:
            raise serializers.ValidationError('El ejercicio debe estar entre 2026 y 2100.')
        if (data['kind'] in {'pat', 'evaluation'} and data['quarter'] != 0) or (data['kind'] == 'report' and not 1 <= data['quarter'] <= 4):
            raise serializers.ValidationError('PAT y evaluación usan periodo 0; informes, trimestres 1 a 4.')
        if data['opens_at'] >= data['closes_at']:
            raise serializers.ValidationError('El cierre debe ser posterior a la apertura.')
        if data['kind'] != 'pat':
            data['evaluation_date'] = None
        if data.get('evaluation_open') and data['kind'] != 'pat':
            raise serializers.ValidationError('La evaluación anual solo se habilita en un periodo PAT.')
        return data


class WindowDeleteInput(StrictInputMixin, serializers.Serializer):
    version = serializers.IntegerField(min_value=1)
    confirm_assigned = serializers.BooleanField(default=False)


class AssignmentInput(StrictInputMixin, serializers.Serializer):
    """El revisor procede de la cuenta, nunca de una elección por entrega."""
    window = serializers.IntegerField(min_value=1)
    owner = serializers.IntegerField(min_value=1)


class BulkAssignmentInput(StrictInputMixin, serializers.Serializer):
    """Seleccion explícita de destinatarios para un periodo ya configurado."""
    window = serializers.IntegerField(min_value=1)
    version = serializers.IntegerField(min_value=1)
    owners = serializers.ListField(child=serializers.IntegerField(min_value=1), min_length=1, max_length=1000)

    def validate_owners(self, owners):
        if len(owners) != len(set(owners)):
            raise serializers.ValidationError('No repitas personas en la selección.')
        return owners


class SupervisorGroupInput(StrictInputMixin, serializers.Serializer):
    """Grupo completo de un director con la asignación observada por el cliente."""

    director = serializers.IntegerField(min_value=1)
    workers = serializers.ListField(child=serializers.IntegerField(min_value=1), max_length=500)
    expected = serializers.DictField(child=serializers.IntegerField(min_value=1, allow_null=True))
    effective_from = serializers.DateField()
    reason = serializers.CharField(max_length=500)


class EntryInput(StrictInputMixin, serializers.Serializer):
    id = serializers.UUIDField()
    action = serializers.UUIDField(allow_null=True)
    scheduled_month = serializers.IntegerField(min_value=1, max_value=12, allow_null=True, required=False)
    description = serializers.CharField(max_length=5000)
    unit = serializers.CharField(max_length=150)
    realized = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    performed_on = serializers.DateField(allow_null=True)
    explanation = serializers.CharField(max_length=10000, allow_blank=True)
    government_candidate = serializers.BooleanField()
    planned = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0, allow_null=True, required=False)
    details = serializers.CharField(max_length=10000, allow_blank=True, required=False)
    shortfall_reason = serializers.CharField(max_length=5000, allow_blank=True, required=False)
    impact = serializers.CharField(max_length=5000, allow_blank=True, required=False)
    evidence_url = serializers.URLField(max_length=500, allow_blank=True, required=False)


class DeliveryInput(StrictInputMixin, serializers.Serializer):
    version = serializers.IntegerField(min_value=1)
    plan = serializers.UUIDField()
    plan_version = serializers.IntegerField(min_value=1)
    entries = EntryInput(many=True, max_length=200, required=False)


class PrepareRecordInput(StrictInputMixin, serializers.Serializer):
    record_version = serializers.IntegerField(min_value=1)
    obligation_version = serializers.IntegerField(min_value=1)


class TransitionInput(StrictInputMixin, serializers.Serializer):
    version = serializers.IntegerField(min_value=1)
    action = serializers.ChoiceField(choices=['submit', 'approve', 'return', 'reopen'])
    note = serializers.CharField(max_length=3000, allow_blank=True, default='')
    issues = serializers.ListField(child=serializers.DictField(), max_length=200, required=False, default=list)

    def validate_issues(self, issues):
        """Cada marca identifica una sola actividad y exige una explicación concreta."""
        normalized, seen = [], set()
        for issue in issues:
            if set(issue) != {'target_id', 'comment'}:
                raise serializers.ValidationError('Cada observación requiere target_id y comment.')
            target = str(serializers.UUIDField().run_validation(issue['target_id']))
            comment = serializers.CharField(max_length=3000, allow_blank=False).run_validation(issue['comment']).strip()
            if target in seen or not comment:
                raise serializers.ValidationError('No repitas actividades y escribe el motivo de cada marca.')
            seen.add(target)
            normalized.append({'target_id': target, 'comment': comment})
        return normalized


class ExtensionInput(StrictInputMixin, serializers.Serializer):
    obligation = serializers.IntegerField(min_value=1)
    reason = serializers.CharField(max_length=3000)
    requested_until = serializers.DateTimeField()


class ExtensionDecisionInput(StrictInputMixin, serializers.Serializer):
    granted = serializers.BooleanField()
    until = serializers.DateTimeField(allow_null=True)
    note = serializers.CharField(max_length=3000)


class GovernmentInput(StrictInputMixin, serializers.Serializer):
    obligation = serializers.IntegerField(min_value=1)
    version = serializers.IntegerField(min_value=1)
    entry_id = serializers.UUIDField()
    suitable = serializers.BooleanField()
    reason = serializers.CharField(max_length=3000)


class ActionAssessmentInput(StrictInputMixin, serializers.Serializer):
    """La ausencia de dictamen usa version 0; cada cambio exige fundamento."""

    version = serializers.IntegerField(min_value=0)
    fulfilled = serializers.BooleanField()
    reason = serializers.CharField(max_length=3000, allow_blank=False)


class ReportAccessInput(StrictInputMixin, serializers.Serializer):
    """No admite is_active, rol ni privilegios: solo el permiso de enviar informes."""
    version = serializers.IntegerField(min_value=1)
    enabled = serializers.BooleanField()
    reason = serializers.CharField(max_length=1000)


class ExemptionInput(StrictInputMixin, serializers.Serializer):
    """Una exención cambia el denominador; requiere decisión del titular."""
    version = serializers.IntegerField(min_value=1)
    revoke = serializers.BooleanField(default=False)
    reason = serializers.CharField(max_length=3000, allow_blank=False)


class ExemptionRequestInput(StrictInputMixin, serializers.Serializer):
    obligation = serializers.IntegerField(min_value=1)
    reason = serializers.CharField(max_length=3000, allow_blank=False)


class ExemptionDecisionInput(StrictInputMixin, serializers.Serializer):
    granted = serializers.BooleanField()
    note = serializers.CharField(max_length=3000, allow_blank=False)


class HistoricalAccessInput(StrictInputMixin, serializers.Serializer):
    """Permiso individual temporal para informes de ejercicios cerrados."""
    version = serializers.IntegerField(min_value=1)
    until = serializers.DateTimeField(allow_null=True)
    reason = serializers.CharField(max_length=3000, allow_blank=False)
