from django.urls import path

from apps.projects.finance_views import (
    ProjectExpenseListCreateView,
    ProjectFinanceSummaryView,
    ProjectInvoiceListCreateView,
    ProjectPaymentListCreateView,
)
from apps.projects.query_views import ProjectQueryListCreateView
from apps.projects.site_progress_views import (
    DailyLogDetailView,
    IssueDetailView,
    ProjectDailyLogListCreateView,
    ProjectIssueListCreateView,
    ProjectProgressView,
    ProjectSiteMilestoneListCreateView,
    ProjectTaskListCreateView,
    TaskDetailView,
)
from apps.projects.views import (
    ProjectActivityListView,
    ProjectCompletedListView,
    ProjectDeletedListView,
    ProjectDetailView,
    ProjectListCreateView,
    ProjectPermanentDeleteView,
    ProjectRestoreView,
)

urlpatterns = [
    path("", ProjectListCreateView.as_view(), name="project-list-create"),
    path("completed/", ProjectCompletedListView.as_view(), name="project-completed-list"),
    path("deleted/", ProjectDeletedListView.as_view(), name="project-deleted-list"),
    path("<int:project_id>/queries/", ProjectQueryListCreateView.as_view(), name="project-query-list-create"),
    path("<int:project_id>/activities/", ProjectActivityListView.as_view(), name="project-activity-list"),
    path("<int:project_id>/invoices/", ProjectInvoiceListCreateView.as_view(), name="project-invoice-list-create"),
    path("<int:project_id>/expenses/", ProjectExpenseListCreateView.as_view(), name="project-expense-list-create"),
    path("<int:project_id>/payments/", ProjectPaymentListCreateView.as_view(), name="project-payment-list-create"),
    path(
        "<int:project_id>/finance-summary/",
        ProjectFinanceSummaryView.as_view(),
        name="project-finance-summary",
    ),
    path("<int:project_id>/progress/", ProjectProgressView.as_view(), name="project-progress"),
    path(
        "<int:project_id>/milestones/",
        ProjectSiteMilestoneListCreateView.as_view(),
        name="project-site-milestone-list-create",
    ),
    path(
        "<int:project_id>/tasks/",
        ProjectTaskListCreateView.as_view(),
        name="project-task-list-create",
    ),
    path(
        "<int:project_id>/tasks/<int:task_id>/",
        TaskDetailView.as_view(),
        name="project-task-detail",
    ),
    path(
        "<int:project_id>/issues/",
        ProjectIssueListCreateView.as_view(),
        name="project-issue-list-create",
    ),
    path(
        "<int:project_id>/issues/<int:issue_id>/",
        IssueDetailView.as_view(),
        name="project-issue-detail",
    ),
    path(
        "<int:project_id>/daily-logs/",
        ProjectDailyLogListCreateView.as_view(),
        name="project-daily-log-list-create",
    ),
    path(
        "<int:project_id>/daily-logs/<int:log_id>/",
        DailyLogDetailView.as_view(),
        name="project-daily-log-detail",
    ),
    path("<int:project_id>/", ProjectDetailView.as_view(), name="project-detail"),
    path("<int:project_id>/restore/", ProjectRestoreView.as_view(), name="project-restore"),
    path("<int:project_id>/permanent/", ProjectPermanentDeleteView.as_view(), name="project-permanent-delete"),
]
