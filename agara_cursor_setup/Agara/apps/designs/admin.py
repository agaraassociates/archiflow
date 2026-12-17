from django.contrib import admin

from apps.designs.models import Design


@admin.register(Design)
class DesignAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "project",
        "design_type",
        "status",
        "version_label",
        "original_filename",
        "is_deleted",
        "uploaded_at",
    )
    list_filter = ("is_deleted", "design_type", "status")
    search_fields = ("name", "project__name", "original_filename", "cloudinary_public_id")
    readonly_fields = (
        "cloudinary_public_id",
        "secure_url",
        "resource_type",
        "original_filename",
        "file_type",
        "file_size",
        "uploaded_by",
        "uploaded_at",
        "created_at",
        "updated_at",
        "deleted_at",
        "deleted_by",
    )

    def get_queryset(self, request):
        return Design.all_objects.select_related("project", "uploaded_by")

    def has_delete_permission(self, request, obj=None):
        return False
