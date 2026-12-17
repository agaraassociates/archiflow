from unittest.mock import patch

from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.clients.models import Client
from apps.clients.services import create_client, soft_delete_client


class ClientAPITestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@clients.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

    def _create_client(self, **kwargs):
        defaults = {
            "name": "Test Client",
            "email": "client@example.com",
            "city": "Mumbai",
        }
        defaults.update(kwargs)
        return create_client(
            user=self.admin,
            validated_data=defaults,
            request=None,
        )

    def test_authenticated_admin_can_create_client(self):
        response = self.client.post(
            reverse("client-list-create"),
            {
                "name": "Rajesh Mehta",
                "email": "rajesh@example.com",
                "phone": "+91 98200 12345",
                "company": "Mehta Family Trust",
                "city": "Mumbai",
                "type": "Residential",
            },
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["success"])
        self.assertNotIn("client", response.data)
        self.assertIn("data", response.data)
        self.assertEqual(response.data["data"]["name"], "Rajesh Mehta")
        self.assertIn("createdAt", response.data["data"])
        self.assertIn("updatedAt", response.data["data"])
        self.assertNotIn("created_at", response.data["data"])
        self.assertNotIn("updated_at", response.data["data"])
        self.assertTrue(Client.objects.filter(name="Rajesh Mehta").exists())

    def test_unauthenticated_request_is_rejected(self):
        response = self.client.get(reverse("client-list-create"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_client_list_works(self):
        self._create_client(name="Client A")
        self._create_client(name="Client B")

        response = self.client.get(reverse("client-list-create"), **self.auth_header)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["count"], 2)

    def test_client_detail_works(self):
        client = self._create_client(name="Detail Client")

        response = self.client.get(
            reverse("client-detail", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn("client", response.data)
        self.assertEqual(response.data["data"]["name"], "Detail Client")

    def test_client_update_works(self):
        client = self._create_client(name="Before Update")

        response = self.client.patch(
            reverse("client-detail", kwargs={"client_id": client.pk}),
            {"name": "After Update", "city": "Pune"},
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertNotIn("client", response.data)
        self.assertIn("data", response.data)
        self.assertEqual(response.data["data"]["name"], "After Update")
        self.assertEqual(response.data["data"]["city"], "Pune")
        self.assertIn("createdAt", response.data["data"])
        self.assertIn("updatedAt", response.data["data"])
        self.assertNotIn("created_at", response.data["data"])
        self.assertNotIn("updated_at", response.data["data"])
        client.refresh_from_db()
        self.assertEqual(client.name, "After Update")
        self.assertEqual(client.city, "Pune")

    def test_client_soft_delete_excludes_from_normal_queries(self):
        client = self._create_client(name="Delete Me")

        response = self.client.delete(
            reverse("client-detail", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(Client.objects.filter(pk=client.pk).exists())
        self.assertTrue(Client.all_objects.filter(pk=client.pk, is_deleted=True).exists())

        detail_response = self.client.get(
            reverse("client-detail", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)

        list_response = self.client.get(reverse("client-list-create"), **self.auth_header)
        self.assertEqual(list_response.data["count"], 0)

    def test_audit_log_created_for_create_update_delete(self):
        create_response = self.client.post(
            reverse("client-list-create"),
            {"name": "Audit Client", "email": "audit@example.com"},
            format="json",
            **self.auth_header,
        )
        client_id = create_response.data["data"]["id"]

        self.client.patch(
            reverse("client-detail", kwargs={"client_id": client_id}),
            {"city": "Delhi"},
            format="json",
            **self.auth_header,
        )

        self.client.delete(
            reverse("client-detail", kwargs={"client_id": client_id}),
            **self.auth_header,
        )

        actions = list(
            AuditLog.objects.filter(entity_type="Client", entity_id=str(client_id))
            .order_by("id")
            .values_list("action", flat=True)
        )
        self.assertEqual(actions, [AuditAction.CREATE, AuditAction.UPDATE, AuditAction.DELETE])

    def test_validation_errors_return_expected_shape(self):
        response = self.client.post(
            reverse("client-list-create"),
            {"name": "   "},
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("errors", response.data)
        self.assertIn("name", response.data["errors"])

    @patch("apps.clients.services.client_has_any_projects", return_value=True)
    def test_client_delete_blocked_when_projects_exist(self, _mock_has_projects):
        client = self._create_client(name="Blocked Delete")

        response = self.client.delete(
            reverse("client-detail", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertTrue(Client.objects.filter(pk=client.pk).exists())

    @patch("apps.clients.services.client_has_any_projects", return_value=False)
    def test_client_delete_allowed_without_project_model(self, _mock_has_projects):
        client = self._create_client(name="Allowed Delete")

        response = self.client.delete(
            reverse("client-detail", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(Client.all_objects.filter(pk=client.pk, is_deleted=True).exists())

    def test_client_restore_works(self):
        client = self._create_client(name="Restore Me")
        self.client.delete(
            reverse("client-detail", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )

        response = self.client.post(
            reverse("client-restore", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(Client.objects.filter(pk=client.pk).exists())
        self.assertTrue(response.data["success"])
        self.assertNotIn("client", response.data)
        self.assertIn("data", response.data)
        self.assertEqual(response.data["data"]["id"], client.pk)
        self.assertIn("createdAt", response.data["data"])
        self.assertIn("updatedAt", response.data["data"])
        self.assertNotIn("created_at", response.data["data"])
        self.assertNotIn("updated_at", response.data["data"])

    def test_client_list_and_detail_include_frontend_data_envelope_and_stats(self):
        client = self._create_client(name="Frontend Contract Client", city="Mumbai")

        # 1. Test List
        list_response = self.client.get(reverse("client-list-create"), **self.auth_header)
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertIn("data", list_response.data)
        self.assertNotIn("results", list_response.data)
        self.assertEqual(len(list_response.data["data"]), 1)
        client_item = list_response.data["data"][0]
        self.assertEqual(client_item["id"], client.pk)
        self.assertEqual(client_item["projectCount"], 0)
        self.assertEqual(client_item["activeProjects"], 0)
        self.assertEqual(client_item["totalRevenue"], 0)
        self.assertIsNotNone(client_item["lastContact"])
        self.assertIn("createdAt", client_item)
        self.assertIn("updatedAt", client_item)
        self.assertNotIn("created_at", client_item)
        self.assertNotIn("updated_at", client_item)
        self.assertNotIn("project_count", client_item)
        self.assertNotIn("active_projects", client_item)
        self.assertNotIn("total_revenue", client_item)
        self.assertNotIn("last_contact", client_item)

        # 2. Test Detail
        detail_response = self.client.get(
            reverse("client-detail", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertIn("data", detail_response.data)
        self.assertNotIn("client", detail_response.data)
        self.assertEqual(detail_response.data["data"]["projectCount"], 0)
        self.assertEqual(detail_response.data["data"]["activeProjects"], 0)
        self.assertEqual(detail_response.data["data"]["totalRevenue"], 0)
        self.assertNotIn("project_count", detail_response.data["data"])
        self.assertNotIn("active_projects", detail_response.data["data"])
        self.assertNotIn("total_revenue", detail_response.data["data"])
        self.assertNotIn("last_contact", detail_response.data["data"])

    def test_client_computed_fields_with_projects_and_finance(self):
        from decimal import Decimal
        from django.utils import timezone
        from apps.projects.constants import InvoiceStatus, ProjectStatus
        from apps.projects.models import Invoice, Payment, Project

        client = self._create_client(name="Multi Project Client")

        # Create active project
        p1 = Project.objects.create(
            client=client,
            name="Villa Project",
            status=ProjectStatus.IN_PROGRESS,
        )
        # Create completed project
        p2 = Project.objects.create(
            client=client,
            name="Apartment Project",
            status=ProjectStatus.COMPLETED,
        )

        # Create paid invoice
        Invoice.objects.create(
            project=p1,
            amount=Decimal("500000.00"),
            issued_date=timezone.localdate(),
            due_date=timezone.localdate(),
            status=InvoiceStatus.PAID,
        )
        # Create pending invoice (should not count as paid revenue)
        Invoice.objects.create(
            project=p1,
            amount=Decimal("200000.00"),
            issued_date=timezone.localdate(),
            due_date=timezone.localdate(),
            status=InvoiceStatus.PENDING,
        )

        response = self.client.get(
            reverse("client-detail", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(data["projectCount"], 2)
        self.assertEqual(data["activeProjects"], 1)
        self.assertEqual(data["totalRevenue"], 500000.0)
        self.assertIsNotNone(data["lastContact"])

    def test_client_serializer_exposes_deletion_metadata(self):
        client = self._create_client(name="Metadata Client")
        response = self.client.get(
            reverse("client-detail", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertIn("isDeleted", data)
        self.assertIn("deletedAt", data)
        self.assertIn("deletedBy", data)
        self.assertFalse(data["isDeleted"])
        self.assertIsNone(data["deletedAt"])
        self.assertEqual(data["deletedBy"], "")

    def test_client_deleted_list_returns_soft_deleted_clients_only(self):
        c1 = self._create_client(name="Active Client")
        c2 = self._create_client(name="Deleted Client 1")
        c3 = self._create_client(name="Deleted Client 2")

        self.client.delete(reverse("client-detail", kwargs={"client_id": c2.pk}), **self.auth_header)
        self.client.delete(reverse("client-detail", kwargs={"client_id": c3.pk}), **self.auth_header)

        # Test dedicated deleted list endpoint
        response = self.client.get(reverse("client-deleted-list"), **self.auth_header)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["count"], 2)
        deleted_ids = [d["id"] for d in response.data["data"]]
        self.assertIn(c2.pk, deleted_ids)
        self.assertIn(c3.pk, deleted_ids)
        self.assertNotIn(c1.pk, deleted_ids)
        self.assertTrue(response.data["data"][0]["isDeleted"])
        self.assertIsNotNone(response.data["data"][0]["deletedAt"])
        self.assertEqual(response.data["data"][0]["deletedBy"], self.admin.email)

        # Test query param ?deleted=true on standard list
        param_response = self.client.get(reverse("client-list-create") + "?deleted=true", **self.auth_header)
        self.assertEqual(param_response.status_code, status.HTTP_200_OK)
        self.assertEqual(param_response.data["count"], 2)

    def test_client_deleted_list_requires_admin_permission(self):
        # Unauthenticated
        unauth_resp = self.client.get(reverse("client-deleted-list"))
        self.assertEqual(unauth_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # Non-admin
        regular_user = User.objects.create_user(email="regular@clients.test", password="test-password")
        reg_token = Token.objects.create(user=regular_user)
        non_admin_header = {"HTTP_AUTHORIZATION": f"Token {reg_token.key}"}
        forbidden_resp = self.client.get(reverse("client-deleted-list"), **non_admin_header)
        self.assertEqual(forbidden_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_client_restore_already_active_returns_400_bad_request(self):
        client = self._create_client(name="Already Active Client")
        response = self.client.post(
            reverse("client-restore", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("non_field_errors", response.data["errors"])
        self.assertEqual(response.data["errors"]["non_field_errors"][0], "Client is already active.")

    def test_client_restore_nonexistent_returns_404_not_found(self):
        response = self.client.post(
            reverse("client-restore", kwargs={"client_id": 999999}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(response.data["success"])

    def test_client_restore_preserves_id_and_audit_log(self):
        client = self._create_client(name="Audit Restore Client")
        original_id = client.pk

        # Soft delete
        self.client.delete(reverse("client-detail", kwargs={"client_id": original_id}), **self.auth_header)

        # Restore
        restore_resp = self.client.post(
            reverse("client-restore", kwargs={"client_id": original_id}),
            **self.auth_header,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(restore_resp.data["data"]["id"], original_id)
        self.assertFalse(restore_resp.data["data"]["isDeleted"])
        self.assertIsNone(restore_resp.data["data"]["deletedAt"])

        # Check audit logs include CREATE, DELETE, UPDATE (restore)
        actions = list(
            AuditLog.objects.filter(entity_type="Client", entity_id=str(original_id))
            .order_by("id")
            .values_list("action", flat=True)
        )
        self.assertEqual(actions, [AuditAction.CREATE, AuditAction.DELETE, AuditAction.UPDATE])

    def test_permanent_delete_soft_deleted_client_success(self):
        client = self._create_client(name="Permanent Delete Client")
        client_id = client.pk

        # Soft delete first
        del_resp = self.client.delete(
            reverse("client-detail", kwargs={"client_id": client_id}),
            **self.auth_header,
        )
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)

        # Permanent delete
        perm_resp = self.client.delete(
            reverse("client-permanent-delete", kwargs={"client_id": client_id}),
            **self.auth_header,
        )
        self.assertEqual(perm_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(perm_resp.data["success"])

        # Confirm removed from database
        self.assertFalse(Client.all_objects.filter(pk=client_id).exists())

        # Audit log verification
        latest_audit = (
            AuditLog.objects.filter(entity_type="Client", entity_id=str(client_id))
            .order_by("-id")
            .first()
        )
        self.assertIsNotNone(latest_audit)
        self.assertEqual(latest_audit.action, AuditAction.DELETE)
        self.assertTrue(latest_audit.old_value.get("permanent_deleted"))

    def test_permanent_delete_rejects_active_client(self):
        client = self._create_client(name="Active Client Perm Delete")
        client_id = client.pk

        resp = self.client.delete(
            reverse("client-permanent-delete", kwargs={"client_id": client_id}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("Move it to the Recycle Bin first", resp.data["errors"]["non_field_errors"][0])
        self.assertTrue(Client.objects.filter(pk=client_id).exists())

    def test_permanent_delete_non_existent_client_returns_404(self):
        resp = self.client.delete(
            reverse("client-permanent-delete", kwargs={"client_id": 999999}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(resp.data["success"])

    def test_permanent_delete_requires_admin_permissions(self):
        client = self._create_client(name="Perm Auth Test")
        self.client.delete(
            reverse("client-detail", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )

        # 1. Unauthenticated
        unauth_resp = self.client.delete(
            reverse("client-permanent-delete", kwargs={"client_id": client.pk})
        )
        self.assertEqual(unauth_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # 2. Non-admin user
        regular_user = User.objects.create_user(email="regular_perm@clients.test", password="test-password")
        reg_token = Token.objects.create(user=regular_user)
        non_admin_header = {"HTTP_AUTHORIZATION": f"Token {reg_token.key}"}

        forbidden_resp = self.client.delete(
            reverse("client-permanent-delete", kwargs={"client_id": client.pk}),
            **non_admin_header,
        )
        self.assertEqual(forbidden_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_permanent_delete_blocked_when_active_project_exists(self):
        from apps.projects.models import Project

        client = self._create_client(name="Client With Active Project")
        client.is_deleted = True
        client.save(update_fields=["is_deleted"])

        Project.objects.create(
            client=client,
            name="Active Client Project",
        )

        resp = self.client.delete(
            reverse("client-permanent-delete", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("Related projects exist", resp.data["errors"]["non_field_errors"][0])
        self.assertTrue(Client.all_objects.filter(pk=client.pk).exists())

    def test_permanent_delete_blocked_when_soft_deleted_project_exists(self):
        from apps.projects.models import Project

        client = self._create_client(name="Client With Deleted Project")
        client.is_deleted = True
        client.save(update_fields=["is_deleted"])

        proj = Project.objects.create(
            client=client,
            name="Deleted Client Project",
        )
        proj.is_deleted = True
        proj.save(update_fields=["is_deleted"])

        resp = self.client.delete(
            reverse("client-permanent-delete", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("Related projects exist", resp.data["errors"]["non_field_errors"][0])
        self.assertTrue(Client.all_objects.filter(pk=client.pk).exists())

    def test_permanent_delete_blocked_when_document_exists(self):
        from django.utils import timezone
        from apps.documents.models import Document

        client = self._create_client(name="Client With Document")
        client.is_deleted = True
        client.save(update_fields=["is_deleted"])

        Document.objects.create(
            client=client,
            name="Client Brief",
            document_type="brief",
            cloudinary_public_id="doc_brief_123",
            secure_url="https://res.cloudinary.com/test/brief.pdf",
            resource_type="raw",
            original_filename="brief.pdf",
            file_type="application/pdf",
            file_size=2048,
            uploaded_at=timezone.now(),
        )

        resp = self.client.delete(
            reverse("client-permanent-delete", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("Related documents exist", resp.data["errors"]["non_field_errors"][0])
        self.assertTrue(Client.all_objects.filter(pk=client.pk).exists())

    def test_permanent_delete_blocked_when_both_project_and_document_exist(self):
        from django.utils import timezone
        from apps.documents.models import Document
        from apps.projects.models import Project

        client = self._create_client(name="Client With Both")
        client.is_deleted = True
        client.save(update_fields=["is_deleted"])

        Project.objects.create(client=client, name="Test Project")
        Document.objects.create(
            client=client,
            name="Client Doc",
            document_type="other",
            cloudinary_public_id="doc_both_123",
            secure_url="https://res.cloudinary.com/test/doc.pdf",
            resource_type="raw",
            original_filename="doc.pdf",
            file_type="application/pdf",
            file_size=1024,
            uploaded_at=timezone.now(),
        )

        resp = self.client.delete(
            reverse("client-permanent-delete", kwargs={"client_id": client.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("Related projects and documents exist", resp.data["errors"]["non_field_errors"][0])
        self.assertTrue(Client.all_objects.filter(pk=client.pk).exists())

    def test_permanent_delete_atomic_rollback(self):
        client = self._create_client(name="Rollback Client")
        client_id = client.pk
        client.is_deleted = True
        client.save(update_fields=["is_deleted"])

        with patch("apps.audit.services.log_delete", side_effect=RuntimeError("Simulated audit logging failure")):
            with self.assertRaises(RuntimeError):
                self.client.delete(
                    reverse("client-permanent-delete", kwargs={"client_id": client_id}),
                    **self.auth_header,
                )

        # Database record must NOT have been deleted due to atomic rollback
        self.assertTrue(Client.all_objects.filter(pk=client_id).exists())


class ClientAdminPermissionMatrixTests(APITestCase):
    """M5 Category B HTTP Admin permission matrix tests across Clients routes."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.cli.m5@clients.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_empty = User.objects.create_superuser(
            email="empty.cli.m5@clients.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.admin_view = User.objects.create_superuser(
            email="view.cli.m5@clients.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"clients.view": True},
        )
        self.admin_create = User.objects.create_superuser(
            email="create.cli.m5@clients.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"clients.create": True},
        )
        self.admin_update = User.objects.create_superuser(
            email="update.cli.m5@clients.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"clients.update": True},
        )
        self.admin_delete = User.objects.create_superuser(
            email="delete.cli.m5@clients.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"clients.delete": True},
        )
        self.admin_restore = User.objects.create_superuser(
            email="restore.cli.m5@clients.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"clients.restore": True},
        )
        self.admin_unrelated = User.objects.create_superuser(
            email="projview.cli.m5@clients.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"projects.view": True},
        )
        self.client_record = create_client(user=self.founder, validated_data={"name": "Primary Client M5"}, request=None)
        self.deleted_client = create_client(user=self.founder, validated_data={"name": "Deleted Client M5"}, request=None)
        soft_delete_client(user=self.founder, client=self.deleted_client, request=None)
        self.client_user = User.objects.create_user(
            email="client.cli.m5@clients.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_client_crud_deleted_restore_and_permanent_routes_matrix(self):
        list_url = reverse("client-list-create")
        deleted_url = reverse("client-deleted-list")
        detail_url = reverse("client-detail", kwargs={"client_id": self.client_record.pk})
        del_restore_url = reverse("client-restore", kwargs={"client_id": self.deleted_client.pk})
        del_perm_url = reverse("client-permanent-delete", kwargs={"client_id": self.deleted_client.pk})

        # Unauthenticated
        for method, url in (
            ("get", list_url),
            ("post", list_url),
            ("get", deleted_url),
            ("get", detail_url),
            ("patch", detail_url),
            ("delete", detail_url),
            ("post", del_restore_url),
            ("delete", del_perm_url),
        ):
            self.assertEqual(getattr(self.client, method)(url).status_code, status.HTTP_401_UNAUTHORIZED)

        # GET list & detail: clients.view only
        for url in (list_url, detail_url):
            self.assertEqual(self.client.get(url, **self._auth(self.admin_view)).status_code, status.HTTP_200_OK)
            for denied in (self.admin_empty, self.admin_create, self.admin_update, self.admin_delete, self.admin_restore, self.admin_unrelated, self.client_user):
                self.assertEqual(self.client.get(url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # POST create: clients.create only
        for denied in (self.admin_empty, self.admin_view, self.admin_update, self.admin_delete, self.client_user):
            self.assertEqual(self.client.post(list_url, {"name": "Blocked Client"}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        created = self.client.post(list_url, {"name": "Created Client M5", "city": "Delhi"}, format="json", **self._auth(self.admin_create))
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        c2_id = created.data["data"]["id"]
        c2_detail = reverse("client-detail", kwargs={"client_id": c2_id})
        c2_restore = reverse("client-restore", kwargs={"client_id": c2_id})
        c2_perm = reverse("client-permanent-delete", kwargs={"client_id": c2_id})

        # PATCH detail: clients.update only (works without clients.view)
        for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_delete, self.client_user):
            self.assertEqual(self.client.patch(c2_detail, {"city": "Noida"}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.patch(c2_detail, {"city": "Noida"}, format="json", **self._auth(self.admin_update)).status_code, status.HTTP_200_OK)

        # DELETE detail: clients.delete only (works without clients.view)
        for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_update, self.admin_restore, self.client_user):
            self.assertEqual(self.client.delete(c2_detail, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(c2_detail, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)

        # GET /api/clients/deleted/: OR-rule (restore OR delete; view/create/empty/client -> 403)
        self.assertEqual(self.client.get(deleted_url, **self._auth(self.admin_restore)).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(deleted_url, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)
        for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_update, self.client_user):
            self.assertEqual(self.client.get(deleted_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # POST /api/clients/<id>/restore/: clients.restore only
        for denied in (self.admin_empty, self.admin_view, self.admin_delete, self.admin_update, self.client_user):
            self.assertEqual(self.client.post(c2_restore, {}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(c2_restore, {}, format="json", **self._auth(self.admin_restore)).status_code, status.HTTP_200_OK)

        # Permanent delete: Founder-only (incl Client 403)
        self.assertEqual(self.client.delete(c2_detail, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)
        for denied in (self.admin_empty, self.admin_delete, self.admin_restore, self.client_user):
            self.assertEqual(self.client.delete(c2_perm, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(c2_perm, **self._auth(self.founder)).status_code, status.HTTP_200_OK)


class ClientLifecycleL4RegressionTests(APITestCase):
    """L4 regression coverage for Client restore/update atomicity and ClientCommunication/ClientQuery permanent-delete guards."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="l4-founder@clients.test",
            password="test-l4-password",
            role=UserRole.FOUNDER,
        )
        self.admin_full_non_founder = User.objects.create_superuser(
            email="l4-admin@clients.test",
            password="test-l4-password",
            role=UserRole.ADMIN,
            restrictions={
                "clients.view": True,
                "clients.update": True,
                "clients.delete": True,
                "clients.restore": True,
            },
        )
        self.founder_header = self._auth(self.founder)
        self.admin_header = self._auth(self.admin_full_non_founder)

    @staticmethod
    def _auth(user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_client_restore_success_and_audit_failure_rollback(self):
        from apps.clients.services import restore_client

        client_rec = create_client(
            user=self.founder,
            validated_data={"name": "Restore Rollback Client", "city": "Pune"},
        )
        soft_delete_client(user=self.founder, client=client_rec)
        client_rec.refresh_from_db()
        original_deleted_at = client_rec.deleted_at
        self.assertTrue(client_rec.is_deleted)
        self.assertEqual(client_rec.deleted_by, self.founder)

        audit_count_before = AuditLog.objects.count()

        # Audit failure inside restore_client rolls back is_deleted / deleted_at / deleted_by completely
        with patch("apps.audit.services.log_update", side_effect=RuntimeError("Simulated restore audit failure")):
            with self.assertRaises(RuntimeError):
                restore_client(user=self.founder, client_id=client_rec.pk)

        client_rec.refresh_from_db()
        self.assertTrue(client_rec.is_deleted)
        self.assertEqual(client_rec.deleted_at, original_deleted_at)
        self.assertEqual(client_rec.deleted_by, self.founder)
        self.assertEqual(AuditLog.objects.count(), audit_count_before)

        # Invalid / nonexistent and already-active restore paths make no partial DB/audit writes
        self.assertEqual(
            self.client.post(reverse("client-restore", kwargs={"client_id": 999999}), {}, format="json", **self.founder_header).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(AuditLog.objects.count(), audit_count_before)

        # Successful restore persists active state & emits UPDATE audit event
        restore_resp = self.client.post(
            reverse("client-restore", kwargs={"client_id": client_rec.pk}),
            {},
            format="json",
            **self.founder_header,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(restore_resp.data["data"]["isDeleted"])

        client_rec.refresh_from_db()
        self.assertFalse(client_rec.is_deleted)
        self.assertIsNone(client_rec.deleted_at)
        self.assertIsNone(client_rec.deleted_by)
        self.assertTrue(
            AuditLog.objects.filter(entity_type="Client", entity_id=str(client_rec.pk), action=AuditAction.UPDATE).exists()
        )

        # Already-active restore -> 400 with no partial DB/audit change
        audit_after_restore = AuditLog.objects.count()
        already_active_resp = self.client.post(
            reverse("client-restore", kwargs={"client_id": client_rec.pk}),
            {},
            format="json",
            **self.founder_header,
        )
        self.assertEqual(already_active_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(AuditLog.objects.count(), audit_after_restore)

    def test_client_update_success_and_audit_failure_rollback(self):
        from apps.clients.services import ClientNotFoundError, update_client

        client_rec = create_client(
            user=self.founder,
            validated_data={"name": "Original Client", "city": "Chennai"},
        )
        audit_before = AuditLog.objects.count()

        # Audit failure inside update_client rolls back field changes
        with patch("apps.audit.services.log_update", side_effect=RuntimeError("Simulated update audit failure")):
            with self.assertRaises(RuntimeError):
                self.client.patch(
                    reverse("client-detail", kwargs={"client_id": client_rec.pk}),
                    {"name": "Rolled Back Name", "city": "Delhi"},
                    format="json",
                    **self.founder_header,
                )

        client_rec.refresh_from_db()
        self.assertEqual(client_rec.name, "Original Client")
        self.assertEqual(client_rec.city, "Chennai")
        self.assertEqual(AuditLog.objects.count(), audit_before)

        # Successful update persists changes & creates UPDATE audit entry
        ok_resp = self.client.patch(
            reverse("client-detail", kwargs={"client_id": client_rec.pk}),
            {"name": "Updated Client", "city": "Bengaluru"},
            format="json",
            **self.founder_header,
        )
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        client_rec.refresh_from_db()
        self.assertEqual(client_rec.name, "Updated Client")
        self.assertEqual(client_rec.city, "Bengaluru")
        update_log = AuditLog.objects.filter(
            entity_type="Client", entity_id=str(client_rec.pk), action=AuditAction.UPDATE
        ).latest("id")
        self.assertEqual(update_log.old_value["city"], "Chennai")
        self.assertEqual(update_log.new_value["city"], "Bengaluru")

        # Direct update_client on soft-deleted client fails closed with ClientNotFoundError and zero writes
        soft_delete_client(user=self.founder, client=client_rec)
        audit_after_delete = AuditLog.objects.count()
        with self.assertRaises(ClientNotFoundError):
            update_client(user=self.founder, client=client_rec, validated_data={"name": "Ghost Update"})
        client_rec.refresh_from_db()
        self.assertEqual(client_rec.name, "Updated Client")
        self.assertEqual(AuditLog.objects.count(), audit_after_delete)

    def test_soft_delete_communication_audit_failure_rolls_back(self):
        from apps.clients.models import ClientCommunication
        from apps.clients.services import create_client_communication, soft_delete_client_communication

        client_rec = create_client(user=self.founder, validated_data={"name": "Comm Rollback Client"})
        comm = create_client_communication(
            user=self.founder,
            client_id=client_rec.pk,
            type="call",
            subject="Check-in Call",
            summary="Follow-up details",
            communication_date="2026-11-10",
        )
        audit_before = AuditLog.objects.count()
        with patch("apps.audit.services.log_delete", side_effect=RuntimeError("Simulated comm delete audit failure")):
            with self.assertRaises(RuntimeError):
                soft_delete_client_communication(user=self.founder, communication_id=comm.pk)

        comm.refresh_from_db()
        self.assertFalse(comm.is_deleted)
        self.assertEqual(AuditLog.objects.count(), audit_before)

    def test_permanent_delete_blocked_by_active_communications_and_purges_soft_deleted_atomically(self):
        from apps.clients.models import ClientCommunication
        from apps.clients.services import create_client_communication, soft_delete_client_communication

        client_rec = create_client(user=self.founder, validated_data={"name": "Comm Option B Client"})
        comm_active = create_client_communication(
            user=self.founder,
            client_id=client_rec.pk,
            type="email",
            subject="Active Proposal",
            summary="Confidential active summary.",
            communication_date="2026-11-12",
        )
        comm_soft_1 = create_client_communication(
            user=self.founder,
            client_id=client_rec.pk,
            type="call",
            subject="Archived Call 1",
            summary="Confidential call 1 summary.",
            communication_date="2026-11-10",
        )
        comm_soft_2 = create_client_communication(
            user=self.founder,
            client_id=client_rec.pk,
            type="meeting",
            subject="Archived Meeting 2",
            summary="Confidential meeting 2 summary.",
            communication_date="2026-11-11",
        )
        soft_delete_client_communication(user=self.founder, communication_id=comm_soft_1.pk)
        soft_delete_client_communication(user=self.founder, communication_id=comm_soft_2.pk)
        soft_delete_client(user=self.founder, client=client_rec)

        perm_url = reverse("client-permanent-delete", kwargs={"client_id": client_rec.pk})
        audit_before = AuditLog.objects.count()

        # 1. Active ClientCommunication blocks permanent deletion (and leaves soft-deleted communications untouched)
        resp_active = self.client.delete(perm_url, **self.founder_header)
        self.assertEqual(resp_active.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp_active.data["success"])
        self.assertIn("communications", resp_active.data["errors"]["non_field_errors"][0])
        self.assertTrue(Client.all_objects.filter(pk=client_rec.pk).exists())
        self.assertTrue(ClientCommunication.all_objects.filter(pk=comm_active.pk).exists())
        self.assertTrue(ClientCommunication.all_objects.filter(pk=comm_soft_1.pk).exists())
        self.assertTrue(ClientCommunication.all_objects.filter(pk=comm_soft_2.pk).exists())
        self.assertEqual(AuditLog.objects.count(), audit_before)

        # Soft-delete the remaining active communication
        soft_delete_client_communication(user=self.founder, communication_id=comm_active.pk)
        audit_before_purge = AuditLog.objects.count()

        # 2. Audit failure during communication purge or client deletion rolls back all purges and Client
        call_counter = {"count": 0}

        def fail_on_second_audit(*args, **kwargs):
            call_counter["count"] += 1
            if call_counter["count"] == 2:
                raise RuntimeError("Simulated communication purge audit failure")
            from apps.audit.services import log_audit
            return log_audit(
                user=kwargs["user"],
                action=AuditAction.DELETE,
                entity_type=kwargs["entity_type"],
                entity_id=kwargs["entity_id"],
                old_value=kwargs["old_value"],
                new_value=None,
                ip_address=kwargs.get("ip_address"),
            )

        with patch("apps.audit.services.log_delete", side_effect=fail_on_second_audit):
            with self.assertRaises(RuntimeError):
                self.client.delete(perm_url, **self.founder_header)

        self.assertTrue(Client.all_objects.filter(pk=client_rec.pk).exists())
        self.assertEqual(
            ClientCommunication.all_objects.filter(pk__in=[comm_active.pk, comm_soft_1.pk, comm_soft_2.pk]).count(),
            3,
        )
        self.assertEqual(AuditLog.objects.count(), audit_before_purge)

        # 3. Client deletion failure rolls back all earlier communication purges and their audit entries
        with patch.object(Client, "delete", side_effect=RuntimeError("Simulated Client.delete failure")):
            with self.assertRaises(RuntimeError):
                self.client.delete(perm_url, **self.founder_header)

        self.assertTrue(Client.all_objects.filter(pk=client_rec.pk).exists())
        self.assertEqual(
            ClientCommunication.all_objects.filter(pk__in=[comm_active.pk, comm_soft_1.pk, comm_soft_2.pk]).count(),
            3,
        )
        self.assertEqual(AuditLog.objects.count(), audit_before_purge)

        # 4. Success: soft-deleted communications explicitly purged & audited, then Client permanently deleted & audited
        client_id = client_rec.pk
        comm_ids = [comm_soft_1.pk, comm_soft_2.pk, comm_active.pk]
        resp_ok = self.client.delete(perm_url, **self.founder_header)
        self.assertEqual(resp_ok.status_code, status.HTTP_200_OK)
        self.assertTrue(resp_ok.data["success"])

        self.assertFalse(Client.all_objects.filter(pk=client_id).exists())
        self.assertFalse(ClientCommunication.all_objects.filter(client_id=client_id).exists())

        # Every purged communication has an AuditAction.DELETE entry with permanent_deleted=True (and no summary leak)
        for cid in comm_ids:
            comm_perm_log = AuditLog.objects.filter(
                entity_type="ClientCommunication",
                entity_id=str(cid),
                action=AuditAction.DELETE,
            ).order_by("-id").first()
            self.assertIsNotNone(comm_perm_log)
            self.assertTrue(comm_perm_log.old_value.get("permanent_deleted"))
            self.assertEqual(comm_perm_log.old_value.get("client_id"), client_id)
            self.assertNotIn("summary", comm_perm_log.old_value)

        client_perm_log = AuditLog.objects.filter(
            entity_type="Client",
            entity_id=str(client_id),
            action=AuditAction.DELETE,
        ).order_by("-id").first()
        self.assertIsNotNone(client_perm_log)
        self.assertTrue(client_perm_log.old_value.get("permanent_deleted"))

    def test_permanent_delete_blocked_by_active_and_soft_deleted_client_queries(self):
        from apps.projects.models import ClientQuery, Project

        client_rec = create_client(user=self.founder, validated_data={"name": "Query Guard Client"})
        project = Project.objects.create(client=client_rec, name="Query Project")
        query = ClientQuery.objects.create(
            project=project,
            created_by=self.founder,
            subject="Electrical layout question",
            description="Please confirm switchboard height.",
        )
        client_rec.is_deleted = True
        client_rec.save(update_fields=["is_deleted"])

        perm_url = reverse("client-permanent-delete", kwargs={"client_id": client_rec.pk})

        # Both Project and ClientQuery block permanent delete and mention queries explicitly
        resp = self.client.delete(perm_url, **self.founder_header)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("projects", resp.data["errors"]["non_field_errors"][0])
        self.assertIn("queries", resp.data["errors"]["non_field_errors"][0])
        self.assertTrue(Client.all_objects.filter(pk=client_rec.pk).exists())
        self.assertTrue(ClientQuery.all_objects.filter(pk=query.pk).exists())

        # Even if client_has_any_projects were bypassed and query is soft-deleted, query guard blocks deletion
        query.is_deleted = True
        query.save(update_fields=["is_deleted"])
        with patch("apps.clients.services.client_has_any_projects", return_value=False):
            resp_query_only = self.client.delete(perm_url, **self.founder_header)
        self.assertEqual(resp_query_only.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Related queries exist", resp_query_only.data["errors"]["non_field_errors"][0])
        self.assertTrue(Client.all_objects.filter(pk=client_rec.pk).exists())
        self.assertTrue(ClientQuery.all_objects.filter(pk=query.pk).exists())

    def test_permanent_delete_succeeds_when_all_guards_satisfied_and_enforces_founder_only(self):
        client_rec = create_client(user=self.founder, validated_data={"name": "Clean Purge Client"})
        soft_delete_client(user=self.founder, client=client_rec)
        client_id = client_rec.pk
        perm_url = reverse("client-permanent-delete", kwargs={"client_id": client_id})

        # Admin without Founder role receives 403
        self.assertEqual(self.client.delete(perm_url, **self.admin_header).status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Client.all_objects.filter(pk=client_id).exists())

        # Founder permanently deletes client cleanly when no Projects, Documents, Communications, Queries, or Users exist
        ok_resp = self.client.delete(perm_url, **self.founder_header)
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(Client.all_objects.filter(pk=client_id).exists())
        perm_log = AuditLog.objects.filter(
            entity_type="Client", entity_id=str(client_id), action=AuditAction.DELETE
        ).latest("id")
        self.assertTrue(perm_log.old_value.get("permanent_deleted"))


class ClientSoftDeleteL7M3Tests(APITestCase):
    """L7-M3 focused regression tests for soft_delete_client DB-state guards and rollback."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.l7m3@clients.test",
            password="StrongFounderPassword123!",
            role=UserRole.FOUNDER,
        )
        self.founder_token = Token.objects.create(user=self.founder)
        self.founder_header = {"HTTP_AUTHORIZATION": f"Token {self.founder_token.key}"}

    def test_soft_delete_client_rejects_already_deleted_and_stale_instances(self):
        from apps.clients.services import ClientNotFoundError

        client_rec = create_client(user=self.founder, validated_data={"name": "Soft Del L7M3 Client"})
        stale_client = Client.objects.get(pk=client_rec.pk)
        self.assertFalse(stale_client.is_deleted)

        soft_delete_client(user=self.founder, client=client_rec)
        delete_count = AuditLog.objects.filter(
            entity_type="Client",
            entity_id=str(client_rec.pk),
            action=AuditAction.DELETE,
        ).count()
        self.assertEqual(delete_count, 1)

        # Already soft-deleted instance must raise ClientNotFoundError without duplicate DELETE audit
        with self.assertRaises(ClientNotFoundError):
            soft_delete_client(user=self.founder, client=client_rec)

        # Stale in-memory instance (is_deleted=False in Python) must also raise ClientNotFoundError
        with self.assertRaises(ClientNotFoundError):
            soft_delete_client(user=self.founder, client=stale_client)

        self.assertEqual(
            AuditLog.objects.filter(
                entity_type="Client",
                entity_id=str(client_rec.pk),
                action=AuditAction.DELETE,
            ).count(),
            1,
        )

    def test_soft_delete_client_handles_missing_none_and_unsaved_inputs(self):
        from apps.clients.services import ClientNotFoundError, permanent_delete_client

        for bad_input in (None, Client(name="Unsaved")):
            with self.assertRaises(ClientNotFoundError):
                soft_delete_client(user=self.founder, client=bad_input)

        client_rec = create_client(user=self.founder, validated_data={"name": "Purged Ref Client"})
        stale_ref = Client.objects.get(pk=client_rec.pk)
        soft_delete_client(user=self.founder, client=client_rec)
        permanent_delete_client(user=self.founder, client_id=client_rec.pk)

        with self.assertRaises(ClientNotFoundError):
            soft_delete_client(user=self.founder, client=stale_ref)

    def test_soft_delete_client_rolls_back_all_changes_on_audit_failure(self):
        from apps.accounts.services import create_user_account

        client_rec = create_client(user=self.founder, validated_data={"name": "Rollback Client"})
        linked_user = create_user_account(
            actor=self.founder,
            validated_data={
                "email": "linked.l7m3@clients.test",
                "password": "StrongPassword123!",
                "role": UserRole.CLIENT,
                "client": client_rec,
            },
        )
        linked_token = Token.objects.create(user=linked_user)
        before_audits = AuditLog.objects.count()

        # Failure on DEACTIVATE log_audit rolls back client soft deletion, user deactivation, and token deletion
        with patch("apps.audit.services.log_audit", side_effect=RuntimeError("Linked user DEACTIVATE audit failure")):
            with self.assertRaises(RuntimeError):
                soft_delete_client(user=self.founder, client=client_rec)

        client_rec.refresh_from_db()
        linked_user.refresh_from_db()
        self.assertFalse(client_rec.is_deleted)
        self.assertIsNone(client_rec.deleted_at)
        self.assertIsNone(client_rec.deleted_by)
        self.assertTrue(linked_user.is_active)
        self.assertTrue(Token.objects.filter(pk=linked_token.pk).exists())
        self.assertEqual(AuditLog.objects.count(), before_audits)

        # Failure on Client DELETE audit also rolls back everything
        with patch("apps.audit.services.log_delete", side_effect=RuntimeError("Client DELETE audit failure")):
            with self.assertRaises(RuntimeError):
                soft_delete_client(user=self.founder, client=client_rec)

        client_rec.refresh_from_db()
        linked_user.refresh_from_db()
        self.assertFalse(client_rec.is_deleted)
        self.assertIsNone(client_rec.deleted_at)
        self.assertIsNone(client_rec.deleted_by)
        self.assertTrue(linked_user.is_active)
        self.assertTrue(Token.objects.filter(pk=linked_token.pk).exists())
        self.assertEqual(AuditLog.objects.count(), before_audits)

    def test_soft_delete_client_http_404_on_already_deleted_and_project_guard_preserved(self):
        from apps.clients.services import ClientDeletionBlockedError
        from apps.projects.models import Project

        client_rec = create_client(user=self.founder, validated_data={"name": "HTTP Guard Client"})
        project = Project.objects.create(client=client_rec, name="Blocking Project")
        stale_client = Client.objects.get(pk=client_rec.pk)

        with self.assertRaises(ClientDeletionBlockedError):
            soft_delete_client(user=self.founder, client=stale_client)

        project.delete()
        detail_url = reverse("client-detail", kwargs={"client_id": client_rec.pk})
        self.assertEqual(self.client.delete(detail_url, **self.founder_header).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(detail_url, **self.founder_header).status_code, status.HTTP_404_NOT_FOUND)


class ClientUpdateL7M4Tests(APITestCase):
    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.l7m4@clients.test",
            password="test-password-l7m4",
            role=UserRole.FOUNDER,
        )
        self.crm_client = create_client(user=self.founder, validated_data={"name": "Update L7M4 Client"})

    def test_update_client_stale_deleted_missing_and_audit_rollback(self):
        from apps.clients.services import ClientNotFoundError, update_client

        audit_before = AuditLog.objects.count()
        with patch("apps.audit.services.log_update", side_effect=RuntimeError("client update audit failed")):
            with self.assertRaises(RuntimeError):
                update_client(user=self.founder, client=self.crm_client, validated_data={"name": "Should Rollback"})
        self.crm_client.refresh_from_db()
        self.assertEqual(self.crm_client.name, "Update L7M4 Client")
        self.assertEqual(AuditLog.objects.count(), audit_before)

        stale_client = Client.objects.get(pk=self.crm_client.pk)
        soft_delete_client(user=self.founder, client=self.crm_client)
        audit_after_delete = AuditLog.objects.count()

        for bad_client in (stale_client, None, Client(name="Unsaved")):
            with self.assertRaises(ClientNotFoundError):
                update_client(user=self.founder, client=bad_client, validated_data={"name": "Resurrect?"})

        refreshed = Client.all_objects.get(pk=self.crm_client.pk)
        self.assertTrue(refreshed.is_deleted)
        self.assertEqual(refreshed.name, "Update L7M4 Client")
        self.assertEqual(AuditLog.objects.count(), audit_after_delete)




