"""
Two-Founder, Admin Permission Matrix, and Client Isolation Test Suite.

Tests the approved authorization architecture:
1. Two Founder accounts with equal access and mutual protection.
2. Third Founder prevention via DB/model constraints.
3. Founder mutual protection against modification, deactivation, and deletion.
4. Self-deactivation and self-deletion prevention for Founders.
5. Admin default-deny authorization (empty restrictions = complete denial).
6. Admin positive permission granting and enforcement across modules.
7. Admin administrative boundaries (cannot create Admins or alter permissions).
8. Strict Founder-only permanent deletion (Admin denied even with full permissions).
9. Dashboard financial masking (zeroed/masked for Admins without finance.view).
10. Client assigned-project isolation.
11. Append-only audit logging for security events.
"""
from decimal import Decimal
from django.db import IntegrityError
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.accounts.services import FounderProtectionError
from apps.audit.models import AuditLog
from apps.clients.models import Client
from apps.clients.services import create_client
from apps.core.permissions import CANONICAL_PERMISSIONS
from apps.projects.constants import ProjectStatus
from apps.projects.models import Project
from apps.projects.services import create_project


class TwoFounderModelAndConstraintsTestCase(APITestCase):
    """Verifies that exactly two Founder accounts can exist and slot rules are enforced."""

    def setUp(self):
        # Clear users for clean constraint testing
        User.objects.all().delete()

    def test_two_founders_can_occupy_slot_1_and_2(self):
        f1 = User.objects.create(
            email="founder1@studio.test",
            role=UserRole.FOUNDER,
            founder_slot=1,
            is_active=True,
        )
        f2 = User.objects.create(
            email="founder2@studio.test",
            role=UserRole.FOUNDER,
            founder_slot=2,
            is_active=True,
        )
        self.assertEqual(f1.founder_slot, 1)
        self.assertEqual(f2.founder_slot, 2)
        self.assertEqual(User.objects.filter(role=UserRole.FOUNDER).count(), 2)

    def test_third_founder_rejected_by_slot_occupancy(self):
        User.objects.create(
            email="f1@studio.test",
            role=UserRole.FOUNDER,
            founder_slot=1,
        )
        User.objects.create(
            email="f2@studio.test",
            role=UserRole.FOUNDER,
            founder_slot=2,
        )
        # Attempting to create a 3rd founder in slot 1 or 2 must fail unique constraint
        with self.assertRaises(IntegrityError):
            User.objects.create(
                email="f3@studio.test",
                role=UserRole.FOUNDER,
                founder_slot=1,
            )

    def test_founder_slot_must_be_1_or_2(self):
        with self.assertRaises(IntegrityError):
            User.objects.create(
                email="invalid_slot@studio.test",
                role=UserRole.FOUNDER,
                founder_slot=3,
            )

    def test_non_founder_cannot_have_founder_slot(self):
        with self.assertRaises(IntegrityError):
            User.objects.create(
                email="admin_with_slot@studio.test",
                role=UserRole.ADMIN,
                founder_slot=1,
            )

    def test_founder_must_have_founder_slot(self):
        with self.assertRaises(IntegrityError):
            User.objects.create(
                email="founder_no_slot@studio.test",
                role=UserRole.FOUNDER,
                founder_slot=None,
            )


class FounderMutualProtectionTestCase(APITestCase):
    """Verifies that neither Founder can modify, deactivate, or delete the other Founder."""

    def setUp(self):
        User.objects.all().delete()
        self.founder1 = User.objects.create_user(
            email="founder1@studio.test",
            password="pass-founder-1",
            role=UserRole.FOUNDER,
            founder_slot=1,
            first_name="Founder",
            last_name="One",
        )
        self.founder2 = User.objects.create_user(
            email="founder2@studio.test",
            password="pass-founder-2",
            role=UserRole.FOUNDER,
            founder_slot=2,
            first_name="Founder",
            last_name="Two",
        )
        self.token1 = Token.objects.create(user=self.founder1)
        self.token2 = Token.objects.create(user=self.founder2)
        self.auth1 = {"HTTP_AUTHORIZATION": f"Token {self.token1.key}"}
        self.auth2 = {"HTTP_AUTHORIZATION": f"Token {self.token2.key}"}

    def test_founder1_cannot_modify_founder2(self):
        url = reverse("user-detail", kwargs={"pk": self.founder2.pk})
        resp = self.client.patch(
            url,
            {"first_name": "TamperedName"},
            format="json",
            **self.auth1,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.founder2.refresh_from_db()
        self.assertEqual(self.founder2.first_name, "Founder")

    def test_founder1_cannot_deactivate_founder2(self):
        url = reverse("user-deactivate", kwargs={"pk": self.founder2.pk})
        resp = self.client.post(
            url,
            {},
            format="json",
            **self.auth1,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.founder2.refresh_from_db()
        self.assertTrue(self.founder2.is_active)

    def test_founder1_cannot_delete_founder2(self):
        url = reverse("user-detail", kwargs={"pk": self.founder2.pk})
        resp = self.client.delete(url, **self.auth1)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(User.objects.filter(pk=self.founder2.pk).exists())

    def test_founder_cannot_deactivate_self(self):
        url = reverse("user-deactivate", kwargs={"pk": self.founder1.pk})
        resp = self.client.post(
            url,
            {},
            format="json",
            **self.auth1,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.founder1.refresh_from_db()
        self.assertTrue(self.founder1.is_active)

    def test_founder_cannot_delete_self(self):
        url = reverse("user-detail", kwargs={"pk": self.founder1.pk})
        resp = self.client.delete(url, **self.auth1)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(User.objects.filter(pk=self.founder1.pk).exists())

    def test_founder_can_update_own_name(self):
        url = reverse("user-detail", kwargs={"pk": self.founder1.pk})
        resp = self.client.patch(
            url,
            {"first_name": "UpdatedFounder1"},
            format="json",
            **self.auth1,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.founder1.refresh_from_db()
        self.assertEqual(self.founder1.first_name, "UpdatedFounder1")

    def test_founder_protection_logged_in_audit_log(self):
        url = reverse("user-deactivate", kwargs={"pk": self.founder2.pk})
        self.client.post(
            url,
            {},
            format="json",
            **self.auth1,
        )
        log = AuditLog.objects.filter(
            action="FOUNDER_PROTECTION_BLOCKED",
            entity_id=str(self.founder2.pk),
        ).first()
        self.assertIsNotNone(log)


class AdminLifecycleAndAuthorityTestCase(APITestCase):
    """Verifies Founder management of Admins and Admin authority boundaries."""

    def setUp(self):
        User.objects.all().delete()
        self.founder = User.objects.create_user(
            email="founder@studio.test",
            password="pass-founder",
            role=UserRole.FOUNDER,
            founder_slot=1,
        )
        self.token_founder = Token.objects.create(user=self.founder)
        self.auth_founder = {"HTTP_AUTHORIZATION": f"Token {self.token_founder.key}"}

        self.admin = User.objects.create_user(
            email="admin@studio.test",
            password="pass-admin",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.token_admin = Token.objects.create(user=self.admin)
        self.auth_admin = {"HTTP_AUTHORIZATION": f"Token {self.token_admin.key}"}

    def test_founder_can_create_admin_with_restrictions(self):
        url = reverse("user-list-create")
        resp = self.client.post(
            url,
            {
                "email": "new_admin@studio.test",
                "password": "Password123!",
                "first_name": "New",
                "last_name": "Admin",
                "role": "admin",
                "restrictions": {"projects.view": True, "projects.create": True},
            },
            format="json",
            **self.auth_founder,
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        new_admin = User.objects.get(email="new_admin@studio.test")
        self.assertEqual(new_admin.role, UserRole.ADMIN)
        self.assertTrue(new_admin.restrictions.get("projects.view"))

    def test_founder_can_update_admin_restrictions(self):
        url = reverse("user-detail", kwargs={"pk": self.admin.pk})
        resp = self.client.patch(
            url,
            {"restrictions": {"finance.view": True}},
            format="json",
            **self.auth_founder,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.restrictions.get("finance.view"))

    def test_founder_can_deactivate_and_activate_admin(self):
        url_deact = reverse("user-deactivate", kwargs={"pk": self.admin.pk})
        resp = self.client.post(url_deact, {}, format="json", **self.auth_founder)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_active)

        url_act = reverse("user-activate", kwargs={"pk": self.admin.pk})
        resp2 = self.client.post(url_act, {}, format="json", **self.auth_founder)
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_admin_cannot_create_admin(self):
        url = reverse("user-list-create")
        resp = self.client.post(
            url,
            {
                "email": "rogue_admin@studio.test",
                "password": "Password123!",
                "role": "admin",
            },
            format="json",
            **self.auth_admin,
        )
        self.assertIn(resp.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN])

    def test_admin_cannot_modify_other_admin(self):
        other_admin = User.objects.create_user(
            email="other@studio.test",
            password="pass",
            role=UserRole.ADMIN,
        )
        url = reverse("user-detail", kwargs={"pk": other_admin.pk})
        resp = self.client.patch(
            url,
            {"restrictions": {"finance.view": True}},
            format="json",
            **self.auth_admin,
        )
        self.assertIn(resp.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN])

    def test_admin_cannot_modify_self_restrictions(self):
        url = reverse("user-detail", kwargs={"pk": self.admin.pk})
        resp = self.client.patch(
            url,
            {"restrictions": {"finance.view": True}},
            format="json",
            **self.auth_admin,
        )
        self.assertIn(resp.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN])

    def test_admin_cannot_modify_founder(self):
        url = reverse("user-detail", kwargs={"pk": self.founder.pk})
        resp = self.client.patch(
            url,
            {"first_name": "Tampered"},
            format="json",
            **self.auth_admin,
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_cannot_deactivate_founder(self):
        url = reverse("user-deactivate", kwargs={"pk": self.founder.pk})
        resp = self.client.post(
            url,
            {},
            format="json",
            **self.auth_admin,
        )
        self.assertIn(resp.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN])


class AdminDefaultDenyAndPositivePermissionsTestCase(APITestCase):
    """Verifies that empty restrictions deny access and positive permissions grant access."""

    def setUp(self):
        User.objects.all().delete()
        self.founder = User.objects.create_user(
            email="founder@studio.test",
            password="pass-founder",
            role=UserRole.FOUNDER,
            founder_slot=1,
        )
        self.client_record = create_client(
            user=self.founder,
            validated_data={"name": "Test Client Organization"},
            request=None,
        )
        self.project = create_project(
            user=self.founder,
            validated_data={"name": "Test Project", "client": self.client_record},
            request=None,
        )

        # Admin with empty restrictions (deny-by-default)
        self.admin_denied = User.objects.create_user(
            email="denied_admin@studio.test",
            password="pass",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.token_denied = Token.objects.create(user=self.admin_denied)
        self.auth_denied = {"HTTP_AUTHORIZATION": f"Token {self.token_denied.key}"}

    def test_admin_empty_restrictions_denied_projects(self):
        resp = self.client.get("/api/projects/", **self.auth_denied)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_empty_restrictions_denied_clients(self):
        resp = self.client.get("/api/clients/", **self.auth_denied)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_empty_restrictions_denied_finance_invoices(self):
        resp = self.client.get("/api/invoices/", **self.auth_denied)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_empty_restrictions_denied_boq(self):
        resp = self.client.get("/api/boq/", **self.auth_denied)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_empty_restrictions_denied_quotations(self):
        resp = self.client.get("/api/quotations/", **self.auth_denied)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_empty_restrictions_denied_materials(self):
        resp = self.client.get("/api/materials/", **self.auth_denied)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_empty_restrictions_denied_designs(self):
        resp = self.client.get("/api/designs/", **self.auth_denied)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_empty_restrictions_denied_documents(self):
        resp = self.client.get("/api/documents/", **self.auth_denied)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_empty_restrictions_denied_calendar(self):
        resp = self.client.get("/api/calendar/events/", **self.auth_denied)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_empty_restrictions_denied_settings(self):
        resp = self.client.get("/api/settings/", **self.auth_denied)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_denial_logs_access_denied_audit_event(self):
        self.client.get("/api/projects/", **self.auth_denied)
        log = AuditLog.objects.filter(
            action="ACCESS_DENIED",
            user=self.admin_denied,
        ).first()
        self.assertIsNotNone(log)

    def test_admin_with_projects_view_can_access_projects(self):
        admin = User.objects.create_user(
            email="proj_admin@studio.test",
            password="pass",
            role=UserRole.ADMIN,
            restrictions={"projects.view": True},
        )
        token = Token.objects.create(user=admin)
        resp = self.client.get("/api/projects/", HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_admin_with_clients_view_can_access_clients(self):
        admin = User.objects.create_user(
            email="client_admin@studio.test",
            password="pass",
            role=UserRole.ADMIN,
            restrictions={"clients.view": True},
        )
        token = Token.objects.create(user=admin)
        resp = self.client.get("/api/clients/", HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_admin_with_finance_view_can_access_invoices(self):
        admin = User.objects.create_user(
            email="fin_admin@studio.test",
            password="pass",
            role=UserRole.ADMIN,
            restrictions={"finance.view": True},
        )
        token = Token.objects.create(user=admin)
        resp = self.client.get("/api/invoices/", HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_admin_with_boq_view_can_access_boq(self):
        admin = User.objects.create_user(
            email="boq_admin@studio.test",
            password="pass",
            role=UserRole.ADMIN,
            restrictions={"boq.view": True},
        )
        token = Token.objects.create(user=admin)
        resp = self.client.get("/api/boq/", HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_admin_with_materials_view_can_access_materials(self):
        admin = User.objects.create_user(
            email="mat_admin@studio.test",
            password="pass",
            role=UserRole.ADMIN,
            restrictions={"materials.view": True},
        )
        token = Token.objects.create(user=admin)
        resp = self.client.get("/api/materials/", HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)


class PermanentDeletionStrictlyFounderOnlyTestCase(APITestCase):
    """Verifies that permanent deletion is strictly Founder-only."""

    def setUp(self):
        User.objects.all().delete()
        self.founder = User.objects.create_user(
            email="founder@studio.test",
            password="pass-founder",
            role=UserRole.FOUNDER,
            founder_slot=1,
        )
        self.token_founder = Token.objects.create(user=self.founder)
        self.auth_founder = {"HTTP_AUTHORIZATION": f"Token {self.token_founder.key}"}

        # Admin with ALL canonical permissions granted
        all_perms = {perm: True for perm in CANONICAL_PERMISSIONS}
        self.full_admin = User.objects.create_user(
            email="full_admin@studio.test",
            password="pass-admin",
            role=UserRole.ADMIN,
            restrictions=all_perms,
        )
        self.token_admin = Token.objects.create(user=self.full_admin)
        self.auth_admin = {"HTTP_AUTHORIZATION": f"Token {self.token_admin.key}"}

        self.client_record = create_client(
            user=self.founder,
            validated_data={"name": "Client Org"},
            request=None,
        )
        self.project = create_project(
            user=self.founder,
            validated_data={"name": "Project to Delete", "client": self.client_record},
            request=None,
        )

    def test_admin_with_all_permissions_denied_permanent_project_deletion(self):
        url = reverse("project-permanent-delete", kwargs={"project_id": self.project.pk})
        resp = self.client.delete(url, **self.auth_admin)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_with_all_permissions_denied_permanent_client_deletion(self):
        url = reverse("client-permanent-delete", kwargs={"client_id": self.client_record.pk})
        resp = self.client.delete(url, **self.auth_admin)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)


class DashboardFinancialMaskingTestCase(APITestCase):
    """Verifies that financial metrics are masked for Admins without finance.view."""

    def setUp(self):
        User.objects.all().delete()
        self.founder = User.objects.create_user(
            email="founder@studio.test",
            password="pass-founder",
            role=UserRole.FOUNDER,
            founder_slot=1,
        )
        self.token_founder = Token.objects.create(user=self.founder)
        self.auth_founder = {"HTTP_AUTHORIZATION": f"Token {self.token_founder.key}"}

        # Admin with reports.view only
        self.admin_masked = User.objects.create_user(
            email="admin_masked@studio.test",
            password="pass",
            role=UserRole.ADMIN,
            restrictions={"reports.view": True},
        )
        self.token_masked = Token.objects.create(user=self.admin_masked)
        self.auth_masked = {"HTTP_AUTHORIZATION": f"Token {self.token_masked.key}"}

        # Admin with both reports.view and finance.view
        self.admin_full = User.objects.create_user(
            email="admin_full@studio.test",
            password="pass",
            role=UserRole.ADMIN,
            restrictions={"reports.view": True, "finance.view": True},
        )
        self.token_full = Token.objects.create(user=self.admin_full)
        self.auth_full = {"HTTP_AUTHORIZATION": f"Token {self.token_full.key}"}

    def test_founder_sees_full_financial_metrics_on_dashboard(self):
        resp = self.client.get("/api/dashboard/", **self.auth_founder)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("activeBoqValue", resp.data["data"])
        self.assertIn("revenue", resp.data["data"]["kpis"])

    def test_admin_without_finance_view_sees_masked_financials(self):
        resp = self.client.get("/api/dashboard/", **self.auth_masked)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # Financial fields must be omitted entirely (not zero-masked)
        self.assertNotIn("activeBoqValue", resp.data["data"])
        self.assertNotIn("revenue", resp.data["data"]["kpis"])

    def test_admin_without_dashboard_view_denied_dashboard(self):
        no_dash_admin = User.objects.create_user(
            email="no_dash@studio.test",
            password="pass",
            role=UserRole.ADMIN,
            restrictions={},
        )
        token = Token.objects.create(user=no_dash_admin)
        resp = self.client.get("/api/dashboard/", HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_financial_summary_report_denied_without_finance_view(self):
        resp = self.client.get("/api/reports/financial-summary/", **self.auth_masked)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)


class ClientIsolationTestCase(APITestCase):
    """Verifies that Client accounts cannot access studio modules and are scoped to their project."""

    def setUp(self):
        User.objects.all().delete()
        self.founder = User.objects.create_user(
            email="founder@studio.test",
            password="pass-founder",
            role=UserRole.FOUNDER,
            founder_slot=1,
        )
        self.client_record = create_client(
            user=self.founder,
            validated_data={"name": "Client Alpha"},
            request=None,
        )
        self.project = create_project(
            user=self.founder,
            validated_data={"name": "Client Project Alpha", "client": self.client_record},
            request=None,
        )
        self.client_user = User.objects.create_user(
            email="client@alpha.test",
            password="pass-client",
            role=UserRole.CLIENT,
            client_id=self.client_record.pk,
        )
        self.token_client = Token.objects.create(user=self.client_user)
        self.auth_client = {"HTTP_AUTHORIZATION": f"Token {self.token_client.key}"}

    def test_client_cannot_access_user_management(self):
        resp = self.client.get("/api/users/", **self.auth_client)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_client_cannot_access_internal_expenses(self):
        resp = self.client.get("/api/expenses/", **self.auth_client)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_client_cannot_access_internal_boq(self):
        resp = self.client.get("/api/boq/", **self.auth_client)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_client_dashboard_is_client_scoped(self):
        resp = self.client.get("/api/dashboard/", **self.auth_client)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # Client dashboard does not contain company totalClients
        self.assertNotIn("totalClients", resp.data["data"])
        self.assertEqual(resp.data["data"]["totalProjects"], 1)
