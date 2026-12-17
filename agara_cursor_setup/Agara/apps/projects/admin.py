from django.contrib import admin

from apps.projects.models import Expense, Invoice, Payment, Project


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "client",
        "status",
        "progress_percent",
        "type",
        "is_deleted",
        "created_at",
    )
    list_filter = ("status", "is_deleted", "type")
    search_fields = ("name", "client__name")
    readonly_fields = ("created_at", "updated_at", "deleted_at", "deleted_by")

    def get_queryset(self, request):
        return Project.all_objects.select_related("client")

    def has_delete_permission(self, request, obj=None):
        return False


class FinanceAdminMixin:
    readonly_fields = ("created_at", "updated_at", "deleted_at", "deleted_by")

    def get_queryset(self, request):
        return self.model.all_objects.select_related("project", "project__client")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Invoice)
class InvoiceAdmin(FinanceAdminMixin, admin.ModelAdmin):
    list_display = (
        "invoice_number",
        "project",
        "amount",
        "issued_date",
        "due_date",
        "status",
        "is_deleted",
    )
    list_filter = ("status", "is_deleted")
    search_fields = ("invoice_number", "project__name", "project__client__name")


@admin.register(Expense)
class ExpenseAdmin(FinanceAdminMixin, admin.ModelAdmin):
    list_display = (
        "description",
        "project",
        "category",
        "amount",
        "expense_date",
        "is_deleted",
    )
    list_filter = ("category", "is_deleted")
    search_fields = ("description", "category", "project__name")


@admin.register(Payment)
class PaymentAdmin(FinanceAdminMixin, admin.ModelAdmin):
    list_display = (
        "reference",
        "project",
        "invoice",
        "amount",
        "payment_date",
        "is_deleted",
    )
    list_filter = ("is_deleted",)
    search_fields = ("reference", "project__name", "invoice__invoice_number")
