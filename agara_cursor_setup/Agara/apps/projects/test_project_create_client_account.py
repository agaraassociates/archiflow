from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.clients.models import Client
from apps.projects.models import Project


class ProjectCreateClientPortalAccountIntegrationTests(TestCase):
    """
    Test suite for optional Client Portal account creation within Project Create workflow.
    Validates account creation, duplicate prevention, password validation, and atomic rollback.
    """

    def setUp(self):
        self.api_client = APIClient()

        # Founder user for project + client portal account creation
        self.founder_user = User.objects.create_user(
            email="founder@agara.test",
            password="FounderPassword123!",
            role=UserRole.FOUNDER,
            is_staff=True,
            is_active=True,
        )
        self.founder_token = Token.objects.create(user=self.founder_user)
        self.auth_headers = {"HTTP_AUTHORIZATION": f"Token {self.founder_token.key}"}

        # Admin user with project permissions (still cannot create Client accounts)
        self.admin_user = User.objects.create_user(
            email="admin@agara.test",
            password="AdminPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={
                "projects.view": True,
                "projects.create": True,
                "clients.view": True,
                "clients.manage_portal": True,
            },
        )
        self.admin_token = Token.objects.create(user=self.admin_user)
        self.admin_headers = {"HTTP_AUTHORIZATION": f"Token {self.admin_token.key}"}

        # Client without portal account
        self.client_no_account = Client.objects.create(
            name="Ramesh Patel",
            company="Patel Enterprises",
            email="ramesh@patel.test",
            phone="9876543210",
            city="Hyderabad",
            type="Residential",
        )

        # Client with active portal account
        self.client_active_account = Client.objects.create(
            name="Suresh Kumar",
            company="Kumar Logistics",
            email="suresh@kumar.test",
            phone="9876543211",
            city="Bengaluru",
            type="Commercial",
        )
        self.user_active = User.objects.create_user(
            email="suresh.portal@kumar.test",
            password="SecurePassword123!",
            role=UserRole.CLIENT,
            client=self.client_active_account,
            is_staff=False,
            is_active=True,
        )

        # Client with inactive portal account
        self.client_inactive_account = Client.objects.create(
            name="Pooja Sharma",
            company="Sharma Holdings",
            email="pooja@sharma.test",
            phone="9876543212",
            city="Mumbai",
            type="Villa",
        )
        self.user_inactive = User.objects.create_user(
            email="pooja.portal@sharma.test",
            password="SecurePassword123!",
            role=UserRole.CLIENT,
            client=self.client_inactive_account,
            is_staff=False,
            is_active=False,
        )

    def _project_payload(self, client_id, **extra):
        payload = {
            "name": "Skyline Heights",
            "clientId": client_id,
            "type": "residential",
            "location": "Jubilee Hills, Hyderabad",
            "description": "Luxury villa project",
            "serviceTypes": ["architecture", "construction"],
        }
        payload.update(extra)
        return payload

    def test_project_creation_without_account_creation(self):
        """Project creation works normally when no account payload is provided."""
        initial_projects = Project.objects.count()
        initial_users = User.objects.count()

        payload = self._project_payload(self.client_no_account.id)
        response = self.api_client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.auth_headers,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["success"])
        self.assertEqual(Project.objects.count(), initial_projects + 1)
        self.assertEqual(User.objects.count(), initial_users)

        project = Project.objects.get(id=response.data["data"]["id"])
        self.assertEqual(project.client_id, self.client_no_account.id)
        self.assertEqual(self.client_no_account.users.count(), 0)

    def test_project_creation_with_valid_client_portal_credentials(self):
        """Project creation atomically creates a linked CLIENT user account."""
        initial_projects = Project.objects.count()
        initial_users = User.objects.count()

        payload = self._project_payload(
            self.client_no_account.id,
            account={
                "email": "ramesh.portal@patel.test",
                "password": "StrongPatelPassword123!",
            },
        )
        response = self.api_client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.auth_headers,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["success"])
        self.assertEqual(Project.objects.count(), initial_projects + 1)
        self.assertEqual(User.objects.count(), initial_users + 1)

        # Verify client user
        client_user = self.client_no_account.users.filter(role=UserRole.CLIENT).first()
        self.assertIsNotNone(client_user)
        self.assertEqual(client_user.email, "ramesh.portal@patel.test")
        self.assertTrue(client_user.is_active)
        self.assertEqual(client_user.client_id, self.client_no_account.id)

        # Verify login with newly created credentials
        login_res = self.api_client.post(
            reverse("auth-login"),
            {"email": "ramesh.portal@patel.test", "password": "StrongPatelPassword123!"},
            format="json",
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertIn("token", login_res.data)

        # Verify password is never in response
        self.assertNotIn("password", str(response.data))

    def test_project_creation_with_account_defaulting_to_client_email(self):
        """If login email is omitted, client's registered email is used."""
        payload = self._project_payload(
            self.client_no_account.id,
            account={
                "password": "StrongPatelPassword123!",
            },
        )
        response = self.api_client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.auth_headers,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        client_user = self.client_no_account.users.filter(role=UserRole.CLIENT).first()
        self.assertIsNotNone(client_user)
        self.assertEqual(client_user.email, self.client_no_account.email)

    def test_weak_password_rejection_and_atomic_rollback(self):
        """Weak password fails validation and rolls back project creation entirely."""
        initial_projects = Project.objects.count()
        initial_users = User.objects.count()
        initial_audits = AuditLog.objects.count()

        payload = self._project_payload(
            self.client_no_account.id,
            account={
                "password": "123",
            },
        )
        response = self.api_client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.auth_headers,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("account", response.data["errors"])

        # Atomicity check: nothing persisted
        self.assertEqual(Project.objects.count(), initial_projects)
        self.assertEqual(User.objects.count(), initial_users)
        self.assertEqual(AuditLog.objects.count(), initial_audits)
        self.assertEqual(self.client_no_account.users.count(), 0)

    def test_duplicate_email_rejection_and_atomic_rollback(self):
        """Email already taken by another user rolls back project creation entirely."""
        initial_projects = Project.objects.count()
        initial_users = User.objects.count()
        initial_audits = AuditLog.objects.count()

        payload = self._project_payload(
            self.client_no_account.id,
            account={
                "email": self.admin_user.email,
                "password": "StrongPassword123!",
            },
        )
        response = self.api_client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.auth_headers,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("account", response.data["errors"])

        # Atomicity check
        self.assertEqual(Project.objects.count(), initial_projects)
        self.assertEqual(User.objects.count(), initial_users)
        self.assertEqual(AuditLog.objects.count(), initial_audits)

    def test_existing_active_account_no_duplicate_account_on_project_create(self):
        """Creating a project for a client who already has an account preserves their single account."""
        initial_users = User.objects.count()

        payload = self._project_payload(self.client_active_account.id)
        response = self.api_client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.auth_headers,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.count(), initial_users)
        self.assertEqual(self.client_active_account.users.count(), 1)
        self.user_active.refresh_from_db()
        self.assertTrue(self.user_active.is_active)

    def test_existing_inactive_account_remains_inactive_on_project_create(self):
        """Creating a project for a deactivated client does not alter or re-activate their account."""
        initial_users = User.objects.count()

        payload = self._project_payload(self.client_inactive_account.id)
        response = self.api_client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.auth_headers,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.count(), initial_users)
        self.assertEqual(self.client_inactive_account.users.count(), 1)
        self.user_inactive.refresh_from_db()
        self.assertFalse(self.user_inactive.is_active)

    def test_direct_api_attempt_to_create_duplicate_account_rejected_and_rolled_back(self):
        """Direct API call supplying account payload for client with existing account is rejected and rolled back."""
        initial_projects = Project.objects.count()
        initial_users = User.objects.count()
        initial_audits = AuditLog.objects.count()

        payload = self._project_payload(
            self.client_active_account.id,
            account={
                "password": "AnotherPassword123!",
            },
        )
        response = self.api_client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.auth_headers,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])

        # Atomicity check
        self.assertEqual(Project.objects.count(), initial_projects)
        self.assertEqual(User.objects.count(), initial_users)
        self.assertEqual(AuditLog.objects.count(), initial_audits)

    def test_multiple_projects_linked_to_same_client_use_single_portal_account(self):
        """Multiple projects can belong to one client who holds a single portal account."""
        # 1. Create first project with portal account
        res1 = self.api_client.post(
            reverse("project-list-create"),
            self._project_payload(
                self.client_no_account.id,
                name="Project 1 — Residence",
                account={"password": "StrongPassword123!"},
            ),
            format="json",
            **self.auth_headers,
        )
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)

        # 2. Create second project without account payload
        res2 = self.api_client.post(
            reverse("project-list-create"),
            self._project_payload(
                self.client_no_account.id,
                name="Project 2 — Commercial Space",
            ),
            format="json",
            **self.auth_headers,
        )
        self.assertEqual(res2.status_code, status.HTTP_201_CREATED)

        # Verify client has 2 projects and exactly 1 user
        self.assertEqual(self.client_no_account.projects.count(), 2)
        self.assertEqual(self.client_no_account.users.count(), 1)

    def test_client_role_cannot_create_project_or_account(self):
        """Client users are forbidden from creating projects."""
        client_token = Token.objects.create(user=self.user_active)
        client_headers = {"HTTP_AUTHORIZATION": f"Token {client_token.key}"}

        response = self.api_client.post(
            reverse("project-list-create"),
            self._project_payload(self.client_active_account.id),
            format="json",
            **client_headers,
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_create_project_without_account_but_denied_nested_account(self):
        """Admin with projects.create creates a project cleanly, but nested account creation returns 403 and rolls back."""
        ok_res = self.api_client.post(
            reverse("project-list-create"),
            self._project_payload(self.client_no_account.id, name="Admin Solo Project"),
            format="json",
            **self.admin_headers,
        )
        self.assertEqual(ok_res.status_code, status.HTTP_201_CREATED)

        before_projects = Project.objects.count()
        blocked_res = self.api_client.post(
            reverse("project-list-create"),
            self._project_payload(
                self.client_no_account.id,
                name="Admin Nested Account Blocked",
                account={"email": "blocked.nested@patel.test", "password": "StrongPassword123!"},
            ),
            format="json",
            **self.admin_headers,
        )
        self.assertEqual(blocked_res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(blocked_res.data["success"])
        self.assertEqual(Project.objects.count(), before_projects)
        self.assertEqual(self.client_no_account.users.count(), 0)

