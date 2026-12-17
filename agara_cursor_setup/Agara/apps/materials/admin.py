from django.contrib import admin

from apps.materials.models import Material, MaterialCategory, MaterialSubcategory
from apps.materials.services import assert_material_can_be_hard_deleted


@admin.register(MaterialCategory)
class MaterialCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "is_deleted", "created_at")
    search_fields = ("name",)
    readonly_fields = ("created_at", "updated_at", "deleted_at", "deleted_by")

    def get_queryset(self, request):
        return MaterialCategory.all_objects.all()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MaterialSubcategory)
class MaterialSubcategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "is_deleted", "created_at")
    list_filter = ("category", "is_deleted")
    search_fields = ("name", "category__name")
    readonly_fields = ("created_at", "updated_at", "deleted_at", "deleted_by")

    def get_queryset(self, request):
        return MaterialSubcategory.all_objects.select_related("category")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ("name", "subcategory", "unit", "rate", "supplier", "is_deleted", "created_at")
    list_filter = ("is_deleted", "subcategory__category")
    search_fields = ("name", "supplier", "subcategory__name")
    readonly_fields = ("created_at", "updated_at", "deleted_at", "deleted_by")

    def get_queryset(self, request):
        return Material.all_objects.select_related("subcategory", "subcategory__category")

    def has_delete_permission(self, request, obj=None):
        if obj is None:
            return False
        try:
            assert_material_can_be_hard_deleted(obj)
        except Exception:
            return False
        return False
