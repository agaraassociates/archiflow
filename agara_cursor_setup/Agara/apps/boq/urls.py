from django.urls import path

from apps.boq.views import (
    BoqCategoryDetailView,
    BoqCategoryListCreateView,
    BoqDeletedListView,
    BoqDetailView,
    BoqFloorAreaDetailView,
    BoqFloorAreaListCreateView,
    BoqItemDetailView,
    BoqItemListCreateView,
    BoqListCreateView,
    BoqPermanentDeleteView,
    BoqRestoreView,
)

urlpatterns = [
    path("", BoqListCreateView.as_view(), name="boq-list-create"),
    path("deleted/", BoqDeletedListView.as_view(), name="boq-deleted-list"),
    path("<int:boq_id>/", BoqDetailView.as_view(), name="boq-detail"),
    path("<int:boq_id>/restore/", BoqRestoreView.as_view(), name="boq-restore"),
    path("<int:boq_id>/permanent/", BoqPermanentDeleteView.as_view(), name="boq-permanent-delete"),
    path("<int:boq_id>/floors/", BoqFloorAreaListCreateView.as_view(), name="boq-floor-list-create"),
    path("floors/<int:floor_id>/", BoqFloorAreaDetailView.as_view(), name="boq-floor-detail"),
    path(
        "floors/<int:floor_id>/categories/",
        BoqCategoryListCreateView.as_view(),
        name="boq-category-list-create",
    ),
    path("categories/<int:category_id>/", BoqCategoryDetailView.as_view(), name="boq-category-detail"),
    path(
        "categories/<int:category_id>/items/",
        BoqItemListCreateView.as_view(),
        name="boq-item-list-create",
    ),
    path("items/<int:item_id>/", BoqItemDetailView.as_view(), name="boq-item-detail"),
]
