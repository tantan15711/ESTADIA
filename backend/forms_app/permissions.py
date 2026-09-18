from django.db.models import Q
from rest_framework.permissions import BasePermission, SAFE_METHODS


def visible_records(queryset, user):
    if user.is_superuser:
        return queryset
    scope = Q(owner=user)
    if user.role == 'director' and user.department_id:
        scope |= Q(department_id=user.department_id)
    return queryset.filter(scope)


def can_edit(record, user):
    return user.is_superuser or record.owner_id == user.id


class RecordPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        return request.method in SAFE_METHODS or can_edit(obj, request.user)
