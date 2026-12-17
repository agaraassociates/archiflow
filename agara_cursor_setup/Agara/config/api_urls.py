"""
API URL namespace for Agara Architect.

Base path: /api/ (no version prefix).

Business endpoints are added in later steps.
"""
from django.urls import include, path
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.boq.views import ProjectBoqFloorListView, ProjectBoqListCreateView
from apps.projects.finance_views import (
    ExpenseDeletedListView,
    ExpenseDetailView,
    ExpenseListView,
    ExpensePermanentDeleteView,
    ExpenseRestoreView,
    GlobalFinanceSummaryView,
    InvoiceDeletedListView,
    InvoiceDetailView,
    InvoiceListView,
    InvoicePermanentDeleteView,
    InvoiceRestoreView,
    PaymentDeletedListView,
    PaymentDetailView,
    PaymentListView,
    PaymentPermanentDeleteView,
    PaymentRestoreView,
)
from apps.projects.site_progress_views import (
    DailyLogDetailView,
    IssueDetailView,
    SiteMilestoneDetailView,
    SiteMilestoneListCreateView,
    TaskDetailView,
)
from apps.dashboard.views import DashboardView
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def api_root(request):
    """Authenticated API root health endpoint confirming the API namespace is active."""
    return Response(
        {
            "name": "Agara Architect API",
            "status": "ok",
        }
    )


urlpatterns = [
    path("", api_root, name="api-root"),
    # OpenAPI 3.0 / Swagger / Redoc Documentation
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("auth/", include("apps.accounts.urls")),
    path("users/", include("apps.accounts.user_urls")),
    path("clients/", include("apps.clients.urls")),
    path("projects/<int:project_id>/boq/floors/", ProjectBoqFloorListView.as_view(), name="project-boq-floor-list"),
    path("projects/<int:project_id>/boq/", ProjectBoqListCreateView.as_view(), name="project-boq-list-create"),
    path("projects/", include("apps.projects.urls")),
    path("queries/", include("apps.projects.query_urls")),
    path("materials/", include("apps.materials.urls")),
    path("boq/", include("apps.boq.urls")),
    path("designs/", include("apps.designs.urls")),
    path("documents/", include("apps.documents.urls")),
    path("quotations/", include("apps.quotations.urls")),
    path("calendar/", include("apps.calendar.urls")),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("finance/summary/", GlobalFinanceSummaryView.as_view(), name="finance-summary"),
    path("invoices/", InvoiceListView.as_view(), name="invoice-list"),
    path("invoices/deleted/", InvoiceDeletedListView.as_view(), name="invoice-deleted-list"),
    path("invoices/<int:invoice_id>/", InvoiceDetailView.as_view(), name="invoice-detail"),
    path("invoices/<int:invoice_id>/restore/", InvoiceRestoreView.as_view(), name="invoice-restore"),
    path("invoices/<int:invoice_id>/permanent/", InvoicePermanentDeleteView.as_view(), name="invoice-permanent-delete"),
    path("expenses/", ExpenseListView.as_view(), name="expense-list"),
    path("expenses/deleted/", ExpenseDeletedListView.as_view(), name="expense-deleted-list"),
    path("expenses/<int:expense_id>/", ExpenseDetailView.as_view(), name="expense-detail"),
    path("expenses/<int:expense_id>/restore/", ExpenseRestoreView.as_view(), name="expense-restore"),
    path("expenses/<int:expense_id>/permanent/", ExpensePermanentDeleteView.as_view(), name="expense-permanent-delete"),
    path("payments/", PaymentListView.as_view(), name="payment-list"),
    path("payments/deleted/", PaymentDeletedListView.as_view(), name="payment-deleted-list"),
    path("payments/<int:payment_id>/", PaymentDetailView.as_view(), name="payment-detail"),
    path("payments/<int:payment_id>/restore/", PaymentRestoreView.as_view(), name="payment-restore"),
    path("payments/<int:payment_id>/permanent/", PaymentPermanentDeleteView.as_view(), name="payment-permanent-delete"),

    path("milestones/", SiteMilestoneListCreateView.as_view(), name="site-milestone-list-create"),
    path("milestones/<int:milestone_id>/", SiteMilestoneDetailView.as_view(), name="site-milestone-detail"),
    path("tasks/<int:task_id>/", TaskDetailView.as_view(), name="task-detail"),
    path("issues/<int:issue_id>/", IssueDetailView.as_view(), name="issue-detail"),
    path("daily-logs/<int:log_id>/", DailyLogDetailView.as_view(), name="daily-log-detail"),
    path("reports/", include("apps.dashboard.urls")),
    path("settings/", include("apps.configuration.urls")),
]
