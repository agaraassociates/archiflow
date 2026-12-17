from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.test import RequestFactory
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import UserRole
from apps.accounts.permissions import CanManageUsers
from apps.accounts.selectors import list_users_for_actor
from apps.accounts.services import (
    FounderProtectionError,
    PrivilegeEscalationError,
    UserManagementError,
    create_user_account,
    deactivate_user_account,
    permanent_delete_user_account,
    update_user_account,
)
from apps.clients.services import create_client


User = get_user_model()


class DummyView:
    def __init__(self, with_pk=False):
        self.kwargs = {"pk": 1} if with_pk else {}


class AccountsAuthorizationRemediationTestCase(APITestCase):
    """Regression suite for CO_FOUNDER removal and defensive restriction validation in apps.accounts."""

    def setUp(self):
        User.objects.all().delete()
        self.factory = RequestFactory()
        self.founder = User.objects.create_user(
            email="founder1@acctrem.test",
            password="pass-founder",
            role=UserRole.FOUNDER,
            founder_slot=1,
            is_staff=True,
            is_superuser=True,
        )
        self.founder_2 = User.objects.create_user(
            email="founder2@acctrem.test",
            password="pass-founder",
            role=UserRole.FOUNDER,
            founder_slot=2,
            is_staff=True,
            is_superuser=True,
        )
        self.admin_with_users_view = User.objects.create_user(
            email="admin_view@acctrem.test",
            password="pass-admin",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"users.view": True},
        )
        self.admin_no_users_view = User.objects.create_user(
            email="admin_noview@acctrem.test",
            password="pass-admin",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=True,
            restrictions={},
        )
        self.legacy_cofounder = User(
            email="legacy_cf@acctrem.test",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            is_superuser=True,
            restrictions={"users.view": True},
        )
        self.legacy_cofounder.set_password("pass-cf")
        self.legacy_cofounder.save()
        self.crm_client = create_client(user=self.founder, validated_data={"name": "Acct Rem Client"})
        self.client_user = User.objects.create_user(
            email="client@acctrem.test",
            password="pass-client",
            role=UserRole.CLIENT,
            client=self.crm_client,
            is_superuser=True,
            restrictions={"users.view": True},
        )

        self.auth_founder = self._auth(self.founder)
        self.auth_admin_view = self._auth(self.admin_with_users_view)
        self.auth_admin_noview = self._auth(self.admin_no_users_view)
        self.auth_cofounder = self._auth(self.legacy_cofounder)
        self.auth_client = self._auth(self.client_user)

    @staticmethod
    def _auth(user):
        return {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=user).key}"}

    def _req(self, user, method="GET", path="/api/users/"):
        request = getattr(self.factory, method.lower())(path)
        request.user = user
        return request

    def test_legacy_cofounder_denied_user_listing_and_self_update(self):
        # Selector & HTTP listing denied despite users.view=True & is_superuser=True
        self.assertEqual(list_users_for_actor(self.legacy_cofounder).count(), 0)
        self.assertEqual(self.client.get("/api/users/", **self.auth_cofounder).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.get(f"/api/users/{self.admin_no_users_view.pk}/", **self.auth_cofounder).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(f"/api/users/{self.legacy_cofounder.pk}/", **self.auth_cofounder).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Self-update denied both via API and direct service call
        self.assertEqual(
            self.client.patch(
                f"/api/users/{self.legacy_cofounder.pk}/",
                {"firstName": "ShouldFail"},
                format="json",
                **self.auth_cofounder,
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        with self.assertRaises(PrivilegeEscalationError):
            update_user_account(
                actor=self.legacy_cofounder,
                target_user=self.legacy_cofounder,
                validated_data={"first_name": "ShouldFail"},
            )
        self.legacy_cofounder.refresh_from_db()
        self.assertEqual(self.legacy_cofounder.first_name, "")

        # Permission class directly denies CO_FOUNDER
        perm = CanManageUsers()
        self.assertFalse(perm.has_permission(self._req(self.legacy_cofounder, "GET"), DummyView(False)))
        self.assertFalse(
            perm.has_object_permission(
                self._req(self.legacy_cofounder, "PATCH", f"/api/users/{self.legacy_cofounder.pk}/"),
                DummyView(True),
                self.legacy_cofounder,
            )
        )

    def test_admin_users_view_grant_and_deny(self):
        # Admin without users.view denied listing and other-user detail
        self.assertEqual(list_users_for_actor(self.admin_no_users_view).count(), 0)
        self.assertEqual(self.client.get("/api/users/", **self.auth_admin_noview).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.get(f"/api/users/{self.client_user.pk}/", **self.auth_admin_noview).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Admin with users.view=True allowed list/detail of Admin & Client, never Founder or legacy CO_FOUNDER
        visible_ids = set(list_users_for_actor(self.admin_with_users_view).values_list("pk", flat=True))
        self.assertEqual(
            visible_ids,
            {self.admin_with_users_view.pk, self.admin_no_users_view.pk, self.client_user.pk},
        )
        self.assertNotIn(self.founder.pk, visible_ids)
        self.assertNotIn(self.legacy_cofounder.pk, visible_ids)

        list_resp = self.client.get("/api/users/", **self.auth_admin_view)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        detail_resp = self.client.get(f"/api/users/{self.client_user.pk}/", **self.auth_admin_view)
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)

    def test_malformed_and_non_bool_restrictions_fail_closed_in_permissions_and_selectors(self):
        perm = CanManageUsers()
        bad_restriction_values = (
            None,
            [],
            ["users.view"],
            "users.view",
            123,
            True,
            False,
            {"users.view": 1},
            {"users.view": "true"},
            {"users.view": None},
            {"can_manage_users": True},
        )
        for bad_val in bad_restriction_values:
            # Real persisted Admin row with bad JSON in restrictions (e.g. legacy/manual DB write)
            self.admin_no_users_view.restrictions = bad_val
            if bad_val is not None:
                self.admin_no_users_view.save(update_fields=["restrictions"])

            self.assertEqual(list_users_for_actor(self.admin_no_users_view).count(), 0)
            self.assertFalse(perm.has_permission(self._req(self.admin_no_users_view, "GET"), DummyView(False)))
            self.assertFalse(
                perm.has_object_permission(
                    self._req(self.admin_no_users_view, "GET", f"/api/users/{self.client_user.pk}/"),
                    DummyView(True),
                    self.client_user,
                )
            )
            if bad_val is not None:
                api_list = self.client.get("/api/users/", **self.auth_admin_noview)
                self.assertEqual(api_list.status_code, status.HTTP_403_FORBIDDEN)
                api_detail = self.client.get(f"/api/users/{self.client_user.pk}/", **self.auth_admin_noview)
                self.assertEqual(api_detail.status_code, status.HTTP_403_FORBIDDEN)

            # In-memory malformed stub (including None and non-dict types) fails closed cleanly
            stub = SimpleNamespace(
                pk=self.admin_no_users_view.pk,
                is_authenticated=True,
                is_active=True,
                is_superuser=True,
                role=UserRole.ADMIN,
                restrictions=bad_val,
            )
            self.assertEqual(list_users_for_actor(stub).count(), 0)
            self.assertFalse(perm.has_permission(self._req(stub, "GET"), DummyView(False)))
            self.assertFalse(
                perm.has_object_permission(
                    self._req(stub, "GET", f"/api/users/{self.client_user.pk}/"),
                    DummyView(True),
                    self.client_user,
                )
            )

    def test_service_layer_rejects_malformed_non_bool_and_unknown_or_legacy_restrictions(self):
        invalid_payloads = (
            None,
            [],
            ["users.view"],
            "users.view",
            123,
            True,
            False,
            {"users.view": 1},
            {"users.view": "true"},
            {"users.view": None},
            {"can_manage_users": True},
            {"can_manage_finance": True},
            {"unknown.permission": True},
        )
        initial_count = User.objects.count()
        initial_admin_restrictions = dict(self.admin_with_users_view.restrictions)

        for bad_restrictions in invalid_payloads:
            with self.assertRaises(UserManagementError):
                create_user_account(
                    actor=self.founder,
                    validated_data={
                        "email": f"badsvc_{id(bad_restrictions)}@acctrem.test",
                        "password": "StrongPassword123!",
                        "role": UserRole.ADMIN,
                        "restrictions": bad_restrictions,
                    },
                )
            with self.assertRaises(UserManagementError):
                update_user_account(
                    actor=self.founder,
                    target_user=self.admin_with_users_view,
                    validated_data={"restrictions": bad_restrictions},
                )

        self.assertEqual(User.objects.count(), initial_count)
        self.admin_with_users_view.refresh_from_db()
        self.assertEqual(self.admin_with_users_view.restrictions, initial_admin_restrictions)

    def test_founder_protection_and_client_isolation_intact(self):
        # Founder mutual protection
        with self.assertRaises(FounderProtectionError):
            update_user_account(
                actor=self.founder,
                target_user=self.founder_2,
                validated_data={"role": UserRole.ADMIN},
            )
        with self.assertRaises(FounderProtectionError):
            deactivate_user_account(actor=self.founder, target_user=self.founder_2)
        with self.assertRaises(FounderProtectionError):
            permanent_delete_user_account(actor=self.founder, target_user=self.founder_2)

        # Client denied user listing & management everywhere
        self.assertEqual(list_users_for_actor(self.client_user).count(), 0)
        self.assertEqual(self.client.get("/api/users/", **self.auth_client).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.get(f"/api/users/{self.admin_with_users_view.pk}/", **self.auth_client).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                f"/api/clients/{self.crm_client.pk}/account/deactivate/",
                **self.auth_client,
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_collection_head_options_and_unmapped_methods_on_users_and_alias(self):
        for base_url in ("/api/users/", "/api/auth/users/"):
            # Admin lacking users.view is denied on GET, HEAD, OPTIONS, POST, PUT, PATCH, DELETE
            for method_name in ("get", "head", "options", "post", "put", "patch", "delete"):
                resp = getattr(self.client, method_name)(base_url, **self.auth_admin_noview)
                self.assertEqual(
                    resp.status_code,
                    status.HTTP_403_FORBIDDEN,
                    f"{method_name.upper()} {base_url} without users.view returned {resp.status_code}",
                )

            # Admin with users.view=True succeeds on GET/HEAD/OPTIONS, still denied on write/unmapped methods
            for safe_method in ("get", "head", "options"):
                resp = getattr(self.client, safe_method)(base_url, **self.auth_admin_view)
                self.assertEqual(
                    resp.status_code,
                    status.HTTP_200_OK,
                    f"{safe_method.upper()} {base_url} with users.view returned {resp.status_code}",
                )
            for write_method in ("post", "put", "patch", "delete"):
                resp = getattr(self.client, write_method)(base_url, **self.auth_admin_view)
                self.assertEqual(
                    resp.status_code,
                    status.HTTP_403_FORBIDDEN,
                    f"{write_method.upper()} {base_url} with users.view returned {resp.status_code}",
                )

            # Founder retains full collection read access on primary and alias
            for safe_method in ("get", "head", "options"):
                self.assertEqual(getattr(self.client, safe_method)(base_url, **self.auth_founder).status_code, status.HTTP_200_OK)

            # Client and legacy Co-Founder remain denied on HEAD/OPTIONS too
            for safe_method in ("head", "options"):
                self.assertEqual(getattr(self.client, safe_method)(base_url, **self.auth_client).status_code, status.HTTP_403_FORBIDDEN)
                self.assertEqual(getattr(self.client, safe_method)(base_url, **self.auth_cofounder).status_code, status.HTTP_403_FORBIDDEN)

    def test_no_user_id_enumeration_across_detail_and_toggle_endpoints(self):
        nonexistent_pk = 999999

        # Admin WITHOUT users.view receives uniform 403 for existing and nonexistent PKs
        for target_pk in (self.client_user.pk, self.admin_with_users_view.pk, self.founder.pk, nonexistent_pk):
            for base_prefix in ("/api/users", "/api/auth/users"):
                detail_url = f"{base_prefix}/{target_pk}/"
                for method_name in ("get", "head", "options", "patch", "put", "delete", "post"):
                    resp = getattr(self.client, method_name)(
                        detail_url,
                        {"firstName": "Probe"} if method_name in ("patch", "put") else None,
                        format="json",
                        **self.auth_admin_noview,
                    )
                    self.assertEqual(
                        resp.status_code,
                        status.HTTP_403_FORBIDDEN,
                        f"noview {method_name.upper()} {detail_url} returned {resp.status_code}",
                    )
                for action_suffix in ("activate", "deactivate"):
                    toggle_url = f"{detail_url}{action_suffix}/"
                    for method_name in ("post", "get", "head", "options"):
                        resp = getattr(self.client, method_name)(toggle_url, **self.auth_admin_noview)
                        self.assertEqual(
                            resp.status_code,
                            status.HTTP_403_FORBIDDEN,
                            f"noview {method_name.upper()} {toggle_url} returned {resp.status_code}",
                        )

        # Admin WITH users.view=True still gets 403 on other-user PATCH/PUT/DELETE and activate/deactivate (existing & missing PKs)
        for target_pk in (self.client_user.pk, self.founder.pk, nonexistent_pk):
            detail_url = f"/api/users/{target_pk}/"
            for method_name in ("patch", "put", "delete", "post"):
                resp = getattr(self.client, method_name)(
                    detail_url,
                    {"firstName": "Probe"} if method_name in ("patch", "put") else None,
                    format="json",
                    **self.auth_admin_view,
                )
                self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
            for action_suffix in ("activate", "deactivate"):
                self.assertEqual(
                    self.client.post(f"{detail_url}{action_suffix}/", **self.auth_admin_view).status_code,
                    status.HTTP_403_FORBIDDEN,
                )

        # Admin WITH users.view=True can GET and HEAD operational user, 404 on missing PK
        self.assertEqual(self.client.get(f"/api/users/{self.client_user.pk}/", **self.auth_admin_view).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.head(f"/api/users/{self.client_user.pk}/", **self.auth_admin_view).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(f"/api/users/{nonexistent_pk}/", **self.auth_admin_view).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.head(f"/api/users/{nonexistent_pk}/", **self.auth_admin_view).status_code, status.HTTP_404_NOT_FOUND)

    def test_admin_self_profile_get_head_options_patch_put_and_founder_only_ops(self):
        own_url = f"/api/users/{self.admin_no_users_view.pk}/"
        own_alias_url = f"/api/auth/users/{self.admin_no_users_view.pk}/"

        # Self GET, HEAD, OPTIONS succeed even without users.view
        for url in (own_url, own_alias_url):
            self.assertEqual(self.client.get(url, **self.auth_admin_noview).status_code, status.HTTP_200_OK)
            self.assertEqual(self.client.head(url, **self.auth_admin_noview).status_code, status.HTTP_200_OK)
            self.assertEqual(self.client.options(url, **self.auth_admin_noview).status_code, status.HTTP_200_OK)

        # Self PATCH and PUT update allowed profile fields without escalating restrictions
        patch_resp = self.client.patch(own_url, {"firstName": "SelfUpdated"}, format="json", **self.auth_admin_noview)
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        put_resp = self.client.put(own_alias_url, {"lastName": "SelfPut"}, format="json", **self.auth_admin_noview)
        self.assertEqual(put_resp.status_code, status.HTTP_200_OK)
        self.admin_no_users_view.refresh_from_db()
        self.assertEqual(self.admin_no_users_view.first_name, "SelfUpdated")
        self.assertEqual(self.admin_no_users_view.last_name, "SelfPut")

        # Self DELETE and self activate/deactivate remain strictly Founder-only (403)
        self.assertEqual(self.client.delete(own_url, **self.auth_admin_noview).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(f"{own_url}deactivate/", **self.auth_admin_noview).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(f"{own_url}activate/", **self.auth_admin_noview).status_code, status.HTTP_403_FORBIDDEN)

        # Founder retains creation, activation, deactivation, and deletion capability
        create_resp = self.client.post(
            "/api/users/",
            {"email": "founder_created_m1@acctrem.test", "password": "StrongPassword123!", "role": "admin"},
            format="json",
            **self.auth_founder,
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        created_id = create_resp.data["data"]["id"]
        self.assertEqual(self.client.post(f"/api/users/{created_id}/deactivate/", **self.auth_founder).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.post(f"/api/users/{created_id}/activate/", **self.auth_founder).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(f"/api/users/{created_id}/", **self.auth_founder).status_code, status.HTTP_200_OK)

    def test_soft_deleted_client_login_denied_even_while_user_active_and_me_profile(self):
        # Admin without users.view and Client can read /api/auth/me/
        self.assertEqual(self.client.get("/api/auth/me/", **self.auth_admin_noview).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/api/auth/me/", **self.auth_client).status_code, status.HTTP_200_OK)

        # Soft-deleted Client record blocks /api/auth/login/ even if User.is_active=True
        self.crm_client.is_deleted = True
        self.crm_client.save(update_fields=["is_deleted"])
        login_resp = self.client.post(
            "/api/auth/login/",
            {"email": "client@acctrem.test", "password": "pass-client"},
            format="json",
        )
        self.assertIn(login_resp.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN, status.HTTP_400_BAD_REQUEST))
        self.assertFalse(login_resp.data.get("success", True))
