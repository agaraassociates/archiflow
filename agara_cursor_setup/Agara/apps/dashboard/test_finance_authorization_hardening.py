from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APITestCase

from apps.accounts.models import UserRole
from apps.boq.services import create_boq, create_boq_item, create_category as create_boq_category, create_floor_area
from apps.clients.services import create_client
from apps.dashboard.constants import ReportType
from apps.dashboard.selectors import (
    get_boq_summary_report,
    get_client_portfolio_report,
    get_dashboard_data,
    get_financial_summary_report,
    get_report_data,
    has_finance_access,
)
from apps.materials.services import (
    create_category as create_material_category,
    create_material,
    create_subcategory,
)
from apps.projects.constants import ProjectStatus
from apps.projects.services import create_invoice, create_payment, create_project


User = get_user_model()


class FinalFinanceAuthorizationHardeningTestCase(APITestCase):
    """Regression suite for strict fail-closed finance authorization in dashboard and reports."""

    def setUp(self):
        User.objects.all().delete()
        self.today = timezone.now().date()
        self.founder = User.objects.create_user(
            email="founder_fin@studio.test",
            password="pass-founder",
            role=UserRole.FOUNDER,
            founder_slot=1,
        )
        self.inactive_founder = User.objects.create_user(
            email="inactive_founder_fin@studio.test",
            password="pass-founder",
            role=UserRole.FOUNDER,
            founder_slot=2,
            is_active=False,
        )
        self.admin_with_finance = User.objects.create_user(
            email="admin_fin@studio.test",
            password="pass-admin",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"dashboard.view": True, "reports.view": True, "reports.export": True, "finance.view": True},
        )
        self.admin_without_finance = User.objects.create_user(
            email="admin_nofin@studio.test",
            password="pass-admin",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"dashboard.view": True, "reports.view": True, "reports.export": True},
        )
        self.admin_legacy_finance = User.objects.create_user(
            email="admin_legacy_fin@studio.test",
            password="pass-admin",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"dashboard.view": True, "reports.view": True, "reports.export": True, "can_manage_finance": True},
        )
        self.inactive_admin_finance = User.objects.create_user(
            email="inactive_admin_fin@studio.test",
            password="pass-admin",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=False,
            restrictions={"dashboard.view": True, "reports.view": True, "finance.view": True},
        )

        self.client_record = create_client(
            user=self.founder,
            validated_data={"name": "Hardening Client"},
            request=None,
        )
        self.project = create_project(
            user=self.founder,
            validated_data={
                "name": "Hardening Project",
                "client": self.client_record,
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )
        self.client_user = User.objects.create_user(
            email="client_fin@studio.test",
            password="pass-client",
            role=UserRole.CLIENT,
            client=self.client_record,
        )

        # Seed BOQ and invoice/payment financial values
        boq = create_boq(user=self.founder, project=self.project, request=None)
        floor_area = create_floor_area(user=self.founder, boq=boq, name="Ground Floor", request=None)
        boq_cat = create_boq_category(user=self.founder, floor_area=floor_area, name="Civil", request=None)
        mat_cat = create_material_category(user=self.founder, name="Cement", request=None)
        mat_sub = create_subcategory(user=self.founder, category=mat_cat, name="OPC", request=None)
        material = create_material(
            user=self.founder,
            validated_data={
                "subcategory": mat_sub,
                "name": "OPC 53",
                "unit": "bag",
                "rate": Decimal("400.00"),
                "supplier": "UltraTech",
            },
            request=None,
        )
        create_boq_item(
            user=self.founder,
            category=boq_cat,
            material=material,
            quantity=Decimal("10.00"),
            unit="bag",
            rate=Decimal("400.00"),
            request=None,
        )
        invoice = create_invoice(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={
                "invoice_number": "INV-HARDEN-1",
                "amount": Decimal("5000.00"),
                "issued_date": self.today,
                "due_date": self.today,
                "status": "paid",
            },
            request=None,
        )
        create_payment(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={
                "invoice": invoice,
                "amount": Decimal("5000.00"),
                "payment_date": self.today,
                "reference": "PAY-HARDEN-1",
            },
            request=None,
        )

        self.auth_founder = self._auth_header(self.founder)
        self.auth_admin_fin = self._auth_header(self.admin_with_finance)
        self.auth_admin_nofin = self._auth_header(self.admin_without_finance)
        self.auth_admin_legacy = self._auth_header(self.admin_legacy_finance)
        self.auth_client = self._auth_header(self.client_user)

    @staticmethod
    def _auth_header(user):
        token = Token.objects.create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_has_finance_access_fail_closed_matrix(self):
        # Missing / anonymous users
        self.assertFalse(has_finance_access(None))
        self.assertFalse(has_finance_access(AnonymousUser()))

        # Founder active vs inactive
        self.assertTrue(has_finance_access(self.founder))
        self.assertFalse(has_finance_access(self.inactive_founder))

        # Admin active with explicit bool True vs inactive
        self.assertTrue(has_finance_access(self.admin_with_finance))
        self.assertFalse(has_finance_access(self.inactive_admin_finance))

        # Admin missing / empty / False / legacy / superuser without finance.view
        self.assertFalse(has_finance_access(self.admin_without_finance))
        self.assertFalse(has_finance_access(self.admin_legacy_finance))

        for bad_restrictions in (
            None,
            {},
            {"finance.view": False},
            {"finance.view": 1},
            {"finance.view": "true"},
            {"finance.view": None},
            [],
            ["finance.view"],
            "finance.view",
            123,
            True,
        ):
            candidate = SimpleNamespace(
                is_authenticated=True,
                is_active=True,
                is_superuser=True,
                role=UserRole.ADMIN,
                restrictions=bad_restrictions,
            )
            self.assertFalse(
                has_finance_access(candidate),
                f"Expected False for admin restrictions={bad_restrictions!r}",
            )

        # Client denied even with spoofed restrictions or superuser flag
        self.assertFalse(has_finance_access(self.client_user))
        spoofed_client = SimpleNamespace(
            is_authenticated=True,
            is_active=True,
            is_superuser=True,
            role=UserRole.CLIENT,
            restrictions={"finance.view": True},
        )
        self.assertFalse(has_finance_access(spoofed_client))

        # Invalid / unsupported / deprecated roles denied even with finance.view=True
        for unsupported_role in (UserRole.CO_FOUNDER, "superadmin", "", None):
            bad_role_user = SimpleNamespace(
                is_authenticated=True,
                is_active=True,
                is_superuser=True,
                role=unsupported_role,
                restrictions={"finance.view": True},
            )
            self.assertFalse(
                has_finance_access(bad_role_user),
                f"Expected False for role={unsupported_role!r}",
            )

    def test_direct_selectors_fail_closed_for_none_and_unauthorized_users(self):
        denied_actors = [
            None,
            AnonymousUser(),
            self.inactive_founder,
            self.inactive_admin_finance,
            self.client_user,
        ]
        for actor in denied_actors:
            with self.assertRaises(PermissionDenied):
                get_dashboard_data(user=actor)
            with self.assertRaises(PermissionDenied):
                get_boq_summary_report(project_id=self.project.pk, user=actor)
            with self.assertRaises(PermissionDenied):
                get_client_portfolio_report(client_id=self.client_record.pk, user=actor)
            with self.assertRaises(PermissionDenied):
                get_financial_summary_report(client_id=self.client_record.pk, user=actor)
            with self.assertRaises(PermissionDenied):
                get_report_data(ReportType.FINANCIAL_SUMMARY, client_id=self.client_record.pk, user=actor)

        # Zero-arg default calls fail closed with PermissionDenied
        with self.assertRaises(PermissionDenied):
            get_dashboard_data()
        with self.assertRaises(PermissionDenied):
            get_boq_summary_report(project_id=self.project.pk)
        with self.assertRaises(PermissionDenied):
            get_client_portfolio_report(client_id=self.client_record.pk)
        with self.assertRaises(PermissionDenied):
            get_financial_summary_report(client_id=self.client_record.pk)

        # Admin with reports.view=True but without finance.view receives scrubbed non-financial payloads
        for actor in (self.admin_without_finance, self.admin_legacy_finance):
            dashboard = get_dashboard_data(user=actor)
            self.assertNotIn("active_boq_value", dashboard)
            self.assertNotIn("revenue", dashboard["kpis"])

            boq_report = get_boq_summary_report(project_id=self.project.pk, user=actor)
            self.assertNotIn("total_boq_value", boq_report["summary"])
            self.assertNotIn("boq_total", boq_report["projects"][0])
            self.assertNotIn("total", boq_report["projects"][0]["categories"][0])

            cp_report = get_client_portfolio_report(client_id=self.client_record.pk, user=actor)
            row = cp_report["clients"][0]
            for key in (
                "invoice_total",
                "expense_total",
                "payment_total",
                "paid_amount",
                "outstanding_amount",
                "overdue_invoice_count",
                "overdue_invoice_amount",
            ):
                self.assertNotIn(key, row)

            with self.assertRaises(PermissionDenied):
                get_financial_summary_report(client_id=self.client_record.pk, user=actor)
            with self.assertRaises(PermissionDenied):
                get_report_data(ReportType.FINANCIAL_SUMMARY, client_id=self.client_record.pk, user=actor)

        # Authorized Founder & Admin with finance.view=True receive full finance values
        for actor in (self.founder, self.admin_with_finance):
            dashboard = get_dashboard_data(user=actor)
            self.assertEqual(dashboard["active_boq_value"], Decimal("4000.00"))
            self.assertEqual(dashboard["kpis"]["revenue"], Decimal("5000.00"))

            boq_report = get_boq_summary_report(project_id=self.project.pk, user=actor)
            self.assertEqual(boq_report["summary"]["total_boq_value"], Decimal("4000.00"))
            self.assertEqual(boq_report["projects"][0]["boq_total"], Decimal("4000.00"))

            cp_report = get_client_portfolio_report(client_id=self.client_record.pk, user=actor)
            self.assertEqual(cp_report["clients"][0]["invoice_total"], Decimal("5000.00"))

            fin_report = get_financial_summary_report(client_id=self.client_record.pk, user=actor)
            self.assertEqual(fin_report["summary"]["invoice_total"], Decimal("5000.00"))

    @override_settings(REPORTLAB_ENABLED=True, CLOUDINARY_ENABLED=True)
    def test_api_endpoints_enforce_finance_view_and_fail_closed(self):
        # Dashboard HTTP
        self.assertEqual(self.client.get("/api/dashboard/").status_code, status.HTTP_401_UNAUTHORIZED)
        for denied_fin_auth in (self.auth_admin_nofin, self.auth_admin_legacy):
            resp = self.client.get("/api/dashboard/", **denied_fin_auth)
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertNotIn("activeBoqValue", resp.data["data"])
            self.assertNotIn("revenue", resp.data["data"]["kpis"])

        for allowed_fin_auth in (self.auth_founder, self.auth_admin_fin):
            resp = self.client.get("/api/dashboard/", **allowed_fin_auth)
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertEqual(resp.data["data"]["activeBoqValue"], "4000.00")
            self.assertEqual(resp.data["data"]["kpis"]["revenue"], "5000.00")

        # BOQ Summary & Client Portfolio HTTP
        for denied_fin_auth in (self.auth_admin_nofin, self.auth_admin_legacy):
            boq_resp = self.client.get("/api/reports/boq-summary/", **denied_fin_auth)
            self.assertEqual(boq_resp.status_code, status.HTTP_200_OK)
            self.assertNotIn("totalBoqValue", boq_resp.data["data"]["summary"])

            cp_resp = self.client.get("/api/reports/client-portfolio/", **denied_fin_auth)
            self.assertEqual(cp_resp.status_code, status.HTTP_200_OK)
            self.assertNotIn("invoice_total", cp_resp.data["report"]["clients"][0])

        for allowed_fin_auth in (self.auth_founder, self.auth_admin_fin):
            boq_resp = self.client.get("/api/reports/boq-summary/", **allowed_fin_auth)
            self.assertEqual(boq_resp.status_code, status.HTTP_200_OK)
            self.assertIn("totalBoqValue", boq_resp.data["data"]["summary"])

            cp_resp = self.client.get("/api/reports/client-portfolio/", **allowed_fin_auth)
            self.assertEqual(cp_resp.status_code, status.HTTP_200_OK)
            self.assertIn("invoice_total", cp_resp.data["report"]["clients"][0])

        # Financial Summary Report & PDF generation HTTP
        for forbidden_auth in (self.auth_admin_nofin, self.auth_admin_legacy, self.auth_client):
            self.assertEqual(
                self.client.get("/api/reports/financial-summary/", **forbidden_auth).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.post(
                    "/api/reports/financial-summary/generate-pdf/",
                    {"client_id": self.client_record.pk},
                    format="json",
                    **forbidden_auth,
                ).status_code,
                status.HTTP_403_FORBIDDEN,
            )

        with (
            patch("apps.dashboard.services.generate_report_pdf", return_value=BytesIO(b"%PDF-1.4 mock")),
            patch(
                "apps.dashboard.services.upload_pdf_buffer",
                return_value={
                    "cloudinary_public_id": "reports/fin.pdf",
                    "secure_url": "https://res.cloudinary.com/demo/fin.pdf",
                    "resource_type": "raw",
                    "original_filename": "fin.pdf",
                    "file_type": "application/pdf",
                    "file_size": 12,
                },
            ),
        ):
            for allowed_fin_auth in (self.auth_founder, self.auth_admin_fin):
                fin_resp = self.client.get("/api/reports/financial-summary/", **allowed_fin_auth)
                self.assertEqual(fin_resp.status_code, status.HTTP_200_OK)
                self.assertEqual(fin_resp.data["report"]["summary"]["invoice_total"], "5000.00")

                pdf_resp = self.client.post(
                    "/api/reports/financial-summary/generate-pdf/",
                    {"client_id": self.client_record.pk},
                    format="json",
                    **allowed_fin_auth,
                )
                self.assertEqual(pdf_resp.status_code, status.HTTP_201_CREATED)
