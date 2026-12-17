from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.boq.services import create_boq, create_boq_item, create_category, create_floor_area
from apps.calendar.constants import MilestoneStatus
from apps.calendar.services import create_project_milestone
from apps.clients.services import create_client, soft_delete_client
from apps.dashboard.constants import ReportType
from apps.dashboard.selectors import get_boq_summary_report, get_financial_summary_report, get_project_summary_report
from apps.documents.constants import DocumentType
from apps.documents.models import Document
from apps.materials.services import create_category as create_material_category
from apps.materials.services import create_material, create_subcategory
from apps.projects.constants import InvoiceStatus, ProjectStatus
from apps.projects.models import Expense, Invoice
from apps.projects.services import create_invoice, create_project, soft_delete_project
from apps.quotations.constants import QuotationStatus
from apps.quotations.services import create_quotation
from integrations.cloudinary.service import CloudinaryUploadError

MOCK_PDF_UPLOAD = {
    "cloudinary_public_id": "reports/client_1/report-project-summary",
    "secure_url": "https://res.cloudinary.com/test/raw/upload/v1/reports/client_1/report-project-summary.pdf",
    "resource_type": "raw",
    "original_filename": "report-project-summary-client-1.pdf",
    "file_type": "application/pdf",
    "file_size": 4096,
}


class ReportsAPITestCase(APITestCase):
    def setUp(self):
        super().setUp()
        # Safeguard: prevent any unmocked call from reaching real Cloudinary
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: unmocked call attempted to connect to real Cloudinary!"),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.admin = User.objects.create_superuser(
            email="admin@reports.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Reports Client"},
            request=None,
        )
        self.other_client = create_client(
            user=self.admin,
            validated_data={"name": "Other Client"},
            request=None,
        )
        self.project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Reports Project",
                "status": ProjectStatus.IN_PROGRESS,
                "progress_percent": 40,
            },
            request=None,
        )
        self.completed_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Completed Project",
                "status": ProjectStatus.COMPLETED,
                "progress_percent": 100,
            },
            request=None,
        )
        self._seed_boq()
        self._seed_finance()
        create_quotation(
            user=self.admin,
            project=self.project,
            title="Reports Quote",
            tax_rate=Decimal("18.00"),
            request=None,
        )
        create_project_milestone(
            user=self.admin,
            validated_data={
                "project": self.project,
                "title": "Foundation Complete",
                "milestone_date": timezone.localdate(),
                "status": MilestoneStatus.COMPLETED,
            },
            request=None,
        )

    def _seed_boq(self):
        boq = create_boq(user=self.admin, project=self.project, request=None)
        floor = create_floor_area(user=self.admin, boq=boq, name="Ground Floor", request=None)
        category = create_category(user=self.admin, floor_area=floor, name="Civil", request=None)
        material_category = create_material_category(
            user=self.admin,
            name="Construction",
            request=None,
        )
        subcategory = create_subcategory(
            user=self.admin,
            category=material_category,
            name="Cement",
            request=None,
        )
        material = create_material(
            user=self.admin,
            validated_data={
                "subcategory": subcategory,
                "name": "OPC Cement",
                "unit": "bag",
                "rate": Decimal("400.00"),
                "supplier": "UltraTech",
            },
            request=None,
        )
        create_boq_item(
            user=self.admin,
            category=category,
            material=material,
            quantity=Decimal("10.00"),
            unit="bag",
            rate=Decimal("400.00"),
            request=None,
        )

    def _seed_finance(self):
        create_invoice(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={
                "invoice_number": "INV-R1",
                "amount": Decimal("1000.00"),
                "issued_date": timezone.localdate(),
                "due_date": timezone.localdate(),
                "status": InvoiceStatus.PENDING,
                "notes": "",
            },
            request=None,
        )
        create_invoice(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={
                "invoice_number": "INV-R2",
                "amount": Decimal("500.00"),
                "issued_date": timezone.localdate(),
                "due_date": timezone.localdate(),
                "status": InvoiceStatus.PAID,
                "notes": "",
            },
            request=None,
        )
        Expense.objects.create(
            project=self.project,
            category="labour",
            description="Site labour",
            amount=Decimal("200.00"),
            expense_date=timezone.localdate(),
        )

    def test_report_types_and_root(self):
        root_response = self.client.get(reverse("report-root"), **self.auth_header)
        self.assertEqual(root_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(root_response.data["report_types"]), 4)

        types_response = self.client.get(reverse("report-types"), **self.auth_header)
        self.assertEqual(types_response.status_code, status.HTTP_200_OK)
        self.assertTrue(types_response.data["success"])

    def test_project_summary_report(self):
        response = self.client.get(reverse("report-project-summary"), **self.auth_header)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["report"]["summary"]["total_projects"], 2)
        self.assertEqual(response.data["report"]["summary"]["active_projects"], 1)
        self.assertEqual(response.data["report"]["summary"]["completed_projects"], 1)
        self.assertEqual(
            response.data["report"]["summary"]["quotation_status_counts"][QuotationStatus.DRAFT],
            1,
        )

    def test_project_summary_filters(self):
        response = self.client.get(
            reverse("report-project-summary"),
            {"client_id": self.client_record.pk, "status": ProjectStatus.IN_PROGRESS},
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["report"]["summary"]["total_projects"], 1)
        self.assertEqual(response.data["report"]["projects"][0]["progress_percent"], 40)

    def test_invalid_client_filter(self):
        response = self.client.get(
            reverse("report-project-summary"),
            {"client_id": 99999},
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("client_id", response.data["errors"])

    def test_boq_summary_report(self):
        response = self.client.get(reverse("report-boq-summary"), **self.auth_header)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertIn("data", response.data)
        self.assertEqual(response.data["data"]["summary"]["totalBoqValue"], "4000.00")
        self.assertEqual(response.data["data"]["summary"]["itemCount"], 1)
        self.assertEqual(response.data["data"]["summary"]["projectCount"], 2)
        project = next(p for p in response.data["data"]["projects"] if p["projectId"] == self.project.pk)
        self.assertEqual(project["projectName"], self.project.name)
        self.assertEqual(project["clientId"], self.client_record.pk)
        self.assertEqual(project["clientName"], self.client_record.name)
        self.assertEqual(project["boqTotal"], "4000.00")
        self.assertEqual(project["itemCount"], 1)
        self.assertEqual(len(project["categories"]), 1)
        category = project["categories"][0]
        self.assertEqual(category["categoryName"], "Civil")
        self.assertEqual(category["floorAreaName"], "Ground Floor")
        self.assertEqual(category["total"], "4000.00")

    def test_boq_summary_project_filter(self):
        report = get_boq_summary_report(project_id=self.project.pk, user=self.admin)
        self.assertEqual(report["summary"]["project_count"], 1)
        self.assertEqual(report["projects"][0]["boq_total"], Decimal("4000.00"))

    def test_financial_summary_report(self):
        response = self.client.get(reverse("report-financial-summary"), **self.auth_header)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["report"]["summary"]["invoice_total"], "1500.00")
        self.assertEqual(response.data["report"]["summary"]["expense_total"], "200.00")
        self.assertEqual(response.data["report"]["summary"]["outstanding_amount"], "1000.00")

    def test_client_portfolio_report(self):
        response = self.client.get(reverse("report-client-portfolio"), **self.auth_header)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["report"]["summary"]["total_clients"], 2)
        client_row = next(
            row for row in response.data["report"]["clients"] if row["client_id"] == self.client_record.pk
        )
        self.assertEqual(client_row["project_count"], 2)
        self.assertEqual(client_row["milestone_completed"], 1)

    def test_soft_deleted_records_excluded(self):
        soft_delete_project(user=self.admin, project=self.project, request=None)
        report = get_project_summary_report(client_id=self.client_record.pk, user=self.admin)
        self.assertEqual(report["summary"]["total_projects"], 1)
        self.assertEqual(report["projects"][0]["name"], "Completed Project")

        finance_report = get_financial_summary_report(client_id=self.client_record.pk, user=self.admin)
        self.assertEqual(finance_report["summary"]["invoice_total"], Decimal("0.00"))

    def test_empty_result_set(self):
        report = get_project_summary_report(client_id=self.other_client.pk, user=self.admin)
        self.assertEqual(report["summary"]["total_projects"], 0)
        self.assertEqual(report["projects"], [])

    @patch("apps.dashboard.services.upload_pdf_buffer", return_value=MOCK_PDF_UPLOAD)
    @patch("apps.dashboard.services.generate_report_pdf")
    def test_report_pdf_generation_and_document_creation(self, mock_pdf, mock_upload):
        mock_pdf.return_value = BytesIO(b"%PDF-1.4 test")

        response = self.client.post(
            reverse("report-generate-pdf", kwargs={"report_type": ReportType.PROJECT_SUMMARY}),
            {"client_id": self.client_record.pk, "project_id": self.project.pk},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["result"]["secure_url"], MOCK_PDF_UPLOAD["secure_url"])

        document = Document.objects.get(pk=response.data["result"]["document_id"])
        self.assertEqual(document.document_type, DocumentType.REPORT)
        self.assertEqual(document.client_id, self.client_record.pk)
        self.assertEqual(document.project_id, self.project.pk)
        mock_pdf.assert_called_once()
        mock_upload.assert_called_once()

    def test_unmocked_cloudinary_call_aborts_with_safety_violation(self):
        """Verify that an unmocked call attempting to reach Cloudinary raises RuntimeError."""
        from integrations.cloudinary.service import delete_file

        with self.assertRaises(RuntimeError) as ctx:
            delete_file(public_id="unmocked_safety_test_id")
        self.assertIn("Test safety violation", str(ctx.exception))

    @patch("apps.dashboard.services.upload_pdf_buffer", side_effect=CloudinaryUploadError())
    @patch("apps.dashboard.services.generate_report_pdf")
    def test_report_pdf_cloudinary_failure(self, mock_pdf, _mock_upload):
        mock_pdf.return_value = BytesIO(b"%PDF-1.4 test")
        response = self.client.post(
            reverse("report-generate-pdf", kwargs={"report_type": ReportType.BOQ_SUMMARY}),
            {"client_id": self.client_record.pk},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("pdf", response.data["errors"])

    @patch("apps.dashboard.services.upload_pdf_buffer", return_value=MOCK_PDF_UPLOAD)
    @patch("apps.dashboard.services.generate_report_pdf")
    def test_report_pdf_audit_logging(self, mock_pdf, _mock_upload):
        mock_pdf.return_value = BytesIO(b"%PDF-1.4 test")
        response = self.client.post(
            reverse("report-generate-pdf", kwargs={"report_type": ReportType.FINANCIAL_SUMMARY}),
            {"client_id": self.client_record.pk},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            AuditLog.objects.filter(entity_type="Report", entity_id=ReportType.FINANCIAL_SUMMARY).exists()
        )
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="Document",
                entity_id=str(response.data["result"]["document_id"]),
                action=AuditAction.CREATE,
            ).exists()
        )

    def test_invalid_report_type_pdf(self):
        response = self.client.post(
            reverse("report-generate-pdf", kwargs={"report_type": "invalid-report"}),
            {"client_id": self.client_record.pk},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_cross_client_project_pdf_rejected(self):
        other_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.other_client,
                "name": "Other Client Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )
        response = self.client.post(
            reverse("report-generate-pdf", kwargs={"report_type": ReportType.PROJECT_SUMMARY}),
            {"client_id": self.client_record.pk, "project_id": other_project.pk},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("project_id", response.data["errors"])

    def test_authentication_required(self):
        response = self.client.get(reverse("report-project-summary"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_is_admin_user_permission(self):
        user = User.objects.create_user(
            email="user@reports.test",
            password="test-user-password-not-in-source",
        )
        token = Token.objects.create(user=user)
        response = self.client.get(
            reverse("report-project-summary"),
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_deleted_client_excluded_from_portfolio(self):
        soft_delete_client(user=self.admin, client=self.other_client, request=None)
        response = self.client.get(reverse("report-client-portfolio"), **self.auth_header)
        self.assertEqual(response.data["report"]["summary"]["total_clients"], 1)


class DashboardAndReportsAdminPermissionMatrixTests(APITestCase):
    """M5 Category B HTTP Admin permission matrix tests across Dashboard and all Reports routes."""

    def setUp(self):
        super().setUp()
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: unmocked Cloudinary call!"),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.founder = User.objects.create_superuser(
            email="founder.rep.m5@reports.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_empty = User.objects.create_superuser(
            email="empty.rep.m5@reports.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.admin_rep_view = User.objects.create_superuser(
            email="rep.view.m5@reports.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"reports.view": True},
        )
        self.admin_rep_export = User.objects.create_superuser(
            email="rep.export.m5@reports.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"reports.export": True},
        )
        self.admin_fin_view = User.objects.create_superuser(
            email="fin.view.m5@reports.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"finance.view": True},
        )
        self.admin_export_fin = User.objects.create_superuser(
            email="rep.export.fin.m5@reports.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"reports.export": True, "finance.view": True},
        )
        self.client_record = create_client(user=self.founder, validated_data={"name": "Rep M5 Client"}, request=None)
        self.client_user = User.objects.create_user(
            email="client.rep.m5@reports.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
        )
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.client_record, "name": "Rep M5 Project", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        create_invoice(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={
                "invoice_number": "INV-REP-M5",
                "amount": Decimal("5000.00"),
                "issued_date": timezone.localdate() - timezone.timedelta(days=15),
                "due_date": timezone.localdate() - timezone.timedelta(days=5),
                "status": InvoiceStatus.PENDING,
                "notes": "",
            },
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_dashboard_and_report_read_routes_matrix(self):
        dash_url = reverse("dashboard")
        root_url = reverse("report-root")
        summary_url = reverse("report-summary")
        types_url = reverse("report-types")
        proj_sum_url = reverse("report-project-summary")
        boq_sum_url = reverse("report-boq-summary")
        port_url = reverse("report-client-portfolio")
        fin_sum_url = reverse("report-financial-summary")

        # Dashboard: reports.view succeeds (and payment alerts omitted without finance.view);
        # finance.view-only, reports.export-only, empty -> 403
        res_dash = self.client.get(dash_url, **self._auth(self.admin_rep_view))
        self.assertEqual(res_dash.status_code, status.HTTP_200_OK)
        alert_types = {a.get("category") or a.get("sourceType") or a.get("type") for a in res_dash.data["data"].get("businessAlerts", [])}
        self.assertNotIn("payment", alert_types)
        for denied in (self.admin_empty, self.admin_rep_export, self.admin_fin_view):
            self.assertEqual(self.client.get(dash_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # Unauthenticated on all report routes
        for url in (root_url, summary_url, types_url, proj_sum_url, boq_sum_url, port_url, fin_sum_url):
            self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)

        # Studio read routes requiring reports.view ONLY (Client, export-only, fin-only, empty -> 403)
        for url in (root_url, summary_url, types_url, proj_sum_url, boq_sum_url, port_url):
            query_url = f"{url}?project_id={self.project.pk}&client_id={self.client_record.pk}" if "summary" in url or "portfolio" in url else url
            self.assertEqual(self.client.get(query_url, **self._auth(self.admin_rep_view)).status_code, status.HTTP_200_OK)
            for denied in (self.admin_empty, self.admin_rep_export, self.admin_fin_view, self.client_user):
                self.assertEqual(self.client.get(url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # financial-summary requires BOTH reports.view AND finance.view
        for denied in (self.admin_empty, self.admin_rep_view, self.admin_fin_view, self.admin_export_fin, self.client_user):
            self.assertEqual(self.client.get(fin_sum_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(fin_sum_url, **self._auth(self.founder)).status_code, status.HTTP_200_OK)

    @patch("apps.dashboard.services.upload_pdf_buffer", return_value=MOCK_PDF_UPLOAD)
    @patch("apps.dashboard.services.generate_report_pdf")
    def test_report_generate_pdf_export_vs_view_and_finance_splits(self, mock_pdf, _mock_upload):
        mock_pdf.return_value = BytesIO(b"%PDF-1.4 rep")
        non_fin_url = reverse("report-generate-pdf", kwargs={"report_type": ReportType.PROJECT_SUMMARY})
        fin_url = reverse("report-generate-pdf", kwargs={"report_type": ReportType.FINANCIAL_SUMMARY})
        payload = {"client_id": self.client_record.pk, "project_id": self.project.pk}

        for url in (non_fin_url, fin_url):
            self.assertEqual(self.client.post(url, payload, format="json").status_code, status.HTTP_401_UNAUTHORIZED)
            for denied in (self.admin_empty, self.admin_rep_view, self.admin_fin_view, self.client_user):
                self.assertEqual(self.client.post(url, payload, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # reports.export-only (without reports.view): 201 on non-financial, 403 on financial-summary
        self.assertEqual(
            self.client.post(non_fin_url, payload, format="json", **self._auth(self.admin_rep_export)).status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            self.client.post(fin_url, payload, format="json", **self._auth(self.admin_rep_export)).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # reports.export + finance.view (without reports.view): 201 on financial-summary
        self.assertEqual(
            self.client.post(fin_url, payload, format="json", **self._auth(self.admin_export_fin)).status_code,
            status.HTTP_201_CREATED,
        )

    def test_report_pdf_upload_compensation_on_db_or_audit_failure(self):
        from apps.dashboard.services import generate_report_pdf_document
        from integrations.cloudinary.service import CloudinaryDeleteError

        upload_meta = {
            **MOCK_PDF_UPLOAD,
            "delivery_type": "upload",
        }
        initial_doc_count = Document.all_objects.count()

        # 1. Audit failure after PDF upload triggers delete_file compensation and rolls back Document + AuditLog
        with patch("apps.dashboard.services.generate_report_pdf", return_value=BytesIO(b"%PDF-1.4 rep")), \
             patch("apps.dashboard.services.upload_pdf_buffer", return_value=upload_meta), \
             patch("apps.dashboard.services.log_create", side_effect=[None, RuntimeError("Report audit write failure")]), \
             patch("apps.dashboard.services.delete_file", return_value=True) as mock_del:
            with self.assertRaises(RuntimeError) as ctx:
                generate_report_pdf_document(
                    user=self.founder,
                    report_type=ReportType.PROJECT_SUMMARY,
                    client_id=self.client_record.pk,
                    project_id=self.project.pk,
                )
            self.assertIn("Report audit write failure", str(ctx.exception))
            mock_del.assert_called_once_with(
                public_id=upload_meta["cloudinary_public_id"],
                resource_type="raw",
                delivery_type="upload",
                invalidate=True,
            )

        self.assertEqual(Document.all_objects.count(), initial_doc_count)
        self.assertFalse(
            AuditLog.objects.filter(entity_type="Document", action=AuditAction.CREATE).exists()
        )

        # 2. Compensation delete_file failure must not mask the original DB/audit exception
        with patch("apps.dashboard.services.generate_report_pdf", return_value=BytesIO(b"%PDF-1.4 rep")), \
             patch("apps.dashboard.services.upload_pdf_buffer", return_value=upload_meta), \
             patch("apps.dashboard.services.Document.objects.create", side_effect=RuntimeError("DB insert failed")), \
             patch("apps.dashboard.services.delete_file", side_effect=CloudinaryDeleteError("Cleanup failed")) as mock_del, \
             self.assertLogs("apps.documents.services", level="ERROR") as cm:
            with self.assertRaises(RuntimeError) as ctx:
                generate_report_pdf_document(
                    user=self.founder,
                    report_type=ReportType.BOQ_SUMMARY,
                    client_id=self.client_record.pk,
                    project_id=self.project.pk,
                )
            self.assertIn("DB insert failed", str(ctx.exception))
            mock_del.assert_called_once()
        self.assertTrue(any("compensation failed" in msg.lower() for msg in cm.output))
        self.assertEqual(Document.all_objects.count(), initial_doc_count)
