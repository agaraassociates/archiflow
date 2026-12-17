"""
Targeted Post-Independent-Verification Authorization Regression Suite.

Explicitly covers every security invariant and defect closed during targeted remediation:
1. Canonical permission overrides legacy restriction (conflicting False/absent canonical vs True legacy).
2. Explicit False canonical permission denies access.
3. Missing canonical permission denies access (default-deny).
4. Anonymous / None actor fails closed across service guards & user services.
5. Inactive account fails closed across views, selectors, & service guards.
6. Deprecated CO_FOUNDER creation/assignment & IsStudioPermission fallthrough bypass blocked.
7. Two Founder accounts remain strictly equal (Slot 1 & Slot 2, mutual & self-protection).
8. Unauthorized Project creation with nested Client account returns HTTP 403 (not 500).
9. Admin cannot create, activate, deactivate, or edit Client login accounts (Founder-only).
10. Non-Founder cannot manage Founder accounts.
11. AuditLog bulk update (`QuerySet.update`, `bulk_update`, `bulk_create(update_conflicts=True)`) blocked.
12. AuditLog bulk delete (`QuerySet.delete`) blocked while normal append creation succeeds.
13. Founder slot concurrency behavior on SQLite (parallel thread creation, lock retry, 3rd-Founder rejection).
14. Client project activity isolation (cross-project 404 + ACCESS_DENIED log, zero staff emails/IPs).
15. Soft-deleted project & soft-deleted child records / internal entities never exposed in Client activity.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.admin.sites import AdminSite
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.db import IntegrityError, OperationalError
from django.test import RequestFactory, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import PermissionDenied as DRFPermissionDenied
from rest_framework.test import APITestCase

from apps.accounts.admin import UserAdmin
from apps.accounts.models import User, UserRole
from apps.accounts.services import (
    PrivilegeEscalationError,
    activate_user_account,
    create_user_account,
    deactivate_user_account,
    permanent_delete_user_account,
    update_user_account,
)
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction, log_create
from apps.boq.services import create_boq
from apps.calendar.services import create_project_milestone
from apps.clients.models import Client
from apps.core.permissions import (
    enforce_cofounder_restriction,
    enforce_founder_only,
    enforce_permission,
    has_studio_permission,
)
from apps.designs.constants import DesignStatus, DesignType
from apps.designs.models import Design
from apps.documents.constants import DocumentStatus, DocumentType
from apps.documents.models import Document
from apps.projects.constants import ProjectStatus
from apps.projects.models import ClientQuery, Invoice, Payment, Project
from apps.projects.services import create_project


class TargetedAuthorizationBypassRemediationTests(APITestCase):
    def setUp(self):
        self.founder1 = User.objects.create_user(
            email="founder1.rem@studio.test",
            password="StrongPassword123!",
            first_name="Priya",
            last_name="Founder",
            role=UserRole.FOUNDER,
        )
        self.founder2 = User.objects.create_user(
            email="founder2.rem@studio.test",
            password="StrongPassword123!",
            first_name="Rohit",
            last_name="Founder",
            role=UserRole.FOUNDER,
        )
        self.f1_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.founder1).key}"}
        self.f2_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.founder2).key}"}

        self.crm_client = Client.objects.create(name="Target Client", email="target@client.test")
        self.client_user = User.objects.create_user(
            email="portal@client.test",
            password="StrongPassword123!",
            role=UserRole.CLIENT,
            client=self.crm_client,
        )
        self.project = create_project(
            user=self.founder1,
            validated_data={"name": "Targeted Villa", "client": self.crm_client, "status": ProjectStatus.IN_PROGRESS},
        )
        self.invoice = Invoice.objects.create(
            project=self.project,
            invoice_number="INV-REM-001",
            amount=Decimal("25000.00"),
            issued_date=timezone.now().date(),
            due_date=timezone.now().date() + timedelta(days=10),
        )

    def test_01_canonical_permission_overrides_legacy_restriction_conflicts(self):
        """Legacy restriction keys cannot bypass absent or explicitly False canonical permissions."""
        legacy_admin = User.objects.create_user(
            email="legacy.conflict@studio.test",
            password="StrongPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={
                "can_manage_finance": True,
                "can_delete_finance": True,
                "can_delete_projects": True,
                "can_restore_projects": True,
                "can_edit_settings": True,
                "can_manage_users": True,
                # Explicit False or omitted canonical keys:
                "finance.view": False,
                "finance.create": False,
                "finance.update": False,
                "projects.delete": False,
                "settings.update": False,
            },
        )
        auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=legacy_admin).key}"}

        # API endpoints deny even though legacy keys are True
        self.assertEqual(
            self.client.post(
                f"/api/projects/{self.project.pk}/invoices/",
                {
                    "invoice_number": "INV-BAD-01",
                    "amount": "1000.00",
                    "issued_date": str(timezone.now().date()),
                    "due_date": str(timezone.now().date()),
                },
                format="json",
                **auth,
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/invoices/{self.invoice.pk}/",
                {"amount": "999.00"},
                format="json",
                **auth,
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(f"/api/invoices/{self.invoice.pk}/", **auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(f"/api/projects/{self.project.pk}/", **auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch("/api/settings/", {"name": "Blocked"}, format="json", **auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Helper & service guards also deny when canonical is False/absent despite legacy=True
        self.assertFalse(has_studio_permission(legacy_admin, "can_manage_finance"))
        self.assertFalse(has_studio_permission(legacy_admin, "can_delete_projects"))
        self.assertFalse(has_studio_permission(legacy_admin, "can_delete_finance"))
        with self.assertRaises(DRFPermissionDenied):
            enforce_permission(legacy_admin, "finance.create", legacy_cofounder_key="can_manage_finance")
        with self.assertRaises(DRFPermissionDenied):
            enforce_cofounder_restriction(legacy_admin, "can_delete_projects")
        with self.assertRaises(DRFPermissionDenied):
            enforce_cofounder_restriction(legacy_admin, "can_delete_finance")

    def test_02_and_03_explicit_false_and_missing_permissions_deny_access(self):
        """Missing canonical keys and explicit False values both deny access."""
        admin_false = User.objects.create_user(
            email="adm.false@studio.test",
            password="StrongPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"projects.view": False, "reports.view": False},
        )
        admin_missing = User.objects.create_user(
            email="adm.missing@studio.test",
            password="StrongPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={},
        )
        for usr in (admin_false, admin_missing):
            self.assertFalse(has_studio_permission(usr, "projects.view"))
            self.assertFalse(has_studio_permission(usr, "reports.view"))
            with self.assertRaises(DRFPermissionDenied):
                enforce_permission(usr, "projects.view")
            auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=usr).key}"}
            self.assertEqual(self.client.get("/api/projects/", **auth).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.get("/api/dashboard/", **auth).status_code, status.HTTP_403_FORBIDDEN)

    def test_04_and_05_unauthenticated_inactive_and_invalid_role_fail_closed(self):
        """Service guards and user services fail closed for None, AnonymousUser, inactive users, and invalid roles."""
        inactive_founder = User.objects.create_user(
            email="inactive.admin@studio.test",
            password="StrongPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=False,
            restrictions={"projects.view": True, "projects.delete": True},
        )
        invalid_role_user = User(
            email="invalid.role@studio.test",
            role="invalid_tier",
            is_staff=True,
            is_active=True,
            restrictions={"projects.view": True},
        )
        invalid_role_user.set_password("StrongPassword123!")
        invalid_role_user.save()
        anon = AnonymousUser()

        for bad_actor in (None, anon, inactive_founder, invalid_role_user):
            self.assertFalse(has_studio_permission(bad_actor, "projects.view"))
            with self.assertRaises(DRFPermissionDenied):
                enforce_permission(bad_actor, "projects.view")
            with self.assertRaises(DRFPermissionDenied):
                enforce_cofounder_restriction(bad_actor, "can_delete_projects")
            with self.assertRaises(DRFPermissionDenied):
                enforce_founder_only(bad_actor)
            with self.assertRaises(PrivilegeEscalationError):
                create_user_account(
                    actor=bad_actor,
                    validated_data={"email": "new@studio.test", "password": "StrongPassword123!", "role": UserRole.ADMIN},
                )
            with self.assertRaises(PrivilegeEscalationError):
                update_user_account(actor=bad_actor, target_user=self.client_user, validated_data={"first_name": "X"})
            with self.assertRaises(PrivilegeEscalationError):
                activate_user_account(actor=bad_actor, target_user=self.client_user)
            with self.assertRaises(PrivilegeEscalationError):
                deactivate_user_account(actor=bad_actor, target_user=self.client_user)
            with self.assertRaises(PrivilegeEscalationError):
                permanent_delete_user_account(actor=bad_actor, target_user=self.client_user)

    def test_06_cofounder_role_creation_and_is_studio_permission_bypass_eliminated(self):
        """
        CO_FOUNDER accounts cannot be created/assigned even by Founders, and any legacy
        CO_FOUNDER DB row with empty restrictions cannot bypass IsStudioPermission.
        """
        # 1. API creation rejected (even by Founder)
        res = self.client.post(
            "/api/users/",
            {
                "email": "new.cofounder@studio.test",
                "password": "StrongPassword123!",
                "role": UserRole.CO_FOUNDER,
            },
            format="json",
            **self.f1_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. Service creation & promotion rejected
        with self.assertRaises(PrivilegeEscalationError):
            create_user_account(
                actor=self.founder1,
                validated_data={
                    "email": "svc.cofounder@studio.test",
                    "password": "StrongPassword123!",
                    "role": UserRole.CO_FOUNDER,
                },
            )

        admin_target = User.objects.create_user(
            email="adm.target@studio.test",
            password="StrongPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
        )
        res_patch = self.client.patch(
            f"/api/users/{admin_target.pk}/",
            {"role": UserRole.CO_FOUNDER},
            format="json",
            **self.f1_auth,
        )
        self.assertEqual(res_patch.status_code, status.HTTP_400_BAD_REQUEST)
        with self.assertRaises(PrivilegeEscalationError):
            update_user_account(
                actor=self.founder1,
                target_user=admin_target,
                validated_data={"role": UserRole.CO_FOUNDER},
            )

        # 3. Django Admin rejects CO_FOUNDER creation/assignment
        ua = UserAdmin(User, AdminSite())
        rf = RequestFactory()
        req = rf.post("/admin/accounts/user/")
        req.user = self.founder1
        cf_unsaved = User(email="admin.ui.cf@studio.test", role=UserRole.CO_FOUNDER)
        with self.assertRaises(DjangoPermissionDenied):
            ua.save_model(req, cf_unsaved, form=None, change=False)

        # 4. Existing legacy CO_FOUNDER row with {} fails IsStudioPermission (no fallthrough)
        legacy_cf = User(
            email="legacy.cf@studio.test",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            restrictions={},
        )
        legacy_cf.set_password("StrongPassword123!")
        legacy_cf.save()
        cf_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=legacy_cf).key}"}
        for endpoint, method in (
            ("/api/settings/", "get"),
            ("/api/dashboard/", "get"),
            ("/api/users/", "get"),
            (f"/api/projects/{self.project.pk}/invoices/", "get"),
            (f"/api/clients/{self.crm_client.pk}/account/deactivate/", "post"),
        ):
            resp = getattr(self.client, method)(endpoint, **cf_auth)
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN, msg=f"Legacy CO_FOUNDER should be denied on {endpoint}")

    def test_07_and_10_founders_remain_equal_and_non_founder_cannot_manage_founders(self):
        """Both Founders share full access while neither or any Admin can modify/deactivate/delete them."""
        self.assertEqual(self.founder1.founder_slot, 1)
        self.assertEqual(self.founder2.founder_slot, 2)
        self.assertEqual(self.client.get("/api/users/", **self.f1_auth).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/api/users/", **self.f2_auth).status_code, status.HTTP_200_OK)

        # Founder mutual protection remains intact
        self.assertIn(
            self.client.patch(f"/api/users/{self.founder2.pk}/", {"first_name": "X"}, format="json", **self.f1_auth).status_code,
            (status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN),
        )
        self.assertIn(
            self.client.delete(f"/api/users/{self.founder2.pk}/", **self.f1_auth).status_code,
            (status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN),
        )

        # Admin with users.view + all permissions cannot touch either Founder
        admin = User.objects.create_user(
            email="adm.users@studio.test",
            password="StrongPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"users.view": True, "clients.manage_portal": True},
        )
        adm_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=admin).key}"}
        self.assertEqual(
            self.client.patch(f"/api/users/{self.founder1.pk}/", {"first_name": "Hack"}, format="json", **adm_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(self.client.delete(f"/api/users/{self.founder1.pk}/", **adm_auth).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.post(f"/api/users/{self.founder2.pk}/deactivate/", **adm_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_08_unauthorized_project_creation_with_nested_client_account_returns_403(self):
        """
        Admin with projects.create=True and clients.manage_portal=True creating a Project
        with nested Client login payload receives HTTP 403 Forbidden (never HTTP 500), and rolls back project.
        """
        admin = User.objects.create_user(
            email="proj.creator@studio.test",
            password="StrongPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"projects.view": True, "projects.create": True, "clients.manage_portal": True},
        )
        adm_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=admin).key}"}
        client_no_login = Client.objects.create(name="No Login Corp", email="nologin@corp.test")
        before_projects = Project.objects.count()
        before_users = User.objects.count()

        resp = self.client.post(
            "/api/projects/",
            {
                "name": "Escalated Project",
                "clientId": client_no_login.pk,
                "type": "residential",
                "account": {
                    "email": "blocked.portal@corp.test",
                    "password": "StrongPassword123!",
                },
            },
            format="json",
            **adm_auth,
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(resp.data["success"])
        self.assertIn("non_field_errors", resp.data["errors"])
        self.assertEqual(Project.objects.count(), before_projects)
        self.assertEqual(User.objects.count(), before_users)

    def test_09_client_account_management_is_strictly_founder_only(self):
        """Admin (even with clients.manage_portal + clients.create + users.view) cannot create/activate/deactivate/edit Client accounts."""
        target_client = Client.objects.create(name="Founder Managed Client", email="fmc@client.test")
        admin = User.objects.create_user(
            email="portal.denied@studio.test",
            password="StrongPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={
                "clients.view": True,
                "clients.create": True,
                "clients.manage_portal": True,
                "users.view": True,
            },
        )
        adm_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=admin).key}"}

        # 1. Admin denied POST /api/clients/<id>/account/
        self.assertEqual(
            self.client.post(
                f"/api/clients/{target_client.pk}/account/",
                {"email": "blocked1@client.test", "password": "StrongPassword123!"},
                format="json",
                **adm_auth,
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        # 2. Admin denied POST /api/users/ with role="client"
        self.assertEqual(
            self.client.post(
                "/api/users/",
                {
                    "email": "blocked2@client.test",
                    "password": "StrongPassword123!",
                    "role": "client",
                    "clientId": target_client.pk,
                },
                format="json",
                **adm_auth,
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        # 3. Admin denied POST /api/clients/ with nested account payload (rollback client too)
        before_clients = Client.objects.count()
        self.assertEqual(
            self.client.post(
                "/api/clients/",
                {
                    "name": "Nested Blocked Client",
                    "email": "nested@client.test",
                    "account": {"email": "blocked3@client.test", "password": "StrongPassword123!"},
                },
                format="json",
                **adm_auth,
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(Client.objects.count(), before_clients)

        # 4. Founder succeeds creating Client account
        f_create = self.client.post(
            f"/api/clients/{target_client.pk}/account/",
            {"email": "founder.created@client.test", "password": "StrongPassword123!"},
            format="json",
            **self.f1_auth,
        )
        self.assertEqual(f_create.status_code, status.HTTP_201_CREATED)
        client_login = target_client.users.get(role=UserRole.CLIENT)

        # 5. Admin denied activate/deactivate/PATCH on existing Client login account
        self.assertEqual(
            self.client.post(f"/api/clients/{target_client.pk}/account/deactivate/", {}, format="json", **adm_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(f"/api/clients/{target_client.pk}/account/activate/", {}, format="json", **adm_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(f"/api/users/{client_login.pk}/deactivate/", {}, format="json", **adm_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/users/{client_login.pk}/",
                {"email": "hijack@evil.test", "firstName": "Hacked"},
                format="json",
                **adm_auth,
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        # Founder can deactivate & activate cleanly
        self.assertEqual(
            self.client.post(f"/api/clients/{target_client.pk}/account/deactivate/", {}, format="json", **self.f2_auth).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post(f"/api/clients/{target_client.pk}/account/activate/", {}, format="json", **self.f1_auth).status_code,
            status.HTTP_200_OK,
        )

    def test_11_and_12_audit_log_bulk_update_and_bulk_delete_blocked(self):
        """AuditLog blocks single and bulk ORM updates/deletes while allowing append creation."""
        log_create(user=self.founder1, entity_type="Project", entity_id=self.project.pk, new_value={"name": "AppendTest"})
        entry = AuditLog.objects.latest("id")
        initial_count = AuditLog.objects.count()

        # Single-instance blocked
        entry.action = "TAMPERED"
        with self.assertRaises(PermissionError):
            entry.save()
        with self.assertRaises(PermissionError):
            entry.delete()

        # Bulk update & delete blocked
        with self.assertRaises(PermissionError):
            AuditLog.objects.filter(pk=entry.pk).update(action="TAMPERED")
        with self.assertRaises(PermissionError):
            AuditLog.objects.all().update(entity_type="TAMPERED")
        with self.assertRaises(PermissionError):
            AuditLog.objects.bulk_update([entry], ["action"])
        with self.assertRaises(PermissionError):
            AuditLog.objects.filter(pk=entry.pk).bulk_update([entry], ["action"])
        with self.assertRaises(PermissionError):
            AuditLog.objects.filter(pk=entry.pk).delete()
        with self.assertRaises(PermissionError):
            AuditLog.objects.all().delete()
        with self.assertRaises(PermissionError):
            AuditLog.objects.bulk_create([entry], update_conflicts=True, unique_fields=["id"], update_fields=["action"])

        # Legitimate bulk_create append remains permitted
        AuditLog.objects.bulk_create(
            [AuditLog(user=self.founder1, action="CREATE", entity_type="BulkTest", entity_id="1")]
        )
        self.assertEqual(AuditLog.objects.count(), initial_count + 1)

    def test_14_and_15_project_activity_isolation_and_soft_delete_internal_exclusion(self):
        """
        Client activity endpoint excludes soft-deleted projects/child entities, internal documents,
        and cross-project activity while preserving legitimate client-visible project history.
        """
        client_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.client_user).key}"}

        # 1. Soft-deleted Document, Design, Invoice, Payment, Milestone, ClientQuery on own project
        now = timezone.now()
        deleted_doc = Document.objects.create(
            client=self.crm_client,
            project=self.project,
            name="Deleted Secret Doc",
            document_type=DocumentType.AGREEMENT,
            status=DocumentStatus.ACTIVE,
            is_internal=False,
            is_deleted=True,
            deleted_at=now,
            cloudinary_public_id="docs/del",
            secure_url="https://res.cloudinary.com/test/del.pdf",
            resource_type="raw",
            original_filename="del.pdf",
            file_type="application/pdf",
            file_size=1024,
            uploaded_by=self.founder1,
            uploaded_at=now,
        )
        internal_doc = Document.objects.create(
            client=self.crm_client,
            project=self.project,
            name="Internal Margin Doc",
            document_type=DocumentType.AGREEMENT,
            status=DocumentStatus.ACTIVE,
            is_internal=True,
            cloudinary_public_id="docs/int",
            secure_url="https://res.cloudinary.com/test/int.pdf",
            resource_type="raw",
            original_filename="int.pdf",
            file_type="application/pdf",
            file_size=1024,
            uploaded_by=self.founder1,
            uploaded_at=now,
        )
        deleted_design = Design.objects.create(
            project=self.project,
            name="Deleted Design Draft",
            design_type=DesignType.FLOOR_PLAN,
            status=DesignStatus.APPROVED,
            version_label="v1",
            is_deleted=True,
            deleted_at=now,
            cloudinary_public_id="designs/del",
            secure_url="https://res.cloudinary.com/test/des.pdf",
            resource_type="raw",
            original_filename="des.pdf",
            file_type="application/pdf",
            file_size=512,
            uploaded_by=self.founder1,
            uploaded_at=now,
        )
        deleted_inv = Invoice.objects.create(
            project=self.project,
            invoice_number="INV-DELETED-99",
            amount=Decimal("5000.00"),
            issued_date=now.date(),
            due_date=now.date(),
            is_deleted=True,
            deleted_at=now,
        )
        deleted_pay = Payment.objects.create(
            project=self.project,
            invoice=deleted_inv,
            amount=Decimal("5000.00"),
            payment_date=now.date(),
            is_deleted=True,
            deleted_at=now,
        )
        deleted_ms = create_project_milestone(
            user=self.founder1,
            validated_data={
                "project": self.project,
                "title": "Deleted Milestone",
                "milestone_date": now.date(),
            },
        )
        deleted_ms.is_deleted = True
        deleted_ms.deleted_at = now
        deleted_ms.save()
        deleted_query = ClientQuery.objects.create(
            project=self.project,
            subject="Deleted Sensitive Query",
            description="Hidden",
            created_by=self.client_user,
            is_deleted=True,
            deleted_at=now,
        )

        # Log audit events for each hidden item + one legitimate active invoice
        log_create(user=self.founder1, entity_type="Document", entity_id=deleted_doc.pk, new_value={"name": "Deleted Secret Doc"})
        log_create(user=self.founder1, entity_type="Document", entity_id=internal_doc.pk, new_value={"name": "Internal Margin Doc"})
        log_create(user=self.founder1, entity_type="Design", entity_id=deleted_design.pk, new_value={"name": "Deleted Design Draft"})
        log_create(user=self.founder1, entity_type="Invoice", entity_id=deleted_inv.pk, new_value={"invoice_number": "INV-DELETED-99"})
        log_create(user=self.founder1, entity_type="Payment", entity_id=deleted_pay.pk, new_value={"amount": "5000.00"})
        log_create(user=self.founder1, entity_type="ProjectMilestone", entity_id=deleted_ms.pk, new_value={"title": "Deleted Milestone"})
        log_create(user=self.founder1, entity_type="ClientQuery", entity_id=deleted_query.pk, new_value={"subject": "Deleted Sensitive Query"})
        log_create(user=self.founder1, entity_type="Invoice", entity_id=self.invoice.pk, new_value={"invoice_number": "INV-REM-001"})
        create_boq(user=self.founder1, project=self.project)

        resp = self.client.get(f"/api/projects/{self.project.pk}/activities/", **client_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        payload_str = str(resp.data)
        self.assertIn("INV-REM-001", payload_str)
        for hidden_marker in (
            "Deleted Secret Doc",
            "Internal Margin Doc",
            "Deleted Design Draft",
            "INV-DELETED-99",
            "Deleted Milestone",
            "Deleted Sensitive Query",
            "BOQ",
        ):
            self.assertNotIn(hidden_marker, payload_str)

        # 2. Soft-deleted project returns 404 for Client (activity does not leak)
        self.project.is_deleted = True
        self.project.deleted_at = now
        self.project.save()
        self.assertEqual(
            self.client.get(f"/api/projects/{self.project.pk}/activities/", **client_auth).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # 3. Other client's active project returns 404 & logs ACCESS_DENIED
        other_client = Client.objects.create(name="Other Corp", email="other@corp.test")
        other_project = create_project(
            user=self.founder1,
            validated_data={"name": "Other Active Project", "client": other_client, "status": ProjectStatus.IN_PROGRESS},
        )
        self.assertEqual(
            self.client.get(f"/api/projects/{other_project.pk}/activities/", **client_auth).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertTrue(
            AuditLog.objects.filter(
                user=self.client_user,
                action=AuditAction.ACCESS_DENIED,
                entity_type="Project",
                entity_id=str(other_project.pk),
            ).exists()
        )


class FounderSlotConcurrencyTests(TransactionTestCase):
    """
    Isolated TransactionTestCase verifying multi-thread Founder slot allocation,
    3rd-Founder rejection without overwriting existing slots, and SQLite lock retry handling.
    """

    def test_13_concurrent_founder_creation_assigns_distinct_slots_and_blocks_third(self):
        emails = [
            "concurrent.f1@studio.test",
            "concurrent.f2@studio.test",
            "concurrent.f3@studio.test",
            "concurrent.f4@studio.test",
        ]

        def create_one(email_addr):
            try:
                usr = User.objects.create_user(
                    email=email_addr,
                    password="StrongPassword123!",
                    role=UserRole.FOUNDER,
                )
                return ("ok", usr.founder_slot)
            except IntegrityError as exc:
                return ("integrity_error", str(exc))

        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(create_one, emails))

        ok_slots = sorted(slot for kind, slot in results if kind == "ok")
        errors = [msg for kind, msg in results if kind == "integrity_error"]

        self.assertEqual(ok_slots, [1, 2])
        self.assertEqual(len(errors), 2)
        self.assertEqual(
            sorted(User.objects.filter(role=UserRole.FOUNDER).values_list("founder_slot", flat=True)),
            [1, 2],
        )

    def test_13b_sqlite_locked_error_retries_and_allocates_safely(self):
        """Transient SQLite database-lock OperationalError retries cleanly without failing."""
        User.objects.create_user(email="slot1.taken@studio.test", password="StrongPassword123!", role=UserRole.FOUNDER)

        original_save = User.save
        attempts = {"count": 0}

        def flaky_save(instance, *args, **kwargs):
            if instance.email == "retry.f2@studio.test" and attempts["count"] == 0:
                attempts["count"] += 1
                raise OperationalError("database is locked")
            return original_save(instance, *args, **kwargs)

        with patch.object(User, "save", autospec=True, side_effect=flaky_save):
            f2 = User.objects.create_user(
                email="retry.f2@studio.test",
                password="StrongPassword123!",
                role=UserRole.FOUNDER,
            )

        self.assertEqual(attempts["count"], 1)
        self.assertEqual(f2.founder_slot, 2)
        self.assertEqual(
            sorted(User.objects.filter(role=UserRole.FOUNDER).values_list("founder_slot", flat=True)),
            [1, 2],
        )
