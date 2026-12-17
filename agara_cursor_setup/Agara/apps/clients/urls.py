from django.urls import path

from apps.clients.views import (
    ClientAccountActivateView,
    ClientAccountCreateView,
    ClientAccountDeactivateView,
    ClientCommunicationListCreateView,
    ClientDeletedListView,
    ClientDetailView,
    ClientListCreateView,
    ClientPermanentDeleteView,
    ClientRestoreView,
)

urlpatterns = [
    path("", ClientListCreateView.as_view(), name="client-list-create"),
    path("deleted/", ClientDeletedListView.as_view(), name="client-deleted-list"),
    path("<int:client_id>/communications/", ClientCommunicationListCreateView.as_view(), name="client-communication-list-create"),
    path("<int:client_id>/account/", ClientAccountCreateView.as_view(), name="client-account-create"),
    path("<int:client_id>/account/activate/", ClientAccountActivateView.as_view(), name="client-account-activate"),
    path("<int:client_id>/account/deactivate/", ClientAccountDeactivateView.as_view(), name="client-account-deactivate"),
    path("<int:client_id>/", ClientDetailView.as_view(), name="client-detail"),
    path("<int:client_id>/restore/", ClientRestoreView.as_view(), name="client-restore"),
    path("<int:client_id>/permanent/", ClientPermanentDeleteView.as_view(), name="client-permanent-delete"),
]
