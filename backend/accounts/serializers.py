"""Contratos JSON de sesion; las respuestas nunca incluyen contrasenas."""

from rest_framework import serializers
from .models import User


class UserSerializer(serializers.ModelSerializer):
    """Datos de identidad: área del catálogo para permisos y departamento impreso."""

    department_name = serializers.CharField(source='department.name', read_only=True, default=None)
    affiliation = serializers.CharField(source='department.name', read_only=True, default='')
    role_label = serializers.CharField(source='get_role_display', read_only=True)
    immediate_supervisor = serializers.PrimaryKeyRelatedField(read_only=True)
    immediate_supervisor_name = serializers.SerializerMethodField()
    immediate_supervisor_position = serializers.CharField(source='immediate_supervisor.position', read_only=True, default=None)

    def get_immediate_supervisor_name(self, obj) -> str | None:
        boss = obj.immediate_supervisor
        return (boss.get_full_name() or boss.username) if boss else None
    planning_director_name = serializers.SerializerMethodField()

    def get_planning_director_name(self, obj) -> str | None:
        # Only the session response needs this lookup; never guess among several admins.
        if not self.context.get('include_institution'):
            return None
        heads = list(User.objects.filter(is_active=True, is_superuser=True, role=User.Role.SUPERADMIN)[:2])
        return (heads[0].get_full_name() or heads[0].username) if len(heads) == 1 else None

    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'role', 'role_label', 'department', 'department_name', 'department_text', 'affiliation', 'position', 'is_superuser', 'planning_access',
                  'report_submission_enabled', 'report_access_version', 'report_access_reason', 'report_access_changed_at',
                  'immediate_supervisor', 'immediate_supervisor_name', 'immediate_supervisor_position', 'planning_director_name', 'employment_started_on']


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
