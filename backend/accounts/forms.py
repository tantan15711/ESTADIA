"""Ayudas del administrador en español, sin reemplazar validaciones de Django."""
from django.contrib.auth.forms import AdminPasswordChangeForm, AdminUserCreationForm


class SpanishPasswordHelpMixin:
    """No anunciar LDAP o inicio de sesión único: no están implementados en SGOE."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'usable_password' in self.fields:
            self.fields['usable_password'].help_text = (
                'Habilitado permite iniciar sesión con una contraseña. '
                'Deshabilitado impide el acceso mediante contraseña.'
            )


class SgoeUserCreationForm(SpanishPasswordHelpMixin, AdminUserCreationForm):
    """Alta estándar de Django con ayuda adaptada al sistema."""


class SgoePasswordChangeForm(SpanishPasswordHelpMixin, AdminPasswordChangeForm):
    """Cambio de contraseña con la misma ayuda del formulario de alta."""
