"""API de catalogos y borradores con permisos, transacciones y version optimista."""

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, serializers, viewsets
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from .models import AuditEvent, FormDefinition, Record
from .permissions import RecordPermission, visible_records
from .serializers import FormDefinitionSerializer, RecordSerializer


class Conflict(APIException):
    """HTTP 409: el cliente intento guardar sobre una version que ya cambio."""

    status_code = 409
    default_detail = 'Otra sesión modificó este borrador. Conserva tus cambios y recarga antes de guardar.'
    default_code = 'version_conflict'


class FormDefinitionViewSet(viewsets.ReadOnlyModelViewSet):
    """Consulta formatos activos; devuelve una lista sin paginacion."""

    queryset = FormDefinition.objects.filter(is_active=True)
    serializer_class = FormDefinitionSerializer
    pagination_class = None


@extend_schema_view(list=extend_schema(parameters=[
    OpenApiParameter('form', str), OpenApiParameter('year', int), OpenApiParameter('search', str),
]))
class RecordViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                    mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Lista, crea, consulta y actualiza borradores; no admite PUT ni DELETE."""

    serializer_class = RecordSerializer
    permission_classes = [IsAuthenticated, RecordPermission]
    http_method_names = ['get', 'post', 'patch', 'head', 'options']
    queryset = Record.objects.select_related('form', 'owner', 'department')

    def get_queryset(self):
        """Restringe visibilidad siempre y aplica filtros solo al listado.

        La generacion OpenAPI usa un queryset vacio sin requerir un usuario real.
        select_related evita consultas adicionales por las etiquetas de la respuesta.
        """
        if getattr(self, 'swagger_fake_view', False):
            return self.queryset.none()
        queryset = visible_records(self.queryset, self.request.user)
        if self.action == 'list':
            params = self.request.query_params
            if params.get('form'):
                queryset = queryset.filter(form_id=params['form'])
            if params.get('year'):
                try:
                    year = int(params['year'])
                except ValueError:
                    raise serializers.ValidationError({'year': 'Usa un ejercicio numérico.'})
                if not 2000 <= year <= 2100:
                    raise serializers.ValidationError({'year': 'Usa un ejercicio entre 2000 y 2100.'})
                queryset = queryset.filter(year=year)
            if params.get('search'):
                queryset = queryset.filter(title__icontains=params['search'][:180])
        return queryset

    @transaction.atomic
    def perform_create(self, serializer):
        """Asigna identidad del servidor y guarda borrador/auditoria de forma atomica."""
        user = self.request.user
        from oversight.services import guard_new_work
        guard_new_work(user)
        if not user.department_id:
            raise PermissionDenied('Solicita al administrador que te asigne un departamento.')
        record = serializer.save(owner=user, department=user.department,
                                 schema_version=serializer.validated_data['form'].schema_version)
        AuditEvent.objects.create(record=record, actor=user, action='created', version=record.version)

    @transaction.atomic
    def perform_update(self, serializer):
        """Compara e incrementa version en una sola escritura o responde 409.

        El fallo revierte la transaccion; no crea auditoria ni mezcla contenido.
        La instancia se recarga para serializar la version realmente guardada.
        """
        from oversight.services import guard_new_work
        guard_new_work(self.request.user)
        attrs = dict(serializer.validated_data)
        expected = attrs.pop('version')
        # El WHERE incluye la version: dos solicitudes no pueden sobrescribirla en silencio.
        # QuerySet.update no ejecuta save/auto_now; actualizar la fecha explicitamente.
        updated = Record.objects.filter(pk=serializer.instance.pk, version=expected).update(
            **attrs, version=F('version') + 1, updated_at=timezone.now(),
        )
        if not updated:
            raise Conflict()
        serializer.instance.refresh_from_db()
        AuditEvent.objects.create(record=serializer.instance, actor=self.request.user,
                                  action='updated', version=serializer.instance.version)
