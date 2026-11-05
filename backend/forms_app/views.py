"""API de catalogos y borradores con permisos, transacciones y version optimista."""

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from accounts.permissions import can_capture_documents
from .models import AuditEvent, FormDefinition, Record
from .deletion import delete_draft
from .permissions import RecordPermission, visible_records
from .serializers import FormDefinitionSerializer, RecordSerializer


def assigned_report_can_continue(user, form_id, year, quarter):
    """An assigned overdue report must remain writable even while new work is blocked."""
    if form_id != 'informe-trimestral':
        return False
    from oversight.models import Obligation
    return Obligation.objects.filter(owner=user, window__kind='report', window__year=year,
                                     window__quarter=quarter, state__in=['draft', 'correction']).exists()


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
    OpenApiParameter('form', str), OpenApiParameter('year', int), OpenApiParameter('period', int), OpenApiParameter('search', str),
]))
class RecordViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                    mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """Lista, crea y edita capturas; DELETE solo retira borradores no enviados."""

    serializer_class = RecordSerializer
    permission_classes = [IsAuthenticated, RecordPermission]
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']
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
            if params.get('period'):
                try:
                    period = int(params['period'])
                except ValueError:
                    raise serializers.ValidationError({'period': 'Usa un trimestre numérico.'})
                if not 1 <= period <= 4:
                    raise serializers.ValidationError({'period': 'Usa un trimestre entre 1 y 4.'})
                queryset = queryset.filter(period=period)
            for term in params.get('search', '')[:150].split():
                queryset = queryset.filter(Q(title__icontains=term) |
                                           Q(owner__username__icontains=term) |
                                           Q(owner__first_name__icontains=term) |
                                           Q(owner__last_name__icontains=term) |
                                           Q(department__name__icontains=term) |
                                           Q(department_text__icontains=term))
        return queryset

    @transaction.atomic
    def perform_create(self, serializer):
        """Asigna identidad del servidor y guarda borrador/auditoria de forma atomica."""
        user = self.request.user
        if not can_capture_documents(user):
            raise PermissionDenied('Este perfil solo consulta y revisa entregas; no presenta informes propios.')
        from oversight.services import guard_new_work, prior_report_block_reason
        data = serializer.validated_data
        if data['form'].pk == 'informe-trimestral':
            reason = prior_report_block_reason(user, data['year'], data['period'])
            if reason:
                raise PermissionDenied(reason)
        if not assigned_report_can_continue(user, data['form'].pk, data['year'], data['period']):
            guard_new_work(user)
        if not user.department_id:
            raise PermissionDenied('Solicita al Titular de Planeación que te asigne un área de adscripción.')
        record = serializer.save(owner=user, department=user.department,
                                 department_text=user.department_text.strip() or user.department.name,
                                 schema_version=serializer.validated_data['form'].schema_version)
        AuditEvent.objects.create(record=record, actor=user, action='created', version=record.version)

    @transaction.atomic
    def perform_update(self, serializer):
        """Compara e incrementa version en una sola escritura o responde 409.

        El fallo revierte la transaccion; no crea auditoria ni mezcla contenido.
        La instancia se recarga para serializar la version realmente guardada.
        """
        record = serializer.instance
        from oversight.models import Obligation
        if Obligation.objects.filter(source_record=record, state='exempt').exists():
            raise PermissionDenied('El informe exento es de solo lectura.')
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

    @extend_schema(request={'application/json': {'type': 'object', 'required': ['version'],
                                                  'properties': {'version': {'type': 'integer', 'minimum': 1}}}},
                   responses={204: None})
    def destroy(self, request, *args, **kwargs):
        """Borra un informe propio aún no enviado sin eliminar su entrega esperada."""
        record = self.get_object()
        from oversight.models import Obligation
        if Obligation.objects.filter(source_record=record, state='exempt').exists():
            raise PermissionDenied('El informe exento no puede eliminarse.')
        try:
            version = int(request.data.get('version'))
        except (ValueError, TypeError):
            raise serializers.ValidationError({'version': 'Incluye la versión del borrador.'})
        if version < 1:
            raise serializers.ValidationError({'version': 'La versión debe ser positiva.'})
        delete_draft(record, request.user, version)
        return Response(status=status.HTTP_204_NO_CONTENT)
