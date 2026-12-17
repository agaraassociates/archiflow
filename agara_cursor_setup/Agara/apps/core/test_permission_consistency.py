from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APITestCase

from apps.accounts.models import UserRole
from apps.clients.services import create_client
from apps.core.permissions import (
    CANONICAL_PERMISSIONS,
    CanPermanentlyDeleteRecords,
    IsAdminOrClientReadOnly,
    IsFounderUser,
    IsStudioOrClientScoped,
    IsStudioPermission,
    IsStudioStaff,
    RequireActionPermission,
    _check_restriction_value,
    enforce_cofounder_restriction,
    enforce_founder_only,
    enforce_permission,
    has_studio_permission,
    scope_queryset_for_user,
)
from apps.projects.constants import ProjectStatus
from apps.projects.models import Project
from apps.projects.services import create_project


User = get_user_model()


class DummyView:
    required_permission = "projects.view"
    client_allowed_methods = ("GET", "HEAD", "OPTIONS")
    action_permissions = {"GET": "projects.view", "POST": "projects.create"}


class CorePermissionConsistencyTestCase(APITestCase):
    """Regression suite verifying CO_FOUNDER exclusion and fail-closed restrictions across core permissions."""

    def setUp(self):
        User.objects.all().delete()
        self.factory = RequestFactory()
        self.founder = User.objects.create_user(
            email="founder1@coreperm.test",
            password="pass-founder",
            role=UserRole.FOUNDER,
            founder_slot=1,
            is_staff=True,
            is_superuser=True,
        )
        self.founder_2 = User.objects.create_user(
            email="founder2@coreperm.test",
            password="pass-founder",
            role=UserRole.FOUNDER,
            founder_slot=2,
            is_staff=True,
            is_superuser=True,
        )
        self.admin_allowed = User.objects.create_user(
            email="admin_allowed@coreperm.test",
            password="pass-admin",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"projects.view": True, "settings.update": True, "finance.view": True},
        )
        self.admin_denied = User.objects.create_user(
            email="admin_denied@coreperm.test",
            password="pass-admin",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=True,
            restrictions={"can_manage_finance": True, "can_edit_settings": True, "projects.view": False},
        )
        self.inactive_admin = User.objects.create_user(
            email="inactive_admin@coreperm.test",
            password="pass-admin",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=False,
            restrictions={"projects.view": True, "settings.update": True},
        )
        self.cofounder = User(
            email="legacy_cofounder@coreperm.test",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            is_superuser=True,
            restrictions={perm: True for perm in CANONICAL_PERMISSIONS},
        )
        self.cofounder.set_password("pass-cofounder")
        self.cofounder.save()
        self.client_a = create_client(user=self.founder, validated_data={"name": "Core Perm Client A"})
        self.client_b = create_client(user=self.founder, validated_data={"name": "Core Perm Client B"})
        self.project_a = create_project(
            user=self.founder,
            validated_data={"name": "Project Alpha", "client": self.client_a, "status": ProjectStatus.IN_PROGRESS},
        )
        self.project_b = create_project(
            user=self.founder,
            validated_data={"name": "Project Beta", "client": self.client_b, "status": ProjectStatus.IN_PROGRESS},
        )
        self.client_user = User.objects.create_user(
            email="client_a@coreperm.test",
            password="pass-client",
            role=UserRole.CLIENT,
            client=self.client_a,
            is_superuser=True,
            restrictions={"projects.view": True},
        )

        self.auth_founder = self._auth(self.founder)
        self.auth_admin_allowed = self._auth(self.admin_allowed)
        self.auth_admin_denied = self._auth(self.admin_denied)
        self.auth_cofounder = self._auth(self.cofounder)
        self.auth_client = self._auth(self.client_user)

    @staticmethod
    def _auth(user):
        return {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=user).key}"}

    def _make_req(self, user, method="GET", path="/api/projects/"):
        request = getattr(self.factory, method.lower())(path)
        request.user = user
        return request

    def test_01_and_02_cofounder_denied_by_all_generic_helpers_and_drf_classes(self):
        # 1. Generic helpers
        for perm in ("projects.view", "finance.view", "settings.update", "can_manage_finance"):
            self.assertFalse(has_studio_permission(self.cofounder, perm))
            with self.assertRaises(PermissionDenied):
                enforce_permission(self.cofounder, perm)
            with self.assertRaises(PermissionDenied):
                enforce_cofounder_restriction(self.cofounder, perm)

        with self.assertRaises(PermissionDenied):
            enforce_founder_only(self.cofounder)

        self.assertEqual(scope_queryset_for_user(Project.objects.all(), self.cofounder).count(), 0)

        # 2. DRF permission classes
        view = DummyView()
        req_get = self._make_req(self.cofounder, "GET")
        req_post = self._make_req(self.cofounder, "POST")
        for perm_cls in (
            IsStudioPermission("projects.view"),
            RequireActionPermission(),
            IsStudioOrClientScoped("projects.view", client_allowed_methods=("GET", "HEAD", "OPTIONS")),
            IsStudioStaff(),
            IsAdminOrClientReadOnly(),
            IsFounderUser(),
            CanPermanentlyDeleteRecords(),
        ):
            self.assertFalse(perm_cls.has_permission(req_get, view), f"{perm_cls.__class__.__name__} allowed CO_FOUNDER GET")
            self.assertFalse(perm_cls.has_permission(req_post, view), f"{perm_cls.__class__.__name__} allowed CO_FOUNDER POST")

        # Real HTTP API checks
        self.assertEqual(self.client.get("/api/projects/", **self.auth_cofounder).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get("/api/settings/", **self.auth_cofounder).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get("/api/clients/", **self.auth_cofounder).status_code, status.HTTP_403_FORBIDDEN)

    def test_03_and_04_and_08_admin_permissions_and_superuser_non_bypass(self):
        # Allowed admin succeeds
        self.assertTrue(has_studio_permission(self.admin_allowed, "projects.view"))
        self.assertTrue(enforce_permission(self.admin_allowed, "projects.view"))
        req_allowed = self._make_req(self.admin_allowed, "GET")
        self.assertTrue(IsStudioPermission("projects.view").has_permission(req_allowed, DummyView()))
        self.assertTrue(RequireActionPermission().has_permission(req_allowed, DummyView()))
        self.assertTrue(IsStudioOrClientScoped("projects.view").has_permission(req_allowed, DummyView()))
        self.assertEqual(self.client.get("/api/projects/", **self.auth_admin_allowed).status_code, status.HTTP_200_OK)

        # Denied admin (including is_superuser=True, False canonical key, legacy key only) stays denied
        for perm in ("projects.view", "finance.view", "settings.update"):
            self.assertFalse(has_studio_permission(self.admin_denied, perm))
            with self.assertRaises(PermissionDenied):
                enforce_permission(self.admin_denied, perm)

        req_denied = self._make_req(self.admin_denied, "GET")
        for perm_cls in (
            IsStudioPermission("projects.view"),
            RequireActionPermission(),
            IsStudioOrClientScoped("projects.view"),
            IsFounderUser(),
            CanPermanentlyDeleteRecords(),
        ):
            self.assertFalse(perm_cls.has_permission(req_denied, DummyView()))
        self.assertEqual(self.client.get("/api/projects/", **self.auth_admin_denied).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.patch("/api/settings/", {"name": "Blocked"}, format="json", **self.auth_admin_denied).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_05_malformed_restrictions_fail_closed_without_attribute_error(self):
        malformed_values = (
            None,
            [],
            ["projects.view"],
            "projects.view",
            123,
            True,
            False,
            {"projects.view": 1},
            {"projects.view": "true"},
            {"projects.view": None},
        )
        for bad_val in malformed_values:
            self.assertFalse(_check_restriction_value(bad_val, "projects.view"))

            # Real DB persisted Admin row with malformed restrictions + SimpleNamespace superuser stub
            db_admin = User.objects.create_user(
                email=f"malformed_{type(bad_val).__name__}_{id(bad_val)}@coreperm.test",
                password="pass",
                role=UserRole.ADMIN,
                is_staff=True,
                is_superuser=True,
                restrictions=bad_val if bad_val is not None else {},
            )
            if bad_val is None:
                db_admin.restrictions = None

            stub_admin = SimpleNamespace(
                is_authenticated=True,
                is_active=True,
                is_superuser=True,
                role=UserRole.ADMIN,
                restrictions=bad_val,
            )
            for candidate in (db_admin, stub_admin):
                self.assertFalse(has_studio_permission(candidate, "projects.view"))
                self.assertFalse(has_studio_permission(candidate, "can_manage_finance"))
                with self.assertRaises(PermissionDenied):
                    enforce_permission(candidate, "projects.view")
                req = self._make_req(candidate, "GET")
                self.assertFalse(IsStudioPermission("projects.view").has_permission(req, DummyView()))
                self.assertFalse(RequireActionPermission().has_permission(req, DummyView()))
                self.assertFalse(IsStudioOrClientScoped("projects.view").has_permission(req, DummyView()))

    def test_06_anonymous_inactive_and_truthy_non_bool_users_denied(self):
        self.founder_2.is_active = False
        self.founder_2.save(update_fields=["is_active"])
        bad_actors = [
            None,
            AnonymousUser(),
            self.founder_2,
            self.inactive_admin,
            SimpleNamespace(is_authenticated=1, is_active=True, role=UserRole.FOUNDER, restrictions={}),
            SimpleNamespace(is_authenticated=True, is_active="yes", role=UserRole.FOUNDER, restrictions={}),
            SimpleNamespace(is_authenticated=True, is_active=True, is_superuser=True, role="invalid", restrictions={"projects.view": True}),
        ]
        view = DummyView()
        for actor in bad_actors:
            self.assertFalse(has_studio_permission(actor, "projects.view"))
            with self.assertRaises(PermissionDenied):
                enforce_permission(actor, "projects.view")
            with self.assertRaises(PermissionDenied):
                enforce_founder_only(actor)
            self.assertEqual(scope_queryset_for_user(Project.objects.all(), actor).count(), 0)

            req = self._make_req(actor, "GET")
            for perm_cls in (
                IsStudioPermission("projects.view"),
                RequireActionPermission(),
                IsStudioOrClientScoped("projects.view"),
                IsStudioStaff(),
                IsAdminOrClientReadOnly(),
                IsFounderUser(),
                CanPermanentlyDeleteRecords(),
            ):
                self.assertFalse(perm_cls.has_permission(req, view))

    def test_07_client_scoped_isolation_preserved(self):
        # Client denied studio-only permissions even when is_superuser=True & restrictions populated
        self.assertFalse(has_studio_permission(self.client_user, "projects.view"))
        with self.assertRaises(PermissionDenied):
            enforce_permission(self.client_user, "projects.view")

        req_get = self._make_req(self.client_user, "GET")
        req_post = self._make_req(self.client_user, "POST")
        scoped_perm = IsStudioOrClientScoped("projects.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))
        self.assertTrue(scoped_perm.has_permission(req_get, DummyView()))
        self.assertFalse(scoped_perm.has_permission(req_post, DummyView()))
        self.assertTrue(IsAdminOrClientReadOnly().has_permission(req_get, DummyView()))
        self.assertFalse(IsAdminOrClientReadOnly().has_permission(req_post, DummyView()))

        # Queryset isolation
        scoped_projects = list(scope_queryset_for_user(Project.objects.all(), self.client_user).values_list("pk", flat=True))
        self.assertEqual(scoped_projects, [self.project_a.pk])

        # HTTP endpoint verifies Client sees only own project
        resp = self.client.get("/api/projects/", **self.auth_client)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        project_ids = [item["id"] for item in resp.data["data"]]
        self.assertEqual(project_ids, [self.project_a.pk])

    def test_09_founder_permissions_and_founder_protection_intact(self):
        self.assertTrue(has_studio_permission(self.founder, "projects.view"))
        self.assertTrue(has_studio_permission(self.founder, "finance.view"))
        self.assertTrue(enforce_permission(self.founder, "settings.update"))
        self.assertTrue(enforce_founder_only(self.founder))
        self.assertEqual(
            set(scope_queryset_for_user(Project.objects.all(), self.founder).values_list("pk", flat=True)),
            {self.project_a.pk, self.project_b.pk},
        )

        req_founder = self._make_req(self.founder, "POST")
        for perm_cls in (
            IsStudioPermission("projects.view"),
            RequireActionPermission(),
            IsStudioOrClientScoped("projects.view"),
            IsStudioStaff(),
            IsAdminOrClientReadOnly(),
            IsFounderUser(),
            CanPermanentlyDeleteRecords(),
        ):
            self.assertTrue(perm_cls.has_permission(req_founder, DummyView()))

        # Two-Founder protection: Founder 1 cannot deactivate, edit, or delete Founder 2
        patch_resp = self.client.patch(
            f"/api/users/{self.founder_2.pk}/",
            {"role": UserRole.ADMIN},
            format="json",
            **self.auth_founder,
        )
        self.assertIn(patch_resp.status_code, (status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN))
        self.founder_2.refresh_from_db()
        self.assertEqual(self.founder_2.role, UserRole.FOUNDER)
        del_resp = self.client.delete(f"/api/users/{self.founder_2.pk}/", **self.auth_founder)
        self.assertIn(del_resp.status_code, (status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN))
        self.assertTrue(User.objects.filter(pk=self.founder_2.pk, role=UserRole.FOUNDER, is_active=True).exists())
