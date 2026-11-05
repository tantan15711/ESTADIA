"""API PAT y precargas futuras, protegidas por el mismo ambito que los borradores.

El editor puede enviar el PAT guardado; la revisión reutiliza oversight.
PDF exporta la versión guardada. No hay firma electrónica.
"""

from django.shortcuts import get_object_or_404
from django.http import HttpResponse
from django.db.models import Prefetch, Q
from drf_spectacular.utils import extend_schema, extend_schema_view, OpenApiParameter
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from accounts.permissions import can_capture_documents
from forms_app.permissions import RecordPermission, visible_records
from forms_app.deletion import delete_draft
from .models import AlignmentReference, AnnualPlan, PlannedAction
from .serializers import AlignmentSerializer, AnnualPlanSerializer, QuarterlySourceSerializer, PriorYearSerializer, SubmitPlanSerializer, EvaluationInput
from .services import create_plan, update_plan, evaluate_plan
from .pdf import render_pat
from .renderers import PDFRenderer
from rest_framework.renderers import JSONRenderer


def parse_integer(value, name, lower, upper):
    """No permitir que una consulta invalida se convierta en un listado mas amplio."""
    try:
        result = int(value)
    except (ValueError, TypeError):
        raise serializers.ValidationError({name: 'Se requiere un número entero.'})
    if not lower <= result <= upper:
        raise serializers.ValidationError({name: f'Usa un valor entre {lower} y {upper}.'})
    return result


class AlignmentViewSet(viewsets.ReadOnlyModelViewSet):
    """Consulta para selectores; altas/versionado se realizan desde el admin Django."""

    queryset = AlignmentReference.objects.all()
    serializer_class = AlignmentSerializer
    pagination_class = None


@extend_schema_view(list=extend_schema(parameters=[OpenApiParameter('year', int), OpenApiParameter('search', str)]))
class AnnualPlanViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                        mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """Captura de PAT; PATCH y DELETE requieren la versión vigente."""

    queryset = AnnualPlan.objects.select_related('owner', 'department').prefetch_related(
        Prefetch('actions', queryset=PlannedAction.objects.select_related('pide', 'cacei', 'seaes').prefetch_related('schedule')),
    )
    serializer_class = AnnualPlanSerializer
    permission_classes = [IsAuthenticated, RecordPermission]
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        """Reusa politica conservadora: propio; director lee area; superusuario ve todo."""
        if getattr(self, 'swagger_fake_view', False):
            return self.queryset.none()
        result = visible_records(self.queryset, self.request.user)
        if self.action == 'list':
            params = self.request.query_params
            if params.get('year'):
                result = result.filter(year=parse_integer(params['year'], 'year', 2000, 2100))
            for term in params.get('search', '')[:150].split():
                result = result.filter(Q(responsible_name__icontains=term) |
                                       Q(owner__username__icontains=term) |
                                       Q(department__name__icontains=term) |
                                       Q(department_text__icontains=term))
        return result

    def perform_create(self, serializer):
        """No aceptar propietario ni área de adscripción enviados por React."""
        if not can_capture_documents(self.request.user):
            raise PermissionDenied('Este perfil solo consulta y revisa entregas; no presenta PAT propio.')
        if not self.request.user.department_id:
            raise PermissionDenied('Solicita al Titular de Planeación que te asigne un área de adscripción.')
        serializer.instance = create_plan(serializer.validated_data, self.request.user)

    def perform_update(self, serializer):
        serializer.instance = update_plan(serializer.instance, serializer.validated_data, self.request.user)

    @extend_schema(request={'application/json': {'type': 'object', 'required': ['version'],
                                                  'properties': {'version': {'type': 'integer', 'minimum': 1}}}},
                   responses={204: None})
    def destroy(self, request, *args, **kwargs):
        """El propietario retira un borrador no enviado; la obligación queda pendiente."""
        plan = self.get_object()
        version = parse_integer(request.data.get('version'), 'version', 1, 2147483647)
        delete_draft(plan, request.user, version)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=SubmitPlanSerializer, responses=AnnualPlanSerializer)
    @action(detail=True, methods=['post'])
    def submit(self, request, pk=None):
        """Envía la versión visible al jefe asignado, sin guardar cambios implícitos."""
        from oversight.services import submit_saved_plan
        plan = self.get_object()
        data = SubmitPlanSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        updated = submit_saved_plan(plan, request.user, data.validated_data['version'])
        return Response(self.get_serializer(updated).data)

    @extend_schema(request=EvaluationInput, responses=AnnualPlanSerializer)
    @action(detail=True, methods=['post'], url_path='evaluation')
    def evaluation(self, request, pk=None):
        """Guarda la evaluación del mismo ejercicio sin reabrir la planeación aprobada."""
        plan = self.get_object()
        data = EvaluationInput(data=request.data)
        data.is_valid(raise_exception=True)
        updated = evaluate_plan(plan, data.validated_data, request.user)
        return Response(self.get_serializer(updated).data)

    @extend_schema(responses={(200, 'application/pdf'): bytes}, parameters=[OpenApiParameter('version', int, required=True)])
    @action(detail=True, methods=['get'], url_path='pdf', renderer_classes=[JSONRenderer, PDFRenderer])
    def pdf(self, request, pk=None):
        """La misma autorizacion del detalle protege el PDF; no hay archivos publicos.

        Version obliga al cliente a descargar lo que acaba de guardar/ver. Si otro
        usuario escribio, no entregar silenciosamente una edicion diferente.
        """
        from forms_app.views import Conflict
        plan = self.get_object()
        if plan.obligations.filter(window__kind='pat', state='exempt').exists():
            raise PermissionDenied('El PAT exento se consulta como constancia sin actividades en Entregas.')
        version = parse_integer(request.query_params.get('version'), 'version', 1, 2147483647)
        if version != plan.version:
            raise Conflict()
        # Materializar hijos antes de generar y verificar que no cambio el agregado.
        content = render_pat(plan)
        if AnnualPlan.objects.get(pk=plan.pk).version != version:
            raise Conflict()
        response = HttpResponse(content, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="PAT-{plan.year}-{plan.id}.pdf"'
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        return response

    @extend_schema(parameters=[OpenApiParameter('quarter', int, required=True)], responses=QuarterlySourceSerializer)
    @action(detail=True, methods=['get'], url_path='quarterly-source')
    def quarterly_source(self, request, pk=None):
        """Recupera una vez cada accion activa con al menos un mes del trimestre.

        El programado del PAT es el número anual de meses seleccionados;
        no se divide en metas de unidades trimestrales.
        """
        plan = self.get_object()
        if plan.obligations.filter(window__kind='pat', state='exempt').exists():
            raise PermissionDenied('El PAT exento no contiene acciones para un informe.')
        quarter = parse_integer(request.query_params.get('quarter'), 'quarter', 1, 4)
        months = list(range(quarter * 3 - 2, quarter * 3 + 1))
        actions = [a for a in plan.actions.all() if a.is_active and any(m.month in months for m in a.schedule.all())]
        return Response(QuarterlySourceSerializer({
            'plan_id': plan.pk, 'year': plan.year, 'plan_version': plan.version,
            'quarter': quarter, 'months': months, 'actions': actions,
            'tracking_available': False, 'quarterly_target': None,
        }).data)

    @extend_schema(parameters=[OpenApiParameter('year', int, required=True), OpenApiParameter('plan', str)], responses=PriorYearSerializer)
    @action(detail=False, methods=['get'], url_path='prior-year')
    def prior_year(self, request):
        """Consulta el ano anterior al seleccionado, aun antes de guardar el nuevo PAT.

        Para editar un PAT ajeno autorizado, plan identifica su propietario y area.
        Nunca aceptar un owner arbitrario. Varios borradores se devuelven separados.
        """
        year = parse_integer(request.query_params.get('year'), 'year', 2000, 2100)
        owner, department = request.user, request.user.department
        plan_id = request.query_params.get('plan')
        if plan_id:
            try:
                plan_id = serializers.UUIDField().run_validation(plan_id)
            except serializers.ValidationError:
                raise serializers.ValidationError({'plan': 'UUID de PAT no válido.'})
            plan = get_object_or_404(self.get_queryset(), pk=plan_id)
            owner, department = plan.owner, plan.department
        plans = self.get_queryset().filter(owner=owner, department=department, year=year - 1).exclude(
            obligations__window__kind='pat', obligations__window__deleted_at__isnull=True,
            obligations__state='exempt')
        source = [{
            'id': p.id, 'year': p.year, 'responsible_name': p.responsible_name,
            'actions': [a for a in p.actions.all() if a.is_active],
        } for p in plans]
        return Response(PriorYearSerializer({
            'evaluation_year': year - 1, 'plans': source,
            'tracking_available': False, 'fulfillment_percentage': None,
        }).data)
