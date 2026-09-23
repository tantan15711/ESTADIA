"""Catalogos editables y PAT de solo lectura para no saltarse version/auditoria."""

from django.contrib import admin
from forms_app.admin import ReadOnlyAdmin
from .models import AlignmentReference, AnnualPlan, PlannedAction, PlanEvent


@admin.register(AlignmentReference)
class AlignmentAdmin(admin.ModelAdmin):
    """Gestiona referencias oficiales; clean impide reescribir entradas utilizadas."""

    list_display = ['framework', 'code', 'label', 'edition', 'is_active']
    list_filter = ['framework', 'is_active', 'edition']
    search_fields = ['code', 'label']


@admin.register(AnnualPlan)
class AnnualPlanAdmin(ReadOnlyAdmin):
    list_display = ['year', 'responsible_name', 'department', 'version', 'updated_at']
    list_filter = ['year', 'department']


admin.site.register(PlannedAction, ReadOnlyAdmin)
admin.site.register(PlanEvent, ReadOnlyAdmin)
