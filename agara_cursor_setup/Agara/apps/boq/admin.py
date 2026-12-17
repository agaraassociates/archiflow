from django.contrib import admin

from apps.boq.models import BOQ, BOQCategory, BOQFloorArea, BOQItem


@admin.register(BOQ)
class BOQAdmin(admin.ModelAdmin):
    list_display = ("id", "project", "is_deleted", "created_at")
    list_filter = ("is_deleted",)
    search_fields = ("project__name",)
    readonly_fields = ("created_at", "updated_at", "deleted_at", "deleted_by")

    def get_queryset(self, request):
        return BOQ.all_objects.select_related("project")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BOQFloorArea)
class BOQFloorAreaAdmin(admin.ModelAdmin):
    list_display = ("name", "boq", "is_deleted", "created_at")
    list_filter = ("is_deleted",)
    search_fields = ("name", "boq__project__name")
    readonly_fields = ("created_at", "updated_at", "deleted_at", "deleted_by")

    def get_queryset(self, request):
        return BOQFloorArea.all_objects.select_related("boq", "boq__project")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BOQCategory)
class BOQCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "floor_area", "is_deleted", "created_at")
    list_filter = ("is_deleted",)
    search_fields = ("name", "floor_area__name")
    readonly_fields = ("created_at", "updated_at", "deleted_at", "deleted_by")

    def get_queryset(self, request):
        return BOQCategory.all_objects.select_related("floor_area", "floor_area__boq")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BOQItem)
class BOQItemAdmin(admin.ModelAdmin):
    list_display = ("material", "category", "quantity", "unit", "rate", "amount", "is_deleted")
    list_filter = ("is_deleted",)
    search_fields = ("material__name", "category__name")
    readonly_fields = ("amount", "created_at", "updated_at", "deleted_at", "deleted_by")

    def get_queryset(self, request):
        return BOQItem.all_objects.select_related("material", "category")

    def has_delete_permission(self, request, obj=None):
        return False
