"""Consulta de auditoria en Django; las escrituras usan la API transaccional."""
from django.contrib import admin
from forms_app.admin import ReadOnlyAdmin
from .models import ReportingWindow, EvaluationAssignment, Obligation, Extension, ExemptionRequest, GovernmentDecision, ActionAssessment, WorkflowEvent

for model in [ReportingWindow, EvaluationAssignment, Obligation, Extension, ExemptionRequest, GovernmentDecision, ActionAssessment, WorkflowEvent]:
    admin.site.register(model, ReadOnlyAdmin)
