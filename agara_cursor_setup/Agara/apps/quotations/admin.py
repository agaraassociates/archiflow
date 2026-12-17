from django.contrib import admin

from apps.quotations.models import Quotation, QuotationLineItem, QuotationVersion


@admin.register(Quotation)
class QuotationAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "status", "tax_rate", "is_deleted", "created_at")
    list_filter = ("is_deleted", "status")
    search_fields = ("title", "project__name")
    readonly_fields = ("created_at", "updated_at", "deleted_at", "deleted_by")

    def get_queryset(self, request):
        return Quotation.all_objects.select_related("project")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(QuotationVersion)
class QuotationVersionAdmin(admin.ModelAdmin):
    list_display = (
        "quotation",
        "version_number",
        "grand_total",
        "is_current",
        "is_superseded",
        "is_frozen",
        "created_at",
    )
    list_filter = ("is_current", "is_superseded", "is_frozen")
    search_fields = ("quotation__title",)
    readonly_fields = (
        "quotation",
        "version_number",
        "revision_notes",
        "discount",
        "subtotal",
        "tax_amount",
        "grand_total",
        "is_current",
        "is_superseded",
        "is_frozen",
        "pdf_cloudinary_public_id",
        "pdf_secure_url",
        "pdf_resource_type",
        "created_at",
        "updated_at",
    )

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(QuotationLineItem)
class QuotationLineItemAdmin(admin.ModelAdmin):
    list_display = ("description", "version", "source", "quantity", "unit", "rate", "amount")
    list_filter = ("source",)
    search_fields = ("description", "version__quotation__title")
    readonly_fields = (
        "version",
        "source",
        "boq_item",
        "description",
        "quantity",
        "unit",
        "rate",
        "amount",
        "created_at",
        "updated_at",
    )

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False
