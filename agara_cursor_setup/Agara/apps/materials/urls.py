from django.urls import path

from apps.materials.views import (
    MaterialCategoryDeletedListView,
    MaterialCategoryDetailView,
    MaterialCategoryListCreateView,
    MaterialCategoryPermanentDeleteView,
    MaterialCategoryRestoreView,
    MaterialDeletedListView,
    MaterialDetailView,
    MaterialImportConfirmView,
    MaterialImportPreviewView,
    MaterialImportTemplateView,
    MaterialListCreateView,
    MaterialPermanentDeleteView,
    MaterialRestoreView,
    MaterialSubcategoryDeletedListView,
    MaterialSubcategoryDetailView,
    MaterialSubcategoryListCreateView,
    MaterialSubcategoryPermanentDeleteView,
    MaterialSubcategoryRestoreView,
)

urlpatterns = [
    path("categories/deleted/", MaterialCategoryDeletedListView.as_view(), name="material-category-deleted-list"),
    path("categories/", MaterialCategoryListCreateView.as_view(), name="material-category-list-create"),
    path("categories/<int:category_id>/restore/", MaterialCategoryRestoreView.as_view(), name="material-category-restore"),
    path("categories/<int:category_id>/permanent/", MaterialCategoryPermanentDeleteView.as_view(), name="material-category-permanent-delete"),
    path("categories/<int:category_id>/", MaterialCategoryDetailView.as_view(), name="material-category-detail"),
    path("subcategories/deleted/", MaterialSubcategoryDeletedListView.as_view(), name="material-subcategory-deleted-list"),
    path(
        "subcategories/",
        MaterialSubcategoryListCreateView.as_view(),
        name="material-subcategory-list-create",
    ),
    path(
        "subcategories/<int:subcategory_id>/restore/",
        MaterialSubcategoryRestoreView.as_view(),
        name="material-subcategory-restore",
    ),
    path(
        "subcategories/<int:subcategory_id>/permanent/",
        MaterialSubcategoryPermanentDeleteView.as_view(),
        name="material-subcategory-permanent-delete",
    ),
    path(
        "subcategories/<int:subcategory_id>/",
        MaterialSubcategoryDetailView.as_view(),
        name="material-subcategory-detail",
    ),
    path("deleted/", MaterialDeletedListView.as_view(), name="material-deleted-list"),
    path("import/template/", MaterialImportTemplateView.as_view(), name="material-import-template"),
    path("import/preview/", MaterialImportPreviewView.as_view(), name="material-import-preview"),
    path("import/confirm/", MaterialImportConfirmView.as_view(), name="material-import-confirm"),
    path("", MaterialListCreateView.as_view(), name="material-list-create"),
    path("<int:material_id>/restore/", MaterialRestoreView.as_view(), name="material-restore"),
    path("<int:material_id>/permanent/", MaterialPermanentDeleteView.as_view(), name="material-permanent-delete"),
    path("<int:material_id>/", MaterialDetailView.as_view(), name="material-detail"),
]

