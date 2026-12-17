"""
Phase 1 (P0) Authorization Remediation Targeted Regression Suite.

Covers every Phase 1 verification requirement:
1. Removal of `is_superuser` authorization bypass and `createsuperuser` default-deny.
2. Founder mutual protection & self-protection across API, services, and Django Admin.
3. Founder-only permanent deletion across all 13 API routes and underlying services.
4. Admin user-management boundaries (`users.view`, `clients.manage_portal`, zero-perm `{}`).
5. Default-deny on Finance, Settings, Communications, and Activities.
6. Dashboard, Report, and PDF financial field omission when `finance.view` is absent.
"""
from decimal import Decimal
from unittest.mock import patch

from django.contrib import admin as django_admin
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.test import RequestFactory, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import PermissionDenied as DRFPermissionDenied
from rest_framework.test import APITestCase

from apps.accounts.admin import UserAdmin
from apps.accounts.models import User, UserRole
from apps.accounts.services import (
    FounderProtectionError,
    PrivilegeEscalationError,
    activate_user_account,
    create_user_account,
    deactivate_user_account,
    permanent_delete_user_account,
    update_user_account,
)
from apps.audit.models import AuditLog
from apps.boq.services import (
    create_boq,
    create_boq_item,
    create_category as create_boq_category,
    create_floor_area,
    permanent_delete_boq,
    soft_delete_boq,
)
from apps.calendar.constants import CalendarEventType, MilestoneStatus
from apps.calendar.services import (
    create_calendar_event,
    create_project_milestone,
    permanent_delete_calendar_event,
    permanent_delete_project_milestone,
    soft_delete_calendar_event,
    soft_delete_project_milestone,
)
from apps.clients.models import Client
from apps.clients.services import create_client, permanent_delete_client, soft_delete_client
from apps.core.permissions import CANONICAL_PERMISSIONS
from apps.designs.constants import DesignStatus, DesignType
from apps.designs.models import Design
from apps.designs.services import permanent_delete_design
from apps.documents.constants import DocumentStatus, DocumentType
from apps.documents.models import Document
from apps.documents.services import permanent_delete_document
from apps.materials.services import (
    create_category as create_material_category,
    create_material,
    create_subcategory,
    permanent_delete_category,
    permanent_delete_material,
    permanent_delete_subcategory,
    soft_delete_category,
    soft_delete_material,
    soft_delete_subcategory,
)
from apps.projects.constants import ProjectStatus
from apps.projects.services import (
    create_expense,
    create_invoice,
    create_payment,
    create_project,
    permanent_delete_expense,
    permanent_delete_invoice,
    permanent_delete_payment,
    permanent_delete_project,
    restore_expense,
    restore_invoice,
    restore_payment,
    soft_delete_expense,
    soft_delete_invoice,
    soft_delete_payment,
    soft_delete_project,
)
from apps.quotations.services import create_quotation, permanent_delete_quotation, soft_delete_quotation


class Phase1SuperuserAndPermanentDeleteTests(APITestCase):
    def setUp(self):
        User.objects.all().delete()
        self.founder = User.objects.create_user(
            email="founder_p1@studio.test",
            password="pass-founder-1",
            role=UserRole.FOUNDER,
            founder_slot=1,
            is_staff=True,
            is_superuser=True,
        )
        self.founder_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.founder).key}"}

        # Admin created via createsuperuser: must have restrictions={} and NO bypass
        self.superuser_admin = User.objects.create_superuser(
            email="superadmin@studio.test",
            password="pass-super-admin",
        )
        self.superadmin_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.superuser_admin).key}"}

        # Admin with all canonical perms AND is_superuser=True still cannot permanently delete
        all_perms = {perm: True for perm in CANONICAL_PERMISSIONS}
        self.full_super_admin = User.objects.create_user(
            email="fullsuperadmin@studio.test",
            password="pass-full-super",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=True,
            restrictions=all_perms,
        )
        self.full_super_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.full_super_admin).key}"}

        self.client_rec = create_client(user=self.founder, validated_data={"name": "P1 Client"}, request=None)
        self.project = create_project(
            user=self.founder,
            validated_data={"name": "P1 Project", "client": self.client_rec, "status": ProjectStatus.PLANNING},
            request=None,
        )

    def test_createsuperuser_defaults_to_admin_with_empty_restrictions(self):
        self.assertEqual(self.superuser_admin.role, UserRole.ADMIN)
        self.assertTrue(self.superuser_admin.is_superuser)
        self.assertEqual(self.superuser_admin.restrictions, {})

    def test_superuser_admin_with_empty_restrictions_denied_studio_endpoints(self):
        for path in (
            "/api/projects/",
            "/api/clients/",
            "/api/invoices/",
            "/api/expenses/",
            "/api/payments/",
            "/api/boq/",
            "/api/quotations/",
            "/api/materials/",
            "/api/designs/",
            "/api/documents/",
            "/api/calendar/events/",
            "/api/settings/",
            "/api/dashboard/",
            "/api/reports/",
            "/api/users/",
        ):
            resp = self.client.get(path, **self.superadmin_auth)
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN, f"Expected 403 for {path}, got {resp.status_code}")

    def test_all_13_permanent_delete_routes_and_services_are_founder_only(self):
        # Create soft-deleted records across every resource
        deletable_client = create_client(user=self.founder, validated_data={"name": "Del Client"}, request=None)
        soft_delete_client(user=self.founder, client=deletable_client, request=None)

        deletable_project = create_project(
            user=self.founder,
            validated_data={"name": "Del Project", "client": self.client_rec},
            request=None,
        )
        soft_delete_project(user=self.founder, project=deletable_project, request=None)

        inv = create_invoice(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={
                "invoice_number": "INV-P1-1",
                "amount": Decimal("1000.00"),
                "issued_date": timezone.now().date(),
                "due_date": timezone.now().date(),
            },
        )
        soft_delete_invoice(user=self.founder, invoice=inv)

        exp = create_expense(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={
                "description": "Exp P1",
                "amount": Decimal("500.00"),
                "expense_date": timezone.now().date(),
                "category": "Materials",
            },
        )
        soft_delete_expense(user=self.founder, expense=exp)

        pay = create_payment(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={"amount": Decimal("400.00"), "payment_date": timezone.now().date(), "reference": "PAY-P1"},
        )
        soft_delete_payment(user=self.founder, payment=pay)

        boq = create_boq(user=self.founder, project=self.project)
        soft_delete_boq(user=self.founder, boq=boq)

        quote = create_quotation(user=self.founder, project=self.project, title="Q1")
        soft_delete_quotation(user=self.founder, quotation=quote)

        mat_cat = create_material_category(user=self.founder, name="P1 Cat")
        mat_sub = create_subcategory(user=self.founder, category=mat_cat, name="P1 Sub")
        mat = create_material(
            user=self.founder,
            validated_data={"subcategory": mat_sub, "name": "P1 Mat", "unit": "kg", "rate": Decimal("50.00")},
        )
        soft_delete_material(user=self.founder, material=mat)
        # Separate empty category & subcategory for permanent delete checks
        empty_cat = create_material_category(user=self.founder, name="Empty Cat")
        soft_delete_category(user=self.founder, category=empty_cat)
        empty_sub = create_subcategory(user=self.founder, category=mat_cat, name="Empty Sub")
        soft_delete_subcategory(user=self.founder, subcategory=empty_sub)

        design = Design.objects.create(
            project=self.project,
            name="D1",
            design_type=DesignType.FLOOR_PLAN,
            status=DesignStatus.DRAFT,
            version_label="v1",
            cloudinary_public_id="test/d1",
            secure_url="https://example.com/d1.pdf",
            resource_type="raw",
            original_filename="d1.pdf",
            file_type="application/pdf",
            file_size=100,
            uploaded_by=self.founder,
            uploaded_at=timezone.now(),
            is_deleted=True,
            deleted_at=timezone.now(),
        )
        doc = Document.objects.create(
            client=self.client_rec,
            project=self.project,
            name="Doc1",
            document_type=DocumentType.CONTRACT,
            status=DocumentStatus.DEFAULT,
            cloudinary_public_id="test/doc1",
            secure_url="https://example.com/doc1.pdf",
            resource_type="raw",
            original_filename="doc1.pdf",
            file_type="application/pdf",
            file_size=100,
            uploaded_by=self.founder,
            uploaded_at=timezone.now(),
            is_deleted=True,
            deleted_at=timezone.now(),
        )
        cal_event = create_calendar_event(
            user=self.founder,
            validated_data={"project": self.project, "event_type": CalendarEventType.SITE_VISIT, "title": "Cal", "event_date": timezone.now().date()},
        )
        soft_delete_calendar_event(user=self.founder, event=cal_event)
        milestone = create_project_milestone(
            user=self.founder,
            validated_data={"project": self.project, "title": "MS", "milestone_date": timezone.now().date(), "status": MilestoneStatus.UPCOMING},
        )
        soft_delete_project_milestone(user=self.founder, milestone=milestone)

        target_admin = User.objects.create_user(email="target_del@studio.test", password="p", role=UserRole.ADMIN)

        endpoints = [
            f"/api/projects/{deletable_project.pk}/permanent/",
            f"/api/clients/{deletable_client.pk}/permanent/",
            f"/api/invoices/{inv.pk}/permanent/",
            f"/api/expenses/{exp.pk}/permanent/",
            f"/api/payments/{pay.pk}/permanent/",
            f"/api/boq/{boq.pk}/permanent/",
            f"/api/quotations/{quote.pk}/permanent/",
            f"/api/materials/{mat.pk}/permanent/",
            f"/api/materials/categories/{empty_cat.pk}/permanent/",
            f"/api/materials/subcategories/{empty_sub.pk}/permanent/",
            f"/api/designs/{design.pk}/permanent/",
            f"/api/documents/{doc.pk}/permanent/",
            f"/api/users/{target_admin.pk}/",
        ]
        for url in endpoints:
            resp = self.client.delete(url, **self.full_super_auth)
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN, f"is_superuser admin bypassed DELETE {url}")

        # Direct service calls by superuser Admin must all fail
        service_calls = [
            lambda: permanent_delete_project(user=self.full_super_admin, project_id=deletable_project.pk),
            lambda: permanent_delete_client(user=self.full_super_admin, client_id=deletable_client.pk),
            lambda: permanent_delete_invoice(user=self.full_super_admin, invoice_id=inv.pk),
            lambda: permanent_delete_expense(user=self.full_super_admin, expense_id=exp.pk),
            lambda: permanent_delete_payment(user=self.full_super_admin, payment_id=pay.pk),
            lambda: permanent_delete_boq(user=self.full_super_admin, boq_id=boq.pk),
            lambda: permanent_delete_quotation(user=self.full_super_admin, quotation_id=quote.pk),
            lambda: permanent_delete_material(user=self.full_super_admin, material_id=mat.pk),
            lambda: permanent_delete_category(user=self.full_super_admin, category_id=empty_cat.pk),
            lambda: permanent_delete_subcategory(user=self.full_super_admin, subcategory_id=empty_sub.pk),
            lambda: permanent_delete_design(user=self.full_super_admin, design_id=design.pk),
            lambda: permanent_delete_document(user=self.full_super_admin, document_id=doc.pk),
            lambda: permanent_delete_calendar_event(user=self.full_super_admin, event_id=cal_event.pk),
            lambda: permanent_delete_project_milestone(user=self.full_super_admin, milestone_id=milestone.pk),
        ]
        for fn in service_calls:
            with self.assertRaises(DRFPermissionDenied):
                fn()

        with self.assertRaises(PrivilegeEscalationError):
            permanent_delete_user_account(actor=self.full_super_admin, target_user=target_admin)

        # Founder succeeds on all 13 API routes
        with patch("apps.designs.services.delete_file", return_value=True), patch(
            "apps.documents.services.delete_file", return_value=True
        ):
            for url in endpoints:
                resp = self.client.delete(url, **self.founder_auth)
                self.assertEqual(resp.status_code, status.HTTP_200_OK, f"Founder failed DELETE {url}: {resp.data}")


class Phase1FounderAdminProtectionAndBoundariesTests(APITestCase):
    def setUp(self):
        User.objects.all().delete()
        self.founder1 = User.objects.create_user(
            email="f1_p1@studio.test",
            password="p1",
            role=UserRole.FOUNDER,
            founder_slot=1,
            is_staff=True,
            is_superuser=True,
            first_name="F1",
        )
        self.founder2 = User.objects.create_user(
            email="f2_p1@studio.test",
            password="p2",
            role=UserRole.FOUNDER,
            founder_slot=2,
            is_staff=True,
            is_superuser=True,
            first_name="F2",
        )
        self.admin_zero = User.objects.create_user(
            email="admin_zero@studio.test",
            password="pz",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={},
        )
        self.admin_other = User.objects.create_user(
            email="admin_other@studio.test",
            password="po",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"projects.view": True},
        )
        self.crm_client = create_client(user=self.founder1, validated_data={"name": "Portal Client", "email": "pc@studio.test"})
        self.f1_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.founder1).key}"}
        self.az_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.admin_zero).key}"}

    def test_founder_patch_mutual_protection_logs_audit_event(self):
        url = reverse("user-detail", kwargs={"pk": self.founder2.pk})
        resp = self.client.patch(url, {"firstName": "Hacked"}, format="json", **self.f1_auth)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        log = AuditLog.objects.filter(action="FOUNDER_PROTECTION_BLOCKED", entity_id=str(self.founder2.pk)).first()
        self.assertIsNotNone(log)

    def test_founder_cannot_change_own_email_or_slot_via_service_or_api(self):
        with self.assertRaises(FounderProtectionError):
            update_user_account(actor=self.founder1, target_user=self.founder1, validated_data={"email": "newf1@studio.test"})
        with self.assertRaises(FounderProtectionError):
            update_user_account(actor=self.founder1, target_user=self.founder1, validated_data={"founder_slot": 2})

        url = reverse("user-detail", kwargs={"pk": self.founder1.pk})
        resp = self.client.patch(url, {"email": "newf1@studio.test"}, format="json", **self.f1_auth)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        resp_slot = self.client.patch(url, {"founder_slot": 2}, format="json", **self.f1_auth)
        self.assertEqual(resp_slot.status_code, status.HTTP_400_BAD_REQUEST)

    def test_django_admin_founder_mutual_and_self_protections(self):
        user_admin = UserAdmin(User, django_admin.site)
        rf = RequestFactory()
        req = rf.post("/admin/accounts/user/")
        req.user = self.founder1

        self.assertFalse(user_admin.has_change_permission(req, obj=self.founder2))
        self.assertTrue(user_admin.has_change_permission(req, obj=self.founder1))
        self.assertFalse(user_admin.has_delete_permission(req, obj=self.founder1))
        self.assertFalse(user_admin.has_delete_permission(req, obj=self.founder2))

        readonly = user_admin.get_readonly_fields(req, obj=self.founder1)
        for protected_field in ("email", "role", "founder_slot", "restrictions", "is_active", "is_superuser"):
            self.assertIn(protected_field, readonly)

        with self.assertRaises(DjangoPermissionDenied):
            user_admin.delete_model(req, self.founder2)

        # Cross-founder save attempt blocked
        self.founder2.first_name = "EditedInAdmin"
        with self.assertRaises(DjangoPermissionDenied):
            user_admin.save_model(req, self.founder2, form=None, change=True)
        self.founder2.refresh_from_db()
        self.assertEqual(self.founder2.first_name, "F2")

        # Self-email modification attempt in Django Admin blocked
        self.founder1.email = "hijacked@studio.test"
        with self.assertRaises(DjangoPermissionDenied):
            user_admin.save_model(req, self.founder1, form=None, change=True)
        self.founder1.refresh_from_db()
        self.assertEqual(self.founder1.email, "f1_p1@studio.test")

    def test_zero_perm_admin_denied_user_management_and_client_portal(self):
        self.assertEqual(self.client.get("/api/users/", **self.az_auth).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.get(reverse("user-detail", kwargs={"pk": self.admin_other.pk}), **self.az_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                "/api/users/",
                {"email": "newc@studio.test", "password": "StrongPassword123!", "role": "client", "clientId": self.crm_client.pk},
                format="json",
                **self.az_auth,
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(reverse("user-deactivate", kwargs={"pk": self.admin_other.pk}), **self.az_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(reverse("user-deactivate", kwargs={"pk": self.admin_zero.pk}), **self.az_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                reverse("client-account-create", kwargs={"client_id": self.crm_client.pk}),
                {"email": "pc@studio.test", "password": "StrongPassword123!"},
                format="json",
                **self.az_auth,
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Direct service checks
        with self.assertRaises(PrivilegeEscalationError):
            create_user_account(
                actor=self.admin_zero,
                validated_data={"email": "c2@studio.test", "password": "p", "role": UserRole.CLIENT, "client": self.crm_client},
            )
        with self.assertRaises(PrivilegeEscalationError):
            deactivate_user_account(actor=self.admin_zero, target_user=self.admin_other)
        with self.assertRaises(PrivilegeEscalationError):
            activate_user_account(actor=self.admin_zero, target_user=self.admin_other)

    def test_users_view_and_manage_portal_permissions(self):
        viewer = User.objects.create_user(
            email="viewer@studio.test",
            password="pv",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"users.view": True},
        )
        v_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=viewer).key}"}
        self.assertEqual(self.client.get("/api/users/", **v_auth).status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.post(
                reverse("client-account-create", kwargs={"client_id": self.crm_client.pk}),
                {"email": "pc@studio.test", "password": "StrongPassword123!"},
                format="json",
                **v_auth,
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        portal_mgr = User.objects.create_user(
            email="portal_mgr@studio.test",
            password="pm",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"clients.manage_portal": True},
        )
        pm_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=portal_mgr).key}"}
        # Admin with clients.manage_portal cannot create Client login accounts (Founder-only)
        res = self.client.post(
            reverse("client-account-create", kwargs={"client_id": self.crm_client.pk}),
            {"email": "pc@studio.test", "password": "StrongPassword123!"},
            format="json",
            **pm_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        # Founder creates Client login account cleanly
        f_res = self.client.post(
            reverse("client-account-create", kwargs={"client_id": self.crm_client.pk}),
            {"email": "pc@studio.test", "password": "StrongPassword123!"},
            format="json",
            **self.f1_auth,
        )
        self.assertEqual(f_res.status_code, status.HTTP_201_CREATED)
        # Portal manager still cannot deactivate another Admin
        self.assertEqual(
            self.client.post(reverse("user-deactivate", kwargs={"pk": self.admin_other.pk}), **pm_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )


class Phase1DefaultDenyAndFinancialOmissionTests(APITestCase):
    def setUp(self):
        User.objects.all().delete()
        self.founder = User.objects.create_user(
            email="founder_fin@studio.test",
            password="pf",
            role=UserRole.FOUNDER,
            founder_slot=1,
            is_staff=True,
        )
        self.admin_zero = User.objects.create_user(
            email="admin_zero_fin@studio.test",
            password="pz",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={},
        )
        self.admin_reports_no_fin = User.objects.create_user(
            email="admin_rep@studio.test",
            password="pr",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"reports.view": True, "reports.export": True},
        )
        self.client_rec = create_client(user=self.founder, validated_data={"name": "Fin Client"})
        self.client_user = User.objects.create_user(
            email="client_fin@studio.test",
            password="pc",
            role=UserRole.CLIENT,
            client=self.client_rec,
        )
        self.project = create_project(user=self.founder, validated_data={"name": "Fin Project", "client": self.client_rec})
        self.inv = create_invoice(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={
                "invoice_number": "INV-O1",
                "amount": Decimal("5000.00"),
                "issued_date": timezone.now().date(),
                "due_date": timezone.now().date(),
                "status": "paid",
            },
        )
        self.exp = create_expense(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={
                "description": "Labor",
                "amount": Decimal("1200.00"),
                "expense_date": timezone.now().date(),
                "category": "Labour",
            },
        )
        self.pay = create_payment(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={"invoice": self.inv, "amount": Decimal("5000.00"), "payment_date": timezone.now().date()},
        )
        boq = create_boq(user=self.founder, project=self.project)
        fa = create_floor_area(user=self.founder, boq=boq, name="GF")
        cat = create_boq_category(user=self.founder, floor_area=fa, name="Work")
        mc = create_material_category(user=self.founder, name="MatCat")
        ms = create_subcategory(user=self.founder, category=mc, name="MatSub")
        m = create_material(user=self.founder, validated_data={"subcategory": ms, "name": "Brick", "unit": "nos", "rate": Decimal("10.00")})
        create_boq_item(user=self.founder, category=cat, material=m, quantity=Decimal("100.00"), unit="nos", rate=Decimal("10.00"))

        self.f_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.founder).key}"}
        self.az_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.admin_zero).key}"}
        self.rep_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.admin_reports_no_fin).key}"}
        self.cl_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.client_user).key}"}

    def test_zero_perm_admin_denied_finance_settings_comms_activities(self):
        denied_gets = [
            f"/api/projects/{self.project.pk}/invoices/",
            f"/api/invoices/{self.inv.pk}/",
            "/api/invoices/deleted/",
            f"/api/projects/{self.project.pk}/expenses/",
            f"/api/expenses/{self.exp.pk}/",
            "/api/expenses/deleted/",
            f"/api/projects/{self.project.pk}/payments/",
            f"/api/payments/{self.pay.pk}/",
            "/api/payments/deleted/",
            f"/api/projects/{self.project.pk}/finance-summary/",
            f"/api/projects/{self.project.pk}/activities/",
            f"/api/clients/{self.client_rec.pk}/communications/",
            "/api/settings/",
        ]
        for url in denied_gets:
            self.assertEqual(self.client.get(url, **self.az_auth).status_code, status.HTTP_403_FORBIDDEN, f"Allowed {url}")

        # Finance view only cannot create or update or restore finance records
        fin_viewer = User.objects.create_user(
            email="fin_view@studio.test",
            password="pfv",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"finance.view": True},
        )
        fv_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=fin_viewer).key}"}
        self.assertEqual(
            self.client.post(
                f"/api/projects/{self.project.pk}/invoices/",
                {"invoice_number": "INV-X", "amount": "100.00", "issued_date": str(timezone.now().date()), "due_date": str(timezone.now().date())},
                format="json",
                **fv_auth,
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(f"/api/invoices/{self.inv.pk}/", {"amount": "123.00"}, format="json", **fv_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        with self.assertRaises(DRFPermissionDenied):
            restore_invoice(user=fin_viewer, invoice_id=self.inv.pk)
        with self.assertRaises(DRFPermissionDenied):
            restore_expense(user=fin_viewer, expense_id=self.exp.pk)
        with self.assertRaises(DRFPermissionDenied):
            restore_payment(user=fin_viewer, payment_id=self.pay.pk)

    def test_client_denied_settings_and_communications(self):
        self.assertEqual(self.client.get("/api/settings/", **self.cl_auth).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.get(f"/api/clients/{self.client_rec.pk}/communications/", **self.cl_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_dashboard_and_reports_omit_financial_fields_without_finance_view(self):
        # Dashboard
        dash_resp = self.client.get("/api/dashboard/", **self.rep_auth)
        self.assertEqual(dash_resp.status_code, status.HTTP_200_OK)
        self.assertNotIn("activeBoqValue", dash_resp.data["data"])
        self.assertNotIn("revenue", dash_resp.data["data"]["kpis"])

        # Founder still gets them
        f_dash = self.client.get("/api/dashboard/", **self.f_auth)
        self.assertIn("activeBoqValue", f_dash.data["data"])
        self.assertIn("revenue", f_dash.data["data"]["kpis"])

        # BOQ summary report
        boq_resp = self.client.get("/api/reports/boq-summary/", **self.rep_auth)
        self.assertEqual(boq_resp.status_code, status.HTTP_200_OK)
        self.assertNotIn("totalBoqValue", boq_resp.data["data"]["summary"])
        self.assertNotIn("boqTotal", boq_resp.data["data"]["projects"][0])
        self.assertNotIn("total", boq_resp.data["data"]["projects"][0]["categories"][0])

        # Client portfolio report
        cp_resp = self.client.get("/api/reports/client-portfolio/", **self.rep_auth)
        self.assertEqual(cp_resp.status_code, status.HTTP_200_OK)
        row = cp_resp.data["report"]["clients"][0]
        for key in ("invoice_total", "expense_total", "payment_total", "paid_amount", "outstanding_amount", "overdue_invoice_count", "overdue_invoice_amount"):
            self.assertNotIn(key, row)

    @override_settings(REPORTLAB_ENABLED=True, CLOUDINARY_ENABLED=True)
    def test_pdf_generation_omits_financials_and_blocks_financial_summary(self):
        # financial-summary PDF denied without finance.view
        fin_pdf = self.client.post(
            "/api/reports/financial-summary/generate-pdf/",
            {"client_id": self.client_rec.pk},
            format="json",
            **self.rep_auth,
        )
        self.assertEqual(fin_pdf.status_code, status.HTTP_403_FORBIDDEN)

        captured_payloads = []

        def fake_upload(*, buffer, filename, folder):
            captured_payloads.append((filename, buffer.read()))
            return {
                "cloudinary_public_id": f"reports/{filename}",
                "secure_url": f"https://res.cloudinary.com/demo/{filename}",
                "resource_type": "raw",
                "original_filename": filename,
                "file_type": "application/pdf",
                "file_size": 100,
            }

        with patch("apps.dashboard.services.upload_pdf_buffer", side_effect=fake_upload):
            cp_pdf = self.client.post(
                "/api/reports/client-portfolio/generate-pdf/",
                {"client_id": self.client_rec.pk},
                format="json",
                **self.rep_auth,
            )
            self.assertEqual(cp_pdf.status_code, status.HTTP_201_CREATED)
            cp_row = cp_pdf.data["result"]["report"]["clients"][0]
            self.assertNotIn("invoice_total", cp_row)
            self.assertNotIn("outstanding_amount", cp_row)

            boq_pdf = self.client.post(
                "/api/reports/boq-summary/generate-pdf/",
                {"client_id": self.client_rec.pk},
                format="json",
                **self.rep_auth,
            )
            self.assertEqual(boq_pdf.status_code, status.HTTP_201_CREATED)
            self.assertNotIn("total_boq_value", boq_pdf.data["result"]["report"]["summary"])
            self.assertNotIn("boq_total", boq_pdf.data["result"]["report"]["projects"][0])
            self.assertEqual(len(captured_payloads), 2)
            for _, pdf_bytes in captured_payloads:
                self.assertTrue(pdf_bytes.startswith(b"%PDF"))
                self.assertNotIn(b"Total Boq Value", pdf_bytes)
                self.assertNotIn(b"1000.00", pdf_bytes)
