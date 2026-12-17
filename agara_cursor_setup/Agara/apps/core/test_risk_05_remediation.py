import os
import subprocess
import sys

from django.conf import settings
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.response import Response
from rest_framework.test import APITestCase, APIRequestFactory
from rest_framework.views import APIView

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.clients.models import Client
from apps.core.permissions import CANONICAL_PERMISSIONS


class _BareDefaultPermissionView(APIView):
    """Minimal APIView with no explicit permission_classes to verify global DRF default."""

    def get(self, request):
        return Response({"ok": True})


class Risk05AccessAndSettingsTests(APITestCase):
    """Comprehensive regression tests for RISK-05 OpenAPI, API root, DRF defaults, and DEBUG config."""

    def setUp(self):
        self.founder = User.objects.create_user(
            email="risk05.founder@studio.test",
            password="StrongPass123!",
            role=UserRole.FOUNDER,
            is_staff=True,
            is_superuser=True,
        )
        self.inactive_founder = User.objects.create_user(
            email="risk05.inactive.founder@studio.test",
            password="StrongPass123!",
            role=UserRole.FOUNDER,
            is_staff=True,
            is_active=False,
        )
        # Even a maximally permitted Admin must NOT be allowed to retrieve OpenAPI docs/schema.
        self.full_admin = User.objects.create_user(
            email="risk05.admin@studio.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={perm: True for perm in CANONICAL_PERMISSIONS},
        )
        self.crm_client = Client.objects.create(
            name="Risk05 Client Corp",
            email="risk05.clientcorp@test.local",
        )
        self.client_user = User.objects.create_user(
            email="risk05.client@studio.test",
            password="StrongPass123!",
            role=UserRole.CLIENT,
            client=self.crm_client,
        )

        self.founder_token = Token.objects.create(user=self.founder).key
        self.inactive_founder_token = Token.objects.create(user=self.inactive_founder).key
        self.admin_token = Token.objects.create(user=self.full_admin).key
        self.client_token = Token.objects.create(user=self.client_user).key

    def _auth_headers(self, token_key):
        return {"HTTP_AUTHORIZATION": f"Token {token_key}"}

    # ------------------------------------------------------------------
    # 1. OpenAPI schema, Swagger UI, ReDoc, and shortcut redirect routes
    # ------------------------------------------------------------------

    def test_schema_docs_redoc_and_redirects_deny_anonymous(self):
        for url in (
            "/api/schema/",
            "/api/schema/?format=json",
            "/api/docs/",
            "/api/redoc/",
            "/swagger/",
            "/docs/",
        ):
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_schema_docs_redoc_and_redirects_deny_client_and_admin(self):
        for role_label, token in (("client", self.client_token), ("admin", self.admin_token)):
            for url in (
                "/api/schema/",
                "/api/schema/?format=json",
                "/api/docs/",
                "/api/redoc/",
                "/swagger/",
                "/docs/",
            ):
                with self.subTest(role=role_label, url=url):
                    resp = self.client.get(url, **self._auth_headers(token))
                    self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_inactive_founder_denied_schema_and_docs(self):
        for url in (
            "/api/schema/",
            "/api/docs/",
            "/api/redoc/",
            "/swagger/",
            "/docs/",
        ):
            with self.subTest(url=url):
                resp = self.client.get(url, **self._auth_headers(self.inactive_founder_token))
                self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_active_founder_allowed_schema_docs_redoc_and_redirects(self):
        headers = self._auth_headers(self.founder_token)

        schema_yaml = self.client.get("/api/schema/", **headers)
        self.assertEqual(schema_yaml.status_code, status.HTTP_200_OK)

        schema_json = self.client.get("/api/schema/?format=json", **headers)
        self.assertEqual(schema_json.status_code, status.HTTP_200_OK)
        payload = schema_json.json()
        self.assertIn("paths", payload)
        self.assertGreater(len(payload["paths"]), 50)

        docs_resp = self.client.get("/api/docs/", **headers)
        self.assertEqual(docs_resp.status_code, status.HTTP_200_OK)

        redoc_resp = self.client.get("/api/redoc/", **headers)
        self.assertEqual(redoc_resp.status_code, status.HTTP_200_OK)

        for shortcut in ("/swagger/", "/docs/"):
            with self.subTest(shortcut=shortcut):
                redirect_resp = self.client.get(shortcut, **headers)
                self.assertEqual(redirect_resp.status_code, status.HTTP_302_FOUND)
                self.assertEqual(redirect_resp["Location"], "/api/docs/")

                followed = self.client.get(shortcut, follow=True, **headers)
                self.assertEqual(followed.status_code, status.HTTP_200_OK)

    def test_serve_public_schema_generation_has_no_auditlog_side_effects(self):
        """
        Founder schema generation with SERVE_PUBLIC=True must NOT invoke per-view
        mock permission checks or write ACCESS_DENIED AuditLog records.
        """
        self.assertEqual(
            settings.SPECTACULAR_SETTINGS.get("SERVE_PERMISSIONS"),
            [
                "rest_framework.permissions.IsAuthenticated",
                "apps.core.permissions.IsFounderUser",
            ],
        )
        self.assertIs(settings.SPECTACULAR_SETTINGS.get("SERVE_PUBLIC"), True)

        before_count = AuditLog.objects.count()
        resp = self.client.get("/api/schema/?format=json", **self._auth_headers(self.founder_token))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(AuditLog.objects.count(), before_count)

    # ------------------------------------------------------------------
    # 2. /api/ root endpoint access policy
    # ------------------------------------------------------------------

    def test_api_root_requires_authentication(self):
        anon_resp = self.client.get("/api/")
        self.assertEqual(anon_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        inactive_resp = self.client.get("/api/", **self._auth_headers(self.inactive_founder_token))
        self.assertEqual(inactive_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        for role_label, token in (
            ("client", self.client_token),
            ("admin", self.admin_token),
            ("founder", self.founder_token),
        ):
            with self.subTest(role=role_label):
                resp = self.client.get("/api/", **self._auth_headers(token))
                self.assertEqual(resp.status_code, status.HTTP_200_OK)
                self.assertEqual(resp.json(), {"name": "Agara Architect API", "status": "ok"})

    # ------------------------------------------------------------------
    # 3. Global DRF DEFAULT_PERMISSION_CLASSES fail-closed behavior
    # ------------------------------------------------------------------

    def test_global_default_permission_class_is_is_authenticated(self):
        self.assertEqual(
            settings.REST_FRAMEWORK.get("DEFAULT_PERMISSION_CLASSES"),
            ["rest_framework.permissions.IsAuthenticated"],
        )

        factory = APIRequestFactory()
        view = _BareDefaultPermissionView.as_view()

        anon_req = factory.get("/api/_bare/")
        anon_resp = view(anon_req)
        self.assertEqual(anon_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        authed_req = factory.get("/api/_bare/", **self._auth_headers(self.client_token))
        authed_resp = view(authed_req)
        self.assertEqual(authed_resp.status_code, status.HTTP_200_OK)

    # ------------------------------------------------------------------
    # 4. Intentionally public auth routes vs protected domain routes
    # ------------------------------------------------------------------

    def test_public_auth_endpoints_remain_accessible_without_token(self):
        login_url = reverse("auth-login")
        reset_req_url = reverse("auth-password-reset")
        reset_confirm_url = reverse("auth-password-reset-confirm")

        # Valid login without token returns 200 and token
        login_ok = self.client.post(
            login_url,
            {"email": self.client_user.email, "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(login_ok.status_code, status.HTTP_200_OK)
        self.assertTrue(login_ok.json().get("success"))
        self.assertTrue(login_ok.json().get("token"))

        # Wrong password returns 401 from login_user(), not DRF missing-auth block
        login_bad = self.client.post(
            login_url,
            {"email": self.client_user.email, "password": "WrongPassword!"},
            format="json",
        )
        self.assertEqual(login_bad.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(login_bad.json().get("message"), "Invalid email or password.")

        # Password reset request remains AllowAny
        reset_req = self.client.post(
            reset_req_url,
            {"email": self.client_user.email},
            format="json",
        )
        self.assertEqual(reset_req.status_code, status.HTTP_200_OK)

        # Password reset confirm remains AllowAny (reaches validation -> 400, not 401)
        reset_confirm = self.client.post(
            reset_confirm_url,
            {"uid": "invalid", "token": "invalid", "new_password": "NewStrongPass123!"},
            format="json",
        )
        self.assertEqual(reset_confirm.status_code, status.HTTP_400_BAD_REQUEST)

    def test_protected_domain_endpoints_remain_protected(self):
        # Studio-only GET endpoints reject anonymous (401) and Client (403), allow Founder (200).
        for url in ("/api/clients/", "/api/settings/", "/api/users/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)
                self.assertEqual(
                    self.client.get(url, **self._auth_headers(self.client_token)).status_code,
                    status.HTTP_403_FORBIDDEN,
                )
                self.assertEqual(
                    self.client.get(url, **self._auth_headers(self.founder_token)).status_code,
                    status.HTTP_200_OK,
                )

        # Client-scoped list endpoint /api/projects/ rejects anonymous (401) and denies Client POST (403).
        self.assertEqual(self.client.get("/api/projects/").status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.post("/api/projects/", {}, format="json", **self._auth_headers(self.client_token)).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Full-permission Admin can view user directory (users.view) but cannot create users (Founder-only).
        self.assertEqual(
            self.client.get("/api/users/", **self._auth_headers(self.admin_token)).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post("/api/users/", {}, format="json", **self._auth_headers(self.admin_token)).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    # ------------------------------------------------------------------
    # 5. Environment-driven DEBUG & DEV_AUTH_BYPASS safeguards
    # ------------------------------------------------------------------

    def test_debug_defaults_false_and_respects_env_overrides(self):
        base_env = {k: v for k, v in os.environ.items() if k not in ("DJANGO_DEBUG", "DEBUG")}
        cmd = [
            sys.executable,
            "-c",
            "import config.settings as s; print('DEBUG=' + str(s.DEBUG) + ';BYPASS=' + str(s.DEV_AUTH_BYPASS))",
        ]

        default_res = subprocess.run(
            cmd, cwd=str(settings.BASE_DIR), env=base_env, capture_output=True, text=True, check=True
        )
        self.assertIn("DEBUG=False;BYPASS=False", default_res.stdout.strip())

        django_debug_env = dict(base_env, DJANGO_DEBUG="True")
        dev_res = subprocess.run(
            cmd, cwd=str(settings.BASE_DIR), env=django_debug_env, capture_output=True, text=True, check=True
        )
        self.assertIn("DEBUG=True;BYPASS=False", dev_res.stdout.strip())

        plain_debug_env = dict(base_env, DEBUG="True")
        plain_res = subprocess.run(
            cmd, cwd=str(settings.BASE_DIR), env=plain_debug_env, capture_output=True, text=True, check=True
        )
        self.assertIn("DEBUG=True;BYPASS=False", plain_res.stdout.strip())

    @override_settings(DEV_AUTH_BYPASS=True, DEBUG=False)
    def test_dev_auth_bypass_remains_disabled_when_debug_is_false(self):
        self.assertEqual(self.client.get("/api/").status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get("/api/schema/").status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get("/api/projects/").status_code, status.HTTP_401_UNAUTHORIZED)

    @override_settings(DEV_AUTH_BYPASS=True, DEBUG=True)
    def test_dev_auth_bypass_does_not_bypass_client_or_admin_for_founder_docs(self):
        """
        Explicit Client tokens are never elevated under DEV_AUTH_BYPASS=True/DEBUG=True.
        And when the fallback active staff account is an Admin (not a Founder),
        Founder-only schema/docs routes still deny unauthenticated bypass requests with 403.
        """
        resp_client = self.client.get("/api/schema/", **self._auth_headers(self.client_token))
        self.assertEqual(resp_client.status_code, status.HTTP_403_FORBIDDEN)

        self.founder.is_active = False
        self.founder.save(update_fields=["is_active"])
        resp_admin_bypass = self.client.get("/api/schema/")
        self.assertEqual(resp_admin_bypass.status_code, status.HTTP_403_FORBIDDEN)
