from django.contrib import admin

from apps.configuration.models import CompanySettings


@admin.register(CompanySettings)
class CompanySettingsAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "phone", "updated_at")
    readonly_fields = ("created_at", "updated_at")

    def has_delete_permission(self, request, obj=None):
        # Physical delete is not allowed for the singleton settings record.
        return False

    def has_add_permission(self, request):
        # Only one settings record should exist; it is created on first access.
        if CompanySettings.objects.exists():
            return False
        return super().has_add_permission(request)
