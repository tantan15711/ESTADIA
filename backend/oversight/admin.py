"""Consulta de auditoria en Django; las escrituras usan la API transaccional."""
from django.contrib import admin
from forms_app.admin import ReadOnlyAdmin
from .models import ReportingWindow, Obligation, Extension, GovernmentDecision, WorkflowEvent

for model in [ReportingWindow, Obligation, Extension, GovernmentDecision, WorkflowEvent]:
    admin.site.register(model, ReadOnlyAdmin)
