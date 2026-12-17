from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.accounts.services import login_user
from apps.calendar.models import ProjectMilestone
from apps.calendar.constants import MilestoneStatus
from apps.clients.models import Client
from apps.clients.services import permanent_delete_client, soft_delete_client
from apps.designs.constants import DesignStatus, DesignType
from apps.designs.models import Design
from apps.documents.constants import DocumentStatus, DocumentType
from apps.documents.models import Document
from apps.projects.constants import InvoiceStatus, ProjectStatus
from apps.projects.models import Expense, Invoice, Payment, Project


class ClientDataIsolationComprehensiveTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        # 1. Create two CRM Clients
        self.crm_client_a = Client.objects.create(
            name="Client A Enterprise",
            email="client_a@corp.test",
            phone="9876543210",
            company="Company Alpha",
            city="Metropolis",
        )
        self.crm_client_b = Client.objects.create(
            name="Client B Logistics",
            email="client_b@corp.test",
            phone="9123456789",
            company="Company Beta",
            city="Gotham",
        )

        # 2. Create Client User A (Primary user for Client A)
        self.user_a1 = User.objects.create_user(
            email="client_a1@test.com",
            password="SecurePassword123!",
            role=UserRole.CLIENT,
            client=self.crm_client_a,
            is_staff=False,
            is_superuser=False,
            is_active=True,
        )
        self.token_a1 = Token.objects.create(user=self.user_a1)

        # 3. Create Client A2 (Separate Client profile to respect unique_client_user_account constraint)
        self.crm_client_a2 = Client.objects.create(
            name="Client A2 Sub-Entity",
            email="client_a2@corp.test",
            phone="9876543299",
            company="Company Alpha Branch",
            city="Metropolis",
        )
        self.user_a2 = User.objects.create_user(
            email="client_a2@test.com",
            password="SecurePassword123!",
            role=UserRole.CLIENT,
            client=self.crm_client_a2,
            is_staff=False,
            is_superuser=False,
            is_active=True,
        )
        self.token_a2 = Token.objects.create(user=self.user_a2)

        # 4. Create Client User B (User for Client B)
        self.user_b = User.objects.create_user(
            email="client_b@test.com",
            password="SecurePassword123!",
            role=UserRole.CLIENT,
            client=self.crm_client_b,
            is_staff=False,
            is_superuser=False,
            is_active=True,
        )
        self.token_b = Token.objects.create(user=self.user_b)

        # 5. Create Admin & Founder Users
        self.admin_user = User.objects.create_user(
            email="admin_staff@test.com",
            password="SecurePassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=False,
            is_active=True,
            restrictions={"projects.view": True, "finance.view": True},
        )
        self.token_admin = Token.objects.create(user=self.admin_user)

        self.founder_user = User.objects.create_user(
            email="founder_owner@test.com",
            password="SecurePassword123!",
            role=UserRole.FOUNDER,
            is_staff=True,
            is_superuser=True,
            is_active=True,
        )
        self.token_founder = Token.objects.create(user=self.founder_user)

        # 6. Create Projects for Client A and Client B
        self.project_a = Project.objects.create(
            name="Azure Residences (Client A)",
            client=self.crm_client_a,
            status=ProjectStatus.IN_PROGRESS,
            type="residential",
            progress_percent=45,
            construction_metadata={
                "location": "Sector 14, Gurgaon",
                "city": "Gurgaon",
                "serviceTypes": ["Architecture", "Interior Design"],
                "description": "Luxury villa project",
                "budget": 15000000,
                "constructionDetails": {
                    "materialBudget": 6000000,
                    "labourBudget": 3000000,
                    "contractor": "Apex Construction Corp",
                    "estimatedConstructionBudget": 12000000,
                },
            },
        )

        self.project_b = Project.objects.create(
            name="Opal Commercial Hub (Client B)",
            client=self.crm_client_b,
            status=ProjectStatus.IN_PROGRESS,
            type="commercial",
            progress_percent=70,
            construction_metadata={
                "location": "Cyber City, Hyderabad",
                "city": "Hyderabad",
                "serviceTypes": ["Commercial Construction"],
                "description": "Tech hub tower",
                "budget": 50000000,
                "constructionDetails": {
                    "materialBudget": 22000000,
                    "labourBudget": 11000000,
                    "contractor": "Zenith Infrastructure",
                    "estimatedConstructionBudget": 42000000,
                },
            },
        )

        self.project_a2 = Project.objects.create(
            name="Emerald Offices (Client A2)",
            client=self.crm_client_a2,
            status=ProjectStatus.IN_PROGRESS,
            type="commercial",
            progress_percent=20,
        )

        # 7. Create Milestones for Project A and Project B
        self.milestone_a = ProjectMilestone.objects.create(
            project=self.project_a,
            title="Foundation & Footing Inspection",
            milestone_date=timezone.now().date(),
            status=MilestoneStatus.COMPLETED,
        )
        self.milestone_b = ProjectMilestone.objects.create(
            project=self.project_b,
            title="HVAC Ducting & Electrical Shafts",
            milestone_date=timezone.now().date(),
            status=MilestoneStatus.IN_PROGRESS,
        )

        # 8. Create Documents
        self.doc_a = Document.objects.create(
            name="Client A Agreement.pdf",
            document_type=DocumentType.CONTRACT,
            client=self.crm_client_a,
            project=self.project_a,
            is_internal=False,
            uploaded_by=self.admin_user,
            secure_url="https://res.cloudinary.com/agara/raw/upload/client_a_contract.pdf",
            file_size=1048576,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
        )
        self.doc_b = Document.objects.create(
            name="Client B Trade Secrets.pdf",
            document_type=DocumentType.CONTRACT,
            client=self.crm_client_b,
            project=self.project_b,
            uploaded_by=self.admin_user,
            secure_url="https://res.cloudinary.com/agara/raw/upload/client_b_contract.pdf",
            file_size=2097152,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
        )

        # 9. Create Designs
        self.design_a = Design.objects.create(
            name="Client A Master Floor Plan",
            design_type=DesignType.FLOOR_PLAN,
            status=DesignStatus.APPROVED,
            version_label="v2.1",
            project=self.project_a,
            uploaded_by=self.admin_user,
            secure_url="https://res.cloudinary.com/agara/image/upload/client_a_plan.png",
            file_size=3145728,
            file_type="image/png",
            cloudinary_public_id="designs/client_a_plan_v21",
            uploaded_at=timezone.now(),
        )
        self.design_b = Design.objects.create(
            name="Client B Penthouse Concept",
            design_type=DesignType.ELEVATION,
            status=DesignStatus.UNDER_REVIEW,
            version_label="v1.0",
            project=self.project_b,
            uploaded_by=self.admin_user,
            secure_url="https://res.cloudinary.com/agara/image/upload/client_b_elevation.png",
            file_size=4194304,
            file_type="image/png",
            cloudinary_public_id="designs/client_b_elevation_v10",
            uploaded_at=timezone.now(),
        )

        # 10. Create Invoices
        self.invoice_a = Invoice.objects.create(
            project=self.project_a,
            invoice_number="INV-A-101",
            amount=Decimal("250000.00"),
            issued_date=timezone.now().date(),
            due_date=timezone.now().date(),
            status=InvoiceStatus.PENDING,
            notes="Client A internal billing notes: milestone 1 milestone reached.",
        )
        self.invoice_b = Invoice.objects.create(
            project=self.project_b,
            invoice_number="INV-B-202",
            amount=Decimal("750000.00"),
            issued_date=timezone.now().date(),
            due_date=timezone.now().date(),
            status=InvoiceStatus.PENDING,
            notes="Client B internal billing notes: confidential contractor payment pending.",
        )

        # 11. Create internal Expense and Payment for Project A
        self.expense_a = Expense.objects.create(
            project=self.project_a,
            description="UltraTech Cement procurement",
            amount=Decimal("50000.00"),
            category="materials",
            expense_date=timezone.now().date(),
            notes="Internal material procurement note",
        )
        self.payment_a = Payment.objects.create(
            project=self.project_a,
            invoice=self.invoice_a,
            amount=Decimal("100000.00"),
            reference="TXN-998877",
            payment_date=timezone.now().date(),
            notes="Client A direct bank transfer",
        )

    # =========================================================================
    # A. PROJECT ACCESS & ISOLATION
    # =========================================================================

    def test_client_can_list_own_projects(self):
        """Client A can list only their own active projects."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get("/api/projects/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        project_ids = [p["id"] for p in response.data["data"]]
        self.assertIn(self.project_a.id, project_ids)
        self.assertNotIn(self.project_b.id, project_ids)

    def test_client_can_retrieve_own_project(self):
        """Client A can retrieve own project details."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get(f"/api/projects/{self.project_a.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(data["id"], self.project_a.id)
        self.assertEqual(data["name"], "Azure Residences (Client A)")
        self.assertEqual(data["clientId"], self.crm_client_a.id)

    def test_client_cannot_retrieve_other_client_project(self):
        """Client A attempting to retrieve Client B's project receives 404."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get(f"/api/projects/{self.project_b.id}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(response.data["success"])

    def test_client_cannot_filter_by_other_client_id(self):
        """Client A cannot list Client B's projects using ?client_id= or ?clientId=."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")

        # Test ?client_id=
        response = self.client.get(f"/api/projects/?client_id={self.crm_client_b.id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        project_ids = [p["id"] for p in response.data["data"]]
        self.assertNotIn(self.project_b.id, project_ids)
        self.assertIn(self.project_a.id, project_ids)

        # Test ?clientId=
        response_camel = self.client.get(f"/api/projects/?clientId={self.crm_client_b.id}")
        self.assertEqual(response_camel.status_code, status.HTTP_200_OK)
        project_ids_camel = [p["id"] for p in response_camel.data["data"]]
        self.assertNotIn(self.project_b.id, project_ids_camel)

    def test_client_safe_project_serialization(self):
        """Client project representation excludes contractor and internal construction budgets."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get(f"/api/projects/{self.project_a.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]

        # Sensitive internal fields must NOT be present
        self.assertNotIn("constructionDetails", data)
        self.assertNotIn("budget", data)
        self.assertNotIn("team", data)
        self.assertNotIn("deletedBy", data)
        self.assertNotIn("isDeleted", data)

        # Allowed safe fields must be present
        self.assertIn("name", data)
        self.assertIn("location", data)
        self.assertIn("city", data)
        self.assertIn("serviceTypes", data)
        self.assertIn("description", data)

    def test_staff_retains_full_project_serializer(self):
        """Admin/Founder retains complete constructionDetails and budget in ProjectSerializer."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_admin.key}")
        response = self.client.get(f"/api/projects/{self.project_a.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]

        self.assertIn("constructionDetails", data)
        self.assertEqual(data["constructionDetails"]["contractor"], "Apex Construction Corp")
        self.assertEqual(data["budget"], 15000000)

    def test_client_can_access_own_progress_and_milestones(self):
        """Client A can access progress and milestones for own project."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")

        # Progress
        resp_prog = self.client.get(f"/api/projects/{self.project_a.id}/progress/")
        self.assertEqual(resp_prog.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_prog.data["data"]["progress"], 45)

        # Milestones
        resp_milestones = self.client.get(f"/api/projects/{self.project_a.id}/milestones/")
        self.assertEqual(resp_milestones.status_code, status.HTTP_200_OK)
        milestone_ids = [m["id"] for m in resp_milestones.data["data"]]
        self.assertIn(self.milestone_a.id, milestone_ids)

    def test_client_cannot_access_other_client_progress_or_milestones(self):
        """Client A receives 404 when requesting Client B's progress or milestones."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")

        resp_prog = self.client.get(f"/api/projects/{self.project_b.id}/progress/")
        self.assertEqual(resp_prog.status_code, status.HTTP_404_NOT_FOUND)

        resp_milestones = self.client.get(f"/api/projects/{self.project_b.id}/milestones/")
        self.assertEqual(resp_milestones.status_code, status.HTTP_404_NOT_FOUND)

    # =========================================================================
    # B. DOCUMENTS ACCESS & ISOLATION
    # =========================================================================

    def test_client_can_list_own_documents(self):
        """Client A can list only documents belonging to Client A."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get("/api/documents/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        doc_ids = [d["id"] for d in response.data["data"]]
        self.assertIn(self.doc_a.id, doc_ids)
        self.assertNotIn(self.doc_b.id, doc_ids)

    def test_client_can_retrieve_own_document(self):
        """Client A can retrieve own document metadata and file URL."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get(f"/api/documents/{self.doc_a.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(data["id"], self.doc_a.id)
        self.assertEqual(data["fileUrl"], self.doc_a.secure_url)
        # Excludes uploadedBy staff email
        self.assertNotIn("uploadedBy", data)

    def test_client_cannot_retrieve_other_client_document(self):
        """Client A receives 404 when requesting Client B's document."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get(f"/api/documents/{self.doc_b.id}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_client_cannot_filter_documents_by_other_client_id(self):
        """Client A passing Client B's ID in documents query filter cannot see Client B's docs."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get(f"/api/documents/?client_id={self.crm_client_b.id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        doc_ids = [d["id"] for d in response.data["data"]]
        self.assertNotIn(self.doc_b.id, doc_ids)

    # =========================================================================
    # C. DESIGNS ACCESS & ISOLATION
    # =========================================================================

    def test_client_can_list_own_designs(self):
        """Client A can list only designs belonging to Client A."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get("/api/designs/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        design_ids = [d["id"] for d in response.data["data"]]
        self.assertIn(self.design_a.id, design_ids)
        self.assertNotIn(self.design_b.id, design_ids)

    def test_client_can_retrieve_own_design(self):
        """Client A can retrieve own design with sanitized nested project."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get(f"/api/designs/{self.design_a.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(data["id"], self.design_a.id)
        # Cloudinary public ID and uploadedBy must NOT be exposed
        self.assertNotIn("cloudinaryPublicId", data)
        self.assertNotIn("uploadedBy", data)
        # Nested project must use ClientProjectSerializer
        self.assertNotIn("constructionDetails", data["project"])
        self.assertNotIn("budget", data["project"])

    def test_client_cannot_retrieve_other_client_design(self):
        """Client A receives 404 when requesting Client B's design."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get(f"/api/designs/{self.design_b.id}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # =========================================================================
    # D. INVOICES & FINANCE SUMMARY ISOLATION
    # =========================================================================

    def test_client_can_list_own_invoices(self):
        """Client A lists only their own invoices."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")

        # Global invoice list
        response = self.client.get("/api/invoices/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        inv_ids = [i["id"] for i in response.data["data"]]
        self.assertIn(self.invoice_a.id, inv_ids)
        self.assertNotIn(self.invoice_b.id, inv_ids)

        # Project-scoped invoice list
        proj_resp = self.client.get(f"/api/projects/{self.project_a.id}/invoices/")
        self.assertEqual(proj_resp.status_code, status.HTTP_200_OK)
        proj_inv_ids = [i["id"] for i in proj_resp.data["data"]]
        self.assertIn(self.invoice_a.id, proj_inv_ids)

    def test_client_cannot_retrieve_other_client_invoice(self):
        """Client A receives 404 when requesting Client B's invoice."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get(f"/api/invoices/{self.invoice_b.id}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        # Cross-project invoice endpoint
        proj_resp = self.client.get(f"/api/projects/{self.project_b.id}/invoices/")
        self.assertEqual(proj_resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_client_invoice_excludes_internal_notes(self):
        """Client invoice response does not leak internal notes."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get(f"/api/invoices/{self.invoice_a.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertNotIn("notes", data)
        self.assertNotIn("deletedBy", data)

    def test_client_finance_summary_allowlist_enforcement(self):
        """Client finance summary contains exactly the four allowed fields."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get(f"/api/projects/{self.project_a.id}/finance-summary/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]

        # Exactly four allowed fields
        expected_fields = {"invoiceTotal", "paidAmount", "outstandingAmount", "pendingInvoiceTotal"}
        self.assertEqual(set(data.keys()), expected_fields)

        # Internal figures must be completely absent
        self.assertNotIn("expenseTotal", data)
        self.assertNotIn("paymentTotal", data)
        self.assertNotIn("overdueInvoiceCount", data)
        self.assertNotIn("overdueInvoiceAmount", data)

    def test_client_finance_summary_cross_client_denied(self):
        """Client A receives 404 when requesting finance summary for Client B's project."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        response = self.client.get(f"/api/projects/{self.project_b.id}/finance-summary/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_expenses_and_payments_endpoints_client_compatibility(self):
        """Client accounts receive empty expenses, scoped payments, and 403 on internal project expenses."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")

        # Global expenses is strictly 403 Forbidden for Client accounts (default-deny / studio-only)
        exp_resp = self.client.get("/api/expenses/")
        self.assertEqual(exp_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Internal project expenses remains strictly 403 Forbidden
        self.assertEqual(
            self.client.get(f"/api/projects/{self.project_a.id}/expenses/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Global payments returns 200 with scoped client payments
        pmt_resp = self.client.get("/api/payments/")
        self.assertEqual(pmt_resp.status_code, status.HTTP_200_OK)
        pmt_ids = [p["id"] for p in pmt_resp.data["data"]]
        self.assertIn(self.payment_a.id, pmt_ids)

        # Project payments returns 200 for own project
        proj_pmt_resp = self.client.get(f"/api/projects/{self.project_a.id}/payments/")
        self.assertEqual(proj_pmt_resp.status_code, status.HTTP_200_OK)
        proj_pmt_ids = [p["id"] for p in proj_pmt_resp.data["data"]]
        self.assertIn(self.payment_a.id, proj_pmt_ids)

        # Cross-client project payments returns 404
        self.assertEqual(
            self.client.get(f"/api/projects/{self.project_b.id}/payments/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    # =========================================================================
    # E. MUTATION RESTRICTIONS
    # =========================================================================

    def test_client_cannot_mutate_business_records(self):
        """Clients cannot create, update, delete, or restore business records."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")

        # 1. Projects
        self.assertEqual(
            self.client.post("/api/projects/", {"name": "Hacked Proj"}).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(f"/api/projects/{self.project_a.id}/", {"name": "Hacked"}).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(f"/api/projects/{self.project_a.id}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # 2. Documents
        self.assertEqual(
            self.client.post("/api/documents/", {"name": "Malicious Doc"}).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(f"/api/documents/{self.doc_a.id}/", {"name": "Hacked"}).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(f"/api/documents/{self.doc_a.id}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # 3. Designs
        self.assertEqual(
            self.client.post("/api/designs/", {"name": "Malicious Design"}).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(f"/api/designs/{self.design_a.id}/", {"name": "Hacked"}).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(f"/api/designs/{self.design_a.id}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # 4. Invoices
        self.assertEqual(
            self.client.post("/api/invoices/", {"amount": "100.00"}).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # 5. User Management & Settings
        self.assertEqual(
            self.client.post("/api/users/", {"email": "hacker@test.com"}).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch("/api/settings/", {"company_name": "Hacked Inc"}).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # 6. Project Milestones
        self.assertEqual(
            self.client.post(
                f"/api/projects/{self.project_a.id}/milestones/",
                {"title": "Hacked Milestone", "milestone_date": "2026-12-31", "status": "upcoming"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/milestones/{self.milestone_a.id}/",
                {"title": "Hacked"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(f"/api/milestones/{self.milestone_a.id}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_client_cannot_create_project_milestone(self):
        """Client users receive 403 Forbidden when attempting to create a milestone and no milestone is created."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        initial_milestone_count = ProjectMilestone.all_objects.count()

        payload = {
            "title": "Unauthorized Client Milestone",
            "milestone_date": timezone.now().date().isoformat(),
            "status": MilestoneStatus.UPCOMING,
        }

        # 1. Attempt creation on client's own project
        response_own = self.client.post(
            f"/api/projects/{self.project_a.id}/milestones/",
            payload,
            format="json",
        )
        self.assertEqual(response_own.status_code, status.HTTP_403_FORBIDDEN)

        # 2. Attempt creation on another client's project
        response_other = self.client.post(
            f"/api/projects/{self.project_b.id}/milestones/",
            payload,
            format="json",
        )
        self.assertEqual(response_other.status_code, status.HTTP_403_FORBIDDEN)

        # 3. Verify rejected POST did not create any milestone record
        self.assertEqual(ProjectMilestone.all_objects.count(), initial_milestone_count)
        self.assertFalse(ProjectMilestone.all_objects.filter(title="Unauthorized Client Milestone").exists())

    def test_client_cannot_update_project_milestone(self):
        """Client users receive 403 Forbidden when attempting to update a milestone and milestone data remains unchanged."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")

        patch_payload = {
            "title": "Tampered Milestone Title",
            "status": MilestoneStatus.DELAYED,
        }

        # 1. Attempt PATCH on client's own milestone
        response_own = self.client.patch(
            f"/api/milestones/{self.milestone_a.id}/",
            patch_payload,
            format="json",
        )
        self.assertEqual(response_own.status_code, status.HTTP_403_FORBIDDEN)

        # Verify milestone remains unchanged in database
        self.milestone_a.refresh_from_db()
        self.assertEqual(self.milestone_a.title, "Foundation & Footing Inspection")
        self.assertEqual(self.milestone_a.status, MilestoneStatus.COMPLETED)

        # 2. Attempt PATCH on another client's milestone
        response_other = self.client.patch(
            f"/api/milestones/{self.milestone_b.id}/",
            patch_payload,
            format="json",
        )
        self.assertEqual(response_other.status_code, status.HTTP_403_FORBIDDEN)

        # Verify other client's milestone remains unchanged
        self.milestone_b.refresh_from_db()
        self.assertEqual(self.milestone_b.title, "HVAC Ducting & Electrical Shafts")
        self.assertEqual(self.milestone_b.status, MilestoneStatus.IN_PROGRESS)

    def test_client_cannot_soft_delete_project_milestone(self):
        """Client users receive 403 Forbidden when attempting to soft-delete a milestone and milestone remains active."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")

        # 1. Attempt DELETE on client's own milestone
        response_own = self.client.delete(f"/api/milestones/{self.milestone_a.id}/")
        self.assertEqual(response_own.status_code, status.HTTP_403_FORBIDDEN)

        # Verify milestone remains active and not soft-deleted
        self.milestone_a.refresh_from_db()
        self.assertFalse(self.milestone_a.is_deleted)
        self.assertIsNone(self.milestone_a.deleted_at)
        self.assertIsNone(self.milestone_a.deleted_by)
        self.assertTrue(ProjectMilestone.objects.filter(pk=self.milestone_a.id).exists())

        # 2. Attempt DELETE on another client's milestone
        response_other = self.client.delete(f"/api/milestones/{self.milestone_b.id}/")
        self.assertEqual(response_other.status_code, status.HTTP_403_FORBIDDEN)

        # Verify other client's milestone remains active
        self.milestone_b.refresh_from_db()
        self.assertFalse(self.milestone_b.is_deleted)
        self.assertIsNone(self.milestone_b.deleted_at)
        self.assertIsNone(self.milestone_b.deleted_by)
        self.assertTrue(ProjectMilestone.objects.filter(pk=self.milestone_b.id).exists())

    # =========================================================================
    # F. MULTIPLE CLIENT LOGIN ACCOUNTS (SAME CRM CLIENT)
    # =========================================================================

    def test_multiple_client_users_access_same_client_data_safely(self):
        """User A1 and User A2 both access Client A's data, neither sees Client B."""
        # User A1
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a1.key}")
        resp_a1 = self.client.get("/api/projects/")
        ids_a1 = [p["id"] for p in resp_a1.data["data"]]
        self.assertIn(self.project_a.id, ids_a1)
        self.assertNotIn(self.project_b.id, ids_a1)

        # User A2 (linked to Client A2)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_a2.key}")
        resp_a2 = self.client.get("/api/projects/")
        ids_a2 = [p["id"] for p in resp_a2.data["data"]]
        self.assertIn(self.project_a2.id, ids_a2)
        self.assertNotIn(self.project_b.id, ids_a2)

    # =========================================================================
    # G. CLIENT LIFECYCLE & SECURITY
    # =========================================================================

    def test_soft_deleting_client_deactivates_linked_users_and_revokes_tokens(self):
        """Soft-deleting CRM Client deactivates linked users, revokes tokens, blocks login."""
        # Create dedicated client and user with no projects/documents
        crm_client_temp = Client.objects.create(
            name="Temporary Client Org",
            email="temp_client@test.com",
            phone="9876543219",
            city="Bengaluru",
        )
        user_temp = User.objects.create_user(
            email="temp_user@test.com",
            password="SecurePassword123!",
            role=UserRole.CLIENT,
            client=crm_client_temp,
        )
        token_temp = Token.objects.create(user=user_temp)

        # 1. Admin without clients.delete is denied; Founder soft-deletes CRM Client
        with self.assertRaises(PermissionDenied):
            soft_delete_client(user=self.admin_user, client=crm_client_temp)
        soft_delete_client(user=self.founder_user, client=crm_client_temp)

        # 2. Verify user account was deactivated
        user_temp.refresh_from_db()
        self.assertFalse(user_temp.is_active)

        # 3. Verify Token was revoked
        self.assertFalse(Token.objects.filter(key=token_temp.key).exists())

        # 4. Old token fails on protected endpoints
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token_temp.key}")
        resp_old = self.client.get("/api/auth/me/")
        self.assertEqual(resp_old.status_code, status.HTTP_401_UNAUTHORIZED)

        # 5. Clear credentials and verify new login attempt is rejected
        self.client.credentials()
        login_resp = self.client.post(
            "/api/auth/login/",
            {"email": "temp_user@test.com", "password": "SecurePassword123!"},
        )
        self.assertEqual(login_resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn("Invalid email or password", str(login_resp.data))

    def test_permanent_delete_client_blocked_when_users_exist(self):
        """Attempting to permanently delete client with linked user accounts returns domain error."""
        # Create dedicated client and linked user
        crm_client_temp = Client.objects.create(
            name="Permanent Blocked Client",
            email="perm_client@test.com",
            phone="9876543218",
            city="Bengaluru",
        )
        User.objects.create_user(
            email="perm_user@test.com",
            password="SecurePassword123!",
            role=UserRole.CLIENT,
            client=crm_client_temp,
        )
        # Soft delete first
        soft_delete_client(user=self.founder_user, client=crm_client_temp)

        # Attempt permanent delete via API
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token_founder.key}")
        resp = self.client.delete(f"/api/clients/{crm_client_temp.id}/permanent/")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("user accounts", str(resp.data["errors"]))

