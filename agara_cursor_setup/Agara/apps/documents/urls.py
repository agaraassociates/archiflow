from django.urls import path

from apps.documents.views import (
    DocumentDeletedListView,
    DocumentDetailView,
    DocumentListCreateView,
    DocumentPermanentDeleteView,
    DocumentRestoreView,
)

urlpatterns = [
    path("", DocumentListCreateView.as_view(), name="document-list-create"),
    path("deleted/", DocumentDeletedListView.as_view(), name="document-deleted-list"),
    path("<int:document_id>/", DocumentDetailView.as_view(), name="document-detail"),
    path("<int:document_id>/restore/", DocumentRestoreView.as_view(), name="document-restore"),
    path("<int:document_id>/permanent/", DocumentPermanentDeleteView.as_view(), name="document-permanent-delete"),
]
