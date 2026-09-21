"""Alta y mantenimiento de cuentas desde el administrador de Django."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Department, User


@admin.register(User)
class SgoeUserAdmin(UserAdmin):
    """Anade rol y departamento sin reemplazar la gestion de claves de Django."""

    fieldsets = UserAdmin.fieldsets + (('SGOE', {'fields': ('role', 'department')}),)
    add_fieldsets = UserAdmin.add_fieldsets + (('SGOE', {'fields': ('role', 'department')}),)
    list_display = ('username', 'role', 'department', 'is_active')


admin.site.register(Department)
admin.site.site_header = 'Administracion SGOE'
