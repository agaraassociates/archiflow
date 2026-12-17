from django.urls import path

from apps.designs.views import (
    DesignDeletedListView,
    DesignDetailView,
    DesignListCreateView,
    DesignPermanentDeleteView,
    DesignRestoreView,
)

urlpatterns = [
    path("", DesignListCreateView.as_view(), name="design-list-create"),
    path("deleted/", DesignDeletedListView.as_view(), name="design-deleted-list"),
    path("<int:design_id>/", DesignDetailView.as_view(), name="design-detail"),
    path("<int:design_id>", DesignDetailView.as_view(), name="design-detail-no-slash"),
    path("<int:design_id>/restore/", DesignRestoreView.as_view(), name="design-restore"),
    path("<int:design_id>/permanent/", DesignPermanentDeleteView.as_view(), name="design-permanent-delete"),
]

