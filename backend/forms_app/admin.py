from django.contrib import admin
from .models import AuditEvent, FormDefinition, Record


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Record)
class RecordAdmin(ReadOnlyAdmin):
    list_display = ('title', 'form', 'owner', 'department', 'version', 'updated_at')
    list_filter = ('form', 'department', 'year')
    search_fields = ('title',)


@admin.register(AuditEvent)
class AuditAdmin(ReadOnlyAdmin):
    list_display = ('record', 'actor', 'action', 'version', 'created_at')


admin.site.register(FormDefinition, ReadOnlyAdmin)
