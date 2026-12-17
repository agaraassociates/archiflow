from datetime import date, time
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.boq.models import BOQ, BOQCategory, BOQFloorArea, BOQItem
from apps.boq.selectors import (
    get_active_boq,
    get_active_category as get_active_boq_category,
    get_active_floor_area,
    get_active_item as get_active_boq_item,
    get_active_project as get_active_boq_project,
    list_boqs,
    list_categories as list_boq_categories,
    list_deleted_boqs,
    list_floor_areas,
    list_items as list_boq_items,
)
from apps.calendar.constants import CalendarEventType, MilestoneStatus
from apps.calendar.models import CalendarEvent, ProjectMilestone
from apps.calendar.selectors import (
    get_active_calendar_event,
    get_active_project_milestone,
    get_upcoming_calendar_events,
    list_calendar_events,
    list_project_milestones,
)
from apps.clients.models import Client
from apps.clients.selectors import (
    get_active_client,
    list_client_communications,
    list_clients,
    list_deleted_clients,
)
from apps.configuration.models import CompanySettings
from apps.configuration.selectors import get_company_settings
from apps.core.permissions import CANONICAL_PERMISSIONS
from apps.dashboard.selectors import (
    _build_project_summary_report,
    get_boq_summary_report,
    get_client_dashboard_data,
    get_client_portfolio_report,
    get_dashboard_data,
    get_financial_summary_report,
    get_project_summary_report,
    get_report_data,
)
from apps.dashboard.services import generate_report_pdf_document
from apps.designs.constants import DesignStatus, DesignType
from apps.designs.models import Design
from apps.designs.selectors import get_active_design, list_deleted_designs, list_designs
from apps.documents.constants import DocumentStatus, DocumentType
from apps.documents.models import Document
from apps.documents.selectors import get_active_document, list_deleted_documents, list_documents
from apps.materials.models import Material, MaterialCategory, MaterialSubcategory
from apps.materials.selectors import (
    get_active_category as get_active_material_category,
    get_active_material,
    get_active_subcategory,
    list_categories as list_material_categories,
    list_deleted_categories as list_deleted_material_categories,
    list_deleted_materials,
    list_deleted_subcategories,
    list_materials,
    list_subcategories,
)
from apps.projects.constants import InvoiceStatus, ProjectStatus
from apps.projects.models import Expense, Invoice, Payment, Project
from apps.projects.selectors import (
    get_active_expense,
    get_active_invoice,
    get_active_payment,
    get_active_project,
    get_finance_summary_for_project,
    get_project_site_progress,
    list_completed_projects,
    list_deleted_expenses,
    list_deleted_invoices,
    list_deleted_payments,
    list_deleted_projects,
    list_expenses,
    list_invoices,
    list_payments,
    list_projects,
)
from apps.quotations.constants import LineItemSource, QuotationStatus
from apps.quotations.models import Quotation, QuotationLineItem, QuotationVersion
from apps.quotations.selectors import (
    get_active_quotation,
    get_line_item,
    get_quotation_version,
    list_deleted_quotations,
    list_line_items,
    list_quotation_versions,
    list_quotations,
)


class Risk06Milestone2PassThroughTests(TestCase):
    """Verify RISK-06 Milestone 2 caller context pass-through across DRF views."""

    def setUp(self):
        self.api_client = APIClient()

        self.settings_obj = CompanySettings.objects.create(
            name="Agara Test Studio",
            email="studio@agara.test",
            phone="+91 9000000000",
        )

        self.founder = User.objects.create_user(
            email="m2.founder@agara.test",
            password="StrongPass123!",
            role=UserRole.FOUNDER,
            is_staff=True,
            is_superuser=True,
        )
        self.founder_token = Token.objects.create(user=self.founder).key

        self.admin_reports_only = User.objects.create_user(
            email="m2.reports.admin@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={
                "reports.view": True,
                "reports.export": True,
                "clients.view": True,
                "projects.view": True,
            },
        )
        self.admin_reports_only_token = Token.objects.create(user=self.admin_reports_only).key

        self.admin_full = User.objects.create_user(
            email="m2.full.admin@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={perm: True for perm in CANONICAL_PERMISSIONS},
        )
        self.admin_full_token = Token.objects.create(user=self.admin_full).key

        self.crm_client_a = Client.objects.create(
            name="Milestone 2 Client A",
            email="m2.clienta@agara.test",
            phone="9000000001",
            city="Mumbai",
        )
        self.crm_client_b = Client.objects.create(
            name="Milestone 2 Client B",
            email="m2.clientb@agara.test",
            phone="9000000002",
            city="Pune",
        )
        self.client_user_a = User.objects.create_user(
            email="m2.clienta.user@agara.test",
            password="StrongPass123!",
            role=UserRole.CLIENT,
            client=self.crm_client_a,
        )
        self.client_a_token = Token.objects.create(user=self.client_user_a).key

        self.project_a = Project.objects.create(
            client=self.crm_client_a,
            name="Client A Villa",
            status=ProjectStatus.IN_PROGRESS,
            progress_percent=25,
        )
        self.project_b = Project.objects.create(
            client=self.crm_client_b,
            name="Client B Loft",
            status=ProjectStatus.PLANNING,
        )

        self.invoice_a = Invoice.objects.create(
            project=self.project_a,
            invoice_number="INV-M2-001",
            amount=Decimal("50000.00"),
            status=InvoiceStatus.PENDING,
            issued_date=date(2026, 12, 1),
            due_date=date(2026, 12, 31),
        )
        self.expense_a = Expense.objects.create(
            project=self.project_a,
            category="material",
            description="Marble batch",
            amount=Decimal("12000.00"),
            expense_date=date(2026, 12, 2),
        )
        self.payment_a = Payment.objects.create(
            project=self.project_a,
            invoice=self.invoice_a,
            amount=Decimal("20000.00"),
            payment_date=date(2026, 12, 3),
            reference="REF-M2-001",
        )

        self.mat_category = MaterialCategory.objects.create(name="M2 Stone")
        self.mat_subcategory = MaterialSubcategory.objects.create(
            category=self.mat_category,
            name="M2 Marble",
        )
        self.material = Material.objects.create(
            subcategory=self.mat_subcategory,
            name="Statuario Slab",
            unit="sqft",
            rate=Decimal("450.00"),
            supplier="Studio Stone",
        )

        self.boq = BOQ.objects.create(project=self.project_a)
        self.floor_area = BOQFloorArea.objects.create(boq=self.boq, name="Living Room")
        self.boq_category = BOQCategory.objects.create(floor_area=self.floor_area, name="Flooring")
        self.boq_item = BOQItem.objects.create(
            category=self.boq_category,
            material=self.material,
            quantity=Decimal("100.00"),
            unit="sqft",
            rate=Decimal("450.00"),
            amount=Decimal("45000.00"),
        )

        self.calendar_event = CalendarEvent.objects.create(
            project=self.project_a,
            title="Site Walkthrough",
            event_type=CalendarEventType.SITE_VISIT,
            event_date=date(2026, 12, 10),
            start_time=time(10, 0),
            end_time=time(11, 0),
        )
        self.milestone = ProjectMilestone.objects.create(
            project=self.project_a,
            calendar_event=self.calendar_event,
            title="Flooring Complete",
            milestone_date=date(2026, 12, 20),
            status=MilestoneStatus.UPCOMING,
        )

        self.design = Design.objects.create(
            project=self.project_a,
            name="Living Room Elevation",
            design_type=DesignType.THREE_D_RENDER,
            status=DesignStatus.APPROVED,
            secure_url="https://example.test/design.png",
            cloudinary_public_id="designs/m2_design",
            resource_type="image",
            original_filename="design.png",
            file_type="image/png",
            file_size=1024,
            uploaded_by=self.founder,
            uploaded_at=timezone.now(),
        )
        self.document = Document.objects.create(
            client=self.crm_client_a,
            project=self.project_a,
            name="Contract Copy",
            document_type=DocumentType.CONTRACT,
            status=DocumentStatus.ACTIVE,
            is_internal=False,
            secure_url="https://example.test/doc.pdf",
            cloudinary_public_id="documents/m2_doc",
            resource_type="raw",
            original_filename="doc.pdf",
            file_type="application/pdf",
            file_size=1024,
            uploaded_by=self.founder,
            uploaded_at=timezone.now(),
        )

        self.quotation = Quotation.objects.create(
            project=self.project_a,
            title="M2 Living Quote",
            status=QuotationStatus.DRAFT,
            tax_rate=Decimal("18.00"),
        )
        self.quotation_version = QuotationVersion.objects.create(
            quotation=self.quotation,
            version_number=1,
            is_current=True,
            discount=Decimal("0.00"),
        )
        self.line_item = QuotationLineItem.objects.create(
            version=self.quotation_version,
            source=LineItemSource.MANUAL,
            description="Italian Marble",
            quantity=Decimal("10.00"),
            unit="sqft",
            rate=Decimal("500.00"),
            amount=Decimal("5000.00"),
        )

    def _auth(self, token_key):
        self.api_client.credentials(HTTP_AUTHORIZATION=f"Token {token_key}")

    # ------------------------------------------------------------------
    # 1. Settings pass-through (view + update) and Client read preservation
    # ------------------------------------------------------------------

    def test_settings_view_passes_user_and_action_permissions(self):
        self._auth(self.founder_token)
        with patch("apps.configuration.views.get_company_settings", wraps=get_company_settings) as spy:
            resp = self.api_client.get("/api/settings/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        spy.assert_called_once_with(user=self.founder, required_permission="settings.view")

        with patch("apps.configuration.views.get_company_settings", wraps=get_company_settings) as spy:
            resp = self.api_client.patch("/api/settings/", {"name": "Updated Studio"}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        spy.assert_called_once_with(user=self.founder, required_permission="settings.update")

        self._auth(self.admin_full_token)
        with patch("apps.configuration.views.get_company_settings", wraps=get_company_settings) as spy:
            resp = self.api_client.get("/api/settings/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        spy.assert_called_once_with(user=self.admin_full, required_permission="settings.view")
        self.assertEqual(resp.data["data"]["name"], "Updated Studio")

        self._auth(self.client_a_token)
        self.assertEqual(self.api_client.get("/api/settings/").status_code, status.HTTP_403_FORBIDDEN)

    # ------------------------------------------------------------------
    # 2. Finance pass-through (view / update / delete + lists)
    # ------------------------------------------------------------------

    def test_finance_detail_views_pass_user_and_action_specific_permissions(self):
        self._auth(self.founder_token)

        # Invoice GET / PATCH / DELETE
        with patch("apps.projects.finance_views.get_active_invoice", wraps=get_active_invoice) as spy:
            resp = self.api_client.get(f"/api/invoices/{self.invoice_a.pk}/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        spy.assert_called_once_with(self.invoice_a.pk, user=self.founder, required_permission="finance.view")

        with patch("apps.projects.finance_views.get_active_invoice", wraps=get_active_invoice) as spy:
            resp = self.api_client.patch(
                f"/api/invoices/{self.invoice_a.pk}/",
                {"status": InvoiceStatus.CANCELLED},
                format="json",
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        spy.assert_called_once_with(self.invoice_a.pk, user=self.founder, required_permission="finance.update")

        # Expense GET / PATCH / DELETE
        with patch("apps.projects.finance_views.get_active_expense", wraps=get_active_expense) as spy:
            resp = self.api_client.get(f"/api/expenses/{self.expense_a.pk}/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        spy.assert_called_once_with(self.expense_a.pk, user=self.founder, required_permission="finance.view")

        with patch("apps.projects.finance_views.get_active_expense", wraps=get_active_expense) as spy:
            resp = self.api_client.patch(
                f"/api/expenses/{self.expense_a.pk}/",
                {"description": "Updated marble batch"},
                format="json",
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        spy.assert_called_once_with(self.expense_a.pk, user=self.founder, required_permission="finance.update")

        with patch("apps.projects.finance_views.get_active_expense", wraps=get_active_expense) as spy:
            resp = self.api_client.delete(f"/api/expenses/{self.expense_a.pk}/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        spy.assert_called_once_with(self.expense_a.pk, user=self.founder, required_permission="finance.delete")

        # Payment GET / PATCH / DELETE
        with patch("apps.projects.finance_views.get_active_payment", wraps=get_active_payment) as spy:
            resp = self.api_client.get(f"/api/payments/{self.payment_a.pk}/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        spy.assert_called_once_with(self.payment_a.pk, user=self.founder, required_permission="finance.view")

        with patch("apps.projects.finance_views.get_active_payment", wraps=get_active_payment) as spy:
            resp = self.api_client.patch(
                f"/api/payments/{self.payment_a.pk}/",
                {"amount": "21000.00"},
                format="json",
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        spy.assert_called_once_with(self.payment_a.pk, user=self.founder, required_permission="finance.update")

        with patch("apps.projects.finance_views.get_active_payment", wraps=get_active_payment) as spy:
            resp = self.api_client.delete(f"/api/payments/{self.payment_a.pk}/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        spy.assert_called_once_with(self.payment_a.pk, user=self.founder, required_permission="finance.delete")

        # Deleting payment leaves invoice deletable cleanly
        with patch("apps.projects.finance_views.get_active_invoice", wraps=get_active_invoice) as spy:
            resp = self.api_client.delete(f"/api/invoices/{self.invoice_a.pk}/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        spy.assert_called_once_with(self.invoice_a.pk, user=self.founder, required_permission="finance.delete")

    def test_finance_list_and_deleted_list_views_pass_user(self):
        self._auth(self.founder_token)
        with patch("apps.projects.finance_views.get_active_project", wraps=get_active_project) as proj_spy, patch(
            "apps.projects.finance_views.list_expenses", wraps=list_expenses
        ) as exp_spy:
            resp = self.api_client.get(f"/api/projects/{self.project_a.pk}/expenses/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(proj_spy.call_args.kwargs.get("user"), self.founder)
        self.assertEqual(exp_spy.call_args.kwargs.get("user"), self.founder)

        with patch("apps.projects.finance_views.list_expenses", wraps=list_expenses) as exp_spy:
            resp = self.api_client.get("/api/expenses/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(exp_spy.call_args.kwargs.get("user"), self.founder)

        with patch("apps.projects.finance_views.list_deleted_invoices", wraps=list_deleted_invoices) as inv_spy, patch(
            "apps.projects.finance_views.list_deleted_expenses", wraps=list_deleted_expenses
        ) as exp_del_spy, patch(
            "apps.projects.finance_views.list_deleted_payments", wraps=list_deleted_payments
        ) as pay_del_spy, patch(
            "apps.projects.finance_views.get_finance_summary_for_project", wraps=get_finance_summary_for_project
        ) as fin_sum_spy:
            self.assertEqual(self.api_client.get("/api/invoices/deleted/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get("/api/expenses/deleted/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get("/api/payments/deleted/").status_code, status.HTTP_200_OK)
            self.assertEqual(
                self.api_client.get(f"/api/projects/{self.project_a.pk}/finance-summary/").status_code,
                status.HTTP_200_OK,
            )
        self.assertEqual(inv_spy.call_args.kwargs.get("user"), self.founder)
        self.assertEqual(exp_del_spy.call_args.kwargs.get("user"), self.founder)
        self.assertEqual(pay_del_spy.call_args.kwargs.get("user"), self.founder)
        self.assertEqual(fin_sum_spy.call_args.kwargs.get("user"), self.founder)

    # ------------------------------------------------------------------
    # 3. Dashboard & Report callers (including Client Portal routing)
    # ------------------------------------------------------------------

    def test_dashboard_routing_preserves_client_and_studio_pass_through(self):
        self._auth(self.founder_token)
        with patch("apps.dashboard.selectors.get_dashboard_data", wraps=get_dashboard_data) as studio_spy, patch(
            "apps.dashboard.selectors.get_client_dashboard_data", wraps=get_client_dashboard_data
        ) as client_spy:
            resp = self.api_client.get("/api/dashboard/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        studio_spy.assert_called_once_with(user=self.founder)
        client_spy.assert_not_called()

        self._auth(self.client_a_token)
        with patch("apps.dashboard.selectors.get_dashboard_data", wraps=get_dashboard_data) as studio_spy, patch(
            "apps.dashboard.selectors.get_client_dashboard_data", wraps=get_client_dashboard_data
        ) as client_spy:
            resp = self.api_client.get("/api/dashboard/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        client_spy.assert_called_once_with(user=self.client_user_a)
        studio_spy.assert_not_called()

    def test_reports_pass_user_and_preserve_permission_boundaries(self):
        # Admin with reports.view (no finance.view) accesses project-summary but not financial-summary
        self._auth(self.admin_reports_only_token)
        with patch("apps.dashboard.views.get_active_client", wraps=get_active_client) as client_spy, patch(
            "apps.dashboard.views.get_active_project", wraps=get_active_project
        ) as proj_spy, patch(
            "apps.dashboard.views.get_project_summary_report", wraps=get_project_summary_report
        ) as report_spy:
            resp = self.api_client.get(
                f"/api/reports/project-summary/?client_id={self.crm_client_a.pk}&project_id={self.project_a.pk}"
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        client_spy.assert_called_once_with(self.crm_client_a.pk, user=self.admin_reports_only)
        proj_spy.assert_called_once_with(self.project_a.pk, user=self.admin_reports_only)
        self.assertEqual(report_spy.call_args.kwargs.get("user"), self.admin_reports_only)

        self.assertEqual(self.api_client.get("/api/reports/financial-summary/").status_code, status.HTTP_403_FORBIDDEN)

        with patch("apps.dashboard.views.get_boq_summary_report", wraps=get_boq_summary_report) as boq_rep_spy, patch(
            "apps.dashboard.views.get_client_portfolio_report", wraps=get_client_portfolio_report
        ) as cli_rep_spy:
            self.assertEqual(self.api_client.get("/api/reports/boq-summary/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get("/api/reports/client-portfolio/").status_code, status.HTTP_200_OK)
        self.assertEqual(boq_rep_spy.call_args.kwargs.get("user"), self.admin_reports_only)
        self.assertEqual(cli_rep_spy.call_args.kwargs.get("user"), self.admin_reports_only)

        self._auth(self.founder_token)
        with patch(
            "apps.dashboard.views.get_financial_summary_report", wraps=get_financial_summary_report
        ) as fin_rep_spy:
            self.assertEqual(self.api_client.get("/api/reports/financial-summary/").status_code, status.HTTP_200_OK)
        self.assertEqual(fin_rep_spy.call_args.kwargs.get("user"), self.founder)

        # Report PDF generation passes user cleanly down to get_report_data -> _build_project_summary_report
        with patch("apps.dashboard.views.get_active_client", wraps=get_active_client) as client_spy, patch(
            "apps.dashboard.views.get_active_project", wraps=get_active_project
        ) as proj_spy, patch(
            "apps.dashboard.services.generate_report_pdf", return_value=b"%PDF-1.4 mock"
        ), patch(
            "apps.dashboard.services.upload_pdf_buffer",
            return_value={
                "secure_url": "https://example.test/report.pdf",
                "cloudinary_public_id": "reports/m2",
                "resource_type": "raw",
                "original_filename": "report.pdf",
                "file_type": "application/pdf",
                "file_size": 128,
            },
        ), patch(
            "apps.dashboard.services.get_report_data", wraps=get_report_data
        ) as report_data_spy, patch(
            "apps.dashboard.selectors._build_project_summary_report", wraps=_build_project_summary_report
        ) as proj_summary_spy:
            resp = self.api_client.post(
                "/api/reports/project-summary/generate-pdf/",
                {"client_id": self.crm_client_a.pk, "project_id": self.project_a.pk},
                format="json",
            )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        client_spy.assert_called_once_with(self.crm_client_a.pk, user=self.founder)
        proj_spy.assert_called_once_with(self.project_a.pk, user=self.founder)
        self.assertEqual(report_data_spy.call_args.kwargs.get("user"), self.founder)
        proj_summary_spy.assert_called_once_with(client_id=self.crm_client_a.pk, project_id=self.project_a.pk, status=None)

    # ------------------------------------------------------------------
    # 4. Domain DRF views pass user=request.user to selectors
    # ------------------------------------------------------------------

    def test_domain_drf_views_pass_request_user(self):
        self._auth(self.founder_token)

        # Clients
        with patch("apps.clients.views.list_clients", wraps=list_clients) as s1, patch(
            "apps.clients.views.list_deleted_clients", wraps=list_deleted_clients
        ) as s2, patch(
            "apps.clients.views.get_active_client", wraps=get_active_client
        ) as s3, patch(
            "apps.clients.views.list_client_communications", wraps=list_client_communications
        ) as s4:
            self.assertEqual(self.api_client.get("/api/clients/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get("/api/clients/deleted/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get(f"/api/clients/{self.crm_client_a.pk}/").status_code, status.HTTP_200_OK)
            self.assertEqual(
                self.api_client.patch(
                    f"/api/clients/{self.crm_client_a.pk}/", {"city": "Navi Mumbai"}, format="json"
                ).status_code,
                status.HTTP_200_OK,
            )
            self.assertEqual(
                self.api_client.get(f"/api/clients/{self.crm_client_a.pk}/communications/").status_code,
                status.HTTP_200_OK,
            )
        self.assertEqual(s1.call_args.kwargs.get("user"), self.founder)
        self.assertEqual(s2.call_args.kwargs.get("user"), self.founder)
        self.assertEqual(s3.call_args.kwargs.get("user"), self.founder)
        self.assertEqual(s4.call_args.kwargs.get("user"), self.founder)

        # Projects & Site Progress
        with patch("apps.projects.views.list_projects", wraps=list_projects) as lp, patch(
            "apps.projects.views.list_deleted_projects", wraps=list_deleted_projects
        ) as ldp, patch(
            "apps.projects.views.list_completed_projects", wraps=list_completed_projects
        ) as lcp, patch(
            "apps.projects.views.get_active_project", wraps=get_active_project
        ) as gap:
            self.assertEqual(self.api_client.get("/api/projects/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get("/api/projects/deleted/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get("/api/projects/completed/").status_code, status.HTTP_200_OK)
            self.assertEqual(
                self.api_client.patch(
                    f"/api/projects/{self.project_a.pk}/", {"name": "Client A Villa Updated"}, format="json"
                ).status_code,
                status.HTTP_200_OK,
            )
        self.assertEqual(lp.call_args.kwargs.get("user"), self.founder)
        self.assertEqual(ldp.call_args.kwargs.get("user"), self.founder)
        self.assertEqual(lcp.call_args.kwargs.get("user"), self.founder)
        self.assertEqual(gap.call_args.kwargs.get("user"), self.founder)

        with patch("apps.projects.site_progress_views.get_active_project", wraps=get_active_project) as sgap, patch(
            "apps.projects.site_progress_views.get_project_site_progress", wraps=get_project_site_progress
        ) as sgsp, patch(
            "apps.projects.site_progress_views.list_project_milestones", wraps=list_project_milestones
        ) as slpm, patch(
            "apps.projects.site_progress_views.get_active_project_milestone", wraps=get_active_project_milestone
        ) as sgapm:
            self.assertEqual(
                self.api_client.patch(
                    f"/api/projects/{self.project_a.pk}/progress/", {"progress_percent": 50}, format="json"
                ).status_code,
                status.HTTP_200_OK,
            )
            self.assertEqual(
                self.api_client.get(f"/api/projects/{self.project_a.pk}/milestones/").status_code, status.HTTP_200_OK
            )
            self.assertEqual(self.api_client.get("/api/milestones/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get(f"/api/milestones/{self.milestone.pk}/").status_code, status.HTTP_200_OK)
        self.assertEqual(sgap.call_args.kwargs.get("user"), self.founder)
        self.assertEqual(sgsp.call_args.kwargs.get("user"), self.founder)
        self.assertEqual(slpm.call_args.kwargs.get("user"), self.founder)
        self.assertEqual(sgapm.call_args.kwargs.get("user"), self.founder)

        # BOQ
        with patch("apps.boq.views.get_active_project", wraps=get_active_boq_project) as bp, patch(
            "apps.boq.views.list_boqs", wraps=list_boqs
        ) as bl, patch(
            "apps.boq.views.list_deleted_boqs", wraps=list_deleted_boqs
        ) as bdl, patch(
            "apps.boq.views.get_active_boq", wraps=get_active_boq
        ) as bg, patch(
            "apps.boq.views.list_floor_areas", wraps=list_floor_areas
        ) as bfl, patch(
            "apps.boq.views.get_active_floor_area", wraps=get_active_floor_area
        ) as bfg, patch(
            "apps.boq.views.list_categories", wraps=list_boq_categories
        ) as bcl, patch(
            "apps.boq.views.get_active_category", wraps=get_active_boq_category
        ) as bcg, patch(
            "apps.boq.views.list_items", wraps=list_boq_items
        ) as bil, patch(
            "apps.boq.views.get_active_item", wraps=get_active_boq_item
        ) as big:
            self.assertEqual(self.api_client.get(f"/api/projects/{self.project_a.pk}/boq/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get("/api/boq/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get("/api/boq/deleted/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get(f"/api/boq/{self.boq.pk}/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get(f"/api/boq/{self.boq.pk}/floors/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get(f"/api/boq/floors/{self.floor_area.pk}/").status_code, status.HTTP_200_OK)
            self.assertEqual(
                self.api_client.get(f"/api/boq/floors/{self.floor_area.pk}/categories/").status_code, status.HTTP_200_OK
            )
            self.assertEqual(
                self.api_client.get(f"/api/boq/categories/{self.boq_category.pk}/").status_code, status.HTTP_200_OK
            )
            self.assertEqual(
                self.api_client.get(f"/api/boq/categories/{self.boq_category.pk}/items/").status_code, status.HTTP_200_OK
            )
            self.assertEqual(self.api_client.get(f"/api/boq/items/{self.boq_item.pk}/").status_code, status.HTTP_200_OK)
        for spy in (bp, bl, bdl, bg, bfl, bfg, bcl, bcg, bil, big):
            self.assertEqual(spy.call_args.kwargs.get("user"), self.founder)

        # Calendar
        with patch("apps.calendar.views.list_calendar_events", wraps=list_calendar_events) as ce_l, patch(
            "apps.calendar.views.get_active_calendar_event", wraps=get_active_calendar_event
        ) as ce_g, patch(
            "apps.calendar.views.list_project_milestones", wraps=list_project_milestones
        ) as pm_l, patch(
            "apps.calendar.views.get_active_project_milestone", wraps=get_active_project_milestone
        ) as pm_g, patch(
            "apps.calendar.views.get_upcoming_calendar_events", wraps=get_upcoming_calendar_events
        ) as cu:
            self.assertEqual(self.api_client.get("/api/calendar/events/").status_code, status.HTTP_200_OK)
            self.assertEqual(
                self.api_client.get(f"/api/calendar/events/{self.calendar_event.pk}/").status_code, status.HTTP_200_OK
            )
            self.assertEqual(self.api_client.get("/api/calendar/milestones/").status_code, status.HTTP_200_OK)
            self.assertEqual(
                self.api_client.get(f"/api/calendar/milestones/{self.milestone.pk}/").status_code, status.HTTP_200_OK
            )
            self.assertEqual(self.api_client.get("/api/calendar/upcoming/").status_code, status.HTTP_200_OK)
        for spy in (ce_l, ce_g, pm_l, pm_g, cu):
            self.assertEqual(spy.call_args.kwargs.get("user"), self.founder)

        # Designs
        with patch("apps.designs.views.list_designs", wraps=list_designs) as dl, patch(
            "apps.designs.views.list_deleted_designs", wraps=list_deleted_designs
        ) as ddl, patch(
            "apps.designs.views.get_active_design", wraps=get_active_design
        ) as dg:
            self.assertEqual(self.api_client.get("/api/designs/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get("/api/designs/deleted/").status_code, status.HTTP_200_OK)
            self.assertEqual(
                self.api_client.patch(
                    f"/api/designs/{self.design.pk}/", {"name": "Updated Elevation"}, format="json"
                ).status_code,
                status.HTTP_200_OK,
            )
        for spy in (dl, ddl, dg):
            self.assertEqual(spy.call_args.kwargs.get("user"), self.founder)

        # Documents
        with patch("apps.documents.views.list_documents", wraps=list_documents) as docl, patch(
            "apps.documents.views.list_deleted_documents", wraps=list_deleted_documents
        ) as docdl, patch(
            "apps.documents.views.get_active_document", wraps=get_active_document
        ) as docg:
            self.assertEqual(self.api_client.get("/api/documents/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get("/api/documents/deleted/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get(f"/api/documents/{self.document.pk}/").status_code, status.HTTP_200_OK)
        for spy in (docl, docdl, docg):
            self.assertEqual(spy.call_args.kwargs.get("user"), self.founder)

        # Materials
        with patch("apps.materials.views.list_categories", wraps=list_material_categories) as mcl, patch(
            "apps.materials.views.list_deleted_categories", wraps=list_deleted_material_categories
        ) as mcdl, patch(
            "apps.materials.views.get_active_category", wraps=get_active_material_category
        ) as mcg, patch(
            "apps.materials.views.list_subcategories", wraps=list_subcategories
        ) as msl, patch(
            "apps.materials.views.list_deleted_subcategories", wraps=list_deleted_subcategories
        ) as msdl, patch(
            "apps.materials.views.get_active_subcategory", wraps=get_active_subcategory
        ) as msg, patch(
            "apps.materials.views.list_materials", wraps=list_materials
        ) as ml, patch(
            "apps.materials.views.list_deleted_materials", wraps=list_deleted_materials
        ) as mdl, patch(
            "apps.materials.views.get_active_material", wraps=get_active_material
        ) as mg:
            self.assertEqual(self.api_client.get("/api/materials/categories/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get("/api/materials/categories/deleted/").status_code, status.HTTP_200_OK)
            self.assertEqual(
                self.api_client.get(f"/api/materials/categories/{self.mat_category.pk}/").status_code, status.HTTP_200_OK
            )
            self.assertEqual(self.api_client.get("/api/materials/subcategories/").status_code, status.HTTP_200_OK)
            self.assertEqual(
                self.api_client.get("/api/materials/subcategories/deleted/").status_code, status.HTTP_200_OK
            )
            self.assertEqual(
                self.api_client.get(f"/api/materials/subcategories/{self.mat_subcategory.pk}/").status_code,
                status.HTTP_200_OK,
            )
            self.assertEqual(self.api_client.get("/api/materials/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get("/api/materials/deleted/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get(f"/api/materials/{self.material.pk}/").status_code, status.HTTP_200_OK)
        for spy in (mcl, mcdl, mcg, msl, msdl, msg, ml, mdl, mg):
            self.assertEqual(spy.call_args.kwargs.get("user"), self.founder)

        # Quotations
        with patch("apps.quotations.views.list_quotations", wraps=list_quotations) as ql, patch(
            "apps.quotations.views.list_deleted_quotations", wraps=list_deleted_quotations
        ) as qdl, patch(
            "apps.quotations.views.get_active_quotation", wraps=get_active_quotation
        ) as qg, patch(
            "apps.quotations.views.list_quotation_versions", wraps=list_quotation_versions
        ) as qvl, patch(
            "apps.quotations.views.get_quotation_version", wraps=get_quotation_version
        ) as qvg, patch(
            "apps.quotations.views.list_line_items", wraps=list_line_items
        ) as qll, patch(
            "apps.quotations.views.get_line_item", wraps=get_line_item
        ) as qlg:
            self.assertEqual(self.api_client.get("/api/quotations/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get("/api/quotations/deleted/").status_code, status.HTTP_200_OK)
            self.assertEqual(self.api_client.get(f"/api/quotations/{self.quotation.pk}/").status_code, status.HTTP_200_OK)
            self.assertEqual(
                self.api_client.get(f"/api/quotations/{self.quotation.pk}/versions/").status_code, status.HTTP_200_OK
            )
            self.assertEqual(
                self.api_client.get(f"/api/quotations/versions/{self.quotation_version.pk}/").status_code,
                status.HTTP_200_OK,
            )
            self.assertEqual(
                self.api_client.get(
                    f"/api/quotations/versions/{self.quotation_version.pk}/line-items/"
                ).status_code,
                status.HTTP_200_OK,
            )
            self.assertEqual(
                self.api_client.get(f"/api/quotations/line-items/{self.line_item.pk}/").status_code, status.HTTP_200_OK
            )
        for spy in (ql, qdl, qg, qvl, qvg, qll, qlg):
            self.assertEqual(spy.call_args.kwargs.get("user"), self.founder)

    # ------------------------------------------------------------------
    # 5. Client Portal behavior preservation sanity checks
    # ------------------------------------------------------------------

    def test_client_portal_own_and_cross_client_contracts_preserved(self):
        self._auth(self.client_a_token)

        # Own finance summary excludes expense_total
        resp = self.api_client.get(f"/api/projects/{self.project_a.pk}/finance-summary/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertNotIn("expense_total", resp.data["data"])

        # Cross-client project returns 404
        resp = self.api_client.get(f"/api/projects/{self.project_b.pk}/")
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

        # Studio expenses and reports remain 403 for Clients
        self.assertEqual(self.api_client.get("/api/expenses/").status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.api_client.get("/api/reports/project-summary/").status_code, status.HTTP_403_FORBIDDEN)
