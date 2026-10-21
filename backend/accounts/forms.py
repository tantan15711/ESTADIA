"""Ayudas del administrador en español, sin reemplazar validaciones de Django."""
from django import forms
from django.contrib.auth.forms import AdminPasswordChangeForm, AdminUserCreationForm, UserChangeForm
from django.utils import timezone
from .models import AssignmentHistory, User


class SpanishPasswordHelpMixin:
    """No anunciar LDAP o inicio de sesión único: no están implementados en SGOE."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'usable_password' in self.fields:
            self.fields['usable_password'].help_text = (
                'Habilitado permite iniciar sesión con una contraseña. '
                'Deshabilitado impide el acceso mediante contraseña.'
            )


class AssignmentFormMixin:
    """Exige fecha y motivo cuando cambia el área o jefe, no al corregir un nombre."""

    def clean(self):
        data = super().clean()
        previous = User.objects.filter(pk=self.instance.pk).first() if self.instance.pk else None
        old = (previous.department_id, previous.immediate_supervisor_id) if previous else (None, None)
        new = (getattr(data.get('department'), 'pk', None), getattr(data.get('immediate_supervisor'), 'pk', None))
        if old != new:
            effective = data.get('assignment_effective_from')
            if not effective or effective > timezone.localdate():
                self.add_error('assignment_effective_from', 'Indica una fecha vigente, no futura.')
            if not (data.get('assignment_reason') or '').strip():
                self.add_error('assignment_reason', 'Explica el cambio de área o jefatura.')
            current = AssignmentHistory.objects.filter(person=self.instance, effective_until__isnull=True).first() if previous else None
            if current and current.effective_from and effective and effective < current.effective_from:
                self.add_error('assignment_effective_from', 'La fecha precede a la asignación vigente.')
        return data


class SgoeUserCreationForm(AssignmentFormMixin, SpanishPasswordHelpMixin, AdminUserCreationForm):
    """Alta estándar de Django con ayuda adaptada al sistema."""

    assignment_effective_from = forms.DateField(required=False, label='Vigente desde',
                                                 widget=forms.DateInput(attrs={'type': 'date'}))
    assignment_reason = forms.CharField(required=False, max_length=500, label='Motivo del cambio')


class SgoeUserChangeForm(AssignmentFormMixin, UserChangeForm):
    """Edición de cuentas con vigencia explícita para movimientos institucionales."""

    assignment_effective_from = forms.DateField(required=False, label='Vigente desde',
                                                 widget=forms.DateInput(attrs={'type': 'date'}))
    assignment_reason = forms.CharField(required=False, max_length=500, label='Motivo del cambio')


class SgoePasswordChangeForm(SpanishPasswordHelpMixin, AdminPasswordChangeForm):
    """Cambio de contraseña con la misma ayuda del formulario de alta."""
