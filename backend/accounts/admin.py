"""Alta y mantenimiento de cuentas desde el administrador de Django."""

from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group
from .models import Department, User
from .forms import SgoePasswordChangeForm, SgoeUserCreationForm


def permission_label(permission):
    """Traduce la presentación, nunca el código que Django usa para autorizar.

    Los permisos históricos conservan nombres ingleses en la BD. Obtener el
    modelo actual evita mostrar esos nombres obsoletos en los selectores.
    """
    model = permission.content_type.model_class()
    if model is None:
        return permission.name
    verbs = {'add': 'Puede agregar', 'change': 'Puede modificar',
             'delete': 'Puede eliminar', 'view': 'Puede consultar'}
    action, _, _ = permission.codename.partition('_')
    verb = verbs.get(action)
    label = f'{verb} {model._meta.verbose_name}' if verb else permission.name
    return f'{model._meta.app_config.verbose_name} | {label}'


class SpanishPermissionsMixin:
    """Comparte las etiquetas de permisos entre usuarios y grupos."""

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        field = super().formfield_for_manytomany(db_field, request, **kwargs)
        if field is not None and db_field.name in ('user_permissions', 'permissions'):
            field.label_from_instance = permission_label
        return field


@admin.register(User)
class SgoeUserAdmin(SpanishPermissionsMixin, UserAdmin):
    """Anade rol y departamento sin reemplazar la gestion de claves de Django."""

    fieldsets = UserAdmin.fieldsets + (('SGOE', {'fields': ('role', 'department', 'planning_access')}),)
    add_form = SgoeUserCreationForm
    change_password_form = SgoePasswordChangeForm
    add_fieldsets = UserAdmin.add_fieldsets + (('SGOE', {'fields': ('role', 'department', 'planning_access')}),)
    list_display = ('username', 'role', 'department', 'is_active')

    # Incluso staff con permisos delegados debe acudir al titular para cambiar cuentas.
    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    has_add_permission = has_view_permission
    has_change_permission = has_view_permission
    has_delete_permission = has_view_permission


admin.site.register(Department)
admin.site.unregister(Group)


@admin.register(Group)
class SgoeGroupAdmin(SpanishPermissionsMixin, GroupAdmin):
    """Mantiene las funciones de Django con permisos legibles en español."""


admin.site.site_header = 'Administración SGOE'
admin.site.site_title = 'Administración SGOE'
admin.site.index_title = 'Administración del sistema'
