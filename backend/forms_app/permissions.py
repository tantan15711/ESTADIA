"""Politica inicial de acceso: separar visibilidad de permiso de escritura."""

from django.db.models import Q
from rest_framework.permissions import BasePermission, SAFE_METHODS


def visible_records(queryset, user):
    """Filtra un queryset para un usuario autenticado antes de listar o buscar UUID.

    Todos ven lo propio; cada jefe ve solo entregas que tiene asignadas.
    Planeación autorizada ve todo. Un registro fuera de alcance devuelve 404.
    """
    if user.is_superuser or (user.role == 'auxiliar' and user.planning_access):
        return queryset
    scope = Q(owner=user)
    # En PAT, conservar visibilidad del jefe explicitamente asignado aunque
    # despues cambie su departamento. No concede permiso de edicion.
    if queryset.model._meta.label_lower == 'planning.annualplan':
        scope |= Q(obligations__window__deleted_at__isnull=True, obligations__supervisor=user) | Q(
            obligations__window__deleted_at__isnull=True, obligations__review_steps__reviewer=user)
    if queryset.model._meta.label_lower == 'forms_app.record':
        scope |= Q(official_delivery__window__deleted_at__isnull=True, official_delivery__review_steps__reviewer=user)
    return queryset.filter(scope).distinct()


def can_edit(record, user):
    """Permite escribir solo al propietario o al superusuario Django."""
    if not (user.is_superuser or record.owner_id == user.id):
        return False
    delivery = getattr(record, 'official_delivery', None)
    return delivery is None or (delivery.window.deleted_at is None and delivery.state in {'draft', 'correction'})


class RecordPermission(BasePermission):
    """Protege escrituras sobre objetos previamente filtrados por visible_records.

    No usar esta clase sola: los metodos de lectura dependen del queryset
    restringido y la vista debe exigir autenticacion por separado.
    """

    def has_object_permission(self, request, view, obj):
        return request.method in SAFE_METHODS or can_edit(obj, request.user)
