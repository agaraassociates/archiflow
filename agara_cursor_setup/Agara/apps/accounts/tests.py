from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.test.client import RequestFactory
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.clients.models import Client
from apps.core.authentication import OptionalAdminAuthentication
from apps.core.permissions import IsAdminUser


class PasswordResetRequestTests(APITestCase):
    """Tests for POST /api/auth/password-reset/ (Items 1-11)."""

    def setUp(self):
        cache.clear()
        self.url = reverse("auth-password-reset")
        self.admin = User.objects.create_superuser(
            email="admin@example.com",
            password="OldAdminPassword123!",
        )
        self.non_staff = User.objects.create_user(
            email="regular@example.com",
            password="OldAdminPassword123!",
            role=UserRole.CLIENT,
            is_staff=False,
            is_active=True,
        )
        self.inactive_staff = User.objects.create_superuser(
            email="inactive@example.com",
            password="OldAdminPassword123!",
        )
        self.inactive_staff.is_active = False
        self.inactive_staff.save()

        self.inactive_non_staff = User.objects.create_user(
            email="inactive_regular@example.com",
            password="OldAdminPassword123!",
            role=UserRole.CLIENT,
            is_staff=False,
            is_active=False,
        )

    def tearDown(self):
        cache.clear()

    def test_01_existing_active_staff_email_returns_200(self):
        response = self.client.post(self.url, {"email": "admin@example.com"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(
            response.data["message"],
            "If an account with that email exists, reset instructions have been sent.",
        )

    def test_02_non_existing_email_returns_200_no_email_sent(self):
        response = self.client.post(self.url, {"email": "unknown@example.com"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(
            response.data["message"],
            "If an account with that email exists, reset instructions have been sent.",
        )
        self.assertEqual(len(mail.outbox), 0)

    def test_03_existing_active_non_staff_email_returns_200_and_sends_email(self):
        response = self.client.post(self.url, {"email": "regular@example.com"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(
            response.data["message"],
            "If an account with that email exists, reset instructions have been sent.",
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["regular@example.com"])

    def test_03b_existing_inactive_non_staff_email_returns_200_no_email_sent(self):
        response = self.client.post(self.url, {"email": "inactive_regular@example.com"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(
            response.data["message"],
            "If an account with that email exists, reset instructions have been sent.",
        )
        self.assertEqual(len(mail.outbox), 0)

    def test_04_inactive_staff_email_returns_200_no_email_sent(self):
        response = self.client.post(self.url, {"email": "inactive@example.com"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(
            response.data["message"],
            "If an account with that email exists, reset instructions have been sent.",
        )
        self.assertEqual(len(mail.outbox), 0)

    def test_05_generic_response_is_identical_for_all_cases(self):
        resp_admin = self.client.post(self.url, {"email": "admin@example.com"}, format="json")
        resp_unknown = self.client.post(self.url, {"email": "unknown@example.com"}, format="json")
        resp_non_staff = self.client.post(self.url, {"email": "regular@example.com"}, format="json")
        resp_inactive = self.client.post(self.url, {"email": "inactive@example.com"}, format="json")

        expected_payload = {
            "success": True,
            "message": "If an account with that email exists, reset instructions have been sent.",
        }
        self.assertEqual(resp_admin.data, expected_payload)
        self.assertEqual(resp_unknown.data, expected_payload)
        self.assertEqual(resp_non_staff.data, expected_payload)
        self.assertEqual(resp_inactive.data, expected_payload)

    def test_06_valid_reset_email_results_in_email_being_generated(self):
        response = self.client.post(self.url, {"email": "admin@example.com"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        sent_email = mail.outbox[0]
        self.assertIn("admin@example.com", sent_email.to)
        self.assertEqual(sent_email.subject, "Reset Your Password - Agara Architect")

    def test_07_reset_url_contains_uid_and_token(self):
        self.client.post(self.url, {"email": "admin@example.com"}, format="json")
        self.assertEqual(len(mail.outbox), 1)
        email_body = mail.outbox[0].body
        self.assertIn("reset-password?uid=", email_body)
        self.assertIn("&token=", email_body)

    def test_08_invalid_email_format_returns_400(self):
        response = self.client.post(self.url, {"email": "not-a-valid-email"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("email", response.data["errors"])

    def test_09_missing_email_field_returns_400(self):
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("email", response.data["errors"])

    def test_10_rate_limiting_enforces_max_attempts(self):
        # Default limit is 5 per hour per IP
        for _ in range(5):
            response = self.client.post(self.url, {"email": "admin@example.com"}, format="json")
            self.assertEqual(response.status_code, status.HTTP_200_OK)

        response_throttled = self.client.post(self.url, {"email": "admin@example.com"}, format="json")
        self.assertEqual(response_throttled.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("detail", response_throttled.data)
        self.assertIn("throttled", str(response_throttled.data["detail"]).lower())

    def test_11_audit_log_created_for_valid_request(self):
        self.client.post(self.url, {"email": "admin@example.com"}, format="json")
        audit_entry = AuditLog.objects.filter(
            action=AuditAction.PASSWORD_RESET_REQUEST,
            entity_id=str(self.admin.pk),
        ).first()
        self.assertIsNotNone(audit_entry)
        self.assertEqual(audit_entry.entity_type, "User")
        self.assertEqual(audit_entry.new_value.get("email"), "admin@example.com")


class PasswordResetConfirmTests(APITestCase):
    """Tests for POST /api/auth/password-reset/confirm/ (Items 12-25)."""

    def setUp(self):
        cache.clear()
        self.url = reverse("auth-password-reset-confirm")
        self.admin = User.objects.create_superuser(
            email="admin@confirm.test",
            password="OldPassword123!",
        )
        self.token = Token.objects.create(user=self.admin)
        self.uid = urlsafe_base64_encode(force_bytes(self.admin.pk))
        self.reset_token = default_token_generator.make_token(self.admin)

    def tearDown(self):
        cache.clear()

    def test_12_valid_uid_token_password_returns_200(self):
        response = self.client.post(
            self.url,
            {
                "uid": self.uid,
                "token": self.reset_token,
                "new_password": "NewStrongPassword123!",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(
            response.data["message"],
            "Password has been successfully reset. You can now sign in.",
        )

    def test_13_password_is_actually_changed(self):
        self.client.post(
            self.url,
            {
                "uid": self.uid,
                "token": self.reset_token,
                "new_password": "NewStrongPassword123!",
            },
            format="json",
        )
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password("NewStrongPassword123!"))

    def test_14_old_password_no_longer_authenticates(self):
        self.client.post(
            self.url,
            {
                "uid": self.uid,
                "token": self.reset_token,
                "new_password": "NewStrongPassword123!",
            },
            format="json",
        )
        user = authenticate(username=self.admin.email, password="OldPassword123!")
        self.assertIsNone(user)

    def test_15_new_password_authenticates_successfully(self):
        self.client.post(
            self.url,
            {
                "uid": self.uid,
                "token": self.reset_token,
                "new_password": "NewStrongPassword123!",
            },
            format="json",
        )
        user = authenticate(username=self.admin.email, password="NewStrongPassword123!")
        self.assertIsNotNone(user)
        self.assertEqual(user.pk, self.admin.pk)

    def test_16_existing_drf_tokens_are_revoked(self):
        self.client.post(
            self.url,
            {
                "uid": self.uid,
                "token": self.reset_token,
                "new_password": "NewStrongPassword123!",
            },
            format="json",
        )
        self.assertFalse(Token.objects.filter(user=self.admin, key=self.token.key).exists())

    def test_17_old_drf_token_returns_401_after_reset(self):
        self.client.post(
            self.url,
            {
                "uid": self.uid,
                "token": self.reset_token,
                "new_password": "NewStrongPassword123!",
            },
            format="json",
        )
        me_url = reverse("auth-me")
        me_resp = self.client.get(me_url, HTTP_AUTHORIZATION=f"Token {self.token.key}")
        self.assertEqual(me_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_18_valid_reset_token_cannot_be_reused(self):
        # First confirmation succeeds
        response1 = self.client.post(
            self.url,
            {
                "uid": self.uid,
                "token": self.reset_token,
                "new_password": "NewStrongPassword123!",
            },
            format="json",
        )
        self.assertEqual(response1.status_code, status.HTTP_200_OK)

        # Second confirmation with same token must fail with 400
        response2 = self.client.post(
            self.url,
            {
                "uid": self.uid,
                "token": self.reset_token,
                "new_password": "AnotherNewPassword123!",
            },
            format="json",
        )
        self.assertEqual(response2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response2.data["success"])
        self.assertEqual(response2.data["message"], "Invalid or expired reset token.")

    def test_19_invalid_token_returns_400(self):
        response = self.client.post(
            self.url,
            {
                "uid": self.uid,
                "token": "invalid-token-value-xyz",
                "new_password": "NewStrongPassword123!",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["message"], "Invalid or expired reset token.")

    @override_settings(PASSWORD_RESET_TIMEOUT=-1)
    def test_20_expired_token_returns_400(self):
        response = self.client.post(
            self.url,
            {
                "uid": self.uid,
                "token": self.reset_token,
                "new_password": "NewStrongPassword123!",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["message"], "Invalid or expired reset token.")

    def test_21_invalid_uid_returns_400(self):
        response = self.client.post(
            self.url,
            {
                "uid": "not-valid-base64-!!!",
                "token": self.reset_token,
                "new_password": "NewStrongPassword123!",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["message"], "Invalid or expired reset token.")

    def test_22_unknown_user_uid_returns_400(self):
        unknown_uid = urlsafe_base64_encode(force_bytes(999999))
        response = self.client.post(
            self.url,
            {
                "uid": unknown_uid,
                "token": self.reset_token,
                "new_password": "NewStrongPassword123!",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["message"], "Invalid or expired reset token.")

    def test_23_weak_password_returns_400(self):
        response = self.client.post(
            self.url,
            {
                "uid": self.uid,
                "token": self.reset_token,
                "new_password": "123",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("errors", response.data)
        self.assertIn("new_password", response.data["errors"])

        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password("OldPassword123!"))

    def test_24_password_reset_confirmation_creates_audit_action(self):
        self.client.post(
            self.url,
            {
                "uid": self.uid,
                "token": self.reset_token,
                "new_password": "NewStrongPassword123!",
            },
            format="json",
        )
        audit_entry = AuditLog.objects.filter(
            action=AuditAction.PASSWORD_RESET_CONFIRM,
            entity_id=str(self.admin.pk),
        ).first()
        self.assertIsNotNone(audit_entry)
        self.assertEqual(audit_entry.entity_type, "User")
        self.assertEqual(audit_entry.new_value.get("email"), "admin@confirm.test")

    def test_25_password_and_token_never_appear_in_audit_logs(self):
        self.client.post(
            self.url,
            {
                "uid": self.uid,
                "token": self.reset_token,
                "new_password": "NewStrongPassword123!",
            },
            format="json",
        )
        audit_entry = AuditLog.objects.filter(
            action=AuditAction.PASSWORD_RESET_CONFIRM,
            entity_id=str(self.admin.pk),
        ).first()
        self.assertIsNotNone(audit_entry)
        self.assertNotIn("password", audit_entry.new_value)
        self.assertNotIn("new_password", audit_entry.new_value)
        self.assertNotIn("token", audit_entry.new_value)
        self.assertNotIn("reset_token", audit_entry.new_value)

    def test_26_inactive_user_cannot_confirm_password_reset(self):
        # Deactivate user after token generation
        self.admin.is_active = False
        self.admin.save()

        response = self.client.post(
            self.url,
            {
                "uid": self.uid,
                "token": self.reset_token,
                "new_password": "NewStrongPassword123!",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["message"], "Invalid or expired reset token.")


class AuthenticationRegressionTests(APITestCase):
    """Ensure existing login, logout, me, and token auth work cleanly."""

    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="regression@example.com",
            password="AdminPassword123!",
        )
        self.login_url = reverse("auth-login")
        self.logout_url = reverse("auth-logout")
        self.me_url = reverse("auth-me")

    def test_regression_login_success(self):
        response = self.client.post(
            self.login_url,
            {"email": "regression@example.com", "password": "AdminPassword123!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertIn("token", response.data)
        self.assertEqual(response.data["user"]["email"], "regression@example.com")
        self.assertEqual(response.data["user"]["role"], "admin")
        self.assertIn("restrictions", response.data["user"])
        self.assertIn("client", response.data["user"])

    def test_regression_login_invalid_credentials(self):
        response = self.client.post(
            self.login_url,
            {"email": "regression@example.com", "password": "WrongPassword!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(response.data["success"])

    def test_regression_login_client_allowed(self):
        User.objects.create_user(
            email="staffless@example.com",
            password="SomePassword123!",
            role=UserRole.CLIENT,
            is_staff=False,
            is_active=True,
        )
        response = self.client.post(
            self.login_url,
            {"email": "staffless@example.com", "password": "SomePassword123!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["user"]["role"], "client")
        self.assertFalse(response.data["user"]["isStaff"])

    def test_regression_login_inactive_user_rejected(self):
        self.admin.is_active = False
        self.admin.save()
        response = self.client.post(
            self.login_url,
            {"email": "regression@example.com", "password": "AdminPassword123!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(response.data["success"])

    def test_regression_me_authenticated(self):
        token = Token.objects.create(user=self.admin)
        response = self.client.get(
            self.me_url,
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["user"]["email"], "regression@example.com")
        self.assertEqual(response.data["user"]["role"], "admin")
        self.assertIsNone(response.data["user"]["client"])

    def test_regression_me_unauthenticated(self):
        response = self.client.get(self.me_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_regression_me_invalid_token(self):
        response = self.client.get(
            self.me_url,
            HTTP_AUTHORIZATION="Token invalidtoken12345",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_regression_logout_authenticated(self):
        token = Token.objects.create(user=self.admin)
        response = self.client.post(
            self.logout_url,
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertFalse(Token.objects.filter(key=token.key).exists())

    def test_regression_logout_unauthenticated(self):
        response = self.client.post(self.logout_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class RoleCompatibleAuthenticationTests(APITestCase):
    """
    Phase B.2.1 tests verifying that all four supported roles (Founder, Co-Founder, Admin, Client)
    can authenticate, access /api/auth/me/, log out, and perform password resets.
    """

    def setUp(self):
        cache.clear()
        self.login_url = reverse("auth-login")
        self.logout_url = reverse("auth-logout")
        self.me_url = reverse("auth-me")
        self.reset_request_url = reverse("auth-password-reset")
        self.reset_confirm_url = reverse("auth-password-reset-confirm")

        self.password = "SecureRolePass123!"

        # 1. Founder
        self.founder = User.objects.create_superuser(
            email="founder@agara.test",
            password=self.password,
            role=UserRole.FOUNDER,
        )

        # 2. Legacy Co-Founder fixture (persisted directly without manager create_user)
        self.co_founder = User(
            email="cofounder@agara.test",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            is_superuser=False,
            restrictions={"can_delete_projects": False},
        )
        self.co_founder.set_password(self.password)
        self.co_founder.save()

        # 3. Admin
        self.admin_user = User.objects.create_user(
            email="admin@agara.test",
            password=self.password,
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=False,
        )

        # 4. Client
        self.client_entity = Client.objects.create(
            name="Acme Construction",
            company="Acme Group LLC",
            email="contact@acme.test",
        )
        self.client_user = User.objects.create_user(
            email="client@agara.test",
            password=self.password,
            role=UserRole.CLIENT,
            is_staff=False,
            is_superuser=False,
            client=self.client_entity,
        )

        self.all_users = [
            (self.founder, "founder", True, True),
            (self.co_founder, "co_founder", True, False),
            (self.admin_user, "admin", True, False),
            (self.client_user, "client", False, False),
        ]

    def tearDown(self):
        cache.clear()

    def test_login_all_four_roles_succeed(self):
        """Verify that Founder, Co-Founder, Admin, and Client can all log in successfully."""
        for user, expected_role, expected_staff, expected_superuser in self.all_users:
            with self.subTest(role=expected_role):
                response = self.client.post(
                    self.login_url,
                    {"email": user.email, "password": self.password},
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertTrue(response.data["success"])
                self.assertIn("token", response.data)
                self.assertTrue(len(response.data["token"]) > 0)

                user_data = response.data["user"]
                self.assertEqual(user_data["email"], user.email)
                self.assertEqual(user_data["role"], expected_role)
                self.assertEqual(user_data["isStaff"], expected_staff)
                self.assertEqual(user_data["isSuperuser"], expected_superuser)

    def test_login_replaces_previous_token(self):
        """Verify that logging in deletes the previous DRF token and creates a fresh one."""
        old_token = Token.objects.create(user=self.founder)
        old_key = old_token.key

        response = self.client.post(
            self.login_url,
            {"email": self.founder.email, "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        new_key = response.data["token"]

        self.assertNotEqual(new_key, old_key)
        self.assertFalse(Token.objects.filter(key=old_key).exists())
        self.assertTrue(Token.objects.filter(key=new_key, user=self.founder).exists())

    def test_login_does_not_modify_user_role_or_privileges(self):
        """Verify that login does not mutate role, is_staff, or is_superuser flags."""
        for user, expected_role, expected_staff, expected_superuser in self.all_users:
            with self.subTest(role=expected_role):
                self.client.post(
                    self.login_url,
                    {"email": user.email, "password": self.password},
                    format="json",
                )
                user.refresh_from_db()
                self.assertEqual(user.role, expected_role)
                self.assertEqual(user.is_staff, expected_staff)
                self.assertEqual(user.is_superuser, expected_superuser)

    def test_login_inactive_user_rejected_all_roles(self):
        """Verify that inactive accounts of any role are rejected with 401."""
        for user, expected_role, _, _ in self.all_users:
            with self.subTest(role=expected_role):
                user.is_active = False
                user.save()

                response = self.client.post(
                    self.login_url,
                    {"email": user.email, "password": self.password},
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
                self.assertFalse(response.data["success"])
                self.assertEqual(response.data["message"], "Invalid email or password.")

                user.is_active = True
                user.save()

    def test_login_invalid_password_rejected(self):
        """Verify that invalid credentials fail with 401 across all roles."""
        for user, expected_role, _, _ in self.all_users:
            with self.subTest(role=expected_role):
                response = self.client.post(
                    self.login_url,
                    {"email": user.email, "password": "WrongPassword123!"},
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
                self.assertFalse(response.data["success"])

    def test_me_endpoint_all_four_roles(self):
        """Verify that GET /api/auth/me/ returns profile data for all 4 roles."""
        for user, expected_role, expected_staff, expected_superuser in self.all_users:
            with self.subTest(role=expected_role):
                token = Token.objects.create(user=user)
                response = self.client.get(
                    self.me_url,
                    HTTP_AUTHORIZATION=f"Token {token.key}",
                )
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertTrue(response.data["success"])

                user_data = response.data["user"]
                self.assertEqual(user_data["id"], user.id)
                self.assertEqual(user_data["email"], user.email)
                self.assertEqual(user_data["role"], expected_role)
                self.assertEqual(user_data["isStaff"], expected_staff)
                self.assertEqual(user_data["isSuperuser"], expected_superuser)
                self.assertNotIn("password", user_data)

                if expected_role == "co_founder":
                    self.assertEqual(user_data["restrictions"], {"can_delete_projects": False})
                elif expected_role == "client":
                    self.assertIsNotNone(user_data["client"])
                    self.assertEqual(user_data["client"]["id"], self.client_entity.id)
                    self.assertEqual(user_data["client"]["name"], "Acme Construction")
                    self.assertEqual(user_data["client"]["companyName"], "Acme Group LLC")
                else:
                    self.assertIsNone(user_data["client"])

    def test_me_unauthenticated_rejected(self):
        """Verify unauthenticated GET /api/auth/me/ returns 401."""
        response = self.client.get(self.me_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_all_four_roles(self):
        """Verify all 4 roles can log out and their token is deleted."""
        for user, expected_role, _, _ in self.all_users:
            with self.subTest(role=expected_role):
                token = Token.objects.create(user=user)
                response = self.client.post(
                    self.logout_url,
                    HTTP_AUTHORIZATION=f"Token {token.key}",
                )
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertTrue(response.data["success"])
                self.assertFalse(Token.objects.filter(key=token.key).exists())

    def test_logout_only_revokes_requesting_user_token(self):
        """Verify logging out deletes only the requesting user's token, not other users' tokens."""
        token_founder = Token.objects.create(user=self.founder)
        token_client = Token.objects.create(user=self.client_user)

        response = self.client.post(
            self.logout_url,
            HTTP_AUTHORIZATION=f"Token {token_founder.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertFalse(Token.objects.filter(key=token_founder.key).exists())
        self.assertTrue(Token.objects.filter(key=token_client.key).exists())

    def test_logout_unauthenticated_rejected(self):
        """Verify unauthenticated POST /api/auth/logout/ returns 401."""
        response = self.client.post(self.logout_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_password_reset_flow_all_four_roles(self):
        """Verify request and confirmation of password reset for all four roles."""
        for user, expected_role, _, _ in self.all_users:
            with self.subTest(role=expected_role):
                mail.outbox = []
                token = Token.objects.create(user=user)

                # 1. Request reset
                req_resp = self.client.post(
                    self.reset_request_url,
                    {"email": user.email},
                    format="json",
                )
                self.assertEqual(req_resp.status_code, status.HTTP_200_OK)
                self.assertEqual(len(mail.outbox), 1)

                # 2. Extract reset parameters
                uid = urlsafe_base64_encode(force_bytes(user.pk))
                reset_token = default_token_generator.make_token(user)

                # 3. Confirm reset with new password
                new_pass = "BrandNewPass999!"
                confirm_resp = self.client.post(
                    self.reset_confirm_url,
                    {"uid": uid, "token": reset_token, "new_password": new_pass},
                    format="json",
                )
                self.assertEqual(confirm_resp.status_code, status.HTTP_200_OK)
                self.assertTrue(confirm_resp.data["success"])

                # 4. Old token revoked
                self.assertFalse(Token.objects.filter(key=token.key).exists())

                # 5. Authenticate with new password succeeds
                authed_user = authenticate(username=user.email, password=new_pass)
                self.assertIsNotNone(authed_user)
                self.assertEqual(authed_user.pk, user.pk)


class RoleAuthorizationAndBypassRegressionTests(APITestCase):
    """
    Tests verifying that business endpoints remain protected by IsAdminUser,
    that Client users are rejected from staff endpoints, and that DEV_AUTH_BYPASS
    does not elevate authenticated Client users.
    """

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder@auth.test",
            password="Password123!",
            role=UserRole.FOUNDER,
        )

        self.co_founder = User(
            email="cofounder@auth.test",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            is_superuser=False,
            restrictions={"projects.view": True},
        )
        self.co_founder.set_password("Password123!")
        self.co_founder.save()

        self.admin = User.objects.create_user(
            email="admin@auth.test",
            password="Password123!",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=False,
            restrictions={"projects.view": True},
        )

        self.client_user = User.objects.create_user(
            email="client@auth.test",
            password="Password123!",
            role=UserRole.CLIENT,
            is_staff=False,
            is_superuser=False,
        )

        self.business_url = reverse("project-list-create")

    def test_client_denied_access_to_staff_business_endpoint(self):
        """Authenticated Client calling a staff-protected endpoint receives 403 Forbidden."""
        client_token = Token.objects.create(user=self.client_user)
        response = self.client.get(
            self.business_url,
            HTTP_AUTHORIZATION=f"Token {client_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_roles_allowed_access_to_business_endpoint(self):
        """Canonical Founder and permitted Admin receive 200 OK; deprecated Co-Founder is denied with 403."""
        for user, role_name in [(self.founder, "founder"), (self.admin, "admin")]:
            with self.subTest(role=role_name):
                token = Token.objects.create(user=user)
                response = self.client.get(
                    self.business_url,
                    HTTP_AUTHORIZATION=f"Token {token.key}",
                )
                self.assertEqual(response.status_code, status.HTTP_200_OK)

        cofounder_token = Token.objects.create(user=self.co_founder)
        cofounder_response = self.client.get(
            self.business_url,
            HTTP_AUTHORIZATION=f"Token {cofounder_token.key}",
        )
        self.assertEqual(cofounder_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_is_admin_user_permission_class_directly(self):
        """Direct unit test of IsAdminUser permission logic."""
        permission = IsAdminUser()
        factory = RequestFactory()

        # Client user
        req_client = factory.get(self.business_url)
        req_client.user = self.client_user
        self.assertFalse(permission.has_permission(req_client, None))

        # Admin user
        req_admin = factory.get(self.business_url)
        req_admin.user = self.admin
        self.assertTrue(permission.has_permission(req_admin, None))

        # Founder user
        req_founder = factory.get(self.business_url)
        req_founder.user = self.founder
        self.assertTrue(permission.has_permission(req_founder, None))

        # Co-Founder user
        req_co_founder = factory.get(self.business_url)
        req_co_founder.user = self.co_founder
        self.assertTrue(permission.has_permission(req_co_founder, None))

    @override_settings(DEV_AUTH_BYPASS=True, DEBUG=True)
    def test_dev_bypass_does_not_elevate_authenticated_client(self):
        """
        Critical security test:
        Even when DEV_AUTH_BYPASS=True and DEBUG=True, an authenticated Client
        sending their token must NOT bypass staff checks and must receive 403 Forbidden.
        """
        client_token = Token.objects.create(user=self.client_user)
        response = self.client.get(
            self.business_url,
            HTTP_AUTHORIZATION=f"Token {client_token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    @override_settings(DEV_AUTH_BYPASS=True, DEBUG=True)
    def test_optional_admin_authentication_defers_when_auth_header_present(self):
        """OptionalAdminAuthentication returns None when HTTP_AUTHORIZATION is present."""
        factory = RequestFactory()
        authenticator = OptionalAdminAuthentication()

        # Request with authorization header
        req_with_auth = factory.get(
            self.business_url,
            HTTP_AUTHORIZATION="Token someclienttoken",
        )
        result = authenticator.authenticate(req_with_auth)
        self.assertIsNone(result)

        # Request without authorization header falls back to admin
        req_without_auth = factory.get(self.business_url)
        result_unauthed = authenticator.authenticate(req_without_auth)
        self.assertIsNotNone(result_unauthed)
        user, auth = result_unauthed
        self.assertTrue(user.is_staff)

    @override_settings(DEV_AUTH_BYPASS=True, DEBUG=True)
    def test_dev_bypass_permits_unauthenticated_dev_requests(self):
        """In dev bypass mode, requests without credentials fall back to staff admin."""
        response = self.client.get(self.business_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    @override_settings(DEV_AUTH_BYPASS=False, DEBUG=False)
    def test_production_mode_rejects_unauthenticated_requests(self):
        """In production mode (bypass disabled), unauthenticated requests are rejected with 401."""
        response = self.client.get(self.business_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class AccountsLifecycleL7M3Tests(APITestCase):
    """L7-M3 focused regression tests for auth atomicity, service validation, deactivation, and DB guards."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.l7m3@accounts.test",
            password="StrongFounderPassword123!",
            role=UserRole.FOUNDER,
        )
        self.admin_user = User.objects.create_user(
            email="admin.l7m3@accounts.test",
            password="StrongAdminPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
        )
        self.active_client = Client.objects.create(name="Active L7M3 Client")
        self.deleted_client = Client.objects.create(name="Deleted L7M3 Client", is_deleted=True)

    def test_password_reset_audit_failure_rolls_back_password_and_tokens(self):
        from apps.accounts.services import confirm_password_reset

        old_token = Token.objects.create(user=self.admin_user)
        uid = urlsafe_base64_encode(force_bytes(self.admin_user.pk))
        reset_token = default_token_generator.make_token(self.admin_user)

        with patch("apps.accounts.services.log_audit", side_effect=RuntimeError("Audit write failed")):
            with self.assertRaises(RuntimeError):
                confirm_password_reset(
                    uid=uid,
                    token=reset_token,
                    new_password="NewStrongPassword123!",
                    request=None,
                )

        self.admin_user.refresh_from_db()
        self.assertTrue(self.admin_user.check_password("StrongAdminPassword123!"))
        self.assertFalse(self.admin_user.check_password("NewStrongPassword123!"))
        self.assertTrue(Token.objects.filter(pk=old_token.pk).exists())

    def test_login_and_logout_audit_failures_roll_back_token_mutations(self):
        from apps.accounts.services import login_user, logout_user

        existing_token = Token.objects.create(user=self.admin_user)

        with patch("apps.accounts.services.log_audit", side_effect=RuntimeError("Login audit error")):
            with self.assertRaises(RuntimeError):
                login_user(
                    email=self.admin_user.email,
                    password="StrongAdminPassword123!",
                    request=None,
                )

        # Previous token must still exist, and no replacement token committed
        self.assertTrue(Token.objects.filter(pk=existing_token.pk).exists())
        self.assertEqual(Token.objects.filter(user=self.admin_user).count(), 1)

        with patch("apps.accounts.services.log_audit", side_effect=RuntimeError("Logout audit error")):
            with self.assertRaises(RuntimeError):
                logout_user(user=self.admin_user, request=None)

        # Token deletion rolled back cleanly
        self.assertTrue(Token.objects.filter(pk=existing_token.pk).exists())

    def test_direct_service_password_email_and_role_validation(self):
        from apps.accounts.services import (
            PasswordResetError,
            PrivilegeEscalationError,
            UserManagementError,
            confirm_password_reset,
            create_user_account,
            update_user_account,
        )

        uid = urlsafe_base64_encode(force_bytes(self.admin_user.pk))
        reset_token = default_token_generator.make_token(self.admin_user)

        for bad_pw in ("", "123", "12345678", None):
            with self.assertRaises(PasswordResetError):
                confirm_password_reset(
                    uid=uid,
                    token=reset_token,
                    new_password=bad_pw,
                    request=None,
                )

        self.admin_user.refresh_from_db()
        self.assertTrue(self.admin_user.check_password("StrongAdminPassword123!"))

        # Unsupported role & invalid email rejected on create_user_account / update_user_account
        with self.assertRaises(UserManagementError):
            create_user_account(
                actor=self.founder,
                validated_data={
                    "email": "valid.rolecheck@accounts.test",
                    "password": "StrongPassword123!",
                    "role": "superadmin",
                },
            )
        with self.assertRaises(PrivilegeEscalationError):
            create_user_account(
                actor=self.founder,
                validated_data={
                    "email": "cf@accounts.test",
                    "password": "StrongPassword123!",
                    "role": UserRole.CO_FOUNDER,
                },
            )
        for bad_email in ("", "not-an-email", None):
            with self.assertRaises(UserManagementError):
                create_user_account(
                    actor=self.founder,
                    validated_data={
                        "email": bad_email,
                        "password": "StrongPassword123!",
                        "role": UserRole.ADMIN,
                    },
                )
        with self.assertRaises(UserManagementError):
            create_user_account(
                actor=self.founder,
                validated_data={
                    "email": "weakpw@accounts.test",
                    "password": "123",
                    "role": UserRole.ADMIN,
                },
            )
        with self.assertRaises(UserManagementError):
            update_user_account(
                actor=self.founder,
                target_user=self.admin_user,
                validated_data={"email": "bad-email"},
            )
        with self.assertRaises(UserManagementError):
            update_user_account(
                actor=self.founder,
                target_user=self.admin_user,
                validated_data={"password": "123"},
            )

    def test_client_account_creation_and_activation_reject_missing_or_deleted_clients(self):
        from apps.accounts.services import (
            ClientLinkingError,
            activate_user_account,
            create_user_account,
            update_user_account,
        )

        # Create rejected for soft-deleted client (including stale in-memory copy with is_deleted=False)
        stale_client = Client(
            pk=self.deleted_client.pk,
            name=self.deleted_client.name,
            is_deleted=False,
        )
        with self.assertRaises(ClientLinkingError):
            create_user_account(
                actor=self.founder,
                validated_data={
                    "email": "stale.client@accounts.test",
                    "password": "StrongPassword123!",
                    "role": UserRole.CLIENT,
                    "client": stale_client,
                },
            )
        with self.assertRaises(ClientLinkingError):
            create_user_account(
                actor=self.founder,
                validated_data={
                    "email": "missing.client@accounts.test",
                    "password": "StrongPassword123!",
                    "role": UserRole.CLIENT,
                    "client": Client(pk=999999, name="Missing", is_deleted=False),
                },
            )

        # Create valid client user, then soft-delete its client and test activation/reactivation guards
        client_user = create_user_account(
            actor=self.founder,
            validated_data={
                "email": "portal.client@accounts.test",
                "password": "StrongPassword123!",
                "role": UserRole.CLIENT,
                "client": self.active_client,
            },
        )
        client_user.is_active = False
        client_user.save(update_fields=["is_active"])
        self.active_client.is_deleted = True
        self.active_client.save(update_fields=["is_deleted"])

        with self.assertRaises(ClientLinkingError):
            activate_user_account(actor=self.founder, target_user=client_user)
        with self.assertRaises(ClientLinkingError):
            update_user_account(
                actor=self.founder,
                target_user=client_user,
                validated_data={"is_active": True},
            )

        client_user.refresh_from_db()
        self.assertFalse(client_user.is_active)

    def test_update_user_account_deactivation_revokes_tokens_and_rolls_back_on_audit_failure(self):
        from apps.accounts.services import update_user_account

        token = Token.objects.create(user=self.admin_user)

        # Unrelated update must NOT revoke tokens
        update_user_account(
            actor=self.founder,
            target_user=self.admin_user,
            validated_data={"first_name": "UpdatedName"},
        )
        self.assertTrue(Token.objects.filter(pk=token.pk).exists())

        # Audit failure during deactivation via update_user_account rolls back both is_active and token deletion
        with patch("apps.accounts.services.log_audit", side_effect=RuntimeError("Deactivate audit error")):
            with self.assertRaises(RuntimeError):
                update_user_account(
                    actor=self.founder,
                    target_user=self.admin_user,
                    validated_data={"is_active": False},
                )

        self.admin_user.refresh_from_db()
        self.assertTrue(self.admin_user.is_active)
        self.assertTrue(Token.objects.filter(pk=token.pk).exists())

        # Successful deactivation revokes token and creates DEACTIVATE + ADMIN_STATUS_CHANGED audits
        update_user_account(
            actor=self.founder,
            target_user=self.admin_user,
            validated_data={"is_active": False},
        )
        self.admin_user.refresh_from_db()
        self.assertFalse(self.admin_user.is_active)
        self.assertFalse(Token.objects.filter(user=self.admin_user).exists())
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="User",
                entity_id=str(self.admin_user.pk),
                action="DEACTIVATE",
            ).exists()
        )
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="User",
                entity_id=str(self.admin_user.pk),
                action="ADMIN_STATUS_CHANGED",
            ).exists()
        )

    def test_missing_and_stale_user_lifecycle_guards(self):
        from apps.accounts.services import (
            FounderProtectionError,
            UserManagementError,
            activate_user_account,
            deactivate_user_account,
            permanent_delete_user_account,
            update_user_account,
        )

        # None and unsaved targets fail consistently with UserManagementError
        for fn in (activate_user_account, deactivate_user_account, permanent_delete_user_account):
            with self.assertRaises(UserManagementError):
                fn(actor=self.founder, target_user=None)
            with self.assertRaises(UserManagementError):
                fn(actor=self.founder, target_user=User(email="unsaved@accounts.test"))
        with self.assertRaises(UserManagementError):
            update_user_account(actor=self.founder, target_user=None, validated_data={"first_name": "X"})

        # Stale deactivated instance: DB has is_active=True, stale instance thinks is_active=False
        stale_inactive = User.objects.get(pk=self.admin_user.pk)
        stale_inactive.is_active = False  # stale in-memory state only
        tok = Token.objects.create(user=self.admin_user)

        deactivated = deactivate_user_account(actor=self.founder, target_user=stale_inactive)
        self.assertFalse(deactivated.is_active)
        self.assertFalse(Token.objects.filter(pk=tok.pk).exists())
        self.assertEqual(
            AuditLog.objects.filter(entity_type="User", entity_id=str(self.admin_user.pk), action="DEACTIVATE").count(),
            1,
        )

        # Stale instance claiming role=ADMIN for a user actually changed to FOUNDER in DB still blocked
        disposable = User.objects.create_user(
            email="disposable.l7m3@accounts.test",
            password="StrongPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
        )
        stale_disposable = User.objects.get(pk=disposable.pk)
        Token.objects.create(user=disposable)

        # Deactivate rollback on audit error
        with patch("apps.accounts.services.log_audit", side_effect=RuntimeError("Deactivate fail")):
            with self.assertRaises(RuntimeError):
                deactivate_user_account(actor=self.founder, target_user=disposable)
        disposable.refresh_from_db()
        self.assertTrue(disposable.is_active)
        self.assertEqual(Token.objects.filter(user=disposable).count(), 1)

        # Permanent delete succeeds once; second call with stale reference raises UserManagementError without duplicate logs
        permanent_delete_user_account(actor=self.founder, target_user=disposable)
        before_perm_logs = AuditLog.objects.filter(
            entity_type="User",
            entity_id=str(stale_disposable.pk),
            action="PERMANENT_DELETE",
        ).count()
        with self.assertRaises(UserManagementError):
            permanent_delete_user_account(actor=self.founder, target_user=stale_disposable)
        with self.assertRaises(UserManagementError):
            activate_user_account(actor=self.founder, target_user=stale_disposable)
        with self.assertRaises(UserManagementError):
            deactivate_user_account(actor=self.founder, target_user=stale_disposable)
        self.assertEqual(
            AuditLog.objects.filter(
                entity_type="User",
                entity_id=str(stale_disposable.pk),
                action="PERMANENT_DELETE",
            ).count(),
            before_perm_logs,
        )

        # Stale target_user pretending to be ADMIN when DB row is actually a Founder still enforces FounderProtectionError
        fake_stale_founder = User(pk=self.founder.pk, email=self.founder.email, role=UserRole.ADMIN, is_active=True)
        other_founder = User.objects.create_superuser(
            email="founder2.l7m3@accounts.test",
            password="StrongFounderPassword123!",
            role=UserRole.FOUNDER,
        )
        with self.assertRaises(FounderProtectionError):
            deactivate_user_account(actor=other_founder, target_user=fake_stale_founder)

