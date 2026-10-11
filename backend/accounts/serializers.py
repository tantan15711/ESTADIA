"""Contratos JSON de sesion; las respuestas nunca incluyen contrasenas."""

from rest_framework import serializers
from .models import User


class UserSerializer(serializers.ModelSerializer):
    """Datos de identidad para React, con etiquetas y departamento nullable."""

    department_name = serializers.CharField(source='department.name', read_only=True, default=None)
    role_label = serializers.CharField(source='get_role_display', read_only=True)
    immediate_supervisor = serializers.PrimaryKeyRelatedField(read_only=True)
    immediate_supervisor_name = serializers.CharField(source='immediate_supervisor.username', read_only=True, default=None)

    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'role', 'role_label', 'department', 'department_name', 'is_superuser', 'planning_access',
                  'report_submission_enabled', 'report_access_version', 'report_access_reason', 'report_access_changed_at',
                  'immediate_supervisor', 'immediate_supervisor_name']


class LoginSerializer(serializers.Serializer):
    """Valida la entrada sin recortar espacios de la contrasena."""

    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=1024)


class AuthResponseSerializer(serializers.Serializer):
    """Describe para OpenAPI el usuario y token CSRF renovado tras login."""

    user = UserSerializer()
    csrf_token = serializers.CharField()


class CsrfSerializer(serializers.Serializer):
    """Describe el token que el cliente recibe por JSON, no leyendo cookies."""

    csrf_token = serializers.CharField()


class HealthSerializer(serializers.Serializer):
    """Describe la respuesta de disponibilidad del proceso HTTP."""

    status = serializers.CharField()
