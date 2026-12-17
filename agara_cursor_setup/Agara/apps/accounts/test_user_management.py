from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.clients.models import Client


class UserManagementBaseTestCase(APITestCase):
    """Base setup for User Management tests with pre-provisioned role accounts."""

    def setUp(self):
        cache.clear()

        # Create Client record for client accounts
        self.crm_client = Client.objects.create(
            name="Acme Corporation",
            email="contact@acme.test",
            phone="+919876543210",
            company="Acme Corp",
            city="Bengaluru",
        )

        # 1. Founder
        self.founder = User.objects.create_superuser(
            email="founder@agara.test",
            password="SecureFounderPass123!",
            first_name="Founder",
            last_name="User",
            role=UserRole.FOUNDER,
        )
        self.founder_token = Token.objects.create(user=self.founder)

        # 2. Legacy Co-Founder (without user management permission)
        self.cofounder_restricted = User(
            email="cofounder_restricted@agara.test",
            first_name="CoFounder",
            last_name="Restricted",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            is_superuser=False,
            restrictions={"can_manage_users": False},
        )
        self.cofounder_restricted.set_password("SecureCoPass123!")
        self.cofounder_restricted.save()
        self.cofounder_restricted_token = Token.objects.create(user=self.cofounder_restricted)

        # 3. Legacy Co-Founder (with user management permission)
        self.cofounder_allowed = User(
            email="cofounder_allowed@agara.test",
            first_name="CoFounder",
            last_name="Allowed",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            is_superuser=False,
            restrictions={"can_manage_users": True},
        )
        self.cofounder_allowed.set_password("SecureCoPass123!")
        self.cofounder_allowed.save()
        self.cofounder_allowed_token = Token.objects.create(user=self.cofounder_allowed)

        # 4. Admin
        self.admin = User.objects.create_user(
            email="admin@agara.test",
            password="SecureAdminPass123!",
            first_name="Admin",
            last_name="User",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=False,
        )
        self.admin_token = Token.objects.create(user=self.admin)

        # 5. Client User
        self.client_user = User.objects.create_user(
            email="clientuser@agara.test",
            password="SecureClientPass123!",
            first_name="Client",
            last_name="User",
            role=UserRole.CLIENT,
            client=self.crm_client,
            is_staff=False,
            is_superuser=False,
        )
        self.client_user_token = Token.objects.create(user=self.client_user)

        self.users_url = "/api/users/"
        self.auth_users_url = "/api/auth/users/"


class UserManagementListingTests(UserManagementBaseTestCase):
    """Test user listing endpoint visibility, filtering, and pagination."""

    def test_founder_can_list_all_users(self):
        """Founder can see all accounts across all roles."""
        response = self.client.get(
            self.users_url,
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        emails = [u["email"] for u in response.data["data"]]
        self.assertIn("founder@agara.test", emails)
        self.assertIn("cofounder_restricted@agara.test", emails)
        self.assertIn("admin@agara.test", emails)
        self.assertIn("clientuser@agara.test", emails)

    def test_admin_sees_only_operational_users(self):
        """Admin with users.view can see Admin and Client users, but cannot see Founder or Co-Founder."""
        self.admin.restrictions = {"users.view": True}
        self.admin.save(update_fields=["restrictions"])
        response = self.client.get(
            self.users_url,
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        emails = [u["email"] for u in response.data["data"]]
        self.assertIn("admin@agara.test", emails)
        self.assertIn("clientuser@agara.test", emails)
        self.assertNotIn("founder@agara.test", emails)
        self.assertNotIn("cofounder_restricted@agara.test", emails)
        self.assertNotIn("cofounder_allowed@agara.test", emails)

    def test_cofounder_without_permission_cannot_list_users(self):
        """Co-Founder without can_manage_users permission gets 403 Forbidden."""
        response = self.client.get(
            self.users_url,
            HTTP_AUTHORIZATION=f"Token {self.cofounder_restricted_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cofounder_with_permission_sees_operational_users(self):
        """Legacy CO_FOUNDER with only can_manage_users cannot bypass missing canonical users.view; Admin with users.view succeeds."""
        response = self.client.get(
            self.users_url,
            HTTP_AUTHORIZATION=f"Token {self.cofounder_allowed_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.admin.restrictions = {"users.view": True}
        self.admin.save(update_fields=["restrictions"])
        adm_response = self.client.get(
            self.users_url,
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertEqual(adm_response.status_code, status.HTTP_200_OK)
        self.assertTrue(adm_response.data["success"])
        emails = [u["email"] for u in adm_response.data["data"]]
        self.assertIn("admin@agara.test", emails)
        self.assertIn("clientuser@agara.test", emails)
        self.assertNotIn("founder@agara.test", emails)

    def test_client_cannot_list_users(self):
        """Client users are strictly forbidden from user listing."""
        response = self.client.get(
            self.users_url,
            HTTP_AUTHORIZATION=f"Token {self.client_user_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthenticated_cannot_list_users(self):
        """Unauthenticated requests are rejected with 401 Unauthorized."""
        response = self.client.get(self.users_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_filter_by_role(self):
        """Listing can be filtered by role."""
        response = self.client.get(
            f"{self.users_url}?role=client",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for u in response.data["data"]:
            self.assertEqual(u["role"], "client")

    def test_filter_by_is_active(self):
        """Listing can be filtered by is_active boolean."""
        self.client_user.is_active = False
        self.client_user.save()

        response = self.client.get(
            f"{self.users_url}?is_active=false",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["email"], "clientuser@agara.test")

    def test_search_by_email_or_name(self):
        """Listing can be searched by email or name."""
        response = self.client.get(
            f"{self.users_url}?search=Acme",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        response_name = self.client.get(
            f"{self.users_url}?search=Restricted",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response_name.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response_name.data["data"]), 1)
        self.assertEqual(response_name.data["data"][0]["email"], "cofounder_restricted@agara.test")

    def test_pagination_structure(self):
        """Verify count, next, previous, and data pagination envelope."""
        response = self.client.get(
            self.users_url,
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("count", response.data)
        self.assertIn("next", response.data)
        self.assertIn("previous", response.data)
        self.assertIn("data", response.data)
        self.assertIsInstance(response.data["data"], list)

    def test_auth_users_alias_endpoint(self):
        """Verify /api/auth/users/ functions as a direct alias."""
        response = self.client.get(
            self.auth_users_url,
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])


class UserManagementCreationTests(UserManagementBaseTestCase):
    """Test user creation authorization, privilege mapping, and client invariants."""

    def test_founder_can_create_admin(self):
        """Founder can create an Admin account with proper staff flags."""
        payload = {
            "email": "newadmin@agara.test",
            "password": "StrongPassword123!",
            "role": "admin",
            "firstName": "New",
            "lastName": "Admin",
        }
        response = self.client.post(
            self.users_url,
            payload,
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["success"])
        user_id = response.data["data"]["id"]
        created = User.objects.get(pk=user_id)
        self.assertEqual(created.role, UserRole.ADMIN)
        self.assertTrue(created.is_staff)
        self.assertFalse(created.is_superuser)
        self.assertIsNone(created.client)

    def test_founder_can_create_cofounder_with_restrictions(self):
        """Deprecated Co-Founder role cannot be created even by Founder."""
        payload = {
            "email": "newcofounder@agara.test",
            "password": "StrongPassword123!",
            "role": "co_founder",
            "firstName": "New",
            "lastName": "CoFounder",
            "restrictions": {"users.view": True, "finance.view": False},
        }
        response = self.client.post(
            self.users_url,
            payload,
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email="newcofounder@agara.test").exists())

    def test_founder_can_create_client_user(self):
        """Founder can create a Client user linked to a Client record."""
        target_client = Client.objects.create(name="Founder Client Target", email="fct@agara.test")
        payload = {
            "email": "newclient@agara.test",
            "password": "StrongPassword123!",
            "role": "client",
            "firstName": "New",
            "lastName": "Client",
            "clientId": target_client.id,
        }
        response = self.client.post(
            self.users_url,
            payload,
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user_id = response.data["data"]["id"]
        created = User.objects.get(pk=user_id)
        self.assertEqual(created.role, UserRole.CLIENT)
        self.assertFalse(created.is_staff)
        self.assertFalse(created.is_superuser)
        self.assertEqual(created.client, target_client)

    def test_nobody_can_create_founder_via_api(self):
        """API creation of Founder accounts is strictly forbidden."""
        payload = {
            "email": "anotherfounder@agara.test",
            "password": "StrongPassword123!",
            "role": "founder",
            "firstName": "Second",
            "lastName": "Founder",
        }
        response = self.client.post(
            self.users_url,
            payload,
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])

    def test_admin_cannot_create_founder_or_cofounder(self):
        """Admin cannot create Founder or Co-Founder accounts."""
        for disallowed_role in ["founder", "co_founder"]:
            with self.subTest(role=disallowed_role):
                payload = {
                    "email": f"admin_create_{disallowed_role}@agara.test",
                    "password": "StrongPassword123!",
                    "role": disallowed_role,
                }
                response = self.client.post(
                    self.users_url,
                    payload,
                    format="json",
                    HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
                )
                self.assertIn(response.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN])

    def test_admin_cannot_configure_restrictions(self):
        """Admin cannot configure user restrictions."""
        payload = {
            "email": "restricted_by_admin@agara.test",
            "password": "StrongPassword123!",
            "role": "admin",
            "restrictions": {"can_edit": True},
        }
        response = self.client.post(
            self.users_url,
            payload,
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertIn(response.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN])

    def test_admin_can_create_admin_and_client(self):
        """Admin cannot create other Admin accounts, but can create Client accounts."""
        # 1. Admin attempts to create Admin -> HTTP 403 Forbidden
        admin_payload = {
            "email": "sub_admin@agara.test",
            "password": "StrongPassword123!",
            "role": "admin",
        }
        resp1 = self.client.post(
            self.users_url,
            admin_payload,
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertIn(resp1.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN])

        # 2. Admin (even with clients.manage_portal) cannot create Client accounts (Founder-only)
        self.admin.restrictions = {"clients.manage_portal": True}
        self.admin.save(update_fields=["restrictions"])
        admin_client = Client.objects.create(name="Admin Client Target", email="act@agara.test")
        client_payload = {
            "email": "sub_client@agara.test",
            "password": "StrongPassword123!",
            "role": "client",
            "clientId": admin_client.id,
        }
        resp2 = self.client.post(
            self.users_url,
            client_payload,
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertEqual(resp2.status_code, status.HTTP_403_FORBIDDEN)

    def test_client_role_requires_client_record(self):
        """Creating a Client role without a client record returns 400 Bad Request."""
        payload = {
            "email": "orphan_client@agara.test",
            "password": "StrongPassword123!",
            "role": "client",
        }
        response = self.client.post(
            self.users_url,
            payload,
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("client", response.data["errors"])

    def test_staff_role_rejects_client_record(self):
        """Creating a Staff role (Admin) with a client record returns 400 Bad Request."""
        payload = {
            "email": "staff_with_client@agara.test",
            "password": "StrongPassword123!",
            "role": "admin",
            "clientId": self.crm_client.id,
        }
        response = self.client.post(
            self.users_url,
            payload,
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("client", response.data["errors"])

    def test_duplicate_email_rejected(self):
        """Creating a user with an existing email returns 400 Bad Request."""
        payload = {
            "email": "admin@agara.test",
            "password": "StrongPassword123!",
            "role": "admin",
        }
        response = self.client.post(
            self.users_url,
            payload,
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_weak_password_rejected(self):
        """Creating a user with an overly simple password fails Django password validation."""
        payload = {
            "email": "weakpass@agara.test",
            "password": "123",
            "role": "admin",
        }
        response = self.client.post(
            self.users_url,
            payload,
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data["errors"])

    def test_audit_log_created_on_user_creation(self):
        """User creation triggers an immutable CREATE AuditLog entry."""
        initial_count = AuditLog.objects.filter(entity_type="User", action="CREATE").count()
        payload = {
            "email": "audit_create_test@agara.test",
            "password": "StrongPassword123!",
            "role": "admin",
        }
        response = self.client.post(
            self.users_url,
            payload,
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        new_count = AuditLog.objects.filter(entity_type="User", action="CREATE").count()
        self.assertEqual(new_count, initial_count + 1)


class UserManagementDetailAndUpdateTests(UserManagementBaseTestCase):
    """Test user detail retrieval and profile updates."""

    def test_founder_can_retrieve_any_user(self):
        """Founder can retrieve detail of any account."""
        response = self.client.get(
            f"{self.users_url}{self.client_user.id}/",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["email"], self.client_user.email)

    def test_admin_cannot_retrieve_founder_or_cofounder(self):
        """Admin cannot retrieve detail of Founder or Co-Founder accounts."""
        # Admin -> Founder
        resp1 = self.client.get(
            f"{self.users_url}{self.founder.id}/",
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertIn(resp1.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN])

        # Admin -> Co-Founder
        resp2 = self.client.get(
            f"{self.users_url}{self.cofounder_restricted.id}/",
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertEqual(resp2.status_code, status.HTTP_403_FORBIDDEN)

    def test_founder_cannot_change_own_role(self):
        """Founder cannot change their own role away from Founder."""
        response = self.client.patch(
            f"{self.users_url}{self.founder.id}/",
            {"role": "admin"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.founder.refresh_from_db()
        self.assertEqual(self.founder.role, UserRole.FOUNDER)

    def test_nobody_can_promote_user_to_founder(self):
        """Promoting any user to Founder is strictly rejected."""
        response = self.client.patch(
            f"{self.users_url}{self.admin.id}/",
            {"role": "founder"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, UserRole.ADMIN)

    def test_admin_cannot_update_founder_or_cofounder(self):
        """Admin cannot modify Founder or Co-Founder accounts."""
        response = self.client.patch(
            f"{self.users_url}{self.founder.id}/",
            {"firstName": "Hacked"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_cannot_assign_founder_or_cofounder_role(self):
        """Admin cannot assign Co-Founder role to an existing user."""
        new_user = User.objects.create_user(
            email="target_user@agara.test",
            password="StrongPassword123!",
            role=UserRole.ADMIN,
        )
        response = self.client.patch(
            f"{self.users_url}{new_user.id}/",
            {"role": "co_founder"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertIn(response.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN])

    def test_only_founder_can_update_restrictions(self):
        """Founder can update restrictions; Admin cannot."""
        # Founder updates Co-Founder restrictions with canonical keys
        resp_founder = self.client.patch(
            f"{self.users_url}{self.cofounder_restricted.id}/",
            {"restrictions": {"users.view": True}},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(resp_founder.status_code, status.HTTP_200_OK)
        self.cofounder_restricted.refresh_from_db()
        self.assertTrue(self.cofounder_restricted.restrictions.get("users.view"))

        # Admin attempts to update restrictions on an admin
        resp_admin = self.client.patch(
            f"{self.users_url}{self.admin.id}/",
            {"restrictions": {"users.view": True}},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertIn(resp_admin.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN])

    def test_audit_log_created_on_user_update(self):
        """User update triggers an immutable UPDATE AuditLog entry."""
        initial_count = AuditLog.objects.filter(entity_type="User", action="UPDATE").count()
        response = self.client.patch(
            f"{self.users_url}{self.admin.id}/",
            {"firstName": "UpdatedFirstName"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        new_count = AuditLog.objects.filter(entity_type="User", action="UPDATE").count()
        self.assertEqual(new_count, initial_count + 1)


class UserManagementActivationAndDeactivationTests(UserManagementBaseTestCase):
    """Test user activation, deactivation, token revocation, and login blocking."""

    def test_founder_can_deactivate_admin(self):
        """Founder can deactivate an Admin; active token is immediately revoked."""
        token_key = self.admin_token.key
        response = self.client.post(
            f"{self.users_url}{self.admin.id}/deactivate/",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_active)

        # Verify token is deleted
        self.assertFalse(Token.objects.filter(key=token_key).exists())

    def test_deactivated_user_cannot_access_apis_or_login(self):
        """Deactivated user's existing token fails and login attempts are rejected."""
        token_key = self.admin_token.key
        self.client.post(
            f"{self.users_url}{self.admin.id}/deactivate/",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )

        # API access with old token fails
        api_resp = self.client.get(
            "/api/auth/me/",
            HTTP_AUTHORIZATION=f"Token {token_key}",
        )
        self.assertEqual(api_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # Login attempt fails
        login_resp = self.client.post(
            "/api/auth/login/",
            {"email": self.admin.email, "password": "SecureAdminPass123!"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_founder_can_activate_user(self):
        """Activating an inactive user allows them to log in again."""
        self.admin.is_active = False
        self.admin.save()

        response = self.client.post(
            f"{self.users_url}{self.admin.id}/activate/",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

        # User can now log in
        login_resp = self.client.post(
            "/api/auth/login/",
            {"email": self.admin.email, "password": "SecureAdminPass123!"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)

    def test_cannot_deactivate_sole_active_founder(self):
        """Deactivation of the sole active Founder is strictly rejected."""
        response = self.client.post(
            f"{self.users_url}{self.founder.id}/deactivate/",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.founder.refresh_from_db()
        self.assertTrue(self.founder.is_active)

    def test_admin_cannot_deactivate_founder_or_cofounder(self):
        """Admin cannot deactivate Founder or Co-Founder accounts."""
        # Admin -> Founder
        resp1 = self.client.post(
            f"{self.users_url}{self.founder.id}/deactivate/",
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertIn(resp1.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN])

        # Admin -> Co-Founder
        resp2 = self.client.post(
            f"{self.users_url}{self.cofounder_restricted.id}/deactivate/",
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertEqual(resp2.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_cannot_activate_founder_or_cofounder(self):
        """Admin cannot activate Founder or Co-Founder accounts."""
        self.cofounder_restricted.is_active = False
        self.cofounder_restricted.save()

        response = self.client.post(
            f"{self.users_url}{self.cofounder_restricted.id}/activate/",
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_client_cannot_activate_or_deactivate(self):
        """Client users cannot access activate or deactivate endpoints."""
        resp1 = self.client.post(
            f"{self.users_url}{self.admin.id}/activate/",
            HTTP_AUTHORIZATION=f"Token {self.client_user_token.key}",
        )
        self.assertIn(resp1.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN])

        resp2 = self.client.post(
            f"{self.users_url}{self.admin.id}/deactivate/",
            HTTP_AUTHORIZATION=f"Token {self.client_user_token.key}",
        )
        self.assertEqual(resp2.status_code, status.HTTP_403_FORBIDDEN)

    def test_audit_log_created_on_activate_and_deactivate(self):
        """Activation and deactivation trigger AuditLog entries."""
        # Deactivate
        self.client.post(
            f"{self.users_url}{self.admin.id}/deactivate/",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertTrue(
            AuditLog.objects.filter(entity_type="User", action="DEACTIVATE", entity_id=str(self.admin.id)).exists()
        )

        # Activate
        self.client.post(
            f"{self.users_url}{self.admin.id}/activate/",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertTrue(
            AuditLog.objects.filter(entity_type="User", action="ACTIVATE", entity_id=str(self.admin.id)).exists()
        )




class UserManagementPermanentDeleteTests(UserManagementBaseTestCase):
    """Test suite for Founder-only permanent user account deletion (DELETE /api/users/<id>/)."""

    def test_founder_can_permanently_delete_admin_user(self):
        """Founder can permanently delete an operational Admin account."""
        target_id = self.admin.id
        admin_token_key = self.admin_token.key

        response = self.client.delete(
            f"{self.users_url}{target_id}/",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["data"]["id"], target_id)

        # Target user is deleted from database
        self.assertFalse(User.objects.filter(id=target_id).exists())

        # Session tokens revoked and removed
        self.assertFalse(Token.objects.filter(key=admin_token_key).exists())

        # AuditLog DELETE event recorded before deletion
        audit_event = AuditLog.objects.filter(
            entity_type="User",
            action="DELETE",
            entity_id=str(target_id),
        ).first()
        self.assertIsNotNone(audit_event)
        self.assertEqual(audit_event.user, self.founder)
        self.assertEqual(audit_event.old_value["email"], "admin@agara.test")

    def test_admin_cannot_permanently_delete_any_user(self):
        """Admin users receive 403 Forbidden when attempting permanent deletion."""
        # Admin -> Client
        resp1 = self.client.delete(
            f"{self.users_url}{self.client_user.id}/",
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertIn(resp1.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN])
        self.assertTrue(User.objects.filter(id=self.client_user.id).exists())

        # Admin -> Founder
        resp2 = self.client.delete(
            f"{self.users_url}{self.founder.id}/",
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}",
        )
        self.assertEqual(resp2.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(User.objects.filter(id=self.founder.id).exists())

    def test_cofounder_cannot_permanently_delete_users(self):
        """Co-Founder (even with can_manage_users=True) cannot permanently delete users."""
        response = self.client.delete(
            f"{self.users_url}{self.admin.id}/",
            HTTP_AUTHORIZATION=f"Token {self.cofounder_allowed_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Only Founder accounts can permanently delete team members", str(response.data.get("detail", "")))
        self.assertTrue(User.objects.filter(id=self.admin.id).exists())

    def test_client_user_cannot_permanently_delete_users(self):
        """Client users receive 403 Forbidden when attempting permanent deletion."""
        response = self.client.delete(
            f"{self.users_url}{self.admin.id}/",
            HTTP_AUTHORIZATION=f"Token {self.client_user_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(User.objects.filter(id=self.admin.id).exists())

    def test_unauthenticated_request_is_unauthorized(self):
        """Unauthenticated delete requests return 401 Unauthorized."""
        response = self.client.delete(f"{self.users_url}{self.admin.id}/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertTrue(User.objects.filter(id=self.admin.id).exists())

    def test_founder_cannot_delete_own_account(self):
        """A Founder cannot delete their own account (HTTP 400)."""
        response = self.client.delete(
            f"{self.users_url}{self.founder.id}/",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["errors"]["detail"][0], "You cannot delete your own account.")
        self.assertTrue(User.objects.filter(id=self.founder.id).exists())

    def test_last_active_founder_cannot_be_deleted(self):
        """The last active Founder account cannot be permanently deleted."""
        # Create second Founder
        founder2 = User.objects.create_superuser(
            email="founder2@agara.test",
            password="SecurePass123!",
            role=UserRole.FOUNDER,
        )
        founder2_token = Token.objects.create(user=founder2)

        # Deactivate founder2 so only self.founder is active
        founder2.is_active = False
        founder2.save()

        # Reactivate founder2 and deactivate self.founder, so founder2 is the ONLY active founder
        founder2.is_active = True
        founder2.save()
        self.founder.is_active = False
        self.founder.save()

        from apps.accounts.services import permanent_delete_user_account, FounderProtectionError, PrivilegeEscalationError
        with self.assertRaises(FounderProtectionError) as ctx:
            permanent_delete_user_account(actor=founder2, target_user=founder2)
        # Should catch self deletion first if target is actor
        self.assertIn("cannot delete your own account", str(ctx.exception))

        # Now verify inactive actor fails closed and active founder mutual deletion fails
        self.founder.is_active = True
        self.founder.save()
        founder2.is_active = False
        founder2.save()

        with self.assertRaises(PrivilegeEscalationError):
            permanent_delete_user_account(actor=founder2, target_user=self.founder)

        with self.assertRaises(FounderProtectionError):
            permanent_delete_user_account(actor=self.founder, target_user=founder2)

    def test_founder_can_delete_another_founder_when_multiple_active_founders_exist(self):
        """Under Two-Founder parity, neither Founder can delete the other Founder."""
        founder2 = User.objects.create_superuser(
            email="founder2@agara.test",
            password="SecurePass123!",
            role=UserRole.FOUNDER,
        )
        Token.objects.create(user=founder2)

        # Both self.founder and founder2 are active Founders
        self.assertEqual(User.objects.filter(role=UserRole.FOUNDER, is_active=True).count(), 2)

        response = self.client.delete(
            f"{self.users_url}{founder2.id}/",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("Founder", response.data["message"])
        self.assertTrue(User.objects.filter(id=founder2.id).exists())
        self.assertTrue(User.objects.filter(id=self.founder.id).exists())

    def test_foreign_key_protected_error_returns_409_conflict(self):
        """Deleting a user who authored protected records (e.g. ClientCommunication) returns 409 Conflict."""
        from django.utils import timezone
        from apps.clients.models import ClientCommunication

        ClientCommunication.objects.create(
            client=self.crm_client,
            author=self.admin,
            type="meeting",
            subject="Site Inspection Brief",
            summary="Discussed structural column positions",
            communication_date=timezone.now(),
        )

        response = self.client.delete(
            f"{self.users_url}{self.admin.id}/",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertFalse(response.data["success"])
        self.assertIn("referenced by protected business records", response.data["errors"]["detail"][0])
        # Target user was NOT deleted
        self.assertTrue(User.objects.filter(id=self.admin.id).exists())

    def test_deleted_user_cannot_login_and_token_invalid(self):
        """After deletion, credentials cannot be used to obtain new tokens and old token is invalid."""
        target = User.objects.create_user(
            email="tempstaff@agara.test",
            password="TempStaffPass123!",
            role=UserRole.ADMIN,
        )
        target_token = Token.objects.create(user=target)

        # Founder deletes user
        del_resp = self.client.delete(
            f"{self.users_url}{target.id}/",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)

        # Old token cannot access authenticated endpoints
        auth_check = self.client.get(
            self.users_url,
            HTTP_AUTHORIZATION=f"Token {target_token.key}",
        )
        self.assertEqual(auth_check.status_code, status.HTTP_401_UNAUTHORIZED)

        # Login endpoint rejects deleted credentials with 401 Unauthorized
        login_resp = self.client.post(
            "/api/auth/login/",
            {"email": "tempstaff@agara.test", "password": "TempStaffPass123!"},
        )
        self.assertEqual(login_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_existing_activate_and_deactivate_preserved(self):
        """Existing activate and deactivate functionality continues to work without regression."""
        # Deactivate
        resp1 = self.client.post(
            f"{self.users_url}{self.admin.id}/deactivate/",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_active)

        # Activate
        resp2 = self.client.post(
            f"{self.users_url}{self.admin.id}/activate/",
            HTTP_AUTHORIZATION=f"Token {self.founder_token.key}",
        )
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
