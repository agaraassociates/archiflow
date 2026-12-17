from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import UserRole
from apps.clients.models import Client
from apps.clients.services import create_client
from apps.projects.models import Project

User = get_user_model()


class ClientAccountManagementTests(APITestCase):
    """
    Test suite for Phase 1: Client Login Backend Implementation.
    Covers:
    - Creating a Client without a login account.
    - Creating a Client with a login account (atomic workflow).
    - Creating an account for an existing Client.
    - Duplicate Client account prevention (application & DB level).
    - Activating and deactivating Client accounts (revocation & login blocking).
    - Invalid role-to-Client associations.
    - Transaction rollback on creation failure.
    - Multiple projects per client.
    - Password suppression in API responses.
    - Permission boundaries (Founder, Admin, Co-Founder, Client).
    """

    def setUp(self):
        # 1. Founder user
        self.founder = User.objects.create_superuser(
            email="founder@archiflow.test",
            password="StrongFounderPassword123!",
            role=UserRole.FOUNDER,
        )
        self.founder_token = Token.objects.create(user=self.founder)
        self.founder_auth = {"HTTP_AUTHORIZATION": f"Token {self.founder_token.key}"}

        # 2. Admin user with clients.manage_portal permission
        self.admin = User.objects.create_user(
            email="admin@archiflow.test",
            password="StrongAdminPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"clients.manage_portal": True},
        )
        self.admin_token = Token.objects.create(user=self.admin)
        self.admin_auth = {"HTTP_AUTHORIZATION": f"Token {self.admin_token.key}"}

        # 3. Legacy Co-Founder without user management permission
        self.cofounder_restricted = User(
            email="cofounder_restricted@archiflow.test",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            restrictions={"can_manage_users": False},
        )
        self.cofounder_restricted.set_password("StrongCoFounderPassword123!")
        self.cofounder_restricted.save()
        self.cofounder_restricted_token = Token.objects.create(user=self.cofounder_restricted)
        self.cofounder_restricted_auth = {"HTTP_AUTHORIZATION": f"Token {self.cofounder_restricted_token.key}"}

        # URLs
        self.client_list_url = reverse("client-list-create")
        self.user_create_url = reverse("user-list-create")
        self.login_url = reverse("auth-login")

    def test_01_create_client_without_login(self):
        """Founder can create a Client without a login account."""
        payload = {
            "name": "Natarajan Enterprises",
            "email": "contact@natarajan.test",
            "phone": "+91 98765 43210",
            "company": "Natarajan Group",
            "city": "Chennai",
        }
        response = self.client.post(self.client_list_url, payload, format="json", **self.founder_auth)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data["data"]

        self.assertEqual(data["name"], "Natarajan Enterprises")
        self.assertFalse(data["hasAccount"])
        self.assertIsNone(data["userId"])
        self.assertIsNone(data["userEmail"])
        self.assertFalse(data["isAccountActive"])
        self.assertNotIn("password", data)

        # Verify no User record exists
        client_obj = Client.objects.get(pk=data["id"])
        self.assertEqual(client_obj.users.count(), 0)

    def test_02_create_client_with_login_nested_account_atomic(self):
        """Founder creates a Client and login account atomically using nested account payload."""
        payload = {
            "name": "Kavitha Sharma",
            "email": "kavitha.office@sharma.test",
            "phone": "+91 91234 56789",
            "company": "Sharma Holdings",
            "city": "Hyderabad",
            "account": {
                "email": "kavitha.portal@sharma.test",
                "password": "StrongPassword123!",
                "firstName": "Kavitha",
                "lastName": "Sharma",
            },
        }
        response = self.client.post(self.client_list_url, payload, format="json", **self.founder_auth)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data["data"]

        self.assertEqual(data["name"], "Kavitha Sharma")
        self.assertTrue(data["hasAccount"])
        self.assertIsNotNone(data["userId"])
        self.assertEqual(data["userEmail"], "kavitha.portal@sharma.test")
        self.assertTrue(data["isAccountActive"])
        self.assertNotIn("password", data)

        # Verify User model attributes
        client_user = User.objects.get(pk=data["userId"])
        self.assertEqual(client_user.email, "kavitha.portal@sharma.test")
        self.assertEqual(client_user.role, UserRole.CLIENT)
        self.assertFalse(client_user.is_staff)
        self.assertFalse(client_user.is_superuser)
        self.assertEqual(client_user.client_id, data["id"])

        # Verify Token authentication works for the newly created client
        login_res = self.client.post(
            self.login_url,
            {"email": "kavitha.portal@sharma.test", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertIn("token", login_res.data)
        self.assertEqual(login_res.data["user"]["role"], "client")

    def test_03_create_client_with_login_flat_payload_atomic(self):
        """Founder creates a Client and login account using flat createAccount and password fields."""
        payload = {
            "name": "Prakash Rao",
            "email": "prakash.rao@example.test",
            "phone": "+91 99887 76655",
            "createAccount": True,
            "password": "StrongPassword123!",
        }
        response = self.client.post(self.client_list_url, payload, format="json", **self.founder_auth)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data["data"]

        self.assertTrue(data["hasAccount"])
        self.assertEqual(data["userEmail"], "prakash.rao@example.test")
        self.assertTrue(data["isAccountActive"])

        # Test login
        login_res = self.client.post(
            self.login_url,
            {"email": "prakash.rao@example.test", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)

    def test_04_atomic_rollback_on_account_creation_failure(self):
        """If account validation fails (e.g. weak password), the Client record is NOT created."""
        initial_client_count = Client.objects.count()
        initial_user_count = User.objects.count()

        payload = {
            "name": "Failing Client",
            "email": "fail@example.test",
            "account": {
                "email": "fail.login@example.test",
                "password": "123",  # Weak password fails validation
            },
        }
        response = self.client.post(self.client_list_url, payload, format="json", **self.founder_auth)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Verify nothing was persisted
        self.assertEqual(Client.objects.count(), initial_client_count)
        self.assertEqual(User.objects.count(), initial_user_count)
        self.assertFalse(Client.objects.filter(name="Failing Client").exists())

    def test_05_atomic_rollback_on_duplicate_email(self):
        """If user account email already exists in system, Client creation rolls back."""
        initial_client_count = Client.objects.count()

        payload = {
            "name": "Duplicate Email Client",
            "email": "dup@example.test",
            "account": {
                "email": "founder@archiflow.test",  # Already taken by founder
                "password": "StrongPassword123!",
            },
        }
        response = self.client.post(self.client_list_url, payload, format="json", **self.founder_auth)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Client.objects.count(), initial_client_count)

    def test_06_create_login_for_existing_client_via_dedicated_endpoint(self):
        """Founder creates a login account for an existing Client via POST /api/clients/<id>/account/."""
        client_obj = Client.objects.create(
            name="Ananya Verma",
            email="ananya@verma.test",
            company="Verma Estates",
        )
        account_url = reverse("client-account-create", kwargs={"client_id": client_obj.id})

        payload = {
            "email": "ananya.portal@verma.test",
            "password": "StrongPassword123!",
            "firstName": "Ananya",
            "lastName": "Verma",
        }
        response = self.client.post(account_url, payload, format="json", **self.founder_auth)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["data"]["hasAccount"], True)
        self.assertEqual(response.data["data"]["userEmail"], "ananya.portal@verma.test")
        self.assertEqual(response.data["data"]["isAccountActive"], True)

        # Login verification
        login_res = self.client.post(
            self.login_url,
            {"email": "ananya.portal@verma.test", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)

    def test_07_create_login_for_existing_client_defaults_to_client_email(self):
        """If email is omitted in POST /api/clients/<id>/account/, client.email is used."""
        client_obj = Client.objects.create(
            name="Vikram Sethi",
            email="vikram.sethi@domain.test",
        )
        account_url = reverse("client-account-create", kwargs={"client_id": client_obj.id})

        payload = {
            "password": "StrongPassword123!",
        }
        response = self.client.post(account_url, payload, format="json", **self.founder_auth)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["data"]["userEmail"], "vikram.sethi@domain.test")

    def test_08_prevent_duplicate_client_accounts_via_dedicated_endpoint(self):
        """Prevent creating a second account for a Client that already has a login."""
        client_obj = Client.objects.create(name="Single Account Client", email="single@test.com")
        account_url = reverse("client-account-create", kwargs={"client_id": client_obj.id})

        # 1. First account succeeds
        res1 = self.client.post(
            account_url,
            {"email": "first@test.com", "password": "StrongPassword123!"},
            format="json",
            **self.founder_auth,
        )
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)

        # 2. Second account for same client is rejected
        res2 = self.client.post(
            account_url,
            {"email": "second@test.com", "password": "StrongPassword123!"},
            format="json",
            **self.founder_auth,
        )
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("A login account already exists for this client.", str(res2.data))

    def test_09_prevent_duplicate_client_accounts_via_users_endpoint(self):
        """Prevent creating duplicate client user accounts via POST /api/users/."""
        client_obj = Client.objects.create(name="User Endpoint Client", email="uendpoint@test.com")

        # 1. First user linked to client succeeds
        res1 = self.client.post(
            self.user_create_url,
            {
                "email": "user1_client@test.com",
                "password": "StrongPassword123!",
                "role": "client",
                "clientId": client_obj.id,
            },
            format="json",
            **self.founder_auth,
        )
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)

        # 2. Second user linked to same client is rejected
        res2 = self.client.post(
            self.user_create_url,
            {
                "email": "user2_client@test.com",
                "password": "StrongPassword123!",
                "role": "client",
                "clientId": client_obj.id,
            },
            format="json",
            **self.founder_auth,
        )
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("A user account already exists for this client.", str(res2.data))

    def test_10_database_level_unique_constraint_enforcement(self):
        """Database constraint enforces at most one CLIENT user per Client."""
        client_obj = Client.objects.create(name="DB Constraint Client")
        User.objects.create_user(
            email="db1@test.com",
            password="StrongPassword123!",
            role=UserRole.CLIENT,
            client=client_obj,
        )

        with self.assertRaises(IntegrityError):
            User.objects.create_user(
                email="db2@test.com",
                password="StrongPassword123!",
                role=UserRole.CLIENT,
                client=client_obj,
            )

    def test_11_activate_and_deactivate_client_account_via_client_endpoints(self):
        """Founder can deactivate and activate Client account via client-centric endpoints."""
        client_obj = Client.objects.create(name="Toggle Client", email="toggle@test.com")
        account_user = User.objects.create_user(
            email="toggle.login@test.com",
            password="StrongPassword123!",
            role=UserRole.CLIENT,
            client=client_obj,
            is_active=True,
        )
        Token.objects.create(user=account_user)

        deactivate_url = reverse("client-account-deactivate", kwargs={"client_id": client_obj.id})
        activate_url = reverse("client-account-activate", kwargs={"client_id": client_obj.id})

        # 1. Deactivate
        deact_res = self.client.post(deactivate_url, {}, format="json", **self.founder_auth)
        self.assertEqual(deact_res.status_code, status.HTTP_200_OK)
        self.assertFalse(deact_res.data["data"]["isAccountActive"])

        account_user.refresh_from_db()
        self.assertFalse(account_user.is_active)
        # Verify token was revoked
        self.assertEqual(Token.objects.filter(user=account_user).count(), 0)

        # Login attempt fails while deactivated
        login_fail = self.client.post(
            self.login_url,
            {"email": "toggle.login@test.com", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_fail.status_code, status.HTTP_401_UNAUTHORIZED)

        # 2. Activate
        act_res = self.client.post(activate_url, {}, format="json", **self.founder_auth)
        self.assertEqual(act_res.status_code, status.HTTP_200_OK)
        self.assertTrue(act_res.data["data"]["isAccountActive"])

        account_user.refresh_from_db()
        self.assertTrue(account_user.is_active)

        # Login attempt succeeds after activation
        login_success = self.client.post(
            self.login_url,
            {"email": "toggle.login@test.com", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_success.status_code, status.HTTP_200_OK)

    def test_12_admin_can_manage_client_accounts(self):
        """Admin (even with clients.manage_portal) cannot create, activate, or deactivate Client accounts (Founder-only)."""
        client_obj = Client.objects.create(name="Admin Managed Client", email="admin.managed@test.com")
        account_url = reverse("client-account-create", kwargs={"client_id": client_obj.id})

        # Admin denied creating client account
        res = self.client.post(
            account_url,
            {"email": "admin.created@test.com", "password": "StrongPassword123!"},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        # Founder creates client account
        res_founder = self.client.post(
            account_url,
            {"email": "founder.created@test.com", "password": "StrongPassword123!"},
            format="json",
            **self.founder_auth,
        )
        self.assertEqual(res_founder.status_code, status.HTTP_201_CREATED)

        # Admin denied deactivating / activating
        deact_url = reverse("client-account-deactivate", kwargs={"client_id": client_obj.id})
        act_url = reverse("client-account-activate", kwargs={"client_id": client_obj.id})
        self.assertEqual(self.client.post(deact_url, {}, format="json", **self.admin_auth).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(act_url, {}, format="json", **self.admin_auth).status_code, status.HTTP_403_FORBIDDEN)

        # Founder can deactivate
        res_deact = self.client.post(deact_url, {}, format="json", **self.founder_auth)
        self.assertEqual(res_deact.status_code, status.HTTP_200_OK)
        self.assertFalse(res_deact.data["data"]["isAccountActive"])

    def test_13_client_cannot_manage_client_accounts(self):
        """Client users are strictly forbidden from managing client accounts (403 Forbidden)."""
        client_obj = Client.objects.create(name="Target Client")
        client_user = User.objects.create_user(
            email="attacker.client@test.com",
            password="StrongPassword123!",
            role=UserRole.CLIENT,
            client=client_obj,
        )
        client_token = Token.objects.create(user=client_user)
        client_auth = {"HTTP_AUTHORIZATION": f"Token {client_token.key}"}

        account_url = reverse("client-account-create", kwargs={"client_id": client_obj.id})
        res = self.client.post(
            account_url,
            {"email": "hacked@test.com", "password": "StrongPassword123!"},
            format="json",
            **client_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_14_restricted_cofounder_cannot_manage_client_accounts(self):
        """Co-Founder without can_manage_users permission is rejected (403 Forbidden)."""
        client_obj = Client.objects.create(name="CoFounder Target Client")
        account_url = reverse("client-account-create", kwargs={"client_id": client_obj.id})

        res = self.client.post(
            account_url,
            {"email": "cf_blocked@test.com", "password": "StrongPassword123!"},
            format="json",
            **self.cofounder_restricted_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_15_prevent_invalid_role_to_client_associations(self):
        """Ensure staff accounts cannot link to Client and Client accounts must link to Client."""
        client_obj = Client.objects.create(name="Invariants Client")

        # 1. Staff role with client -> rejected; deprecated CO_FOUNDER also rejected
        res_admin = self.client.post(
            self.user_create_url,
            {
                "email": "staff_admin@test.com",
                "password": "StrongPassword123!",
                "role": UserRole.ADMIN,
                "clientId": client_obj.id,
            },
            format="json",
            **self.founder_auth,
        )
        self.assertEqual(res_admin.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Internal staff accounts cannot be associated with a Client record.", str(res_admin.data))

        res_cf = self.client.post(
            self.user_create_url,
            {
                "email": "staff_co_founder@test.com",
                "password": "StrongPassword123!",
                "role": UserRole.CO_FOUNDER,
                "clientId": client_obj.id,
            },
            format="json",
            **self.founder_auth,
        )
        self.assertEqual(res_cf.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("deprecated", str(res_cf.data))

        # 2. Client role without client -> rejected
        res_no_client = self.client.post(
            self.user_create_url,
            {
                "email": "orphan_client@test.com",
                "password": "StrongPassword123!",
                "role": "client",
            },
            format="json",
            **self.founder_auth,
        )
        self.assertEqual(res_no_client.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Client accounts must be associated with a valid Client record.", str(res_no_client.data))

    def test_16_multiple_projects_linked_to_same_client(self):
        """A single Client can have multiple Projects, and ClientSerializer accurately aggregates."""
        client_obj = Client.objects.create(name="Multi Project Client", email="multiproject@test.com")
        User.objects.create_user(
            email="multiproject.portal@test.com",
            password="StrongPassword123!",
            role=UserRole.CLIENT,
            client=client_obj,
        )

        # Create 3 projects
        Project.objects.create(client=client_obj, name="Project Alpha", type="Residential")
        Project.objects.create(client=client_obj, name="Project Beta", type="Commercial")
        Project.objects.create(client=client_obj, name="Project Gamma", type="Residential")

        detail_url = reverse("client-detail", kwargs={"client_id": client_obj.id})
        res = self.client.get(detail_url, **self.founder_auth)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        data = res.data["data"]

        self.assertEqual(data["projectCount"], 3)
        self.assertTrue(data["hasAccount"])
        self.assertEqual(data["userEmail"], "multiproject.portal@test.com")

    def test_17_passwords_never_exposed_in_api(self):
        """Verify password is never exposed in client detail, client list, or account responses."""
        client_obj = Client.objects.create(name="Sanitize Test Client", email="sanitize@test.com")
        account_url = reverse("client-account-create", kwargs={"client_id": client_obj.id})

        res = self.client.post(
            account_url,
            {"email": "sanitize.login@test.com", "password": "SecretPassword123!"},
            format="json",
            **self.founder_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        # Inspect responses
        for key in ["password", "password_hash", "token_key"]:
            self.assertNotIn(key, res.data["data"])

        # Inspect list response
        list_res = self.client.get(self.client_list_url, **self.founder_auth)
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        for item in list_res.data["data"]:
            for key in ["password", "password_hash"]:
                self.assertNotIn(key, item)

