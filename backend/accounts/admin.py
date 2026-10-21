"""Alta y mantenimiento de cuentas desde el administrador de Django."""

from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group
from django.db.models import Q
from .models import AssignmentHistory, Department, User
from .assignment import record_assignment
from .forms import SgoePasswordChangeForm, SgoeUserCreationForm, SgoeUserChangeForm
from forms_app.admin import ReadOnlyAdmin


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
    """Añade identidad institucional sin reemplazar la gestión de claves de Django."""

    fieldsets = UserAdmin.fieldsets + (('SGOE', {'fields': ('role', 'department', 'department_text', 'position', 'immediate_supervisor', 'employment_started_on', 'planning_access', 'assignment_effective_from', 'assignment_reason')}),)
    add_form = SgoeUserCreationForm
    form = SgoeUserChangeForm
    change_password_form = SgoePasswordChangeForm
    add_fieldsets = UserAdmin.add_fieldsets + (('SGOE', {'fields': ('role', 'department', 'department_text', 'position', 'immediate_supervisor', 'employment_started_on', 'planning_access', 'assignment_effective_from', 'assignment_reason')}),)
    list_display = ('username', 'role', 'department', 'department_text', 'immediate_supervisor', 'is_active')
    list_select_related = ('department', 'immediate_supervisor')

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        """Ofrece jefes activos; User.clean comprueba área y evita autoasignaciones.

        La escritura usa los permisos exclusivos de este admin y queda registrada
        por Django en su historial de cambios, con el superusuario responsable.
        """
        if db_field.name == 'immediate_supervisor':
            kwargs['queryset'] = User.objects.filter(is_active=True).filter(
                Q(role__in=[User.Role.DIRECTOR, User.Role.SENIOR]) | Q(is_superuser=True)
            ).order_by('username')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    # Incluso staff con permisos delegados debe acudir al titular para cambiar cuentas.
    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    has_add_permission = has_view_permission
    has_change_permission = has_view_permission
    has_delete_permission = has_view_permission

    def save_model(self, request, obj, form, change):
        before = User.objects.filter(pk=obj.pk).values('department_id', 'immediate_supervisor_id').first() if change else None
        super().save_model(request, obj, form, change)
        record_assignment(obj, before['department_id'] if before else None,
                          before['immediate_supervisor_id'] if before else None,
                          request.user, form.cleaned_data.get('assignment_effective_from'),
                          form.cleaned_data.get('assignment_reason', ''))


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    """El titular mantiene el catálogo de áreas usado para validar jefaturas."""

    list_display = ('name', 'parent')
    search_fields = ('name', 'parent__name')

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    has_add_permission = has_view_permission
    has_change_permission = has_view_permission
    has_delete_permission = has_view_permission


@admin.register(AssignmentHistory)
class AssignmentHistoryAdmin(ReadOnlyAdmin):
    list_display = ('person', 'department', 'supervisor', 'effective_from', 'effective_until', 'actor')
    list_filter = ('department', 'effective_from')

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_module_permission(self, request):
        return request.user.is_superuser
admin.site.unregister(Group)


@admin.register(Group)
class SgoeGroupAdmin(SpanishPermissionsMixin, GroupAdmin):
    """Mantiene las funciones de Django con permisos legibles en español."""


admin.site.site_header = 'Administración SGOE'
admin.site.site_title = 'Administración SGOE'
admin.site.index_title = 'Administración del sistema'
