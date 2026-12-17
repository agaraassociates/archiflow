from django.contrib import admin

from apps.documents.models import Document


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "client",
        "project",
        "document_type",
        "status",
        "is_internal",
        "original_filename",
        "is_deleted",
        "uploaded_at",
    )
    list_filter = ("is_deleted", "is_internal", "document_type", "status")
    search_fields = ("name", "client__name", "project__name", "original_filename", "cloudinary_public_id")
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
        return Document.all_objects.select_related("client", "project", "uploaded_by")

    def has_delete_permission(self, request, obj=None):
        return False
