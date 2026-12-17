from django.db import IntegrityError
from django.test import TestCase
from rest_framework.test import APIRequestFactory

from apps.accounts.models import User, UserRole
from apps.accounts.permissions import CanManageUsers
from apps.clients.models import Client
from apps.core.permissions import IsFounderUser, IsStudioPermission, has_studio_permission


class UserManagerRoleValidationTests(TestCase):
    """RISK-06 Milestone 1 tests for UserManager.create_user() role allowlist enforcement."""

    def test_create_user_allows_supported_roles(self):
        founder = User.objects.create_user(
            email="m1.founder@studio.test",
            password="StrongPassword123!",
            role=UserRole.FOUNDER,
        )
        self.assertEqual(founder.role, UserRole.FOUNDER)
        self.assertEqual(founder.founder_slot, 1)
        self.assertTrue(founder.is_staff)

        admin = User.objects.create_user(
            email="m1.admin@studio.test",
            password="StrongPassword123!",
            role=UserRole.ADMIN,
        )
        self.assertEqual(admin.role, UserRole.ADMIN)
        self.assertIsNone(admin.founder_slot)
        self.assertTrue(admin.is_staff)

        crm_client = Client.objects.create(name="M1 Client", email="m1client@corp.test")
        client_user = User.objects.create_user(
            email="m1.client@studio.test",
            password="StrongPassword123!",
            role=UserRole.CLIENT,
            client=crm_client,
        )
        self.assertEqual(client_user.role, UserRole.CLIENT)
        self.assertIsNone(client_user.founder_slot)
        self.assertFalse(client_user.is_staff)

        # Omitted role preserves default model field behavior without forced is_staff elevation.
        default_user = User.objects.create_user(
            email="m1.default@studio.test",
            password="StrongPassword123!",
        )
        self.assertEqual(default_user.role, UserRole.ADMIN)
        self.assertFalse(default_user.is_staff)

    def test_create_user_rejects_co_founder_with_value_error(self):
        initial_count = User.objects.count()
        with self.assertRaises(ValueError):
            User.objects.create_user(
                email="m1.cofounder@studio.test",
                password="StrongPassword123!",
                role=UserRole.CO_FOUNDER,
                is_staff=True,
            )
        self.assertEqual(User.objects.count(), initial_count)
        self.assertFalse(User.objects.filter(email="m1.cofounder@studio.test").exists())

    def test_create_user_rejects_unknown_roles_with_value_error(self):
        initial_count = User.objects.count()
        for bad_role in ("superadmin", "owner", "FOUNDER", "", None, "staff"):
            with self.subTest(bad_role=bad_role):
                with self.assertRaises(ValueError):
                    User.objects.create_user(
                        email="m1.invalidrole@studio.test",
                        password="StrongPassword123!",
                        role=bad_role,
                    )
        self.assertEqual(User.objects.count(), initial_count)

    def test_create_superuser_preserves_admin_default_and_rejects_disallowed_roles(self):
        su = User.objects.create_superuser(
            email="m1.su@studio.test",
            password="StrongPassword123!",
        )
        self.assertEqual(su.role, UserRole.ADMIN)
        self.assertEqual(su.restrictions, {})
        self.assertTrue(su.is_staff)
        self.assertTrue(su.is_superuser)

        for bad_role in (UserRole.CO_FOUNDER, "unknown_role", None):
            with self.subTest(bad_role=bad_role):
                with self.assertRaises(ValueError):
                    User.objects.create_superuser(
                        email="m1.badsu@studio.test",
                        password="StrongPassword123!",
                        role=bad_role,
                    )

    def test_founder_slot_allocation_and_max_two_preserved(self):
        f1 = User.objects.create_user(
            email="m1.f1@studio.test",
            password="StrongPassword123!",
            role=UserRole.FOUNDER,
        )
        f2 = User.objects.create_user(
            email="m1.f2@studio.test",
            password="StrongPassword123!",
            role=UserRole.FOUNDER,
        )
        self.assertEqual({f1.founder_slot, f2.founder_slot}, {1, 2})

        with self.assertRaises(IntegrityError):
            User.objects.create_user(
                email="m1.f3@studio.test",
                password="StrongPassword123!",
                role=UserRole.FOUNDER,
            )

        f1.refresh_from_db()
        f2.refresh_from_db()
        self.assertEqual(User.objects.filter(role=UserRole.FOUNDER).count(), 2)
        self.assertEqual({f1.founder_slot, f2.founder_slot}, {1, 2})

    def test_legacy_cofounder_fixture_via_model_save_still_denied_everywhere(self):
        legacy_cf = User(
            email="m1.legacycf@studio.test",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            is_superuser=True,
            restrictions={"projects.view": True, "users.view": True},
        )
        legacy_cf.set_password("StrongPassword123!")
        legacy_cf.save()

        self.assertFalse(has_studio_permission(legacy_cf, "projects.view"))
        self.assertFalse(has_studio_permission(legacy_cf, "users.view"))

        req = APIRequestFactory().get("/api/projects/")
        req.user = legacy_cf
        self.assertFalse(IsFounderUser().has_permission(req, None))
        self.assertFalse(IsStudioPermission("projects.view").has_permission(req, None))
        self.assertFalse(CanManageUsers().has_permission(req, None))
