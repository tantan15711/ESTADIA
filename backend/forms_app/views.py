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
    status_code = 409
    default_detail = 'Otra sesion modifico este borrador. Conserva tus cambios y recarga antes de guardar.'
    default_code = 'version_conflict'


class FormDefinitionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = FormDefinition.objects.filter(is_active=True)
    serializer_class = FormDefinitionSerializer
    pagination_class = None


@extend_schema_view(list=extend_schema(parameters=[
    OpenApiParameter('form', str), OpenApiParameter('year', int), OpenApiParameter('search', str),
]))
class RecordViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                    mixins.UpdateModelMixin, viewsets.GenericViewSet):
    serializer_class = RecordSerializer
    permission_classes = [IsAuthenticated, RecordPermission]
    http_method_names = ['get', 'post', 'patch', 'head', 'options']
    queryset = Record.objects.select_related('form', 'owner', 'department')

    def get_queryset(self):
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
                    raise serializers.ValidationError({'year': 'Usa un ejercicio numerico.'})
                if not 2000 <= year <= 2100:
                    raise serializers.ValidationError({'year': 'Usa un ejercicio entre 2000 y 2100.'})
                queryset = queryset.filter(year=year)
            if params.get('search'):
                queryset = queryset.filter(title__icontains=params['search'][:180])
        return queryset

    @transaction.atomic
    def perform_create(self, serializer):
        user = self.request.user
        if not user.department_id:
            raise PermissionDenied('Solicita al administrador que te asigne un departamento.')
        record = serializer.save(owner=user, department=user.department,
                                 schema_version=serializer.validated_data['form'].schema_version)
        AuditEvent.objects.create(record=record, actor=user, action='created', version=record.version)

    @transaction.atomic
    def perform_update(self, serializer):
        attrs = dict(serializer.validated_data)
        expected = attrs.pop('version')
        # Compare-and-swap also prevents silent overwrites when two requests arrive simultaneously.
        updated = Record.objects.filter(pk=serializer.instance.pk, version=expected).update(
            **attrs, version=F('version') + 1, updated_at=timezone.now(),
        )
        if not updated:
            raise Conflict()
        serializer.instance.refresh_from_db()
        AuditEvent.objects.create(record=serializer.instance, actor=self.request.user,
                                  action='updated', version=serializer.instance.version)
