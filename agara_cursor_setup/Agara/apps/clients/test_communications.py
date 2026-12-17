from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.clients.constants import CommunicationType
from apps.clients.models import Client, ClientCommunication
from apps.clients.services import (
    create_client_communication,
    soft_delete_client_communication,
)


class CRMClientCommunicationsTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        # 1. CRM Clients
        self.crm_client = Client.objects.create(
            name="Rohan Mehra",
            email="rohan@example.com",
            phone="+91 98765 43210",
            company="Mehra Living Spaces",
            city="Bengaluru",
        )
        self.other_client = Client.objects.create(
            name="Anita Desai",
            email="anita@example.com",
            company="Desai Designs",
            city="Mumbai",
        )
        self.deleted_client = Client.objects.create(
            name="Deleted Client Corp",
            email="deleted@example.com",
            is_deleted=True,
        )

        # 2. Staff Users
        self.founder = User.objects.create_user(
            email="founder@archiflow.test",
            password="test-password-123",
            first_name="Vikram",
            last_name="Founder",
            role=UserRole.FOUNDER,
        )
        self.founder_token = Token.objects.create(user=self.founder)
        self.auth_founder = {"HTTP_AUTHORIZATION": f"Token {self.founder_token.key}"}

        self.cofounder = User(
            email="cofounder@archiflow.test",
            first_name="Deepa",
            last_name="CoFounder",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            restrictions={"communications.view": True, "communications.create": True},
        )
        self.cofounder.set_password("test-password-123")
        self.cofounder.save()
        self.cofounder_token = Token.objects.create(user=self.cofounder)
        self.auth_cofounder = {"HTTP_AUTHORIZATION": f"Token {self.cofounder_token.key}"}

        self.admin = User.objects.create_user(
            email="admin@archiflow.test",
            password="test-password-123",
            first_name="Arun",
            last_name="Admin",
            role=UserRole.ADMIN,
            restrictions={"communications.view": True, "communications.create": True},
        )
        self.admin_token = Token.objects.create(user=self.admin)
        self.auth_admin = {"HTTP_AUTHORIZATION": f"Token {self.admin_token.key}"}

        # 3. Client User
        self.client_user = User.objects.create_user(
            email="rohan@client.test",
            password="test-password-123",
            first_name="Rohan",
            last_name="Client",
            role=UserRole.CLIENT,
            client=self.crm_client,
        )
        self.client_token = Token.objects.create(user=self.client_user)
        self.auth_client = {"HTTP_AUTHORIZATION": f"Token {self.client_token.key}"}

        self.url = reverse(
            "client-communication-list-create",
            kwargs={"client_id": self.crm_client.pk},
        )

    # 1. Founder can create and list communications
    def test_founder_can_create_and_list_communications(self):
        payload = {
            "type": "meeting",
            "subject": "Initial Site Discussion",
            "summary": "Met on site to review layout parameters and setbacks.",
            "date": "2026-11-01",
        }
        create_res = self.client.post(self.url, payload, format="json", **self.auth_founder)
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(create_res.data["success"])
        self.assertEqual(create_res.data["data"]["type"], "meeting")
        self.assertEqual(create_res.data["data"]["subject"], "Initial Site Discussion")
        self.assertEqual(create_res.data["data"]["clientId"], self.crm_client.pk)
        self.assertEqual(create_res.data["data"]["author"]["id"], self.founder.pk)
        self.assertEqual(create_res.data["data"]["date"], "2026-11-01")

        list_res = self.client.get(self.url, **self.auth_founder)
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertTrue(list_res.data["success"])
        self.assertEqual(list_res.data["count"], 1)
        self.assertEqual(len(list_res.data["data"]), 1)
        self.assertEqual(list_res.data["data"][0]["subject"], "Initial Site Discussion")

    # 2. Deprecated Co-Founder cannot create or list communications even with restrictions
    def test_cofounder_can_create_and_list_communications(self):
        payload = {
            "type": "call",
            "subject": "Budget Realignment Call",
            "summary": "Reviewed structural quotation adjustments with the client.",
            "date": "2026-11-02",
        }
        create_res = self.client.post(self.url, payload, format="json", **self.auth_cofounder)
        self.assertEqual(create_res.status_code, status.HTTP_403_FORBIDDEN)

        list_res = self.client.get(self.url, **self.auth_cofounder)
        self.assertEqual(list_res.status_code, status.HTTP_403_FORBIDDEN)

    # 3. Admin can create and list communications
    def test_admin_can_create_and_list_communications(self):
        payload = {
            "type": "whatsapp",
            "subject": "Tile Samples Shared",
            "summary": "Sent photos of marble and terrazzo flooring samples.",
            "date": "2026-11-03",
        }
        create_res = self.client.post(self.url, payload, format="json", **self.auth_admin)
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(create_res.data["success"])
        self.assertEqual(create_res.data["data"]["author"]["id"], self.admin.pk)

        list_res = self.client.get(self.url, **self.auth_admin)
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertTrue(list_res.data["success"])
        self.assertEqual(list_res.data["count"], 1)

    # 4. Client cannot list CRM communications (HTTP 403)
    def test_client_cannot_list_crm_communications(self):
        res = self.client.get(self.url, **self.auth_client)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    # 5. Client cannot create CRM communications (HTTP 403)
    def test_client_cannot_create_crm_communications(self):
        payload = {
            "type": "email",
            "subject": "Unauthorized Client Note",
            "summary": "Client attempting to write to internal CRM log.",
            "date": "2026-11-04",
        }
        res = self.client.post(self.url, payload, format="json", **self.auth_client)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    # 6. Anonymous requests return 401
    def test_anonymous_requests_return_401(self):
        get_res = self.client.get(self.url)
        self.assertEqual(get_res.status_code, status.HTTP_401_UNAUTHORIZED)

        post_res = self.client.post(self.url, {"type": "call", "subject": "Test", "summary": "Test", "date": "2026-11-01"}, format="json")
        self.assertEqual(post_res.status_code, status.HTTP_401_UNAUTHORIZED)

    # 7. Invalid communication types return 400
    def test_invalid_communication_type_returns_400(self):
        payload = {
            "type": "pigeon_post",
            "subject": "Invalid Type Check",
            "summary": "Testing unsupported communication channel.",
            "date": "2026-11-05",
        }
        res = self.client.post(self.url, payload, format="json", **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(res.data["success"])
        self.assertIn("type", res.data["errors"])

    # 8. Missing subject, summary, or date returns 400
    def test_missing_subject_returns_400(self):
        payload = {
            "type": "email",
            "subject": "   ",
            "summary": "Some summary note.",
            "date": "2026-11-05",
        }
        res = self.client.post(self.url, payload, format="json", **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(res.data["success"])
        self.assertIn("subject", res.data["errors"])

    def test_missing_summary_returns_400(self):
        payload = {
            "type": "email",
            "subject": "Design Review",
            "summary": "",
            "date": "2026-11-05",
        }
        res = self.client.post(self.url, payload, format="json", **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(res.data["success"])
        self.assertIn("summary", res.data["errors"])

    def test_missing_date_returns_400(self):
        payload = {
            "type": "call",
            "subject": "Status Call",
            "summary": "Called to update on milestone.",
        }
        res = self.client.post(self.url, payload, format="json", **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(res.data["success"])
        self.assertIn("date", res.data["errors"])

    # 9. Invalid client ID returns 404
    def test_invalid_client_id_returns_404(self):
        invalid_url = reverse("client-communication-list-create", kwargs={"client_id": 999999})
        get_res = self.client.get(invalid_url, **self.auth_admin)
        self.assertEqual(get_res.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(get_res.data["success"])

        post_res = self.client.post(
            invalid_url,
            {"type": "email", "subject": "Sub", "summary": "Sum", "date": "2026-11-01"},
            format="json",
            **self.auth_admin,
        )
        self.assertEqual(post_res.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(post_res.data["success"])

    def test_soft_deleted_client_returns_404(self):
        del_url = reverse("client-communication-list-create", kwargs={"client_id": self.deleted_client.pk})
        get_res = self.client.get(del_url, **self.auth_admin)
        self.assertEqual(get_res.status_code, status.HTTP_404_NOT_FOUND)

        post_res = self.client.post(
            del_url,
            {"type": "email", "subject": "Sub", "summary": "Sum", "date": "2026-11-01"},
            format="json",
            **self.auth_admin,
        )
        self.assertEqual(post_res.status_code, status.HTTP_404_NOT_FOUND)

    # 10. Author is derived from authenticated user
    def test_author_is_derived_from_authenticated_user(self):
        payload = {
            "type": "meeting",
            "subject": "Author Spoof Test",
            "summary": "Trying to impersonate another staff member.",
            "date": "2026-11-05",
            "author": self.founder.pk,
            "author_id": self.founder.pk,
            "authorId": self.founder.pk,
        }
        res = self.client.post(self.url, payload, format="json", **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        # Must be authenticated user (admin), NOT founder from body
        self.assertEqual(res.data["data"]["author"]["id"], self.admin.pk)
        comm = ClientCommunication.objects.get(pk=res.data["data"]["id"])
        self.assertEqual(comm.author_id, self.admin.pk)

    # 11. Client association is derived from URL
    def test_client_association_is_derived_from_url(self):
        payload = {
            "type": "email",
            "subject": "Client Spoof Test",
            "summary": "Trying to target another client in payload body.",
            "date": "2026-11-05",
            "client": self.other_client.pk,
            "client_id": self.other_client.pk,
            "clientId": self.other_client.pk,
        }
        res = self.client.post(self.url, payload, format="json", **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        # Must be client from URL (self.crm_client), NOT self.other_client from body
        self.assertEqual(res.data["data"]["clientId"], self.crm_client.pk)
        comm = ClientCommunication.objects.get(pk=res.data["data"]["id"])
        self.assertEqual(comm.client_id, self.crm_client.pk)

    # 12. Communication history ordering is correct
    def test_communication_history_ordering(self):
        c1 = create_client_communication(
            user=self.admin,
            client_id=self.crm_client.pk,
            type="email",
            subject="Older Communication",
            summary="Sent early in the month.",
            communication_date="2026-10-01",
        )
        c2 = create_client_communication(
            user=self.admin,
            client_id=self.crm_client.pk,
            type="meeting",
            subject="Latest Communication",
            summary="Met recently.",
            communication_date="2026-11-05",
        )
        c3 = create_client_communication(
            user=self.admin,
            client_id=self.crm_client.pk,
            type="call",
            subject="Mid-month Communication",
            summary="Mid month check-in.",
            communication_date="2026-10-15",
        )

        res = self.client.get(self.url, **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        returned_ids = [item["id"] for item in res.data["data"]]
        self.assertEqual(returned_ids, [c2.pk, c3.pk, c1.pk])

    # 13. Audit record is created
    def test_audit_record_created_on_communication_create(self):
        initial_count = AuditLog.objects.filter(entity_type="ClientCommunication").count()
        payload = {
            "type": "meeting",
            "subject": "Audit Check Meeting",
            "summary": "Confidential meeting details that must NOT appear in audit log.",
            "date": "2026-11-06",
        }
        res = self.client.post(self.url, payload, format="json", **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        new_count = AuditLog.objects.filter(entity_type="ClientCommunication").count()
        self.assertEqual(new_count, initial_count + 1)

        log = AuditLog.objects.filter(
            entity_type="ClientCommunication",
            entity_id=str(res.data["data"]["id"]),
        ).latest("created_at")

        self.assertEqual(log.action, AuditAction.CREATE)
        self.assertEqual(log.user, self.admin)
        self.assertEqual(log.new_value["client_id"], self.crm_client.pk)
        self.assertEqual(log.new_value["type"], "meeting")
        self.assertEqual(log.new_value["subject"], "Audit Check Meeting")
        self.assertEqual(log.new_value["communication_date"], "2026-11-06")
        self.assertEqual(log.new_value["author_id"], self.admin.pk)
        # Ensure sensitive summary is NOT leaked into audit metadata
        self.assertNotIn("summary", log.new_value)

    # 14. Soft-delete behavior is consistent with existing lifecycle
    def test_soft_deleted_communications_excluded_from_active_list(self):
        c1 = create_client_communication(
            user=self.admin,
            client_id=self.crm_client.pk,
            type="call",
            subject="Communication to be deleted",
            summary="Soft delete test.",
            communication_date="2026-11-01",
        )
        c2 = create_client_communication(
            user=self.admin,
            client_id=self.crm_client.pk,
            type="email",
            subject="Active Communication",
            summary="Should remain visible.",
            communication_date="2026-11-02",
        )

        with self.assertRaises(PermissionDenied):
            soft_delete_client_communication(user=self.admin, communication_id=c1.pk)

        soft_delete_client_communication(user=self.founder, communication_id=c1.pk)

        res = self.client.get(self.url, **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        returned_ids = [item["id"] for item in res.data["data"]]
        self.assertIn(c2.pk, returned_ids)
        self.assertNotIn(c1.pk, returned_ids)

    # 15. Routine communications allowed for canonical Admin with communications.create despite other False flags
    def test_cofounder_restrictions_do_not_block_routine_communications(self):
        self.admin.restrictions = {
            "communications.view": True,
            "communications.create": True,
            "can_manage_users": False,
            "can_delete_projects": False,
            "can_restore_projects": False,
            "can_permanently_delete_records": False,
            "can_manage_finance": False,
            "can_delete_finance": False,
            "can_edit_settings": False,
        }
        self.admin.save()

        payload = {
            "type": "whatsapp",
            "subject": "Admin WhatsApp Log",
            "summary": "Sent update via WhatsApp.",
            "date": "2026-11-07",
        }
        res = self.client.post(self.url, payload, format="json", **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res.data["success"])

    # 16. Date and communication_date alias support
    def test_date_and_communication_date_alias_support(self):
        payload_alias = {
            "type": "meeting",
            "subject": "Using communication_date parameter",
            "summary": "Testing field name interoperability.",
            "communication_date": "2026-11-07",
        }
        res = self.client.post(self.url, payload_alias, format="json", **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["data"]["date"], "2026-11-07")

    # 17. Case-insensitive communication type normalization
    def test_case_insensitive_type_normalization(self):
        payload = {
            "type": "WHATSAPP",
            "subject": "Uppercase Type Check",
            "summary": "Testing case normalization.",
            "date": "2026-11-07",
        }
        res = self.client.post(self.url, payload, format="json", **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["data"]["type"], "whatsapp")

    # 18. Single-permission split between communications.view and communications.create
    def test_communications_single_permission_split(self):
        admin_view_only = User.objects.create_user(
            email="comm.view.only@archiflow.test",
            password="test-password-123",
            role=UserRole.ADMIN,
            restrictions={"communications.view": True},
        )
        admin_create_only = User.objects.create_user(
            email="comm.create.only@archiflow.test",
            password="test-password-123",
            role=UserRole.ADMIN,
            restrictions={"communications.create": True},
        )
        admin_clients_only = User.objects.create_user(
            email="clients.view.only@archiflow.test",
            password="test-password-123",
            role=UserRole.ADMIN,
            restrictions={"clients.view": True},
        )
        admin_empty = User.objects.create_user(
            email="comm.empty@archiflow.test",
            password="test-password-123",
            role=UserRole.ADMIN,
            restrictions={},
        )
        auth_view = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=admin_view_only).key}"}
        auth_create = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=admin_create_only).key}"}
        auth_clients = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=admin_clients_only).key}"}
        auth_empty = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=admin_empty).key}"}

        payload = {"type": "call", "subject": "Followup", "summary": "Discussed timeline.", "date": "2026-11-08"}
        self.assertEqual(self.client.get(self.url, **auth_view).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.post(self.url, payload, format="json", **auth_view).status_code, status.HTTP_403_FORBIDDEN)

        self.assertEqual(self.client.get(self.url, **auth_create).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(self.url, payload, format="json", **auth_create).status_code, status.HTTP_201_CREATED)

        for auth in (auth_clients, auth_empty):
            self.assertEqual(self.client.get(self.url, **auth).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.post(self.url, payload, format="json", **auth).status_code, status.HTTP_403_FORBIDDEN)

