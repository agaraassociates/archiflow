from django.urls import path

from apps.dashboard.views import (
    BoqSummaryReportView,
    ClientPortfolioReportView,
    FinancialSummaryReportView,
    ProjectSummaryReportView,
    ReportGeneratePdfView,
    ReportRootView,
    ReportTypesView,
)

urlpatterns = [
    path("", ReportRootView.as_view(), name="report-root"),
    path("summary/", ReportRootView.as_view(), name="report-summary"),
    path("types/", ReportTypesView.as_view(), name="report-types"),
    path("project-summary/", ProjectSummaryReportView.as_view(), name="report-project-summary"),
    path("boq-summary/", BoqSummaryReportView.as_view(), name="report-boq-summary"),
    path("financial-summary/", FinancialSummaryReportView.as_view(), name="report-financial-summary"),
    path("client-portfolio/", ClientPortfolioReportView.as_view(), name="report-client-portfolio"),
    path("<str:report_type>/generate-pdf/", ReportGeneratePdfView.as_view(), name="report-generate-pdf"),
]
