from datetime import timedelta
from decimal import Decimal

from django.contrib.admin.sites import AdminSite
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import RequestFactory, TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.accounts.admin import UserAdmin
from apps.accounts.models import User, UserRole
from apps.accounts.services import FounderProtectionError, update_user_account
from apps.audit.models import AuditLog
from apps.clients.models import Client
from apps.core.permissions import CANONICAL_PERMISSIONS
from apps.designs.constants import DesignStatus, DesignType
from apps.designs.models import Design
from apps.documents.constants import DocumentStatus, DocumentType
from apps.documents.models import Document
from apps.projects.constants import CommentVisibility, ProjectStatus
from apps.projects.models import (
    ClientQuery,
    ClientQueryComment,
    DailyLog,
    Invoice,
    Payment,
    Project,
    ProjectTask,
    SiteIssue,
)


class Phase2CanonicalPermissionsCatalogTests(TestCase):
    def test_exact_56_canonical_permissions(self):
        expected = {
            # 1. Projects (5)
            "projects.view", "projects.create", "projects.update", "projects.delete", "projects.restore",
            # 2. Client Queries (2)
            "queries.view", "queries.manage",
            # 3. Site Progress (2)
            "site_progress.view", "site_progress.manage",
            # 4. Clients & Portal (6)
            "clients.view", "clients.create", "clients.update", "clients.delete", "clients.restore", "clients.manage_portal",
            # 5. Client Communications (2)
            "communications.view", "communications.create",
            # 6. Finance (5)
            "finance.view", "finance.create", "finance.update", "finance.delete", "finance.restore",
            # 7. BOQ (5)
            "boq.view", "boq.create", "boq.update", "boq.delete", "boq.restore",
            # 8. Quotations (7)
            "quotations.view", "quotations.create", "quotations.update", "quotations.delete", "quotations.restore", "quotations.freeze", "quotations.generate_pdf",
            # 9. Materials (5)
            "materials.view", "materials.create", "materials.update", "materials.delete", "materials.restore",
            # 10. Designs (5)
            "designs.view", "designs.upload", "designs.update", "designs.delete", "designs.restore",
            # 11. Documents (5)
            "documents.view", "documents.upload", "documents.update", "documents.delete", "documents.restore",
            # 12. Calendar (2)
            "calendar.view", "calendar.manage",
            # 13. Reports & Dashboard (2)
            "reports.view", "reports.export",
            # 14. Settings (2)
            "settings.view", "settings.update",
            # 15. User Directory (1)
            "users.view",
        }
        self.assertEqual(len(expected), 56)
        self.assertEqual(CANONICAL_PERMISSIONS, expected)

        removed_legacy_keys = {
            "dashboard.view",
            "daily_logs.view",
            "daily_logs.manage",
            "settings.manage",
            "designs.create",
            "designs.edit",
            "documents.create",
            "documents.edit",
            "finance.edit",
            "quotations.export",
            "projects.edit",
            "clients.edit",
            "boq.edit",
            "materials.edit",
            "quotations.edit",
        }
        self.assertTrue(CANONICAL_PERMISSIONS.isdisjoint(removed_legacy_keys))


class Phase2SerializerAndCanonicalEnforcementTests(TestCase):
    def setUp(self):
        self.client_api = APIClient()
        self.founder1 = User.objects.create_user(
            email="f1@studio.test", password="Pass123!Strong", role=UserRole.FOUNDER, is_staff=True
        )
        self.founder2 = User.objects.create_user(
            email="f2@studio.test", password="Pass123!Strong", role=UserRole.FOUNDER, is_staff=True
        )
        self.token_f1 = Token.objects.create(user=self.founder1)
        self.auth_f1 = {"HTTP_AUTHORIZATION": f"Token {self.token_f1.key}"}

        self.admin = User.objects.create_user(
            email="adm@studio.test",
            password="Pass123!Strong",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={},
        )
        self.token_adm = Token.objects.create(user=self.admin)
        self.auth_adm = {"HTTP_AUTHORIZATION": f"Token {self.token_adm.key}"}

        self.crm_client = Client.objects.create(name="P2 Client", email="p2client@corp.test")
        self.project = Project.objects.create(
            name="P2 Project",
            client=self.crm_client,
            status=ProjectStatus.IN_PROGRESS,
            construction_metadata={"budget": 100000},
        )
        self.daily_log = DailyLog.objects.create(
            project=self.project,
            date=timezone.now().date(),
            summary="Concrete curing",
            created_by=self.founder1,
        )

    def test_can_wildcard_and_unknown_keys_rejected_on_create_and_update(self):
        for bad_key in ("can_approve_finance", "can_custom_wildcard", "dashboard.view", "daily_logs.view", "settings.manage", "designs.create"):
            create_resp = self.client_api.post(
                "/api/users/",
                {
                    "email": f"bad_{bad_key}@studio.test",
                    "password": "Pass123!Strong",
                    "role": "admin",
                    "first_name": "Bad",
                    "last_name": "Key",
                    "restrictions": {bad_key: True},
                },
                format="json",
                **self.auth_f1,
            )
            self.assertEqual(create_resp.status_code, status.HTTP_400_BAD_REQUEST, msg=f"Create should reject {bad_key}")

            patch_resp = self.client_api.patch(
                f"/api/users/{self.admin.pk}/",
                {"restrictions": {bad_key: True}},
                format="json",
                **self.auth_f1,
            )
            self.assertEqual(patch_resp.status_code, status.HTTP_400_BAD_REQUEST, msg=f"Patch should reject {bad_key}")

    def test_canonical_keys_accepted_and_enforced_across_endpoints(self):
        # Update Admin restrictions to exact canonical keys via API
        patch_resp = self.client_api.patch(
            f"/api/users/{self.admin.pk}/",
            {
                "restrictions": {
                    "reports.view": True,
                    "settings.view": True,
                    "settings.update": True,
                    "projects.update": True,
                    "site_progress.view": True,
                    "site_progress.manage": True,
                }
            },
            format="json",
            **self.auth_f1,
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)

        # Dashboard works with reports.view
        self.assertEqual(self.client_api.get("/api/dashboard/", **self.auth_adm).status_code, status.HTTP_200_OK)
        # Settings GET & PATCH work with settings.view / settings.update
        self.assertEqual(self.client_api.get("/api/settings/", **self.auth_adm).status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client_api.patch("/api/settings/", {"name": "Updated Studio"}, format="json", **self.auth_adm).status_code,
            status.HTTP_200_OK,
        )
        # Project PATCH works with projects.update
        self.assertEqual(
            self.client_api.patch(
                f"/api/projects/{self.project.pk}/",
                {"name": "Updated P2 Project"},
                format="json",
                **self.auth_adm,
            ).status_code,
            status.HTTP_200_OK,
        )
        # Daily log GET & PATCH work with site_progress.view / site_progress.manage
        self.assertEqual(
            self.client_api.get(f"/api/projects/{self.project.pk}/daily-logs/", **self.auth_adm).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client_api.patch(
                f"/api/daily-logs/{self.daily_log.pk}/",
                {"summary": "Updated curing"},
                format="json",
                **self.auth_adm,
            ).status_code,
            status.HTTP_200_OK,
        )


class Phase2FounderInvariantsAndSelfProtectionTests(TestCase):
    def setUp(self):
        self.client_api = APIClient()
        self.founder1 = User.objects.create_user(
            email="founder1@studio.test", password="Pass123!Strong", role=UserRole.FOUNDER, is_staff=True
        )
        self.founder2 = User.objects.create_user(
            email="founder2@studio.test", password="Pass123!Strong", role=UserRole.FOUNDER, is_staff=True
        )
        self.token_f1 = Token.objects.create(user=self.founder1)
        self.auth_f1 = {"HTTP_AUTHORIZATION": f"Token {self.token_f1.key}"}

    def test_founder_slots_assigned_uniquely_and_third_rejected_without_masking(self):
        self.assertEqual(self.founder1.founder_slot, 1)
        self.assertEqual(self.founder2.founder_slot, 2)

        # 3rd founder via create_user raises IntegrityError
        with self.assertRaises(IntegrityError):
            User.objects.create_user(
                email="founder3@studio.test", password="Pass123!Strong", role=UserRole.FOUNDER
            )

        # Direct User.save() must NOT silently rewrite invalid slot or overwrite occupied slot
        bad_user = User(
            email="founder_direct@studio.test",
            role=UserRole.FOUNDER,
            founder_slot=3,
        )
        bad_user.set_password("Pass123!Strong")
        with self.assertRaises(ValidationError):
            bad_user.full_clean()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                bad_user.save()

    def test_founder_self_email_slot_and_system_flags_blocked_everywhere(self):
        # API PATCH self email -> blocked (400/403) + FOUNDER_PROTECTION_BLOCKED
        resp = self.client_api.patch(
            f"/api/users/{self.founder1.pk}/",
            {"email": "hacked@studio.test"},
            format="json",
            **self.auth_f1,
        )
        self.assertIn(resp.status_code, (status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN))
        self.founder1.refresh_from_db()
        self.assertEqual(self.founder1.email, "founder1@studio.test")
        self.assertTrue(AuditLog.objects.filter(action="FOUNDER_PROTECTION_BLOCKED", entity_id=str(self.founder1.pk)).exists())

        # Service layer self email / slot change -> FounderProtectionError
        with self.assertRaises(FounderProtectionError):
            update_user_account(actor=self.founder1, target_user=self.founder1, validated_data={"email": "changed@studio.test"})
        with self.assertRaises(FounderProtectionError):
            update_user_account(actor=self.founder1, target_user=self.founder1, validated_data={"founder_slot": 2})

        # Self name change succeeds
        update_user_account(actor=self.founder1, target_user=self.founder1, validated_data={"first_name": "Priya"})
        self.founder1.refresh_from_db()
        self.assertEqual(self.founder1.first_name, "Priya")

        # Django UserAdmin blocks self email change & cross-founder edit/delete
        ua = UserAdmin(User, AdminSite())
        rf = RequestFactory()
        req = rf.post("/admin/accounts/user/")
        req.user = self.founder1

        self.assertFalse(ua.has_delete_permission(req, obj=self.founder1))
        self.assertFalse(ua.has_delete_permission(req, obj=self.founder2))
        self.assertFalse(ua.has_change_permission(req, obj=self.founder2))

        self.founder1.email = "tampered@studio.test"
        with self.assertRaises(PermissionDenied):
            ua.save_model(req, self.founder1, form=None, change=True)


class Phase2ClientIsolationAndAuditTests(TestCase):
    def setUp(self):
        self.client_api = APIClient()
        self.founder = User.objects.create_user(
            email="f@studio.test", password="Pass123!Strong", role=UserRole.FOUNDER, is_staff=True
        )
        self.client_a = Client.objects.create(name="Client A", email="ca@corp.test")
        self.client_b = Client.objects.create(name="Client B", email="cb@corp.test")
        self.user_a = User.objects.create_user(
            email="ua@corp.test", password="Pass123!Strong", role=UserRole.CLIENT, client=self.client_a
        )
        self.token_a = Token.objects.create(user=self.user_a)
        self.auth_a = {"HTTP_AUTHORIZATION": f"Token {self.token_a.key}"}

        self.project_a = Project.objects.create(
            name="Project A",
            client=self.client_a,
            status=ProjectStatus.IN_PROGRESS,
            construction_metadata={"budget": 500000, "expectedTotalBudget": 600000},
        )
        self.project_b = Project.objects.create(
            name="Project B",
            client=self.client_b,
            status=ProjectStatus.IN_PROGRESS,
            construction_metadata={"budget": 900000},
        )
        self.inv_b = Invoice.objects.create(
            project=self.project_b,
            invoice_number="INV-B-01",
            amount=Decimal("10000.00"),
            issued_date=timezone.now().date(),
            due_date=timezone.now().date() + timedelta(days=7),
        )
        self.pay_b = Payment.objects.create(
            project=self.project_b,
            invoice=self.inv_b,
            amount=Decimal("5000.00"),
            payment_date=timezone.now().date(),
        )
        now = timezone.now()
        self.design_b = Design.objects.create(
            project=self.project_b,
            name="Design B",
            design_type=DesignType.THREE_D_RENDER,
            status=DesignStatus.APPROVED,
            version_label="v1",
            cloudinary_public_id="designs/b1",
            secure_url="https://res.cloudinary.com/test/design_b.pdf",
            resource_type="raw",
            original_filename="design_b.pdf",
            file_type="application/pdf",
            file_size=1024,
            uploaded_by=self.founder,
            uploaded_at=now,
        )
        self.doc_b = Document.objects.create(
            client=self.client_b,
            project=self.project_b,
            name="Doc B",
            document_type=DocumentType.AGREEMENT,
            status=DocumentStatus.ACTIVE,
            cloudinary_public_id="documents/b1",
            secure_url="https://res.cloudinary.com/test/doc_b.pdf",
            resource_type="raw",
            original_filename="doc_b.pdf",
            file_type="application/pdf",
            file_size=2048,
            uploaded_by=self.founder,
            uploaded_at=now,
            is_internal=False,
        )
        self.query_a = ClientQuery.objects.create(
            project=self.project_a,
            subject="Tile Query",
            description="Check marble spec",
            created_by=self.user_a,
        )
        self.internal_comment = ClientQueryComment.objects.create(
            query=self.query_a,
            author=self.founder,
            content="Internal margin note",
            visibility=CommentVisibility.INTERNAL,
        )
        self.task_a = ProjectTask.objects.create(project=self.project_a, title="Internal Task")
        self.issue_a = SiteIssue.objects.create(project=self.project_a, title="Internal Issue")
        self.log_a = DailyLog.objects.create(
            project=self.project_a, date=timezone.now().date(), summary="Internal log", created_by=self.founder
        )

    def test_client_project_serializer_omits_budget_fields(self):
        detail = self.client_api.get(f"/api/projects/{self.project_a.pk}/", **self.auth_a)
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertNotIn("budget", detail.data["data"])
        self.assertNotIn("expectedTotalBudget", detail.data["data"])

        listing = self.client_api.get("/api/projects/", **self.auth_a)
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(listing.data["data"]), 1)
        self.assertNotIn("budget", listing.data["data"][0])
        self.assertNotIn("expectedTotalBudget", listing.data["data"][0])

    def test_client_denied_tasks_issues_daily_logs_expenses_and_settings(self):
        for url in (
            f"/api/projects/{self.project_a.pk}/tasks/",
            f"/api/tasks/{self.task_a.pk}/",
            f"/api/projects/{self.project_a.pk}/issues/",
            f"/api/issues/{self.issue_a.pk}/",
            f"/api/projects/{self.project_a.pk}/daily-logs/",
            f"/api/daily-logs/{self.log_a.pk}/",
            "/api/expenses/",
            f"/api/projects/{self.project_a.pk}/expenses/",
            "/api/settings/",
        ):
            resp = self.client_api.get(url, **self.auth_a)
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN, msg=f"Client should get 403 on {url}")

        # Internal query comment hidden from Client
        q_resp = self.client_api.get(f"/api/queries/{self.query_a.pk}/", **self.auth_a)
        self.assertEqual(q_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(q_resp.data["data"].get("comments", [])), 0)

    def test_cross_project_client_access_returns_404_and_logs_access_denied(self):
        checks = [
            (f"/api/projects/{self.project_b.pk}/", "Project", str(self.project_b.pk)),
            (f"/api/invoices/{self.inv_b.pk}/", "Invoice", str(self.inv_b.pk)),
            (f"/api/payments/{self.pay_b.pk}/", "Payment", str(self.pay_b.pk)),
            (f"/api/designs/{self.design_b.pk}/", "Design", str(self.design_b.pk)),
            (f"/api/documents/{self.doc_b.pk}/", "Document", str(self.doc_b.pk)),
        ]
        for url, entity_type, entity_id in checks:
            resp = self.client_api.get(url, **self.auth_a)
            self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND, msg=f"Cross-project {url} should return 404")
            self.assertTrue(
                AuditLog.objects.filter(
                    user=self.user_a,
                    action="ACCESS_DENIED",
                    entity_type=entity_type,
                    entity_id=entity_id,
                ).exists(),
                msg=f"Expected ACCESS_DENIED audit log for {entity_type}:{entity_id}",
            )

    def test_audit_log_append_only_orm_immutability_and_no_secret_leakage(self):
        # Trigger a security event and test AuditLog immutability
        self.client_api.get("/api/settings/", **self.auth_a)
        entry = AuditLog.objects.filter(action="ACCESS_DENIED").first()
        self.assertIsNotNone(entry)

        entry.action = "TAMPERED"
        with self.assertRaises(PermissionError):
            entry.save()

        with self.assertRaises(PermissionError):
            entry.delete()

        # Verify no passwords or tokens leaked in any AuditLog entry
        for log in AuditLog.objects.all():
            serialized = f"{log.old_value} {log.new_value}"
            self.assertNotIn("Pass123!Strong", serialized)
            self.assertNotIn(self.token_a.key, serialized)
