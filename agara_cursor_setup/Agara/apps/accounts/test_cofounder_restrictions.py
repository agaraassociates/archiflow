import json
from decimal import Decimal
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.clients.models import Client
from apps.clients.services import permanent_delete_client
from unittest.mock import patch

from apps.boq.models import BOQ
from apps.boq.services import permanent_delete_boq
from apps.configuration.models import CompanySettings
from apps.configuration.services import update_company_settings
from apps.designs.models import Design
from apps.designs.services import permanent_delete_design
from apps.documents.models import Document
from apps.documents.services import permanent_delete_document
from apps.materials.models import MaterialCategory, MaterialSubcategory
from apps.materials.services import permanent_delete_category, permanent_delete_subcategory
from apps.projects.constants import ProjectStatus
from apps.projects.models import Expense, Invoice, Payment, Project
from apps.projects.services import (
    create_expense,
    create_invoice,
    create_payment,
    permanent_delete_invoice,
    permanent_delete_project,
    restore_project,
    soft_delete_expense,
    soft_delete_invoice,
    soft_delete_payment,
    soft_delete_project,
    update_expense,
    update_invoice,
    update_payment,
)


class CoFounderRestrictionBaseTestCase(APITestCase):
    """Base setup for Co-Founder restriction enforcement testing."""

    def setUp(self):
        cache.clear()

        # 1. CRM Client
        self.crm_client = Client.objects.create(
            name="Alpha Corp",
            email="contact@alphacorp.test",
            phone="+919876543210",
        )

        # 2. Founder
        self.founder = User.objects.create_superuser(
            email="founder@agara.test",
            password="SecureFounderPass123!",
            first_name="Founder",
            last_name="User",
            role=UserRole.FOUNDER,
        )
        self.founder_token = Token.objects.create(user=self.founder)

        # 3. Restricted Admin with NO permissions (empty dict / default)
        self.cofounder_restricted = User.objects.create_user(
            email="cofounder_none@agara.test",
            password="SecureCoPass123!",
            first_name="CoFounder",
            last_name="Restricted",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=False,
            restrictions={},
        )
        self.cofounder_restricted_token = Token.objects.create(user=self.cofounder_restricted)

        # 4. Restricted Admin with explicit FALSE permissions
        self.cofounder_explicit_false = User.objects.create_user(
            email="cofounder_false@agara.test",
            password="SecureCoPass123!",
            first_name="CoFounder",
            last_name="False",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=False,
            restrictions={
                "can_manage_users": False,
                "can_delete_projects": False,
                "can_restore_projects": False,
                "can_permanently_delete_records": False,
                "can_manage_finance": False,
                "can_delete_finance": False,
                "can_edit_settings": False,
            },
        )
        self.cofounder_explicit_false_token = Token.objects.create(user=self.cofounder_explicit_false)

        # 5. Restricted Admin account with explicit canonical permissions (still denied permanent delete & user creation)
        self.cofounder_allowed = User.objects.create_user(
            email="cofounder_allowed@agara.test",
            password="SecureCoPass123!",
            first_name="CoFounder",
            last_name="Allowed",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=False,
            restrictions={
                "projects.delete": True,
                "projects.restore": True,
                "can_permanently_delete_records": True,
                "finance.view": True,
                "finance.create": True,
                "finance.update": True,
                "finance.delete": True,
                "settings.view": True,
                "settings.update": True,
            },
        )
        self.cofounder_allowed_token = Token.objects.create(user=self.cofounder_allowed)

        # 6. Admin
        self.admin = User.objects.create_user(
            email="admin@agara.test",
            password="SecureAdminPass123!",
            first_name="Admin",
            last_name="User",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=False,
            restrictions={"can_delete_projects": False},  # Should NOT restrict Admin
        )
        self.admin_token = Token.objects.create(user=self.admin)

        # 7. Client User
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
        self.client_token = Token.objects.create(user=self.client_user)

        # Singleton CompanySettings
        self.company_settings, _ = CompanySettings.objects.get_or_create(
            pk=1,
            defaults={"name": "Agara Architecture", "email": "hello@agara.test"},
        )

        self.users_url = "/api/users/"
        self.settings_url = reverse("settings")

    def auth_header(self, token):
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def create_sample_project(self, **kwargs):
        defaults = {
            "name": "Project Emerald",
            "client": self.crm_client,
            "type": "residential",
            "status": ProjectStatus.PLANNING,
        }
        defaults.update(kwargs)
        return Project.objects.create(**defaults)


class SerializerRestrictionsValidationTestCase(CoFounderRestrictionBaseTestCase):
    """Test validation of the restrictions JSONField in user management serializers."""

    def test_non_boolean_restrictions_rejected_on_create(self):
        payload = {
            "email": "newco@agara.test",
            "password": "SecurePassword123!",
            "first_name": "New",
            "last_name": "Co",
            "role": "co_founder",
            "restrictions": {"can_delete_projects": "true"},  # String, not bool
        }
        response = self.client.post(
            self.users_url,
            payload,
            format="json",
            **self.auth_header(self.founder_token),
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("restrictions", response.data["errors"])
        self.assertIn("must be a boolean", str(response.data["errors"]["restrictions"]))

    def test_non_boolean_restrictions_rejected_on_update(self):
        url = f"{self.users_url}{self.cofounder_restricted.pk}/"
        payload = {
            "restrictions": {"can_manage_finance": 1},  # Integer, not bool
        }
        response = self.client.patch(
            url,
            payload,
            format="json",
            **self.auth_header(self.founder_token),
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("restrictions", response.data["errors"])

    def test_valid_boolean_restrictions_accepted(self):
        url = f"{self.users_url}{self.cofounder_restricted.pk}/"
        payload = {
            "restrictions": {
                "projects.delete": True,
                "finance.view": False,
            },
        }
        response = self.client.patch(
            url,
            payload,
            format="json",
            **self.auth_header(self.founder_token),
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.cofounder_restricted.refresh_from_db()
        self.assertTrue(self.cofounder_restricted.restrictions["projects.delete"])
        self.assertFalse(self.cofounder_restricted.restrictions["finance.view"])

    def test_cofounder_cannot_elevate_own_restrictions(self):
        url = f"{self.users_url}{self.cofounder_restricted.pk}/"
        payload = {
            "restrictions": {"projects.delete": True},
        }
        response = self.client.patch(
            url,
            payload,
            format="json",
            **self.auth_header(self.cofounder_restricted_token),
        )
        self.assertIn(response.status_code, (status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN))
        self.cofounder_restricted.refresh_from_db()
        self.assertEqual(self.cofounder_restricted.restrictions, {})


class UserManagementRestrictionTestCase(CoFounderRestrictionBaseTestCase):
    """Test strictly Founder-only user & client account creation enforcement."""

    def test_cofounder_without_manage_users_cannot_create_user(self):
        payload = {
            "email": "operational_admin@agara.test",
            "password": "SecurePassword123!",
            "first_name": "Op",
            "last_name": "Admin",
            "role": "admin",
        }
        response = self.client.post(
            self.users_url,
            payload,
            format="json",
            **self.auth_header(self.cofounder_restricted_token),
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cofounder_with_manage_users_can_create_admin_and_client(self):
        """Non-Founder accounts cannot create Admin or Client accounts (Founder-only)."""
        payload = {
            "email": "operational_admin2@agara.test",
            "password": "SecurePassword123!",
            "first_name": "Op",
            "last_name": "Admin",
            "role": "admin",
        }
        response = self.client.post(
            self.users_url,
            payload,
            format="json",
            **self.auth_header(self.cofounder_allowed_token),
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cofounder_with_manage_users_cannot_create_founder_or_cofounder(self):
        payload = {
            "email": "attempted_cofounder@agara.test",
            "password": "SecurePassword123!",
            "first_name": "Sub",
            "last_name": "Co",
            "role": "co_founder",
        }
        response = self.client.post(
            self.users_url,
            payload,
            format="json",
            **self.auth_header(self.cofounder_allowed_token),
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        founder_resp = self.client.post(
            self.users_url,
            payload,
            format="json",
            **self.auth_header(self.founder_token),
        )
        self.assertEqual(founder_resp.status_code, status.HTTP_400_BAD_REQUEST)


class ProjectDeletionRestrictionTestCase(CoFounderRestrictionBaseTestCase):
    """Test projects.delete enforcement at view and service levels."""

    def test_cofounder_without_permission_cannot_delete_project_api(self):
        project = self.create_sample_project()
        url = reverse("project-detail", kwargs={"project_id": project.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("projects.delete", str(response.data))

        # Check ACCESS_DENIED audit log
        audit = AuditLog.objects.filter(
            user=self.cofounder_restricted,
            action="ACCESS_DENIED",
        ).order_by("-created_at", "-id").first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.new_value.get("permission"), "projects.delete")

    def test_cofounder_with_explicit_false_cannot_delete_project_api(self):
        project = self.create_sample_project()
        url = reverse("project-detail", kwargs={"project_id": project.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_explicit_false_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cofounder_with_permission_can_delete_project_api(self):
        project = self.create_sample_project()
        url = reverse("project-detail", kwargs={"project_id": project.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        project.refresh_from_db()
        self.assertTrue(project.is_deleted)

    def test_cofounder_service_level_enforcement(self):
        project = self.create_sample_project()

        with self.assertRaises(PermissionDenied) as ctx:
            soft_delete_project(user=self.cofounder_restricted, project=project)
        self.assertIn("projects.delete", str(ctx.exception))

    def test_admin_and_founder_unrestricted_in_project_deletion(self):
        self.admin.restrictions = {"projects.delete": True}
        self.admin.save(update_fields=["restrictions"])
        proj1 = self.create_sample_project(name="Proj Admin")
        url1 = reverse("project-detail", kwargs={"project_id": proj1.pk})
        resp1 = self.client.delete(url1, **self.auth_header(self.admin_token))
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)

        # Founder can delete
        proj2 = self.create_sample_project(name="Proj Founder")
        url2 = reverse("project-detail", kwargs={"project_id": proj2.pk})
        resp2 = self.client.delete(url2, **self.auth_header(self.founder_token))
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)


class ProjectRestorationRestrictionTestCase(CoFounderRestrictionBaseTestCase):
    """Test projects.restore enforcement at view and service levels."""

    def test_cofounder_without_permission_cannot_restore_project_api(self):
        project = self.create_sample_project(is_deleted=True, deleted_at=timezone.now(), deleted_by=self.founder)
        url = reverse("project-restore", kwargs={"project_id": project.pk})

        response = self.client.post(url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("projects.restore", str(response.data))

    def test_cofounder_with_permission_can_restore_project_api(self):
        project = self.create_sample_project(is_deleted=True, deleted_at=timezone.now(), deleted_by=self.founder)
        url = reverse("project-restore", kwargs={"project_id": project.pk})

        response = self.client.post(url, **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        project.refresh_from_db()
        self.assertFalse(project.is_deleted)

    def test_cofounder_service_level_restore_enforcement(self):
        project = self.create_sample_project(is_deleted=True, deleted_at=timezone.now(), deleted_by=self.founder)

        with self.assertRaises(PermissionDenied) as ctx:
            restore_project(user=self.cofounder_restricted, project_id=project.pk)
        self.assertIn("projects.restore", str(ctx.exception))


class PermanentDeleteRestrictionTestCase(CoFounderRestrictionBaseTestCase):
    """Test strict Founder-only permanent delete enforcement across modules."""

    def test_cofounder_without_permission_cannot_permanently_delete_project_api(self):
        project = self.create_sample_project(is_deleted=True, deleted_at=timezone.now(), deleted_by=self.founder)
        url = reverse("project-permanent-delete", kwargs={"project_id": project.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Only Founder", str(response.data))

    def test_cofounder_with_permission_can_permanently_delete_project_api(self):
        """Even with legacy can_permanently_delete_records=True, Co-Founder is denied (Founder-only)."""
        project = self.create_sample_project(name="To Perma Delete", is_deleted=True, deleted_at=timezone.now(), deleted_by=self.founder)
        url = reverse("project-permanent-delete", kwargs={"project_id": project.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Project.all_objects.filter(pk=project.pk).exists())

        founder_resp = self.client.delete(url, **self.auth_header(self.founder_token))
        self.assertEqual(founder_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(Project.all_objects.filter(pk=project.pk).exists())

    def test_cofounder_service_level_permanent_delete_enforcement(self):
        project = self.create_sample_project(is_deleted=True, deleted_at=timezone.now(), deleted_by=self.founder)

        with self.assertRaises(PermissionDenied) as ctx:
            permanent_delete_project(user=self.cofounder_restricted, project_id=project.pk)
        self.assertIn("Only Founder", str(ctx.exception))

    def test_cofounder_cannot_permanently_delete_client_without_permission(self):
        client = Client.objects.create(name="Soft Deleted Client", email="c@test.com", is_deleted=True, deleted_at=timezone.now())
        url = reverse("client-permanent-delete", kwargs={"client_id": client.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        with self.assertRaises(PermissionDenied):
            permanent_delete_client(user=self.cofounder_restricted, client_id=client.pk)

    def test_cofounder_cannot_permanently_delete_material_category_without_permission(self):
        cat = MaterialCategory.objects.create(name="Soft Deleted Cat", is_deleted=True, deleted_at=timezone.now())
        url = reverse("material-category-permanent-delete", kwargs={"category_id": cat.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        with self.assertRaises(PermissionDenied):
            permanent_delete_category(user=self.cofounder_restricted, category_id=cat.pk)

    def test_cofounder_with_delete_projects_but_without_permanently_delete_records_cannot_delete(self):
        user = User(
            email="co_del_only@agara.test",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            restrictions={"can_delete_projects": True, "can_permanently_delete_records": False},
        )
        user.set_password("SecurePass123!")
        user.save()
        token = Token.objects.create(user=user)
        project = self.create_sample_project(is_deleted=True, deleted_at=timezone.now(), deleted_by=self.founder)
        url = reverse("project-permanent-delete", kwargs={"project_id": project.pk})

        response = self.client.delete(url, **self.auth_header(token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Only Founder", str(response.data))

    def test_cofounder_cannot_permanently_delete_material_subcategory_without_permission(self):
        cat = MaterialCategory.objects.create(name="Cat Sub Test", is_deleted=False)
        subcat = MaterialSubcategory.objects.create(category=cat, name="Soft Deleted Subcat", is_deleted=True, deleted_at=timezone.now())
        url = reverse("material-subcategory-permanent-delete", kwargs={"subcategory_id": subcat.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Only Founder", str(response.data))

        with self.assertRaises(PermissionDenied):
            permanent_delete_subcategory(user=self.cofounder_restricted, subcategory_id=subcat.pk)

    def test_cofounder_with_permission_can_permanently_delete_material_subcategory(self):
        cat = MaterialCategory.objects.create(name="Cat Sub Test 2", is_deleted=False)
        subcat = MaterialSubcategory.objects.create(category=cat, name="Soft Deleted Subcat 2", is_deleted=True, deleted_at=timezone.now())
        url = reverse("material-subcategory-permanent-delete", kwargs={"subcategory_id": subcat.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(MaterialSubcategory.all_objects.filter(pk=subcat.pk).exists())

        founder_resp = self.client.delete(url, **self.auth_header(self.founder_token))
        self.assertEqual(founder_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(MaterialSubcategory.all_objects.filter(pk=subcat.pk).exists())

    def test_cofounder_cannot_permanently_delete_boq_without_permission(self):
        project = self.create_sample_project()
        boq = BOQ.objects.create(project=project, is_deleted=True, deleted_at=timezone.now())
        url = reverse("boq-permanent-delete", kwargs={"boq_id": boq.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Only Founder", str(response.data))

        with self.assertRaises(PermissionDenied):
            permanent_delete_boq(user=self.cofounder_restricted, boq_id=boq.pk)

    def test_cofounder_with_permission_can_permanently_delete_boq(self):
        project = self.create_sample_project()
        boq = BOQ.objects.create(project=project, is_deleted=True, deleted_at=timezone.now())
        url = reverse("boq-permanent-delete", kwargs={"boq_id": boq.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(BOQ.all_objects.filter(pk=boq.pk).exists())

        founder_resp = self.client.delete(url, **self.auth_header(self.founder_token))
        self.assertEqual(founder_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(BOQ.all_objects.filter(pk=boq.pk).exists())

    def test_cofounder_cannot_permanently_delete_design_without_permission(self):
        project = self.create_sample_project()
        design = Design.objects.create(
            project=project,
            name="Soft Deleted Design",
            design_type="concept",
            cloudinary_public_id="sample_design_id",
            secure_url="https://res.cloudinary.com/sample/image/upload/v1/design.png",
            resource_type="image",
            original_filename="design.png",
            file_type="image/png",
            file_size=1024,
            uploaded_at=timezone.now(),
            is_deleted=True,
            deleted_at=timezone.now(),
        )
        url = reverse("design-permanent-delete", kwargs={"design_id": design.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Only Founder", str(response.data))

        with self.assertRaises(PermissionDenied):
            permanent_delete_design(user=self.cofounder_restricted, design_id=design.pk)

    def test_cofounder_with_permission_can_permanently_delete_design(self):
        project = self.create_sample_project()
        design = Design.objects.create(
            project=project,
            name="Soft Deleted Design 2",
            design_type="concept",
            cloudinary_public_id="sample_design_id_2",
            secure_url="https://res.cloudinary.com/sample/image/upload/v1/design2.png",
            resource_type="image",
            original_filename="design2.png",
            file_type="image/png",
            file_size=1024,
            uploaded_at=timezone.now(),
            is_deleted=True,
            deleted_at=timezone.now(),
        )
        url = reverse("design-permanent-delete", kwargs={"design_id": design.pk})

        with patch("apps.designs.services.delete_file", return_value=True):
            response = self.client.delete(url, **self.auth_header(self.cofounder_allowed_token))
            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
            self.assertTrue(Design.all_objects.filter(pk=design.pk).exists())

            founder_resp = self.client.delete(url, **self.auth_header(self.founder_token))
            self.assertEqual(founder_resp.status_code, status.HTTP_200_OK)
            self.assertFalse(Design.all_objects.filter(pk=design.pk).exists())

    def test_cofounder_cannot_permanently_delete_document_without_permission(self):
        doc = Document.objects.create(
            client=self.crm_client,
            name="Soft Deleted Doc",
            document_type="contract",
            cloudinary_public_id="sample_doc_id",
            secure_url="https://res.cloudinary.com/sample/raw/upload/v1/doc.pdf",
            resource_type="raw",
            original_filename="doc.pdf",
            file_type="application/pdf",
            file_size=2048,
            uploaded_at=timezone.now(),
            is_deleted=True,
            deleted_at=timezone.now(),
        )
        url = reverse("document-permanent-delete", kwargs={"document_id": doc.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Only Founder", str(response.data))

        with self.assertRaises(PermissionDenied):
            permanent_delete_document(user=self.cofounder_restricted, document_id=doc.pk)

    def test_cofounder_with_permission_can_permanently_delete_document(self):
        doc = Document.objects.create(
            client=self.crm_client,
            name="Soft Deleted Doc 2",
            document_type="contract",
            cloudinary_public_id="sample_doc_id_2",
            secure_url="https://res.cloudinary.com/sample/raw/upload/v1/doc2.pdf",
            resource_type="raw",
            original_filename="doc2.pdf",
            file_type="application/pdf",
            file_size=2048,
            uploaded_at=timezone.now(),
            is_deleted=True,
            deleted_at=timezone.now(),
        )
        url = reverse("document-permanent-delete", kwargs={"document_id": doc.pk})

        with patch("apps.documents.services.delete_file", return_value=True):
            response = self.client.delete(url, **self.auth_header(self.cofounder_allowed_token))
            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
            self.assertTrue(Document.all_objects.filter(pk=doc.pk).exists())

            founder_resp = self.client.delete(url, **self.auth_header(self.founder_token))
            self.assertEqual(founder_resp.status_code, status.HTTP_200_OK)
            self.assertFalse(Document.all_objects.filter(pk=doc.pk).exists())

    def test_cofounder_without_permission_cannot_purge_recycle_bin_project(self):
        project = self.create_sample_project(is_deleted=True, deleted_at=timezone.now(), deleted_by=self.founder)
        list_url = reverse("project-deleted-list")
        list_resp = self.client.get(list_url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(list_resp.status_code, status.HTTP_403_FORBIDDEN)

        purge_url = reverse("project-permanent-delete", kwargs={"project_id": project.pk})
        response = self.client.delete(purge_url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Only Founder", str(response.data))


class FinanceRestrictionsTestCase(CoFounderRestrictionBaseTestCase):
    """Test can_manage_finance and can_delete_finance enforcement."""

    def test_cofounder_without_permission_cannot_create_invoice_api(self):
        project = self.create_sample_project()
        url = reverse("project-invoice-list-create", kwargs={"project_id": project.pk})
        payload = {
            "invoice_number": "INV-101",
            "amount": "15000.00",
            "issued_date": str(timezone.now().date()),
            "due_date": str(timezone.now().date()),
        }

        response = self.client.post(
            url,
            payload,
            format="json",
            **self.auth_header(self.cofounder_restricted_token),
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("finance.create", str(response.data))

    def test_cofounder_with_permission_can_create_invoice_api(self):
        project = self.create_sample_project()
        url = reverse("project-invoice-list-create", kwargs={"project_id": project.pk})
        payload = {
            "invoice_number": "INV-102",
            "amount": "15000.00",
            "issued_date": str(timezone.now().date()),
            "due_date": str(timezone.now().date()),
        }

        response = self.client.post(
            url,
            payload,
            format="json",
            **self.auth_header(self.cofounder_allowed_token),
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_cofounder_service_level_create_invoice_enforcement(self):
        project = self.create_sample_project()
        data = {
            "project_id": project.pk,
            "invoice_number": "INV-103",
            "amount": Decimal("15000.00"),
            "issued_date": timezone.now().date(),
            "due_date": timezone.now().date(),
        }

        with self.assertRaises(PermissionDenied) as ctx:
            create_invoice(user=self.cofounder_restricted, project_id=project.pk, validated_data=data)
        self.assertIn("finance.create", str(ctx.exception))

    def test_cofounder_without_permission_cannot_delete_invoice_api(self):
        project = self.create_sample_project()
        invoice = Invoice.objects.create(
            project=project,
            invoice_number="INV-104",
            amount=Decimal("5000.00"),
            issued_date=timezone.now().date(),
            due_date=timezone.now().date(),
        )
        url = reverse("invoice-detail", kwargs={"invoice_id": invoice.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("finance.delete", str(response.data))

    def test_cofounder_with_permission_can_delete_invoice_api(self):
        project = self.create_sample_project()
        invoice = Invoice.objects.create(
            project=project,
            invoice_number="INV-105",
            amount=Decimal("5000.00"),
            issued_date=timezone.now().date(),
            due_date=timezone.now().date(),
        )
        url = reverse("invoice-detail", kwargs={"invoice_id": invoice.pk})

        response = self.client.delete(url, **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        invoice.refresh_from_db()
        self.assertTrue(invoice.is_deleted)

    def test_cofounder_service_level_delete_invoice_enforcement(self):
        project = self.create_sample_project()
        invoice = Invoice.objects.create(
            project=project,
            invoice_number="INV-106",
            amount=Decimal("5000.00"),
            issued_date=timezone.now().date(),
            due_date=timezone.now().date(),
        )

        with self.assertRaises(PermissionDenied) as ctx:
            soft_delete_invoice(user=self.cofounder_restricted, invoice=invoice)
        self.assertIn("finance.delete", str(ctx.exception))

    def test_cofounder_without_permission_cannot_create_expense_api(self):
        project = self.create_sample_project()
        url = reverse("project-expense-list-create", kwargs={"project_id": project.pk})
        payload = {
            "description": "Concrete Bags",
            "amount": "2500.00",
            "expense_date": str(timezone.now().date()),
            "category": "Materials",
        }
        response = self.client.post(url, payload, format="json", **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("finance.create", str(response.data))

    def test_cofounder_with_permission_can_create_expense_api(self):
        project = self.create_sample_project()
        url = reverse("project-expense-list-create", kwargs={"project_id": project.pk})
        payload = {
            "description": "Concrete Bags",
            "amount": "2500.00",
            "expense_date": str(timezone.now().date()),
            "category": "Materials",
        }
        response = self.client.post(url, payload, format="json", **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_cofounder_without_permission_cannot_update_expense_api(self):
        project = self.create_sample_project()
        expense = Expense.objects.create(
            project=project,
            description="Lumber",
            amount=Decimal("1200.00"),
            expense_date=timezone.now().date(),
        )
        url = reverse("expense-detail", kwargs={"expense_id": expense.pk})
        response = self.client.patch(url, {"amount": "1400.00"}, format="json", **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("finance.update", str(response.data))

    def test_cofounder_with_permission_can_update_expense_api(self):
        project = self.create_sample_project()
        expense = Expense.objects.create(
            project=project,
            description="Lumber",
            amount=Decimal("1200.00"),
            expense_date=timezone.now().date(),
        )
        url = reverse("expense-detail", kwargs={"expense_id": expense.pk})
        response = self.client.patch(url, {"amount": "1400.00"}, format="json", **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        expense.refresh_from_db()
        self.assertEqual(expense.amount, Decimal("1400.00"))

    def test_cofounder_without_permission_cannot_delete_expense_api(self):
        project = self.create_sample_project()
        expense = Expense.objects.create(
            project=project,
            description="Steel",
            amount=Decimal("5000.00"),
            expense_date=timezone.now().date(),
        )
        url = reverse("expense-detail", kwargs={"expense_id": expense.pk})
        response = self.client.delete(url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("finance.delete", str(response.data))

    def test_cofounder_with_permission_can_delete_expense_api(self):
        project = self.create_sample_project()
        expense = Expense.objects.create(
            project=project,
            description="Steel",
            amount=Decimal("5000.00"),
            expense_date=timezone.now().date(),
        )
        url = reverse("expense-detail", kwargs={"expense_id": expense.pk})
        response = self.client.delete(url, **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        expense.refresh_from_db()
        self.assertTrue(expense.is_deleted)

    def test_cofounder_without_permission_cannot_create_payment_api(self):
        project = self.create_sample_project()
        url = reverse("project-payment-list-create", kwargs={"project_id": project.pk})
        payload = {
            "amount": "10000.00",
            "payment_date": str(timezone.now().date()),
            "reference": "TXN-101",
        }
        response = self.client.post(url, payload, format="json", **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("finance.create", str(response.data))

    def test_cofounder_with_permission_can_create_payment_api(self):
        project = self.create_sample_project()
        url = reverse("project-payment-list-create", kwargs={"project_id": project.pk})
        payload = {
            "amount": "10000.00",
            "payment_date": str(timezone.now().date()),
            "reference": "TXN-102",
        }
        response = self.client.post(url, payload, format="json", **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_cofounder_without_permission_cannot_update_payment_api(self):
        project = self.create_sample_project()
        payment = Payment.objects.create(
            project=project,
            amount=Decimal("5000.00"),
            payment_date=timezone.now().date(),
            reference="TXN-OLD",
        )
        url = reverse("payment-detail", kwargs={"payment_id": payment.pk})
        response = self.client.patch(url, {"amount": "6000.00"}, format="json", **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("finance.update", str(response.data))

    def test_cofounder_with_permission_can_update_payment_api(self):
        project = self.create_sample_project()
        payment = Payment.objects.create(
            project=project,
            amount=Decimal("5000.00"),
            payment_date=timezone.now().date(),
            reference="TXN-OLD",
        )
        url = reverse("payment-detail", kwargs={"payment_id": payment.pk})
        response = self.client.patch(url, {"amount": "6000.00"}, format="json", **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        payment.refresh_from_db()
        self.assertEqual(payment.amount, Decimal("6000.00"))

    def test_cofounder_without_permission_cannot_delete_payment_api(self):
        project = self.create_sample_project()
        payment = Payment.objects.create(
            project=project,
            amount=Decimal("5000.00"),
            payment_date=timezone.now().date(),
            reference="TXN-DEL",
        )
        url = reverse("payment-detail", kwargs={"payment_id": payment.pk})
        response = self.client.delete(url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("finance.delete", str(response.data))

    def test_cofounder_with_permission_can_delete_payment_api(self):
        project = self.create_sample_project()
        payment = Payment.objects.create(
            project=project,
            amount=Decimal("5000.00"),
            payment_date=timezone.now().date(),
            reference="TXN-DEL",
        )
        url = reverse("payment-detail", kwargs={"payment_id": payment.pk})
        response = self.client.delete(url, **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        payment.refresh_from_db()
        self.assertTrue(payment.is_deleted)

    def test_alternate_finance_route_invoices(self):
        project = self.create_sample_project()
        invoice = Invoice.objects.create(
            project=project,
            invoice_number="ALT-INV-1",
            amount=Decimal("20000.00"),
            issued_date=timezone.now().date(),
            due_date=timezone.now().date(),
        )
        url = reverse("invoice-detail", kwargs={"invoice_id": invoice.pk})
        res_denied = self.client.patch(url, {"amount": "25000.00"}, format="json", **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(res_denied.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("finance.update", str(res_denied.data))

        res_allowed = self.client.patch(url, {"amount": "25000.00"}, format="json", **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(res_allowed.status_code, status.HTTP_200_OK)

    def test_alternate_finance_route_expenses(self):
        project = self.create_sample_project()
        expense = Expense.objects.create(
            project=project,
            description="Alt Route Expense",
            amount=Decimal("3000.00"),
            expense_date=timezone.now().date(),
        )
        url = reverse("expense-detail", kwargs={"expense_id": expense.pk})
        res_denied = self.client.patch(url, {"amount": "3500.00"}, format="json", **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(res_denied.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("finance.update", str(res_denied.data))

        res_allowed = self.client.patch(url, {"amount": "3500.00"}, format="json", **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(res_allowed.status_code, status.HTTP_200_OK)

    def test_alternate_finance_route_payments(self):
        project = self.create_sample_project()
        payment = Payment.objects.create(
            project=project,
            amount=Decimal("8000.00"),
            payment_date=timezone.now().date(),
            reference="ALT-PAY-1",
        )
        url = reverse("payment-detail", kwargs={"payment_id": payment.pk})
        res_denied = self.client.patch(url, {"amount": "8500.00"}, format="json", **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(res_denied.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("finance.update", str(res_denied.data))

        res_allowed = self.client.patch(url, {"amount": "8500.00"}, format="json", **self.auth_header(self.cofounder_allowed_token))
        self.assertEqual(res_allowed.status_code, status.HTTP_200_OK)


class SettingsRestrictionTestCase(CoFounderRestrictionBaseTestCase):
    """Test can_edit_settings enforcement at view and service levels."""

    def test_cofounder_can_view_settings_even_without_edit_permission(self):
        # Empty restrictions cannot bypass settings.view; explicit settings.view=True succeeds without settings.update
        self.assertEqual(
            self.client.get(self.settings_url, **self.auth_header(self.cofounder_restricted_token)).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.cofounder_restricted.restrictions = {"settings.view": True}
        self.cofounder_restricted.save(update_fields=["restrictions"])
        response = self.client.get(self.settings_url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_cofounder_without_permission_cannot_update_settings_api(self):
        payload = {"name": "Hacked Name"}

        response = self.client.patch(
            self.settings_url,
            payload,
            format="json",
            **self.auth_header(self.cofounder_restricted_token),
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("settings.update", str(response.data))

    def test_cofounder_with_permission_can_update_settings_api(self):
        payload = {"name": "New Agara Name"}

        response = self.client.patch(
            self.settings_url,
            payload,
            format="json",
            **self.auth_header(self.cofounder_allowed_token),
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.company_settings.refresh_from_db()
        self.assertEqual(self.company_settings.name, "New Agara Name")

    def test_cofounder_service_level_update_settings_enforcement(self):
        with self.assertRaises(PermissionDenied) as ctx:
            update_company_settings(
                user=self.cofounder_restricted,
                validated_data={"name": "Disallowed Name"},
            )
        self.assertIn("settings.update", str(ctx.exception))

    def test_admin_and_founder_can_update_settings(self):
        self.admin.restrictions = {"settings.update": True}
        self.admin.save(update_fields=["restrictions"])
        resp1 = self.client.patch(
            self.settings_url,
            {"name": "Admin Name"},
            format="json",
            **self.auth_header(self.admin_token),
        )
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)

        resp2 = self.client.patch(
            self.settings_url,
            {"name": "Founder Name"},
            format="json",
            **self.auth_header(self.founder_token),
        )
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)


class SecurityAndInvariantsTestCase(CoFounderRestrictionBaseTestCase):
    def test_unknown_boolean_key_does_not_grant_permissions(self):
        user = User.objects.create_user(
            email="co_unknown@agara.test",
            password="SecurePass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"custom_super_privilege": True, "can_manage_users": False},
        )
        token = Token.objects.create(user=user)
        url = reverse("user-list-create")
        resp = self.client.post(
            url,
            {"email": "newadmin@test.com", "role": "admin", "first_name": "New", "last_name": "Admin"},
            format="json",
            **self.auth_header(token),
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("founder", str(resp.data).lower())

        legacy_cf = User(
            email="legacy_cf_unknown@agara.test",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            restrictions={"custom_super_privilege": True},
        )
        legacy_cf.set_password("SecurePass123!")
        legacy_cf.save()
        cf_token = Token.objects.create(user=legacy_cf)
        cf_resp = self.client.post(
            url,
            {"email": "newadmin2@test.com", "role": "admin", "first_name": "New", "last_name": "Admin"},
            format="json",
            **self.auth_header(cf_token),
        )
        self.assertEqual(cf_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_client_denied_from_all_administrative_actions(self):
        separate_client = Client.objects.create(
            name="Separate Test Client",
            email="separate.client@test.com",
            phone="+919876543299",
        )
        client_user = User.objects.create_user(
            email="client_actor@test.com",
            password="SecurePass123!",
            role=UserRole.CLIENT,
            is_staff=False,
            client=separate_client,
        )
        token = Token.objects.create(user=client_user)
        project = self.create_sample_project()

        # Delete project attempt
        resp1 = self.client.delete(reverse("project-detail", kwargs={"project_id": project.pk}), **self.auth_header(token))
        self.assertEqual(resp1.status_code, status.HTTP_403_FORBIDDEN)

        # Settings attempt
        resp2 = self.client.patch(reverse("settings"), {"name": "Hacked"}, format="json", **self.auth_header(token))
        self.assertEqual(resp2.status_code, status.HTTP_403_FORBIDDEN)

    def test_access_denied_audit_events_persisted_without_duplicate(self):
        initial_count = AuditLog.objects.filter(action="ACCESS_DENIED", user=self.cofounder_restricted).count()
        project = self.create_sample_project()
        url = reverse("project-detail", kwargs={"project_id": project.pk})

        resp = self.client.delete(url, **self.auth_header(self.cofounder_restricted_token))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        new_count = AuditLog.objects.filter(action="ACCESS_DENIED", user=self.cofounder_restricted).count()
        self.assertEqual(new_count, initial_count + 1)

        latest_log = AuditLog.objects.filter(action="ACCESS_DENIED", user=self.cofounder_restricted).order_by("-created_at", "-id").first()
        self.assertIsNotNone(latest_log)
        self.assertEqual(latest_log.new_value.get("permission"), "projects.delete")
