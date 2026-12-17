from django.urls import path

from apps.projects.query_views import (
    QueryCommentDetailView,
    QueryCommentListCreateView,
    QueryDetailView,
    QueryStatusUpdateView,
)

urlpatterns = [
    path("<int:query_id>/", QueryDetailView.as_view(), name="query-detail"),
    path("<int:query_id>/status/", QueryStatusUpdateView.as_view(), name="query-status-update"),
    path("<int:query_id>/comments/", QueryCommentListCreateView.as_view(), name="query-comment-list-create"),
    path("<int:query_id>/comments/<int:comment_id>/", QueryCommentDetailView.as_view(), name="query-comment-detail"),
]
