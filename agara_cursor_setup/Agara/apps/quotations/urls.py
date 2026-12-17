from django.urls import path

from apps.quotations.views import (
    QuotationDeletedListView,
    QuotationDetailView,
    QuotationGeneratePdfView,
    QuotationLineItemDetailView,
    QuotationLineItemListCreateView,
    QuotationListCreateView,
    QuotationPermanentDeleteView,
    QuotationRestoreView,
    QuotationVersionDetailView,
    QuotationVersionFreezeView,
    QuotationVersionListCreateView,
)

urlpatterns = [
    path("", QuotationListCreateView.as_view(), name="quotation-list-create"),
    path("deleted/", QuotationDeletedListView.as_view(), name="quotation-deleted-list"),
    path("<int:quotation_id>/", QuotationDetailView.as_view(), name="quotation-detail"),
    path("<int:quotation_id>/restore/", QuotationRestoreView.as_view(), name="quotation-restore"),
    path("<int:quotation_id>/permanent/", QuotationPermanentDeleteView.as_view(), name="quotation-permanent-delete"),
    path(
        "<int:quotation_id>/versions/",
        QuotationVersionListCreateView.as_view(),
        name="quotation-version-list-create",
    ),
    path("versions/<int:version_id>/", QuotationVersionDetailView.as_view(), name="quotation-version-detail"),
    path(
        "versions/<int:version_id>/line-items/",
        QuotationLineItemListCreateView.as_view(),
        name="quotation-line-item-list-create",
    ),
    path(
        "versions/<int:version_id>/line-items/<int:line_item_id>/",
        QuotationLineItemDetailView.as_view(),
        name="quotation-line-item-detail",
    ),
    path(
        "line-items/<int:line_item_id>/",
        QuotationLineItemDetailView.as_view(),
        name="quotation-line-item-direct-detail",
    ),
    path(
        "versions/<int:version_id>/freeze/",
        QuotationVersionFreezeView.as_view(),
        name="quotation-version-freeze",
    ),
    path(
        "versions/<int:version_id>/generate-pdf/",
        QuotationGeneratePdfView.as_view(),
        name="quotation-version-generate-pdf",
    ),
]

