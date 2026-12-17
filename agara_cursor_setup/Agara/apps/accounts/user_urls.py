from django.urls import path

from apps.accounts.views import (
    UserActivateView,
    UserDeactivateView,
    UserDetailView,
    UserListCreateView,
)

urlpatterns = [
    path("", UserListCreateView.as_view(), name="user-list-create"),
    path("<int:pk>/", UserDetailView.as_view(), name="user-detail"),
    path("<int:pk>/activate/", UserActivateView.as_view(), name="user-activate"),
    path("<int:pk>/deactivate/", UserDeactivateView.as_view(), name="user-deactivate"),
]

