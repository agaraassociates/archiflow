from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.calendar.models import ProjectMilestone
from apps.calendar.constants import MilestoneStatus
from apps.clients.models import Client
from apps.configuration.models import CompanySettings
from apps.designs.constants import DesignStatus, DesignType
from apps.designs.models import Design
from apps.documents.constants import DocumentStatus, DocumentType
from apps.documents.models import Document
from apps.projects.constants import InvoiceStatus, ProjectStatus
from apps.projects.models import Expense, Invoice, Payment, Project
from apps.quotations.constants import QuotationStatus
from apps.quotations.services import create_quotation, update_quotation_status


class ClientPortalIntegrationGapTests(TestCase):
    """
    Comprehensive tests for Phase B.3.4 Client Portal Integration Gap Fixes.
    Verifies GAP-01 through GAP-05 fixes, role isolation, and security guarantees.
    """

    def setUp(self):
        self.client = APIClient()

        # 1. Company Settings
        self.settings = CompanySettings.objects.create(
            name="Studio Agara Architecture",
            email="contact@agara.test",
            phone="+91 9876543210",
        )

        # 2. CRM Clients
        self.crm_client_a = Client.objects.create(
            name="Client A Industries",
            email="client_a@industries.test",
            phone="9876543211",
            city="Mumbai",
        )
        self.crm_client_b = Client.objects.create(
            name="Client B Properties",
            email="client_b@properties.test",
            phone="9876543212",
            city="Delhi",
        )

        # 3. Users: Client A, Client B, Admin, Founder, Co-Founder
        self.user_client_a = User.objects.create_user(
            email="client_a_user@test.com",
            password="SecurePassword123!",
            role=UserRole.CLIENT,
            client=self.crm_client_a,
            is_staff=False,
            is_active=True,
        )
        self.token_client_a = Token.objects.create(user=self.user_client_a)

        self.user_client_b = User.objects.create_user(
            email="client_b_user@test.com",
            password="SecurePassword123!",
            role=UserRole.CLIENT,
            client=self.crm_client_b,
            is_staff=False,
            is_active=True,
        )
        self.token_client_b = Token.objects.create(user=self.user_client_b)

        self.user_admin = User.objects.create_user(
            email="admin_user@test.com",
            password="SecurePassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={
                "designs.view": True,
                "designs.delete": True,
                "designs.restore": True,
                "documents.view": True,
                "documents.delete": True,
                "documents.restore": True,
                "finance.view": True,
                "reports.view": True,
                "settings.view": True,
                "settings.update": True,
            },
        )
        self.token_admin = Token.objects.create(user=self.user_admin)

        self.user_founder = User.objects.create_user(
            email="founder_user@test.com",
            password="SecurePassword123!",
            role=UserRole.FOUNDER,
            is_staff=True,
            is_superuser=True,
            is_active=True,
        )
        self.token_founder = Token.objects.create(user=self.user_founder)

        self.user_cofounder_restricted = User(
            email="cofounder_restricted@test.com",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            restrictions={},  # Default deny all
            is_active=True,
        )
        self.user_cofounder_restricted.set_password("SecurePassword123!")
        self.user_cofounder_restricted.save()
        self.token_cofounder_restricted = Token.objects.create(user=self.user_cofounder_restricted)

        self.user_cofounder_allowed = User(
            email="cofounder_allowed@test.com",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            restrictions={"can_edit_settings": True, "can_manage_finance": True},
            is_active=True,
        )
        self.user_cofounder_allowed.set_password("SecurePassword123!")
        self.user_cofounder_allowed.save()
        self.token_cofounder_allowed = Token.objects.create(user=self.user_cofounder_allowed)

        # 4. Projects
        self.project_a = Project.objects.create(
            name="Azure Horizon Villa",
            client=self.crm_client_a,
            status=ProjectStatus.IN_PROGRESS,
            type="residential",
            progress_percent=60,
        )
        self.project_b = Project.objects.create(
            name="Onyx Commercial Tower",
            client=self.crm_client_b,
            status=ProjectStatus.IN_PROGRESS,
            type="commercial",
            progress_percent=30,
        )

        # 5. Invoices
        self.invoice_a = Invoice.objects.create(
            project=self.project_a,
            invoice_number="INV-A-001",
            amount=Decimal("500000.00"),
            issued_date=timezone.now().date(),
            due_date=timezone.now().date() + timezone.timedelta(days=15),
            status=InvoiceStatus.PENDING,
            notes="Confidential client billing terms",
        )
        self.invoice_b = Invoice.objects.create(
            project=self.project_b,
            invoice_number="INV-B-002",
            amount=Decimal("1200000.00"),
            issued_date=timezone.now().date(),
            due_date=timezone.now().date() + timezone.timedelta(days=15),
            status=InvoiceStatus.PENDING,
            notes="Client B terms",
        )

        # 6. Expenses (internal only)
        self.expense_a = Expense.objects.create(
            project=self.project_a,
            description="Steel reinforcement beams",
            amount=Decimal("180000.00"),
            category="materials",
            expense_date=timezone.now().date(),
            notes="Internal supplier invoice #441",
        )
        self.expense_b = Expense.objects.create(
            project=self.project_b,
            description="HVAC engineering consultancy",
            amount=Decimal("250000.00"),
            category="consulting",
            expense_date=timezone.now().date(),
            notes="Internal subcontractor rate",
        )

        # 7. Payments
        self.payment_a = Payment.objects.create(
            project=self.project_a,
            invoice=self.invoice_a,
            amount=Decimal("200000.00"),
            payment_date=timezone.now().date(),
            reference="PAY-REF-A-991",
            notes="Client wire transfer via HDFC",
        )
        self.payment_b = Payment.objects.create(
            project=self.project_b,
            invoice=self.invoice_b,
            amount=Decimal("600000.00"),
            payment_date=timezone.now().date(),
            reference="PAY-REF-B-882",
            notes="Client wire transfer via ICICI",
        )

        # 8. Designs (active and deleted)
        self.design_a_active = Design.objects.create(
            name="Villa Master Floor Plan",
            design_type=DesignType.FLOOR_PLAN,
            status=DesignStatus.UNDER_REVIEW,
            project=self.project_a,
            uploaded_by=self.user_admin,
            secure_url="https://res.cloudinary.com/agara/raw/upload/plan_a.png",
            file_size=1024,
            file_type="image/png",
            uploaded_at=timezone.now(),
        )
        self.design_a_deleted = Design.objects.create(
            name="Villa Old Concept Plan",
            design_type=DesignType.FLOOR_PLAN,
            status=DesignStatus.DRAFT,
            project=self.project_a,
            uploaded_by=self.user_admin,
            secure_url="https://res.cloudinary.com/agara/raw/upload/old_plan_a.png",
            file_size=1024,
            file_type="image/png",
            uploaded_at=timezone.now(),
            is_deleted=True,
            deleted_at=timezone.now(),
        )

        # 9. Documents (active and deleted)
        self.doc_a_active = Document.objects.create(
            name="Villa Structural Drawing.pdf",
            document_type=DocumentType.DRAWING,
            client=self.crm_client_a,
            project=self.project_a,
            is_internal=False,
            uploaded_by=self.user_admin,
            secure_url="https://res.cloudinary.com/agara/raw/upload/drawing_a.pdf",
            file_size=2048,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
        )
        self.doc_a_deleted = Document.objects.create(
            name="Villa Redacted Contract.pdf",
            document_type=DocumentType.CONTRACT,
            client=self.crm_client_a,
            project=self.project_a,
            uploaded_by=self.user_admin,
            secure_url="https://res.cloudinary.com/agara/raw/upload/old_contract_a.pdf",
            file_size=2048,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
            is_deleted=True,
            deleted_at=timezone.now(),
        )

    # =========================================================================
    # GAP-01: Finance Hub Compatibility (Expenses & Payments)
    # =========================================================================

    def test_client_expenses_returns_empty_result_without_exposing_internal_records(self):
        """GET /api/expenses/ for Client is strictly denied with 403 Forbidden."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_a.key}")
        response = self.client.get("/api/expenses/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_client_cannot_create_expenses(self):
        """POST /api/expenses/ is rejected with 403 Forbidden for Clients."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_a.key}")
        response = self.client.post("/api/expenses/", {"description": "Hacked", "amount": "100.00"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_expenses_returns_actual_records(self):
        """Admin user continues to see all expenses."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_admin.key}")
        response = self.client.get("/api/expenses/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        exp_ids = [e["id"] for e in response.data["data"]]
        self.assertIn(self.expense_a.id, exp_ids)
        self.assertIn(self.expense_b.id, exp_ids)

    def test_client_global_payments_contains_only_own_payments(self):
        """GET /api/payments/ returns only Client A's payments, never Client B's."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_a.key}")
        response = self.client.get("/api/payments/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        pmt_ids = [p["id"] for p in response.data["data"]]
        self.assertIn(self.payment_a.id, pmt_ids)
        self.assertNotIn(self.payment_b.id, pmt_ids)

    def test_client_payment_serializer_excludes_internal_fields(self):
        """Client payment response does not expose internal notes, deletion markers, or audit fields."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_a.key}")
        response = self.client.get("/api/payments/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        payment_data = response.data["data"][0]

        # Approved safe fields present
        self.assertIn("id", payment_data)
        self.assertIn("projectId", payment_data)
        self.assertIn("projectName", payment_data)
        self.assertIn("invoiceId", payment_data)
        self.assertIn("amount", payment_data)
        self.assertIn("paymentDate", payment_data)
        self.assertIn("reference", payment_data)

        # Sensitive/Internal fields excluded
        self.assertNotIn("notes", payment_data)
        self.assertNotIn("isDeleted", payment_data)
        self.assertNotIn("deletedAt", payment_data)
        self.assertNotIn("deletedBy", payment_data)

    def test_client_cannot_create_payments(self):
        """POST /api/payments/ is rejected with 403 Forbidden for Clients."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_a.key}")
        response = self.client.post("/api/payments/", {"amount": "50000.00"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # =========================================================================
    # GAP-04: Project-Specific Client Payments
    # =========================================================================

    def test_client_project_payments_returns_only_own_project_payments(self):
        """GET /api/projects/<id>/payments/ returns payments for that Client's project."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_a.key}")
        response = self.client.get(f"/api/projects/{self.project_a.id}/payments/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        pmt_ids = [p["id"] for p in response.data["data"]]
        self.assertEqual(pmt_ids, [self.payment_a.id])

    def test_client_cross_project_payments_returns_404(self):
        """GET /api/projects/<id>/payments/ for another Client's project returns 404."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_a.key}")
        response = self.client.get(f"/api/projects/{self.project_b.id}/payments/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_client_single_payment_detail_ownership_and_idor(self):
        """GET /api/payments/<id>/ returns 200 for own payment, 404 for another Client's."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_a.key}")

        # Own payment
        own_resp = self.client.get(f"/api/payments/{self.payment_a.id}/")
        self.assertEqual(own_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(own_resp.data["data"]["id"], self.payment_a.id)
        self.assertNotIn("notes", own_resp.data["data"])

        # Other client's payment
        other_resp = self.client.get(f"/api/payments/{self.payment_b.id}/")
        self.assertEqual(other_resp.status_code, status.HTTP_404_NOT_FOUND)

    # =========================================================================
    # GAP-02: Deleted Designs Compatibility
    # =========================================================================

    def test_client_deleted_designs_returns_empty_envelope(self):
        """GET /api/designs/deleted/ for Client is strictly denied with 403 Forbidden."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_a.key}")
        response = self.client.get("/api/designs/deleted/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_deleted_designs_continues_to_return_deleted_assets(self):
        """Staff users continue to receive deleted designs."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_admin.key}")
        response = self.client.get("/api/designs/deleted/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        deleted_ids = [d["id"] for d in response.data["data"]]
        self.assertIn(self.design_a_deleted.id, deleted_ids)

    # =========================================================================
    # GAP-05: Deleted Documents Compatibility
    # =========================================================================

    def test_client_deleted_documents_returns_empty_envelope(self):
        """GET /api/documents/deleted/ for Client is strictly denied with 403 Forbidden."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_a.key}")
        response = self.client.get("/api/documents/deleted/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_deleted_documents_continues_to_return_deleted_assets(self):
        """Staff users continue to receive deleted documents."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_admin.key}")
        response = self.client.get("/api/documents/deleted/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        deleted_ids = [d["id"] for d in response.data["data"]]
        self.assertIn(self.doc_a_deleted.id, deleted_ids)

    # =========================================================================
    # GAP-03: Client Dashboard & Settings Compatibility
    # =========================================================================

    def test_unauthenticated_dashboard_returns_401(self):
        """Unauthenticated requests to /api/dashboard/ return 401."""
        response = self.client.get("/api/dashboard/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_client_dashboard_returns_strictly_scoped_metrics(self):
        """Client dashboard returns metrics scoped to authenticated Client."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_a.key}")
        response = self.client.get("/api/dashboard/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])

        data = response.data["data"]
        # Client A has 1 project, Client B's project is not aggregated
        self.assertEqual(data["totalProjects"], 1)
        self.assertEqual(data["activeProjects"], 1)
        self.assertEqual(data["completedProjects"], 0)
        self.assertEqual(data["pendingInvoiceCount"], 1)

        # Internal revenue is omitted completely for Client accounts (never exposed or zero-filled)
        self.assertNotIn("revenue", data["kpis"])

        # Approval queue contains Client A's design under review
        queue_ids = [item["id"] for item in data["approvalQueue"]]
        self.assertIn(f"design:{self.design_a_active.id}", queue_ids)

    def test_client_dashboard_does_not_leak_client_b_data(self):
        """Client B sees only Client B's projects and pending counts."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_b.key}")
        response = self.client.get("/api/dashboard/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(data["totalProjects"], 1)
        # Approval queue has no Client A designs
        queue_ids = [item["id"] for item in data["approvalQueue"]]
        self.assertNotIn(f"design:{self.design_a_active.id}", queue_ids)

    def test_client_dashboard_excludes_quotation_metadata_and_preserves_studio_dashboards(self):
        """Client GET /api/dashboard/ never exposes quotation metadata; Founder and Admin keep quotation alerts."""
        import json

        quote_a = create_quotation(
            user=self.user_founder,
            project=self.project_a,
            title="Client A Private Quote Title",
            tax_rate=Decimal("18.00"),
            request=None,
        )
        quote_a = update_quotation_status(
            user=self.user_founder,
            quotation=quote_a,
            status=QuotationStatus.SENT,
            request=None,
        )
        quote_b = create_quotation(
            user=self.user_founder,
            project=self.project_b,
            title="Client B Private Quote Title",
            tax_rate=Decimal("18.00"),
            request=None,
        )
        quote_b = update_quotation_status(
            user=self.user_founder,
            quotation=quote_b,
            status=QuotationStatus.SENT,
            request=None,
        )

        # Client A sees own design approval alert/queue, zero quotation metadata
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_a.key}")
        client_a_resp = self.client.get("/api/dashboard/")
        self.assertEqual(client_a_resp.status_code, status.HTTP_200_OK)
        client_a_data = client_a_resp.data["data"]
        self.assertIn(f"design:{self.design_a_active.id}", [item["id"] for item in client_a_data["approvalQueue"]])
        self.assertIn(f"design:{self.design_a_active.id}", [item["id"] for item in client_a_data["businessAlerts"]])

        client_a_serialized = json.dumps(client_a_data, default=str)
        self.assertNotIn("Client A Private Quote Title", client_a_serialized)
        self.assertNotIn("Client B Private Quote Title", client_a_serialized)
        self.assertNotIn(f"/quotations/{quote_a.pk}", client_a_serialized)
        self.assertNotIn(f"quotation:{quote_a.pk}", client_a_serialized)
        for alert in client_a_data["businessAlerts"]:
            self.assertNotEqual(alert.get("sourceType"), "quotation")
            self.assertNotEqual(alert.get("sourceId"), quote_a.pk)

        # Client B cross-client isolation remains intact
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_b.key}")
        client_b_resp = self.client.get("/api/dashboard/")
        self.assertEqual(client_b_resp.status_code, status.HTTP_200_OK)
        client_b_serialized = json.dumps(client_b_resp.data["data"], default=str)
        self.assertNotIn("Client B Private Quote Title", client_b_serialized)
        self.assertNotIn("Client A Private Quote Title", client_b_serialized)
        self.assertNotIn(self.project_a.name, client_b_serialized)

        # Founder dashboard behavior remains unchanged
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_founder.key}")
        founder_resp = self.client.get("/api/dashboard/")
        self.assertEqual(founder_resp.status_code, status.HTTP_200_OK)
        founder_alert_ids = {item["id"] for item in founder_resp.data["data"]["businessAlerts"]}
        self.assertIn(f"quotation:{quote_a.pk}", founder_alert_ids)
        self.assertIn(f"quotation:{quote_b.pk}", founder_alert_ids)

        # Admin dashboard behavior remains unchanged
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_admin.key}")
        admin_resp = self.client.get("/api/dashboard/")
        self.assertEqual(admin_resp.status_code, status.HTTP_200_OK)
        admin_alert_ids = {item["id"] for item in admin_resp.data["data"]["businessAlerts"]}
        self.assertIn(f"quotation:{quote_a.pk}", admin_alert_ids)
        self.assertIn("revenue", admin_resp.data["data"]["kpis"])

    def test_admin_dashboard_response_remains_unchanged(self):
        """Admin dashboard continues to aggregate company-wide metrics."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_admin.key}")
        response = self.client.get("/api/dashboard/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        # Admin sees all projects (2 total)
        self.assertEqual(data["totalProjects"], 2)
        self.assertIn("totalClients", data)

    def test_client_settings_get_returns_safe_contact_fields(self):
        """Client GET /api/settings/ is strictly denied with 403 Forbidden."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_a.key}")
        response = self.client.get("/api/settings/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_client_cannot_modify_settings(self):
        """Client PATCH /api/settings/ is rejected with 403 Forbidden."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_client_a.key}")
        response = self.client.patch("/api/settings/", {"name": "Hacked Studio"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cofounder_settings_restriction_enforced(self):
        """Deprecated Co-Founder is always denied (403); Admin requires canonical settings.update=True."""
        # Restricted Co-Founder
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_cofounder_restricted.key}")
        restricted_resp = self.client.patch("/api/settings/", {"name": "Unauthorized Edit"})
        self.assertEqual(restricted_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Deprecated CO_FOUNDER denied even with settings.update=True or legacy keys
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_cofounder_allowed.key}")
        self.user_cofounder_allowed.restrictions = {"settings.update": True}
        self.user_cofounder_allowed.save(update_fields=["restrictions"])
        cofounder_resp = self.client.patch("/api/settings/", {"name": "CoFounder Blocked"})
        self.assertEqual(cofounder_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Canonical Admin with legacy can_edit_settings only is denied (403)
        self.user_admin.restrictions = {"can_edit_settings": True}
        self.user_admin.save(update_fields=["restrictions"])
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_admin.key}")
        legacy_admin_resp = self.client.patch("/api/settings/", {"name": "Legacy Admin Blocked"})
        self.assertEqual(legacy_admin_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Canonical Admin with settings.update=True allows edit (200)
        self.user_admin.restrictions = {"settings.update": True}
        self.user_admin.save(update_fields=["restrictions"])
        allowed_resp = self.client.patch("/api/settings/", {"name": "Studio Agara Permitted"})
        self.assertEqual(allowed_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(allowed_resp.data["settings"]["name"], "Studio Agara Permitted")

    def test_admin_can_update_settings(self):
        """Admin user retains operational access to update settings."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_admin.key}")
        response = self.client.patch("/api/settings/", {"name": "Studio Agara Official"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["settings"]["name"], "Studio Agara Official")

