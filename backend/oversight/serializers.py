"""Entradas estrictas: el cliente nunca asigna estados, identidad o porcentajes."""
from rest_framework import serializers
from planning.serializers import StrictInputMixin
from .models import ReportingWindow


class WindowInput(StrictInputMixin, serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    version = serializers.IntegerField(required=False, min_value=1)

    class Meta:
        model = ReportingWindow
        fields = ['id', 'version', 'kind', 'year', 'quarter', 'opens_at', 'closes_at', 'evaluation_date', 'report_max_days', 'enabled']
        validators = []
        extra_kwargs = {key: {'required': True} for key in ['kind', 'year', 'quarter', 'opens_at', 'closes_at', 'evaluation_date', 'report_max_days', 'enabled']}

    def validate(self, data):
        if not 2000 <= data['year'] <= 2100:
            raise serializers.ValidationError('Ejercicio fuera de rango.')
        if (data['kind'] == 'pat' and data['quarter'] != 0) or (data['kind'] == 'report' and not 1 <= data['quarter'] <= 4):
            raise serializers.ValidationError('PAT usa periodo 0; informes, trimestres 1 a 4.')
        if data['opens_at'] >= data['closes_at']:
            raise serializers.ValidationError('El cierre debe ser posterior a la apertura.')
        if data['report_max_days'] < 1:
            raise serializers.ValidationError('El plazo por actividad debe ser al menos un día.')
        return data


class AssignmentInput(StrictInputMixin, serializers.Serializer):
    """El revisor procede de la cuenta, nunca de una elección por entrega."""
    window = serializers.IntegerField(min_value=1)
    owner = serializers.IntegerField(min_value=1)


class SupervisorGroupInput(StrictInputMixin, serializers.Serializer):
    """Grupo completo de un director con la asignación observada por el cliente."""

    director = serializers.IntegerField(min_value=1)
    workers = serializers.ListField(child=serializers.IntegerField(min_value=1), max_length=500)
    expected = serializers.DictField(child=serializers.IntegerField(min_value=1, allow_null=True))


class EntryInput(StrictInputMixin, serializers.Serializer):
    id = serializers.UUIDField()
    action = serializers.UUIDField(allow_null=True)
    description = serializers.CharField(max_length=5000)
    unit = serializers.CharField(max_length=150)
    realized = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    performed_on = serializers.DateField(allow_null=True)
    explanation = serializers.CharField(max_length=3000, allow_blank=True)
    government_candidate = serializers.BooleanField()


class DeliveryInput(StrictInputMixin, serializers.Serializer):
    version = serializers.IntegerField(min_value=1)
    plan = serializers.UUIDField()
    plan_version = serializers.IntegerField(min_value=1)
    entries = EntryInput(many=True, max_length=200, required=False)


class TransitionInput(StrictInputMixin, serializers.Serializer):
    version = serializers.IntegerField(min_value=1)
    action = serializers.ChoiceField(choices=['submit', 'approve', 'return', 'reopen'])
    note = serializers.CharField(max_length=3000, allow_blank=True, default='')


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


class ReportAccessInput(StrictInputMixin, serializers.Serializer):
    """No admite is_active, rol ni privilegios: solo el permiso de enviar informes."""
    version = serializers.IntegerField(min_value=1)
    enabled = serializers.BooleanField()
    reason = serializers.CharField(max_length=1000)
