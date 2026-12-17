from django.contrib import admin

from apps.clients.models import Client


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "email",
        "phone",
        "company",
        "city",
        "type",
        "is_deleted",
        "created_at",
    )
    list_filter = ("is_deleted", "type", "city")
    search_fields = ("name", "email", "company", "phone", "gstin")
    readonly_fields = ("created_at", "updated_at", "deleted_at", "deleted_by")

    def get_queryset(self, request):
        return Client.all_objects.all()

    def has_delete_permission(self, request, obj=None):
        # Physical delete is not used for business records.
        return False
