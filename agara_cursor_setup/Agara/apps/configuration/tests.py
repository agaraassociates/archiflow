from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.configuration.models import COMPANY_SETTINGS_PK, CompanySettings
from apps.clients.services import create_client


class CompanySettingsAPITestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@settings.test",
            password="test-admin-password-not-in-source",
            restrictions={"settings.view": True, "settings.update": True},
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}
        self.settings_url = reverse("settings")

    def _create_settings(self, **kwargs):
        defaults = {
            "name": "Agara Associates",
            "email": "contact@agaraassociates.com",
            "phone": "+91 98200 45678",
        }
        defaults.update(kwargs)
        settings = CompanySettings(**defaults)
        settings.save()
        return settings

    def test_get_settings_with_existing_singleton(self):
        settings = self._create_settings()

        response = self.client.get(self.settings_url, **self.auth_header)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertIn("settings", response.data)
        self.assertEqual(response.data["settings"], response.data["data"])
        self.assertEqual(response.data["data"]["id"], settings.pk)
        self.assertEqual(response.data["data"]["name"], "Agara Associates")
        self.assertEqual(response.data["data"]["email"], "contact@agaraassociates.com")
        self.assertEqual(response.data["data"]["phone"], "+91 98200 45678")
        self.assertIn("createdAt", response.data["data"])
        self.assertIn("updatedAt", response.data["data"])
        self.assertNotIn("created_at", response.data["data"])
        self.assertNotIn("updated_at", response.data["data"])

    def test_get_settings_when_singleton_does_not_yet_exist(self):
        self.assertFalse(CompanySettings.objects.exists())

        response = self.client.get(self.settings_url, **self.auth_header)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertIn("settings", response.data)
        self.assertEqual(response.data["settings"], response.data["data"])
        self.assertEqual(response.data["data"]["id"], COMPANY_SETTINGS_PK)
        self.assertEqual(response.data["data"]["name"], "")
        self.assertEqual(response.data["data"]["email"], "")
        self.assertEqual(response.data["data"]["phone"], "")
        self.assertIn("createdAt", response.data["data"])
        self.assertIn("updatedAt", response.data["data"])
        self.assertEqual(CompanySettings.objects.count(), 1)

    def test_patch_name(self):
        self._create_settings(name="Old Name")

        response = self.client.patch(
            self.settings_url,
            {"name": "New Studio Name"},
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("settings", response.data)
        self.assertEqual(response.data["settings"], response.data["data"])
        self.assertEqual(response.data["data"]["name"], "New Studio Name")
        self.assertEqual(response.data["settings"]["name"], "New Studio Name")
        settings = CompanySettings.objects.get(pk=COMPANY_SETTINGS_PK)
        self.assertEqual(settings.name, "New Studio Name")

    def test_patch_email(self):
        self._create_settings(email="old@example.com")

        response = self.client.patch(
            self.settings_url,
            {"email": "new@example.com"},
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["email"], "new@example.com")

    def test_patch_phone(self):
        self._create_settings(phone="+91 11111 11111")

        response = self.client.patch(
            self.settings_url,
            {"phone": "+91 99999 99999"},
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["phone"], "+91 99999 99999")

    def test_partial_patch(self):
        self._create_settings(
            name="Agara Associates",
            email="contact@agaraassociates.com",
            phone="+91 98200 45678",
        )

        response = self.client.patch(
            self.settings_url,
            {"phone": "+91 90000 00000"},
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("settings", response.data)
        self.assertEqual(response.data["settings"], response.data["data"])
        settings = CompanySettings.objects.get(pk=COMPANY_SETTINGS_PK)
        self.assertEqual(settings.name, "Agara Associates")
        self.assertEqual(settings.email, "contact@agaraassociates.com")
        self.assertEqual(settings.phone, "+91 90000 00000")

    def test_blank_name_rejected(self):
        self._create_settings(name="Agara Associates")

        response = self.client.patch(
            self.settings_url,
            {"name": "   "},
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("name", response.data["errors"])

    def test_invalid_email_rejected(self):
        self._create_settings()

        response = self.client.patch(
            self.settings_url,
            {"email": "not-an-email"},
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("email", response.data["errors"])

    def test_unknown_field_rejected(self):
        self._create_settings()

        response = self.client.patch(
            self.settings_url,
            {"logo_url": "https://example.com/logo.png"},
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("logo_url", response.data["errors"])

    def test_singleton_cannot_create_duplicate_settings(self):
        self._create_settings(name="First Record")

        duplicate = CompanySettings(name="Second Record", email="second@example.com")
        duplicate.save()

        self.assertEqual(CompanySettings.objects.count(), 1)
        settings = CompanySettings.objects.get(pk=COMPANY_SETTINGS_PK)
        self.assertEqual(settings.name, "Second Record")
        self.assertEqual(settings.email, "second@example.com")

    def test_unauthenticated_access_rejected(self):
        self._create_settings()

        get_response = self.client.get(self.settings_url)
        patch_response = self.client.patch(
            self.settings_url,
            {"name": "Blocked"},
            format="json",
        )

        self.assertEqual(get_response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(patch_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_non_admin_access_rejected(self):
        self._create_settings()
        regular_user = User.objects.create_user(
            email="user@settings.test",
            password="test-user-password-not-in-source",
        )
        token = Token.objects.create(user=regular_user)

        get_response = self.client.get(
            self.settings_url,
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        patch_response = self.client.patch(
            self.settings_url,
            {"name": "Blocked"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )

        self.assertEqual(get_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(patch_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_access_allowed(self):
        self._create_settings()

        response = self.client.get(self.settings_url, **self.auth_header)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])

    def test_settings_update_creates_audit_log(self):
        self._create_settings(name="Before Audit")

        response = self.client.patch(
            self.settings_url,
            {"name": "After Audit"},
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        audit_log = AuditLog.objects.get(
            entity_type="CompanySettings",
            entity_id=str(COMPANY_SETTINGS_PK),
            action=AuditAction.UPDATE,
        )
        self.assertEqual(audit_log.user_id, self.admin.pk)

    def test_audit_old_and_new_values_are_correct(self):
        self._create_settings(
            name="Agara Associates",
            email="old@example.com",
            phone="+91 98200 45678",
        )

        self.client.patch(
            self.settings_url,
            {"email": "new@example.com", "phone": "+91 90000 00000"},
            format="json",
            **self.auth_header,
        )

        audit_log = AuditLog.objects.get(
            entity_type="CompanySettings",
            entity_id=str(COMPANY_SETTINGS_PK),
            action=AuditAction.UPDATE,
        )
        self.assertEqual(
            audit_log.old_value,
            {
                "id": COMPANY_SETTINGS_PK,
                "name": "Agara Associates",
                "email": "old@example.com",
                "phone": "+91 98200 45678",
            },
        )
        self.assertEqual(
            audit_log.new_value,
            {
                "id": COMPANY_SETTINGS_PK,
                "name": "Agara Associates",
                "email": "new@example.com",
                "phone": "+91 90000 00000",
            },
        )

    def test_no_sensitive_credentials_stored_in_audit_log(self):
        self._create_settings(name="Agara Associates")

        self.client.patch(
            self.settings_url,
            {"name": "Updated Studio"},
            format="json",
            **self.auth_header,
        )

        audit_log = AuditLog.objects.get(
            entity_type="CompanySettings",
            entity_id=str(COMPANY_SETTINGS_PK),
            action=AuditAction.UPDATE,
        )

        for payload in (audit_log.old_value, audit_log.new_value):
            self.assertNotIn("password", payload)
            self.assertNotIn("token", payload)
            self.assertNotIn("secret", payload)
            self.assertNotIn("api_key", payload)
            self.assertNotIn("authorization", payload)
            self.assertEqual(set(payload.keys()), {"id", "name", "email", "phone"})


class CompanySettingsAdminPermissionMatrixTests(APITestCase):
    """M5 Category B HTTP Admin permission matrix tests for /api/settings/ cross-denials and PUT/HEAD/OPTIONS."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.cfg.m5@settings.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_view_only = User.objects.create_superuser(
            email="view.cfg.m5@settings.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"settings.view": True},
        )
        self.admin_update_only = User.objects.create_superuser(
            email="update.cfg.m5@settings.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"settings.update": True},
        )
        self.admin_empty = User.objects.create_superuser(
            email="empty.cfg.m5@settings.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.client_record = create_client(user=self.founder, validated_data={"name": "Cfg M5 Client"}, request=None)
        self.client_user = User.objects.create_user(
            email="client.cfg.m5@settings.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
        )
        self.url = reverse("settings")
        CompanySettings.objects.update_or_create(
            pk=COMPANY_SETTINGS_PK,
            defaults={"name": "Initial Studio", "email": "studio@example.com", "phone": "1234567890"},
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_settings_cross_permission_and_method_matrix(self):
        # settings.view-only: GET/HEAD/OPTIONS -> 200; PATCH/PUT -> 403
        for safe_method in ("get", "head", "options"):
            self.assertEqual(getattr(self.client, safe_method)(self.url, **self._auth(self.admin_view_only)).status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.patch(self.url, {"name": "Blocked"}, format="json", **self._auth(self.admin_view_only)).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.put(self.url, {"name": "Blocked"}, format="json", **self._auth(self.admin_view_only)).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # settings.update-only: GET/HEAD/OPTIONS -> 403; PATCH -> 200; PUT -> 405
        for safe_method in ("get", "head", "options"):
            self.assertEqual(getattr(self.client, safe_method)(self.url, **self._auth(self.admin_update_only)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.patch(self.url, {"name": "Updated Studio M5"}, format="json", **self._auth(self.admin_update_only)).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.put(self.url, {"name": "Put Method"}, format="json", **self._auth(self.admin_update_only)).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

        # Empty Admin & Client denied PATCH/PUT/GET
        for denied in (self.admin_empty, self.client_user):
            self.assertEqual(self.client.get(self.url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.patch(self.url, {"name": "Denied"}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.put(self.url, {"name": "Denied"}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)


class CompanySettingsServiceL7M1Tests(APITestCase):
    """L7-M1 regression tests for update_company_settings atomicity and direct-service validation."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.cfg.l7m1@settings.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        CompanySettings.objects.update_or_create(
            pk=COMPANY_SETTINGS_PK,
            defaults={"name": "Agara Studio", "email": "hello@agara.test", "phone": "+91 90000 11111"},
        )

    def test_update_company_settings_rolls_back_on_audit_failure(self):
        from unittest.mock import patch

        from apps.configuration.services import update_company_settings

        audit_before = AuditLog.objects.count()
        with patch("apps.configuration.services.log_update", side_effect=RuntimeError("Settings audit failed")):
            with self.assertRaises(RuntimeError):
                update_company_settings(
                    user=self.founder,
                    validated_data={"name": "Uncommitted Studio", "email": "fail@agara.test"},
                )

        settings = CompanySettings.objects.get(pk=COMPANY_SETTINGS_PK)
        self.assertEqual(settings.name, "Agara Studio")
        self.assertEqual(settings.email, "hello@agara.test")
        self.assertEqual(AuditLog.objects.count(), audit_before)

    def test_update_company_settings_direct_service_validation(self):
        from apps.configuration.services import InvalidCompanySettingsError, update_company_settings

        audit_before = AuditLog.objects.count()

        # Empty payload rejected
        with self.assertRaises(InvalidCompanySettingsError):
            update_company_settings(user=self.founder, validated_data={})

        # Unsupported fields rejected
        for bad_payload in (
            {"unknown_field": "x"},
            {"id": 99},
            {"name": "Valid Name", "extra": "disallowed"},
        ):
            with self.assertRaises(InvalidCompanySettingsError):
                update_company_settings(user=self.founder, validated_data=bad_payload)

        # Blank or non-string name rejected
        for bad_name in ("", "   ", None, 123):
            with self.assertRaises(InvalidCompanySettingsError):
                update_company_settings(user=self.founder, validated_data={"name": bad_name})

        settings = CompanySettings.objects.get(pk=COMPANY_SETTINGS_PK)
        self.assertEqual(settings.name, "Agara Studio")
        self.assertEqual(AuditLog.objects.count(), audit_before)

        # Valid direct call persists normalized fields and emits UPDATE audit
        updated = update_company_settings(
            user=self.founder,
            validated_data={"name": "  Agara Associates Updated  ", "email": "  team@agara.test  "},
        )
        self.assertEqual(updated.name, "Agara Associates Updated")
        self.assertEqual(updated.email, "team@agara.test")
        self.assertEqual(updated.phone, "+91 90000 11111")
        latest = AuditLog.objects.filter(entity_type="CompanySettings", action=AuditAction.UPDATE).order_by("-id").first()
        self.assertIsNotNone(latest)
        self.assertEqual(latest.old_value["name"], "Agara Studio")
        self.assertEqual(latest.new_value["name"], "Agara Associates Updated")
