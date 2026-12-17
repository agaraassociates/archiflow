from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.clients.models import Client
from apps.projects.constants import CommentVisibility, ProjectStatus, QueryStatus
from apps.projects.models import ClientQuery, ClientQueryComment, Project
from apps.projects.services import (
    InactiveProjectQueryError,
    InternalCommentForbiddenError,
    InvalidQueryStatusTransitionError,
    ProjectPermanentDeleteBlockedError,
    QueryNotFoundError,
    create_query,
    create_query_comment,
    delete_query,
    delete_query_comment,
    permanent_delete_project,
    soft_delete_project,
    update_query_status,
)


class ClientQueriesAndCommentsComprehensiveTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        # 1. CRM Clients
        self.crm_client_a = Client.objects.create(
            name="Client A Enterprise",
            email="client_a@test.com",
            company="Company A",
        )
        self.crm_client_b = Client.objects.create(
            name="Client B Logistics",
            email="client_b@test.com",
            company="Company B",
        )

        # 2. Client Users
        self.user_a = User.objects.create_user(
            email="client_a@test.com",
            password="test-password-123",
            first_name="Alice",
            last_name="ClientA",
            role=UserRole.CLIENT,
            client=self.crm_client_a,
            is_staff=False,
        )
        self.token_a = Token.objects.create(user=self.user_a)
        self.auth_a = {"HTTP_AUTHORIZATION": f"Token {self.token_a.key}"}

        self.user_b = User.objects.create_user(
            email="client_b@test.com",
            password="test-password-123",
            first_name="Bob",
            last_name="ClientB",
            role=UserRole.CLIENT,
            client=self.crm_client_b,
            is_staff=False,
        )
        self.token_b = Token.objects.create(user=self.user_b)
        self.auth_b = {"HTTP_AUTHORIZATION": f"Token {self.token_b.key}"}

        # 3. Staff Users
        self.admin = User.objects.create_superuser(
            email="admin@archiflow.test",
            password="test-password-123",
            first_name="Arun",
            last_name="Admin",
            role=UserRole.ADMIN,
            restrictions={"queries.view": True, "queries.manage": True},
        )
        self.admin_token = Token.objects.create(user=self.admin)
        self.auth_admin = {"HTTP_AUTHORIZATION": f"Token {self.admin_token.key}"}

        self.cofounder = User(
            email="cofounder@archiflow.test",
            first_name="Chetan",
            last_name="CoFounder",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            restrictions={},
        )
        self.cofounder.set_password("test-password-123")
        self.cofounder.save()
        self.cofounder_token = Token.objects.create(user=self.cofounder)
        self.auth_cofounder = {"HTTP_AUTHORIZATION": f"Token {self.cofounder_token.key}"}

        # 4. Projects
        self.project_a = Project.objects.create(
            client=self.crm_client_a,
            name="Alpha Residence",
            status=ProjectStatus.IN_PROGRESS,
        )
        self.project_a_completed = Project.objects.create(
            client=self.crm_client_a,
            name="Alpha Completed Tower",
            status=ProjectStatus.COMPLETED,
        )
        self.project_b = Project.objects.create(
            client=self.crm_client_b,
            name="Beta Villa",
            status=ProjectStatus.PLANNING,
        )

    # -------------------------------------------------------------
    # A. Query Creation & Retrieval Tests
    # -------------------------------------------------------------
    def test_client_create_query_success(self):
        url = reverse("project-query-list-create", kwargs={"project_id": self.project_a.pk})
        payload = {
            "subject": "Electrical layout switchboard placement",
            "description": "Please confirm the location of the main bedroom switches.",
        }
        res = self.client.post(url, payload, format="json", **self.auth_a)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res.data["success"])
        data = res.data["data"]
        self.assertEqual(data["subject"], payload["subject"])
        self.assertEqual(data["description"], payload["description"])
        self.assertEqual(data["status"], QueryStatus.OPEN)
        self.assertEqual(data["projectId"], self.project_a.pk)
        self.assertEqual(data["projectName"], self.project_a.name)
        self.assertEqual(data["createdBy"]["id"], self.user_a.pk)
        self.assertEqual(data["createdBy"]["role"], UserRole.CLIENT)
        self.assertIsNone(data["resolvedAt"])
        self.assertEqual(data["commentsCount"], 0)

        # Database record check
        query = ClientQuery.objects.get(pk=data["id"])
        self.assertEqual(query.subject, payload["subject"])
        self.assertEqual(query.created_by, self.user_a)
        self.assertEqual(query.project, self.project_a)

    def test_client_create_query_missing_fields_fails(self):
        url = reverse("project-query-list-create", kwargs={"project_id": self.project_a.pk})
        # Empty payload
        res = self.client.post(url, {}, format="json", **self.auth_a)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(res.data["success"])
        self.assertIn("subject", res.data["errors"])
        self.assertIn("description", res.data["errors"])

        # Blank whitespace
        res2 = self.client.post(url, {"subject": "   ", "description": "  "}, format="json", **self.auth_a)
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)

    def test_client_cannot_create_query_on_inactive_project(self):
        url = reverse("project-query-list-create", kwargs={"project_id": self.project_a_completed.pk})
        payload = {"subject": "Post completion query", "description": "Need drawings"}
        res = self.client.post(url, payload, format="json", **self.auth_a)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("active", str(res.data["errors"]).lower())

    def test_staff_can_create_query_on_any_project(self):
        url = reverse("project-query-list-create", kwargs={"project_id": self.project_a.pk})
        payload = {"subject": "Internal Site Notice", "description": "Soil test required before excavation."}
        res = self.client.post(url, payload, format="json", **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["data"]["createdBy"]["id"], self.admin.pk)

    def test_client_list_queries_scoped_to_own_project(self):
        # Create queries for project A and project B
        q_a1 = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Query A1",
            description="Desc A1",
            status=QueryStatus.OPEN,
        )
        q_a2 = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.admin,
            subject="Query A2",
            description="Desc A2",
            status=QueryStatus.IN_PROGRESS,
        )
        ClientQuery.objects.create(
            project=self.project_b,
            created_by=self.user_b,
            subject="Query B1",
            description="Desc B1",
            status=QueryStatus.OPEN,
        )

        url = reverse("project-query-list-create", kwargs={"project_id": self.project_a.pk})
        res = self.client.get(url, **self.auth_a)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["count"], 2)
        returned_ids = [q["id"] for q in res.data["data"]]
        self.assertIn(q_a1.pk, returned_ids)
        self.assertIn(q_a2.pk, returned_ids)

        # Filtering by status
        res_open = self.client.get(f"{url}?status=open", **self.auth_a)
        self.assertEqual(res_open.status_code, status.HTTP_200_OK)
        self.assertEqual(res_open.data["count"], 1)
        self.assertEqual(res_open.data["data"][0]["id"], q_a1.pk)

    def test_client_get_query_detail_success(self):
        q = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Detailed Question",
            description="Complete description text",
        )
        url = reverse("query-detail", kwargs={"query_id": q.pk})
        res = self.client.get(url, **self.auth_a)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["data"]["id"], q.pk)
        self.assertEqual(res.data["data"]["subject"], "Detailed Question")
        self.assertIn("comments", res.data["data"])

    # -------------------------------------------------------------
    # B. Cross-Client Isolation (IDOR Protection) Tests
    # -------------------------------------------------------------
    def test_client_a_cannot_access_client_b_queries_returns_404(self):
        # 1. Client A cannot list Client B's project queries
        url_list = reverse("project-query-list-create", kwargs={"project_id": self.project_b.pk})
        res_list = self.client.get(url_list, **self.auth_a)
        self.assertEqual(res_list.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(res_list.data["errors"]["non_field_errors"][0], "Project not found.")

        # 2. Client A cannot post query to Client B's project
        res_post = self.client.post(url_list, {"subject": "Hack", "description": "Hack"}, format="json", **self.auth_a)
        self.assertEqual(res_post.status_code, status.HTTP_404_NOT_FOUND)

        # 3. Client A cannot retrieve Client B's query detail
        q_b = ClientQuery.objects.create(
            project=self.project_b,
            created_by=self.user_b,
            subject="Secret B Query",
            description="Confidential B Details",
        )
        url_detail = reverse("query-detail", kwargs={"query_id": q_b.pk})
        res_detail = self.client.get(url_detail, **self.auth_a)
        self.assertEqual(res_detail.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(res_detail.data["errors"]["non_field_errors"][0], "Query not found.")

        # 4. Client A cannot post comment to Client B's query
        url_comment = reverse("query-comment-list-create", kwargs={"query_id": q_b.pk})
        res_com_post = self.client.post(url_comment, {"content": "Intrusion"}, format="json", **self.auth_a)
        self.assertEqual(res_com_post.status_code, status.HTTP_404_NOT_FOUND)

        # 5. Client A cannot list comments on Client B's query
        res_com_list = self.client.get(url_comment, **self.auth_a)
        self.assertEqual(res_com_list.status_code, status.HTTP_404_NOT_FOUND)

    # -------------------------------------------------------------
    # C. Status Lifecycle & Permissions Tests
    # -------------------------------------------------------------
    def test_client_cannot_change_query_status_returns_403(self):
        q = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Status Change Test",
            description="Testing permissions",
            status=QueryStatus.OPEN,
        )
        url = reverse("query-status-update", kwargs={"query_id": q.pk})
        res = self.client.patch(url, {"status": QueryStatus.RESOLVED}, format="json", **self.auth_a)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Client accounts cannot perform administrative actions", str(res.data))
        q.refresh_from_db()
        self.assertEqual(q.status, QueryStatus.OPEN)

    def test_staff_can_update_query_status_valid_lifecycle(self):
        q = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Lifecycle Test",
            description="Testing transitions",
            status=QueryStatus.OPEN,
        )
        url = reverse("query-status-update", kwargs={"query_id": q.pk})

        # 1. OPEN -> IN_PROGRESS
        res1 = self.client.patch(url, {"status": QueryStatus.IN_PROGRESS}, format="json", **self.auth_admin)
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        self.assertEqual(res1.data["data"]["status"], QueryStatus.IN_PROGRESS)
        q.refresh_from_db()
        self.assertEqual(q.status, QueryStatus.IN_PROGRESS)
        self.assertIsNone(q.resolved_at)

        # 2. IN_PROGRESS -> RESOLVED
        res2 = self.client.patch(url, {"status": "RESOLVED"}, format="json", **self.auth_admin)
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertEqual(res2.data["data"]["status"], QueryStatus.RESOLVED)
        q.refresh_from_db()
        self.assertEqual(q.status, QueryStatus.RESOLVED)
        self.assertIsNotNone(q.resolved_at)
        self.assertEqual(q.resolved_by, self.admin)

        # 3. RESOLVED -> CLOSED
        res3 = self.client.patch(url, {"status": QueryStatus.CLOSED}, format="json", **self.auth_admin)
        self.assertEqual(res3.status_code, status.HTTP_200_OK)
        self.assertEqual(res3.data["data"]["status"], QueryStatus.CLOSED)

        # 4. CLOSED -> OPEN (reopened)
        res4 = self.client.patch(url, {"status": QueryStatus.OPEN}, format="json", **self.auth_admin)
        self.assertEqual(res4.status_code, status.HTTP_200_OK)
        q.refresh_from_db()
        self.assertEqual(q.status, QueryStatus.OPEN)
        self.assertIsNone(q.resolved_at)
        self.assertIsNone(q.resolved_by)

    def test_staff_update_query_status_invalid_transition_returns_400(self):
        q = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Invalid Transition Test",
            description="Testing invalid jumps",
            status=QueryStatus.CLOSED,
        )
        url = reverse("query-status-update", kwargs={"query_id": q.pk})
        # CLOSED cannot transition directly to RESOLVED
        res = self.client.patch(url, {"status": QueryStatus.RESOLVED}, format="json", **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Cannot transition", str(res.data["errors"]))

        # Non-existent status name
        res_bogus = self.client.patch(url, {"status": "bogus_status"}, format="json", **self.auth_admin)
        self.assertEqual(res_bogus.status_code, status.HTTP_400_BAD_REQUEST)

    # -------------------------------------------------------------
    # D. Comments & Visibility Tests
    # -------------------------------------------------------------
    def test_client_and_staff_comments_visibility_isolation(self):
        q = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Comments Isolation Test",
            description="Testing comment separation",
        )
        url = reverse("query-comment-list-create", kwargs={"query_id": q.pk})

        # 1. Client creates CLIENT_VISIBLE comment
        res_c1 = self.client.post(url, {"content": "Client public note"}, format="json", **self.auth_a)
        self.assertEqual(res_c1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_c1.data["data"]["visibility"], CommentVisibility.CLIENT_VISIBLE)

        # 2. Staff creates CLIENT_VISIBLE reply
        res_s1 = self.client.post(
            url,
            {"content": "Studio team response to client", "visibility": CommentVisibility.CLIENT_VISIBLE},
            format="json",
            **self.auth_admin,
        )
        self.assertEqual(res_s1.status_code, status.HTTP_201_CREATED)

        # 3. Staff creates INTERNAL comment
        res_s2 = self.client.post(
            url,
            {"content": "INTERNAL: Contractor quoted double price", "visibility": CommentVisibility.INTERNAL},
            format="json",
            **self.auth_admin,
        )
        self.assertEqual(res_s2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_s2.data["data"]["visibility"], CommentVisibility.INTERNAL)

        # 4. Client retrieves comments feed: strictly excludes INTERNAL comment
        client_feed = self.client.get(url, **self.auth_a)
        self.assertEqual(client_feed.status_code, status.HTTP_200_OK)
        self.assertEqual(client_feed.data["count"], 2)
        client_contents = [c["content"] for c in client_feed.data["data"]]
        self.assertIn("Client public note", client_contents)
        self.assertIn("Studio team response to client", client_contents)
        self.assertNotIn("Contractor quoted double price", str(client_feed.data["data"]))

        # 5. Staff retrieves comments feed: includes all 3 comments
        staff_feed = self.client.get(url, **self.auth_admin)
        self.assertEqual(staff_feed.status_code, status.HTTP_200_OK)
        self.assertEqual(staff_feed.data["count"], 3)
        self.assertIn("Contractor quoted double price", str(staff_feed.data["data"]))

        # 6. Check query detail endpoint commentCount & comments array for Client
        q_url = reverse("query-detail", kwargs={"query_id": q.pk})
        detail_res = self.client.get(q_url, **self.auth_a)
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_res.data["data"]["commentsCount"], 2)  # only client-visible counted
        self.assertEqual(len(detail_res.data["data"]["comments"]), 2)
        self.assertNotIn("Contractor quoted double price", str(detail_res.data["data"]["comments"]))

    def test_client_cannot_create_internal_comment_returns_400(self):
        q = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Internal Exploit Attempt",
            description="Testing visibility injection",
        )
        url = reverse("query-comment-list-create", kwargs={"query_id": q.pk})
        res = self.client.post(
            url,
            {"content": "Secret note", "visibility": CommentVisibility.INTERNAL},
            format="json",
            **self.auth_a,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("visibility", res.data["errors"])
        self.assertIn("cannot create internal comments", str(res.data["errors"]))

    # -------------------------------------------------------------
    # E. Author Sanitization & Privacy Tests
    # -------------------------------------------------------------
    def test_author_sanitization_in_client_query_and_comments(self):
        q = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.admin,
            subject="Studio Initiated Query",
            description="Regarding foundation checks",
        )
        ClientQueryComment.objects.create(
            query=q,
            author=self.admin,
            content="Please review attachments.",
            visibility=CommentVisibility.CLIENT_VISIBLE,
        )

        url = reverse("query-comment-list-create", kwargs={"query_id": q.pk})
        res = self.client.get(url, **self.auth_a)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        author = res.data["data"][0]["author"]
        self.assertIn("Studio Team", author["name"])
        self.assertNotIn("admin@archiflow.test", str(author))

    # -------------------------------------------------------------
    # F. Audit Logging & Timeline Tests
    # -------------------------------------------------------------
    def test_audit_logging_and_activity_timeline_integration(self):
        # 1. Client creates query -> audit CREATE ClientQuery
        url = reverse("project-query-list-create", kwargs={"project_id": self.project_a.pk})
        res = self.client.post(
            url,
            {"subject": "Audited Question", "description": "Audit check"},
            format="json",
            **self.auth_a,
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        query_id = res.data["data"]["id"]

        audit_create = AuditLog.objects.filter(entity_type="ClientQuery", entity_id=str(query_id)).first()
        self.assertIsNotNone(audit_create)
        self.assertEqual(audit_create.action, "CREATE")
        self.assertEqual(audit_create.new_value["subject"], "Audited Question")

        # 2. Staff adds internal comment -> audit does NOT leak internal text
        com_url = reverse("query-comment-list-create", kwargs={"query_id": query_id})
        self.client.post(
            com_url,
            {"content": "INTERNAL SENSITIVE FINANCIAL MARGIN", "visibility": CommentVisibility.INTERNAL},
            format="json",
            **self.auth_admin,
        )
        audit_comment = AuditLog.objects.filter(entity_type="ClientQueryComment").first()
        self.assertIsNotNone(audit_comment)
        self.assertTrue(audit_comment.new_value.get("internal"))
        self.assertNotIn("FINANCIAL MARGIN", str(audit_comment.new_value))

        # 3. Query appears in project activity timeline
        act_url = reverse("project-activity-list", kwargs={"project_id": self.project_a.pk})
        act_res = self.client.get(act_url, **self.auth_a)
        self.assertEqual(act_res.status_code, status.HTTP_200_OK)
        act_titles = [a["title"] for a in act_res.data["data"]]
        self.assertIn("Query created", act_titles)
        self.assertNotIn("FINANCIAL MARGIN", str(act_res.data["data"]))

    # -------------------------------------------------------------
    # G. Authentication & Permission Boundaries
    # -------------------------------------------------------------
    def test_unauthenticated_requests_return_401(self):
        urls = [
            reverse("project-query-list-create", kwargs={"project_id": self.project_a.pk}),
            reverse("query-detail", kwargs={"query_id": 999}),
            reverse("query-status-update", kwargs={"query_id": 999}),
            reverse("query-comment-list-create", kwargs={"query_id": 999}),
        ]
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)
            self.assertEqual(self.client.post(url, {}).status_code, status.HTTP_401_UNAUTHORIZED)
            self.assertEqual(self.client.patch(url, {}).status_code, status.HTTP_401_UNAUTHORIZED)

    # -------------------------------------------------------------

    # H. Reply Edit & Delete Tests (Phase 3 UI & Reply Management)

    # -------------------------------------------------------------

    def test_founder_admin_edit_own_reply_success(self):

        query = ClientQuery.objects.create(project=self.project_a, created_by=self.user_a, subject="Test Q", description="Desc")

        comment = ClientQueryComment.objects.create(query=query, author=self.admin, content="Initial admin reply", visibility=CommentVisibility.CLIENT_VISIBLE)



        url = reverse("query-comment-detail", kwargs={"query_id": query.pk, "comment_id": comment.pk})

        res = self.client.patch(url, {"content": "Updated admin reply", "visibility": CommentVisibility.INTERNAL}, format="json", **self.auth_admin)

        self.assertEqual(res.status_code, status.HTTP_200_OK)

        self.assertTrue(res.data["success"])

        self.assertEqual(res.data["data"]["content"], "Updated admin reply")

        self.assertEqual(res.data["data"]["visibility"], CommentVisibility.INTERNAL)



        comment.refresh_from_db()

        self.assertEqual(comment.content, "Updated admin reply")

        self.assertEqual(comment.visibility, CommentVisibility.INTERNAL)



        # Verify Audit Log

        audit = AuditLog.objects.filter(entity_type="ClientQueryComment", entity_id=str(comment.pk), action="UPDATE").first()

        self.assertIsNotNone(audit)



    def test_founder_admin_attempt_edit_other_user_reply_forbidden(self):

        query = ClientQuery.objects.create(project=self.project_a, created_by=self.user_a, subject="Test Q", description="Desc")

        comment = ClientQueryComment.objects.create(query=query, author=self.user_a, content="Client original text", visibility=CommentVisibility.CLIENT_VISIBLE)



        url = reverse("query-comment-detail", kwargs={"query_id": query.pk, "comment_id": comment.pk})

        res = self.client.patch(url, {"content": "Admin trying to edit client reply"}, format="json", **self.auth_admin)

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        self.assertFalse(res.data["success"])

        self.assertIn("not permitted to edit another user's reply", res.data["errors"]["non_field_errors"][0])



        comment.refresh_from_db()

        self.assertEqual(comment.content, "Client original text")



    def test_client_edit_own_reply_success(self):

        query = ClientQuery.objects.create(project=self.project_a, created_by=self.user_a, subject="Test Q", description="Desc")

        comment = ClientQueryComment.objects.create(query=query, author=self.user_a, content="Client original text", visibility=CommentVisibility.CLIENT_VISIBLE)



        url = reverse("query-comment-detail", kwargs={"query_id": query.pk, "comment_id": comment.pk})

        res = self.client.patch(url, {"content": "Client revised question"}, format="json", **self.auth_a)

        self.assertEqual(res.status_code, status.HTTP_200_OK)

        self.assertTrue(res.data["success"])

        self.assertEqual(res.data["data"]["content"], "Client revised question")

        self.assertEqual(res.data["data"]["visibility"], CommentVisibility.CLIENT_VISIBLE)



        comment.refresh_from_db()

        self.assertEqual(comment.content, "Client revised question")



    def test_client_attempt_edit_other_user_reply_forbidden(self):

        query = ClientQuery.objects.create(project=self.project_a, created_by=self.user_a, subject="Test Q", description="Desc")

        comment = ClientQueryComment.objects.create(query=query, author=self.admin, content="Staff reply", visibility=CommentVisibility.CLIENT_VISIBLE)



        url = reverse("query-comment-detail", kwargs={"query_id": query.pk, "comment_id": comment.pk})

        res = self.client.patch(url, {"content": "Client trying to edit staff reply"}, format="json", **self.auth_a)

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        self.assertFalse(res.data["success"])



        comment.refresh_from_db()

        self.assertEqual(comment.content, "Staff reply")



    def test_client_cannot_change_visibility_to_internal_on_edit(self):

        query = ClientQuery.objects.create(project=self.project_a, created_by=self.user_a, subject="Test Q", description="Desc")

        comment = ClientQueryComment.objects.create(query=query, author=self.user_a, content="Client original text", visibility=CommentVisibility.CLIENT_VISIBLE)



        url = reverse("query-comment-detail", kwargs={"query_id": query.pk, "comment_id": comment.pk})

        res = self.client.patch(url, {"content": "Client revised text", "visibility": "internal"}, format="json", **self.auth_a)

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        self.assertFalse(res.data["success"])

        self.assertIn("cannot create internal comments", res.data["errors"]["visibility"][0])



    def test_edit_empty_reply_validation_fails(self):

        query = ClientQuery.objects.create(project=self.project_a, created_by=self.user_a, subject="Test Q", description="Desc")

        comment = ClientQueryComment.objects.create(query=query, author=self.user_a, content="Initial text", visibility=CommentVisibility.CLIENT_VISIBLE)



        url = reverse("query-comment-detail", kwargs={"query_id": query.pk, "comment_id": comment.pk})

        res = self.client.patch(url, {"content": "   "}, format="json", **self.auth_a)

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        self.assertFalse(res.data["success"])

        self.assertIn("content", res.data["errors"])



    def test_edit_reply_preserves_visibility_if_not_specified(self):

        query = ClientQuery.objects.create(project=self.project_a, created_by=self.user_a, subject="Test Q", description="Desc")

        comment = ClientQueryComment.objects.create(query=query, author=self.admin, content="Initial internal note", visibility=CommentVisibility.INTERNAL)



        url = reverse("query-comment-detail", kwargs={"query_id": query.pk, "comment_id": comment.pk})

        res = self.client.patch(url, {"content": "Updated internal note text"}, format="json", **self.auth_admin)

        self.assertEqual(res.status_code, status.HTTP_200_OK)

        self.assertEqual(res.data["data"]["visibility"], CommentVisibility.INTERNAL)



        comment.refresh_from_db()

        self.assertEqual(comment.visibility, CommentVisibility.INTERNAL)



    def test_authorized_reply_deletion_soft_deletes_and_audits(self):

        query = ClientQuery.objects.create(project=self.project_a, created_by=self.user_a, subject="Test Q", description="Desc")

        comment = ClientQueryComment.objects.create(query=query, author=self.user_a, content="Client comment to delete", visibility=CommentVisibility.CLIENT_VISIBLE)



        url = reverse("query-comment-detail", kwargs={"query_id": query.pk, "comment_id": comment.pk})

        res = self.client.delete(url, **self.auth_a)

        self.assertEqual(res.status_code, status.HTTP_200_OK)

        self.assertTrue(res.data["success"])



        # ActiveCommentManager should exclude soft-deleted comment

        self.assertFalse(ClientQueryComment.objects.filter(pk=comment.pk).exists())

        # all_objects can find it

        deleted_c = ClientQueryComment.all_objects.get(pk=comment.pk)

        self.assertTrue(deleted_c.is_deleted)

        self.assertIsNotNone(deleted_c.deleted_at)

        self.assertEqual(deleted_c.deleted_by, self.user_a)



        # Verify Audit Log

        audit = AuditLog.objects.filter(entity_type="ClientQueryComment", entity_id=str(comment.pk), action="DELETE").first()

        self.assertIsNotNone(audit)

        self.assertEqual(audit.user, self.user_a)



    def test_unauthorized_reply_deletion_forbidden(self):

        query = ClientQuery.objects.create(project=self.project_a, created_by=self.user_a, subject="Test Q", description="Desc")

        comment = ClientQueryComment.objects.create(query=query, author=self.user_a, content="Client comment", visibility=CommentVisibility.CLIENT_VISIBLE)



        # Another user attempts delete

        url = reverse("query-comment-detail", kwargs={"query_id": query.pk, "comment_id": comment.pk})

        res = self.client.delete(url, **self.auth_b)

        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND) # user_b cannot even see query on project_a



        # Admin attempts to delete user_a's comment

        res_admin = self.client.delete(url, **self.auth_admin)

        self.assertEqual(res_admin.status_code, status.HTTP_403_FORBIDDEN)

        self.assertIn("not permitted to delete another user's reply", res_admin.data["errors"]["non_field_errors"][0])



        self.assertTrue(ClientQueryComment.objects.filter(pk=comment.pk).exists())



    def test_client_cannot_edit_or_delete_internal_reply_even_if_knowing_id(self):

        query = ClientQuery.objects.create(project=self.project_a, created_by=self.user_a, subject="Test Q", description="Desc")

        internal_comment = ClientQueryComment.objects.create(query=query, author=self.admin, content="Sensitive staff note", visibility=CommentVisibility.INTERNAL)



        url = reverse("query-comment-detail", kwargs={"query_id": query.pk, "comment_id": internal_comment.pk})

        # Client tries patch

        res_patch = self.client.patch(url, {"content": "Hack"}, format="json", **self.auth_a)

        self.assertEqual(res_patch.status_code, status.HTTP_404_NOT_FOUND)



        # Client tries delete

        res_delete = self.client.delete(url, **self.auth_a)

        self.assertEqual(res_delete.status_code, status.HTTP_404_NOT_FOUND)



    def test_deleted_reply_not_returned_in_comments_list(self):

        query = ClientQuery.objects.create(project=self.project_a, created_by=self.user_a, subject="Test Q", description="Desc")

        c1 = ClientQueryComment.objects.create(query=query, author=self.user_a, content="Active reply", visibility=CommentVisibility.CLIENT_VISIBLE)

        c2 = ClientQueryComment.objects.create(query=query, author=self.user_a, content="Deleted reply", visibility=CommentVisibility.CLIENT_VISIBLE, is_deleted=True)



        list_url = reverse("query-comment-list-create", kwargs={"query_id": query.pk})

        res = self.client.get(list_url, **self.auth_a)

        self.assertEqual(res.status_code, status.HTTP_200_OK)

        comment_ids = [c["id"] for c in res.data["data"]]

        self.assertIn(c1.pk, comment_ids)

        self.assertNotIn(c2.pk, comment_ids)

    # -------------------------------------------------------------------------
    # Section I: Client Original Query Edit & Delete
    # -------------------------------------------------------------------------

    def test_client_successfully_edits_own_original_query(self):
        query = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Original Subject",
            description="Original description text",
            status=QueryStatus.OPEN,
        )

        url = reverse("query-detail", kwargs={"query_id": query.pk})
        payload = {
            "subject": "Updated Subject Title",
            "description": "Updated detailed description of the query.",
        }

        res = self.client.patch(url, payload, format="json", **self.auth_a)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data["success"])
        self.assertEqual(res.data["data"]["subject"], "Updated Subject Title")
        self.assertEqual(res.data["data"]["description"], "Updated detailed description of the query.")

        query.refresh_from_db()
        self.assertEqual(query.subject, "Updated Subject Title")
        self.assertEqual(query.description, "Updated detailed description of the query.")
        self.assertEqual(query.status, QueryStatus.OPEN)
        self.assertEqual(query.project_id, self.project_a.pk)
        self.assertEqual(query.created_by_id, self.user_a.pk)

        # Audit log verification
        audit = AuditLog.objects.filter(
            entity_type="ClientQuery",
            entity_id=str(query.pk),
            action="UPDATE",
        ).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.user, self.user_a)

    def test_client_successfully_soft_deletes_own_original_query(self):
        query = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Query To Delete",
            description="This will be deleted.",
            status=QueryStatus.OPEN,
        )

        url = reverse("query-detail", kwargs={"query_id": query.pk})
        res = self.client.delete(url, **self.auth_a)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data["success"])

        query.refresh_from_db()
        self.assertTrue(query.is_deleted)
        self.assertIsNotNone(query.deleted_at)
        self.assertEqual(query.deleted_by, self.user_a)

        # ActiveQueryManager excludes soft-deleted query
        self.assertFalse(ClientQuery.objects.filter(pk=query.pk).exists())
        self.assertTrue(ClientQuery.all_objects.filter(pk=query.pk, is_deleted=True).exists())

        # Audit log verification
        audit = AuditLog.objects.filter(
            entity_type="ClientQuery",
            entity_id=str(query.pk),
            action="DELETE",
        ).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.user, self.user_a)

    def test_client_cannot_edit_another_clients_query(self):
        # 1. Query created by user_a on project_a
        query_a = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Client A Query",
            description="Client A text",
        )

        url = reverse("query-detail", kwargs={"query_id": query_a.pk})

        # Client B (different client/project) gets 404 (no information leakage)
        res_b = self.client.patch(url, {"description": "Hacked"}, format="json", **self.auth_b)
        self.assertEqual(res_b.status_code, status.HTTP_404_NOT_FOUND)

        # 2. Staff creates a query on project_a (user_a can see project_a, but is not the creator)
        query_staff = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.admin,
            subject="Staff Query on Project A",
            description="Created by staff",
        )
        url_staff_query = reverse("query-detail", kwargs={"query_id": query_staff.pk})
        res_user_a_edit = self.client.patch(url_staff_query, {"description": "Client trying to edit"}, format="json", **self.auth_a)
        self.assertEqual(res_user_a_edit.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("not permitted to edit another user's query", res_user_a_edit.data["errors"]["non_field_errors"][0])

        query_a.refresh_from_db()
        self.assertEqual(query_a.description, "Client A text")
        query_staff.refresh_from_db()
        self.assertEqual(query_staff.description, "Created by staff")

    def test_client_cannot_delete_another_clients_query(self):
        query_a = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Client A Query",
            description="Client A text",
        )

        url = reverse("query-detail", kwargs={"query_id": query_a.pk})

        # Client B gets 404
        res_b = self.client.delete(url, **self.auth_b)
        self.assertEqual(res_b.status_code, status.HTTP_404_NOT_FOUND)

        # Staff query on project_a cannot be deleted by user_a
        query_staff = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.admin,
            subject="Staff Query",
            description="Created by staff",
        )
        url_staff_query = reverse("query-detail", kwargs={"query_id": query_staff.pk})
        res_user_a_del = self.client.delete(url_staff_query, **self.auth_a)
        self.assertEqual(res_user_a_del.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("not permitted to delete another user's query", res_user_a_del.data["errors"]["non_field_errors"][0])

        self.assertTrue(ClientQuery.objects.filter(pk=query_a.pk).exists())
        self.assertTrue(ClientQuery.objects.filter(pk=query_staff.pk).exists())

    def test_empty_query_content_is_rejected(self):
        query = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Valid Subject",
            description="Valid Description",
        )
        url = reverse("query-detail", kwargs={"query_id": query.pk})

        # Whitespace-only description
        res1 = self.client.patch(url, {"description": "    "}, format="json", **self.auth_a)
        self.assertEqual(res1.status_code, status.HTTP_400_BAD_REQUEST)

        # Empty description string
        res2 = self.client.patch(url, {"description": ""}, format="json", **self.auth_a)
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)

        # Whitespace-only subject
        res3 = self.client.patch(url, {"subject": "   "}, format="json", **self.auth_a)
        self.assertEqual(res3.status_code, status.HTTP_400_BAD_REQUEST)

        # Empty body
        res4 = self.client.patch(url, {}, format="json", **self.auth_a)
        self.assertEqual(res4.status_code, status.HTTP_400_BAD_REQUEST)

        query.refresh_from_db()
        self.assertEqual(query.description, "Valid Description")
        self.assertEqual(query.subject, "Valid Subject")

    def test_deleted_query_excluded_from_active_query_listings(self):
        q_active = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Active Query",
            description="I am active.",
        )
        q_deleted = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Deleted Query",
            description="I am deleted.",
            is_deleted=True,
        )

        list_url = reverse("project-query-list-create", kwargs={"project_id": self.project_a.pk})
        res = self.client.get(list_url, **self.auth_a)
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        ids = [item["id"] for item in res.data["data"]]
        self.assertIn(q_active.pk, ids)
        self.assertNotIn(q_deleted.pk, ids)

        # Detail endpoint returns 404 for deleted query
        detail_url = reverse("query-detail", kwargs={"query_id": q_deleted.pk})
        res_detail = self.client.get(detail_url, **self.auth_a)
        self.assertEqual(res_detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_discussion_comments_and_replies_not_accidentally_deleted_on_query_soft_delete(self):
        query = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Query With Comments",
            description="Will be deleted.",
        )
        c_client = ClientQueryComment.objects.create(
            query=query,
            author=self.user_a,
            content="Client response",
            visibility=CommentVisibility.CLIENT_VISIBLE,
        )
        c_staff = ClientQueryComment.objects.create(
            query=query,
            author=self.admin,
            content="Staff internal response",
            visibility=CommentVisibility.INTERNAL,
        )

        url = reverse("query-detail", kwargs={"query_id": query.pk})
        res = self.client.delete(url, **self.auth_a)
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        # Query is soft-deleted
        query.refresh_from_db()
        self.assertTrue(query.is_deleted)

        # Comments are NOT permanently deleted
        self.assertTrue(ClientQueryComment.objects.filter(pk=c_client.pk).exists())
        self.assertTrue(ClientQueryComment.objects.filter(pk=c_staff.pk).exists())
        c_client.refresh_from_db()
        c_staff.refresh_from_db()
        self.assertFalse(c_client.is_deleted)
        self.assertFalse(c_staff.is_deleted)

    def test_existing_founder_admin_query_management_remains_unaffected(self):
        query = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Status Change Query",
            description="Testing admin status change.",
            status=QueryStatus.OPEN,
        )

        # Admin updates status
        status_url = reverse("query-status-update", kwargs={"query_id": query.pk})
        res = self.client.patch(status_url, {"status": QueryStatus.IN_PROGRESS}, format="json", **self.auth_admin)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        query.refresh_from_db()
        self.assertEqual(query.status, QueryStatus.IN_PROGRESS)

        # Admin gets 403 if attempting to use client original author edit/delete
        detail_url = reverse("query-detail", kwargs={"query_id": query.pk})
        res_admin_edit = self.client.patch(detail_url, {"description": "Admin Edit"}, format="json", **self.auth_admin)
        self.assertEqual(res_admin_edit.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Only the original client author can edit this query", res_admin_edit.data["errors"]["non_field_errors"][0])

        res_admin_del = self.client.delete(detail_url, **self.auth_admin)
        self.assertEqual(res_admin_del.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Only the original client author can delete this query", res_admin_del.data["errors"]["non_field_errors"][0])

    def test_existing_discussion_reply_edit_delete_remains_unaffected(self):
        query = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.user_a,
            subject="Thread with Comments",
            description="Testing reply edit/delete unaffected.",
        )
        comment = ClientQueryComment.objects.create(
            query=query,
            author=self.user_a,
            content="Initial comment text",
            visibility=CommentVisibility.CLIENT_VISIBLE,
        )

        comment_url = reverse("query-comment-detail", kwargs={"query_id": query.pk, "comment_id": comment.pk})

        # Edit reply
        res_edit = self.client.patch(comment_url, {"content": "Updated comment text"}, format="json", **self.auth_a)
        self.assertEqual(res_edit.status_code, status.HTTP_200_OK)
        comment.refresh_from_db()
        self.assertEqual(comment.content, "Updated comment text")

        # Delete reply
        res_del = self.client.delete(comment_url, **self.auth_a)
        self.assertEqual(res_del.status_code, status.HTTP_200_OK)
        comment.refresh_from_db()
        self.assertTrue(comment.is_deleted)


class DirectQueryServiceTests(TestCase):
    """
    Direct service-layer tests for create_query, update_query_status,
    and create_query_comment (RISK-07 M2).
    """

    def setUp(self):
        self.crm_client = Client.objects.create(
            name="Direct Service Client",
            email="direct_client@test.com",
            company="Direct Co",
        )
        self.client_user = User.objects.create_user(
            email="direct_client_user@test.com",
            password="test-password-123",
            first_name="Direct",
            last_name="Client",
            role=UserRole.CLIENT,
            client=self.crm_client,
            is_staff=False,
        )
        self.admin = User.objects.create_superuser(
            email="direct_admin@archiflow.test",
            password="test-password-123",
            first_name="Direct",
            last_name="Admin",
            role=UserRole.ADMIN,
            restrictions={"queries.view": True, "queries.manage": True},
        )
        self.active_project = Project.objects.create(
            client=self.crm_client,
            name="Direct Active Project",
            status=ProjectStatus.IN_PROGRESS,
        )
        self.completed_project = Project.objects.create(
            client=self.crm_client,
            name="Direct Completed Project",
            status=ProjectStatus.COMPLETED,
        )
        self.on_hold_project = Project.objects.create(
            client=self.crm_client,
            name="Direct On Hold Project",
            status=ProjectStatus.ON_HOLD,
        )

    def test_client_create_query_inactive_project_raises_error(self):
        """Clients raising a query on completed or on-hold projects receive InactiveProjectQueryError."""
        initial_count = ClientQuery.objects.count()
        with self.assertRaises(InactiveProjectQueryError):
            create_query(
                user=self.client_user,
                project_id=self.completed_project.pk,
                subject="Completed query attempt",
                description="Should fail for completed project.",
            )
        with self.assertRaises(InactiveProjectQueryError):
            create_query(
                user=self.client_user,
                project_id=self.on_hold_project.pk,
                subject="On hold query attempt",
                description="Should fail for on-hold project.",
            )
        self.assertEqual(ClientQuery.objects.count(), initial_count)

    def test_staff_create_query_inactive_project_succeeds(self):
        """Authorized staff can create queries directly on inactive non-deleted projects."""
        query = create_query(
            user=self.admin,
            project_id=self.completed_project.pk,
            subject="Post-completion snag",
            description="Created directly by staff.",
        )
        self.assertEqual(query.project_id, self.completed_project.pk)
        self.assertEqual(query.status, QueryStatus.OPEN)

    def test_update_query_status_missing_or_deleted_raises_query_not_found(self):
        """update_query_status raises QueryNotFoundError for missing, soft-deleted, or deleted-project queries."""
        with self.assertRaises(QueryNotFoundError):
            update_query_status(
                user=self.admin,
                query_id=999999,
                new_status=QueryStatus.IN_PROGRESS,
            )

        deleted_query = create_query(
            user=self.client_user,
            project_id=self.active_project.pk,
            subject="To Delete Query",
            description="Soft deleted query.",
        )
        deleted_query.is_deleted = True
        deleted_query.save(update_fields=["is_deleted"])
        with self.assertRaises(QueryNotFoundError):
            update_query_status(
                user=self.admin,
                query_id=deleted_query.pk,
                new_status=QueryStatus.IN_PROGRESS,
            )

        project_deleted_query = create_query(
            user=self.client_user,
            project_id=self.active_project.pk,
            subject="Deleted Project Query",
            description="Parent project will be soft deleted.",
        )
        self.active_project.is_deleted = True
        self.active_project.save(update_fields=["is_deleted"])
        with self.assertRaises(QueryNotFoundError):
            update_query_status(
                user=self.admin,
                query_id=project_deleted_query.pk,
                new_status=QueryStatus.IN_PROGRESS,
            )

    def test_create_query_comment_missing_or_deleted_raises_query_not_found(self):
        """create_query_comment raises QueryNotFoundError for missing, soft-deleted, or deleted-project queries."""
        with self.assertRaises(QueryNotFoundError):
            create_query_comment(
                user=self.admin,
                query_id=999999,
                content="Missing query comment",
            )
        with self.assertRaises(QueryNotFoundError):
            create_query_comment(
                user=self.client_user,
                query_id=999999,
                content="Missing query comment from client",
            )

        deleted_query = create_query(
            user=self.client_user,
            project_id=self.active_project.pk,
            subject="Soft deleted target",
            description="Will be soft deleted.",
        )
        deleted_query.is_deleted = True
        deleted_query.save(update_fields=["is_deleted"])
        with self.assertRaises(QueryNotFoundError):
            create_query_comment(
                user=self.admin,
                query_id=deleted_query.pk,
                content="Should not comment on deleted query",
            )

        active_query = create_query(
            user=self.client_user,
            project_id=self.active_project.pk,
            subject="Parent project soft delete",
            description="Parent project will be soft deleted.",
        )
        self.active_project.is_deleted = True
        self.active_project.save(update_fields=["is_deleted"])
        with self.assertRaises(QueryNotFoundError):
            create_query_comment(
                user=self.client_user,
                query_id=active_query.pk,
                content="Should fail when project is soft deleted",
            )

    def test_update_query_status_invalid_status_and_transition_raise_error(self):
        """Invalid status labels and disallowed transitions (closed -> resolved) raise InvalidQueryStatusTransitionError."""
        query = create_query(
            user=self.client_user,
            project_id=self.active_project.pk,
            subject="Transition Validation",
            description="Test invalid status and closed->resolved.",
        )

        with self.assertRaises(InvalidQueryStatusTransitionError):
            update_query_status(
                user=self.admin,
                query_id=query.pk,
                new_status="archived_invalid",
            )
        query.refresh_from_db()
        self.assertEqual(query.status, QueryStatus.OPEN)

        update_query_status(
            user=self.admin,
            query_id=query.pk,
            new_status=QueryStatus.CLOSED,
        )
        with self.assertRaises(InvalidQueryStatusTransitionError):
            update_query_status(
                user=self.admin,
                query_id=query.pk,
                new_status=QueryStatus.RESOLVED,
            )
        query.refresh_from_db()
        self.assertEqual(query.status, QueryStatus.CLOSED)

    def test_reopening_query_clears_resolved_metadata(self):
        """Reopening a resolved or closed query clears resolved_at and resolved_by."""
        query = create_query(
            user=self.client_user,
            project_id=self.active_project.pk,
            subject="Reopen Metadata Check",
            description="Resolve then reopen.",
        )

        resolved = update_query_status(
            user=self.admin,
            query_id=query.pk,
            new_status=QueryStatus.RESOLVED,
        )
        self.assertEqual(resolved.status, QueryStatus.RESOLVED)
        self.assertIsNotNone(resolved.resolved_at)
        self.assertEqual(resolved.resolved_by, self.admin)

        reopened = update_query_status(
            user=self.admin,
            query_id=query.pk,
            new_status=QueryStatus.OPEN,
        )
        reopened.refresh_from_db()
        self.assertEqual(reopened.status, QueryStatus.OPEN)
        self.assertIsNone(reopened.resolved_at)
        self.assertIsNone(reopened.resolved_by)

        closed = update_query_status(
            user=self.admin,
            query_id=query.pk,
            new_status=QueryStatus.CLOSED,
        )
        self.assertIsNotNone(closed.resolved_at)
        self.assertEqual(closed.resolved_by, self.admin)

        in_progress = update_query_status(
            user=self.admin,
            query_id=query.pk,
            new_status=QueryStatus.IN_PROGRESS,
        )
        in_progress.refresh_from_db()
        self.assertEqual(in_progress.status, QueryStatus.IN_PROGRESS)
        self.assertIsNone(in_progress.resolved_at)
        self.assertIsNone(in_progress.resolved_by)

    def test_create_query_comment_unknown_visibility_falls_back_to_client_visible(self):
        """Unknown visibility passed by authorized staff falls back to CommentVisibility.CLIENT_VISIBLE."""
        query = create_query(
            user=self.client_user,
            project_id=self.active_project.pk,
            subject="Visibility Fallback Check",
            description="Test unknown visibility string.",
        )

        comment = create_query_comment(
            user=self.admin,
            query_id=query.pk,
            content="Staff reply with unknown visibility",
            visibility="unknown_visibility_value",
        )
        comment.refresh_from_db()
        self.assertEqual(comment.visibility, CommentVisibility.CLIENT_VISIBLE)

        with self.assertRaises(InternalCommentForbiddenError):
            create_query_comment(
                user=self.client_user,
                query_id=query.pk,
                content="Client internal attempt",
                visibility=CommentVisibility.INTERNAL,
            )

    def test_create_query_audit_failure_rolls_back_transaction(self):
        """Audit failure inside create_query rolls back the ClientQuery creation atomically."""
        initial_queries = ClientQuery.objects.count()
        initial_audits = AuditLog.objects.count()

        with patch("apps.audit.services.log_create", side_effect=RuntimeError("Simulated audit create failure")):
            with self.assertRaises(RuntimeError):
                create_query(
                    user=self.client_user,
                    project_id=self.active_project.pk,
                    subject="Rollback Create Query",
                    description="Must not persist on audit failure.",
                )

        self.assertEqual(ClientQuery.objects.count(), initial_queries)
        self.assertEqual(AuditLog.objects.count(), initial_audits)

    def test_update_query_status_audit_failure_rolls_back_transaction(self):
        """Audit failure inside update_query_status rolls back status and resolution metadata."""
        query = create_query(
            user=self.client_user,
            project_id=self.active_project.pk,
            subject="Rollback Update Query Status",
            description="Must retain open status on audit failure.",
        )
        initial_audits = AuditLog.objects.count()

        with patch("apps.audit.services.log_update", side_effect=RuntimeError("Simulated audit update failure")):
            with self.assertRaises(RuntimeError):
                update_query_status(
                    user=self.admin,
                    query_id=query.pk,
                    new_status=QueryStatus.RESOLVED,
                )

        query.refresh_from_db()
        self.assertEqual(query.status, QueryStatus.OPEN)
        self.assertIsNone(query.resolved_at)
        self.assertIsNone(query.resolved_by)
        self.assertEqual(AuditLog.objects.count(), initial_audits)

    def test_create_query_comment_audit_failure_rolls_back_transaction(self):
        """Audit failure inside create_query_comment rolls back the comment creation atomically."""
        query = create_query(
            user=self.client_user,
            project_id=self.active_project.pk,
            subject="Rollback Create Comment",
            description="Must not persist comment on audit failure.",
        )
        initial_comments = ClientQueryComment.objects.count()
        initial_audits = AuditLog.objects.count()

        with patch("apps.audit.services.log_create", side_effect=RuntimeError("Simulated audit comment failure")):
            with self.assertRaises(RuntimeError):
                create_query_comment(
                    user=self.admin,
                    query_id=query.pk,
                    content="Should roll back completely.",
                    visibility=CommentVisibility.INTERNAL,
                )

        self.assertEqual(ClientQueryComment.objects.count(), initial_comments)
        self.assertEqual(AuditLog.objects.count(), initial_audits)


class ClientQueriesAdminPermissionMatrixTests(TestCase):
    """M5 Category B HTTP Admin permission matrix tests across Query & QueryComment routes."""

    def setUp(self):
        self.client = APIClient()
        self.founder = User.objects.create_superuser(
            email="founder.qry.m5@queries.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_empty = User.objects.create_superuser(
            email="empty.qry.m5@queries.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.admin_view = User.objects.create_superuser(
            email="view.qry.m5@queries.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"queries.view": True},
        )
        self.admin_manage = User.objects.create_superuser(
            email="manage.qry.m5@queries.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"queries.manage": True},
        )
        self.admin_unrelated = User.objects.create_superuser(
            email="proj.qry.m5@queries.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"projects.view": True},
        )
        self.crm_client = Client.objects.create(name="Query M5 Client", email="qm5@test.com")
        self.client_user = User.objects.create_user(
            email="client.qry.m5@queries.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.crm_client,
            is_staff=False,
        )
        self.project = Project.objects.create(
            client=self.crm_client,
            name="Query M5 Project",
            status=ProjectStatus.IN_PROGRESS,
        )
        self.query = create_query(
            user=self.client_user,
            project_id=self.project.pk,
            subject="Lighting Layout Question",
            description="Please confirm pendant drop height.",
        )
        self.staff_comment = create_query_comment(
            user=self.founder,
            query_id=self.query.pk,
            content="Internal note on fixture.",
            visibility=CommentVisibility.INTERNAL,
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_queries_and_comments_admin_single_permission_matrix(self):
        q_list_url = reverse("project-query-list-create", kwargs={"project_id": self.project.pk})
        q_detail_url = reverse("query-detail", kwargs={"query_id": self.query.pk})
        q_status_url = reverse("query-status-update", kwargs={"query_id": self.query.pk})
        c_list_url = reverse("query-comment-list-create", kwargs={"query_id": self.query.pk})
        c_detail_url = reverse(
            "query-comment-detail",
            kwargs={"query_id": self.query.pk, "comment_id": self.staff_comment.pk},
        )

        # Unauthenticated
        for method, url in (
            ("get", q_list_url),
            ("post", q_list_url),
            ("get", q_detail_url),
            ("patch", q_detail_url),
            ("delete", q_detail_url),
            ("patch", q_status_url),
            ("get", c_list_url),
            ("post", c_list_url),
            ("patch", c_detail_url),
            ("delete", c_detail_url),
        ):
            self.assertEqual(getattr(self.client, method)(url).status_code, status.HTTP_401_UNAUTHORIZED)

        # GET query list, query detail, comment list: Founder and queries.view-only succeed; queries.manage-only, unrelated, empty -> 403
        for url in (q_list_url, q_detail_url, c_list_url):
            self.assertEqual(self.client.get(url, **self._auth(self.founder)).status_code, status.HTTP_200_OK)
            self.assertEqual(self.client.get(url, **self._auth(self.admin_view)).status_code, status.HTTP_200_OK)
            for denied in (self.admin_empty, self.admin_manage, self.admin_unrelated):
                self.assertEqual(self.client.get(url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # Write endpoints: queries.view-only, unrelated, empty -> 403
        for denied in (self.admin_empty, self.admin_view, self.admin_unrelated):
            self.assertEqual(
                self.client.post(q_list_url, {"subject": "Denied", "description": "Denied"}, format="json", **self._auth(denied)).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.patch(q_status_url, {"status": QueryStatus.IN_PROGRESS}, format="json", **self._auth(denied)).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.post(c_list_url, {"content": "Denied comment"}, format="json", **self._auth(denied)).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.patch(c_detail_url, {"content": "Denied edit"}, format="json", **self._auth(denied)).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(self.client.delete(c_detail_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # Client cannot change query status (403)
        self.assertEqual(
            self.client.patch(q_status_url, {"status": QueryStatus.IN_PROGRESS}, format="json", **self._auth(self.client_user)).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # queries.manage-only Admin succeeds on POST query, status PATCH, POST comment, PATCH/DELETE own comment
        res_q_create = self.client.post(
            q_list_url,
            {"subject": "Admin Created Query", "description": "Created with queries.manage only."},
            format="json",
            **self._auth(self.admin_manage),
        )
        self.assertEqual(res_q_create.status_code, status.HTTP_201_CREATED)
        q2_id = res_q_create.data["data"]["id"]
        q2_detail = reverse("query-detail", kwargs={"query_id": q2_id})
        q2_status = reverse("query-status-update", kwargs={"query_id": q2_id})

        self.assertEqual(
            self.client.patch(q2_status, {"status": QueryStatus.IN_PROGRESS}, format="json", **self._auth(self.admin_manage)).status_code,
            status.HTTP_200_OK,
        )
        res_c_create = self.client.post(
            reverse("query-comment-list-create", kwargs={"query_id": q2_id}),
            {"content": "Admin reply", "visibility": CommentVisibility.INTERNAL},
            format="json",
            **self._auth(self.admin_manage),
        )
        self.assertEqual(res_c_create.status_code, status.HTTP_201_CREATED)
        c2_detail = reverse(
            "query-comment-detail",
            kwargs={"query_id": q2_id, "comment_id": res_c_create.data["data"]["id"]},
        )
        self.assertEqual(
            self.client.patch(c2_detail, {"content": "Admin edited reply"}, format="json", **self._auth(self.admin_manage)).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(self.client.delete(c2_detail, **self._auth(self.admin_manage)).status_code, status.HTTP_200_OK)

        # update_query / delete_query: strictly original Client author only (studio staff including queries.manage & Founder receive 403)
        for studio_actor in (self.admin_manage, self.admin_view, self.founder):
            self.assertEqual(
                self.client.put(q2_detail, {"subject": "Studio Blocked", "description": "Denied"}, format="json", **self._auth(studio_actor)).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.patch(q_detail_url, {"subject": "Studio Blocked"}, format="json", **self._auth(studio_actor)).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(self.client.delete(q2_detail, **self._auth(studio_actor)).status_code, status.HTTP_403_FORBIDDEN)

        # Original Client author can PATCH/PUT/DELETE own query
        self.assertEqual(
            self.client.put(q_detail_url, {"subject": "Updated by Client Author", "description": "Updated"}, format="json", **self._auth(self.client_user)).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(self.client.delete(q_detail_url, **self._auth(self.client_user)).status_code, status.HTTP_200_OK)


class ProjectPermanentDeleteClientQueryGuardTests(TestCase):
    """
    L5 regression tests ensuring ClientQuery history (active and soft-deleted)
    blocks Project permanent deletion so ClientQuery and ClientQueryComment
    records are never silently CASCADE-deleted.
    """

    def setUp(self):
        self.client = APIClient()
        self.founder = User.objects.create_superuser(
            email="founder.l5.qry@queries.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.founder_token = Token.objects.create(user=self.founder)
        self.founder_auth = {"HTTP_AUTHORIZATION": f"Token {self.founder_token.key}"}

        self.crm_client = Client.objects.create(
            name="L5 Query Preservation Client",
            email="l5.client@queries.test",
        )
        self.client_user = User.objects.create_user(
            email="client.l5.qry@queries.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.crm_client,
            is_staff=False,
        )

    def _create_project(self, *, name, proj_status=ProjectStatus.IN_PROGRESS):
        return Project.objects.create(
            client=self.crm_client,
            name=name,
            status=proj_status,
        )

    def test_active_client_query_blocks_permanent_delete_and_preserves_comments(self):
        project = self._create_project(name="Active Query Guard Project")
        query = create_query(
            user=self.client_user,
            project_id=project.pk,
            subject="Foundation Reinforcement",
            description="Please share structural confirmation.",
        )
        visible_comment = create_query_comment(
            user=self.founder,
            query_id=query.pk,
            content="Drawing revision uploaded.",
            visibility=CommentVisibility.CLIENT_VISIBLE,
        )
        internal_comment = create_query_comment(
            user=self.founder,
            query_id=query.pk,
            content="Internal structural consultant note.",
            visibility=CommentVisibility.INTERNAL,
        )

        soft_delete_project(user=self.founder, project=project)

        with self.assertRaises(ProjectPermanentDeleteBlockedError) as ctx:
            permanent_delete_project(user=self.founder, project_id=project.pk)
        self.assertIn("client query", str(ctx.exception).lower())

        url = reverse("project-permanent-delete", kwargs={"project_id": project.pk})
        resp = self.client.delete(url, **self.founder_auth)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("client query", resp.data["errors"]["non_field_errors"][0].lower())

        self.assertTrue(Project.all_objects.filter(pk=project.pk).exists())
        self.assertTrue(ClientQuery.all_objects.filter(pk=query.pk, is_deleted=False).exists())
        self.assertTrue(
            ClientQueryComment.all_objects.filter(
                pk=visible_comment.pk, visibility=CommentVisibility.CLIENT_VISIBLE, is_deleted=False
            ).exists()
        )
        self.assertTrue(
            ClientQueryComment.all_objects.filter(
                pk=internal_comment.pk, visibility=CommentVisibility.INTERNAL, is_deleted=False
            ).exists()
        )
        self.assertFalse(
            any(
                isinstance(entry.old_value, dict) and entry.old_value.get("permanent_deleted") is True
                for entry in AuditLog.objects.filter(
                    entity_type="Project", entity_id=str(project.pk), action=AuditAction.DELETE
                )
            )
        )

    def test_soft_deleted_client_query_also_blocks_permanent_delete_and_preserves_comments(self):
        project = self._create_project(name="Soft Deleted Query Guard Project")
        query = create_query(
            user=self.client_user,
            project_id=project.pk,
            subject="Window Frame Finish",
            description="Powder coated vs anodized aluminum?",
        )
        client_reply = create_query_comment(
            user=self.client_user,
            query_id=query.pk,
            content="Prefer matte black.",
            visibility=CommentVisibility.CLIENT_VISIBLE,
        )
        staff_visible = create_query_comment(
            user=self.founder,
            query_id=query.pk,
            content="Confirmed matte black powder coating.",
            visibility=CommentVisibility.CLIENT_VISIBLE,
        )
        staff_internal = create_query_comment(
            user=self.founder,
            query_id=query.pk,
            content="Vendor quote margin note.",
            visibility=CommentVisibility.INTERNAL,
        )
        delete_query_comment(user=self.client_user, query_id=query.pk, comment_id=client_reply.pk)
        delete_query(user=self.client_user, query_id=query.pk)
        soft_delete_project(user=self.founder, project=project)

        with self.assertRaises(ProjectPermanentDeleteBlockedError) as ctx:
            permanent_delete_project(user=self.founder, project_id=project.pk)
        self.assertIn("client query", str(ctx.exception).lower())

        url = reverse("project-permanent-delete", kwargs={"project_id": project.pk})
        resp = self.client.delete(url, **self.founder_auth)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("client query", resp.data["errors"]["non_field_errors"][0].lower())

        self.assertTrue(Project.all_objects.filter(pk=project.pk).exists())
        self.assertTrue(ClientQuery.all_objects.filter(pk=query.pk, is_deleted=True).exists())
        self.assertTrue(
            ClientQueryComment.all_objects.filter(
                pk=client_reply.pk, visibility=CommentVisibility.CLIENT_VISIBLE, is_deleted=True
            ).exists()
        )
        self.assertTrue(
            ClientQueryComment.all_objects.filter(
                pk=staff_visible.pk, visibility=CommentVisibility.CLIENT_VISIBLE, is_deleted=False
            ).exists()
        )
        self.assertTrue(
            ClientQueryComment.all_objects.filter(
                pk=staff_internal.pk, visibility=CommentVisibility.INTERNAL, is_deleted=False
            ).exists()
        )

    def test_completed_projects_with_active_or_soft_deleted_query_history_are_blocked(self):
        # Completed project with active ClientQuery
        completed_active = self._create_project(
            name="Completed Project Active Query",
            proj_status=ProjectStatus.COMPLETED,
        )
        q_active = create_query(
            user=self.founder,
            project_id=completed_active.pk,
            subject="Handover Checklist Item",
            description="Sign-off confirmation.",
        )
        c_active = create_query_comment(
            user=self.founder,
            query_id=q_active.pk,
            content="Internal handover record.",
            visibility=CommentVisibility.INTERNAL,
        )

        url_active = reverse("project-permanent-delete", kwargs={"project_id": completed_active.pk})
        resp_active = self.client.delete(url_active, **self.founder_auth)
        self.assertEqual(resp_active.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp_active.data["success"])
        self.assertIn("client query", resp_active.data["errors"]["non_field_errors"][0].lower())
        self.assertTrue(Project.all_objects.filter(pk=completed_active.pk).exists())
        self.assertTrue(ClientQuery.all_objects.filter(pk=q_active.pk).exists())
        self.assertTrue(ClientQueryComment.all_objects.filter(pk=c_active.pk).exists())

        # Project active when client creates & soft-deletes query, then moved to COMPLETED
        completed_soft = self._create_project(
            name="Completed Project Soft Deleted Query",
            proj_status=ProjectStatus.IN_PROGRESS,
        )
        q_soft = create_query(
            user=self.client_user,
            project_id=completed_soft.pk,
            subject="As-Built Measurement",
            description="Archived client question.",
        )
        c_visible = create_query_comment(
            user=self.founder,
            query_id=q_soft.pk,
            content="Shared PDF measurement.",
            visibility=CommentVisibility.CLIENT_VISIBLE,
        )
        c_internal = create_query_comment(
            user=self.founder,
            query_id=q_soft.pk,
            content="Internal QA signoff.",
            visibility=CommentVisibility.INTERNAL,
        )
        delete_query(user=self.client_user, query_id=q_soft.pk)
        completed_soft.status = ProjectStatus.COMPLETED
        completed_soft.save(update_fields=["status"])

        with self.assertRaises(ProjectPermanentDeleteBlockedError) as ctx:
            permanent_delete_project(user=self.founder, project_id=completed_soft.pk)
        self.assertIn("client query", str(ctx.exception).lower())

        url_soft = reverse("project-permanent-delete", kwargs={"project_id": completed_soft.pk})
        resp_soft = self.client.delete(url_soft, **self.founder_auth)
        self.assertEqual(resp_soft.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp_soft.data["success"])
        self.assertIn("client query", resp_soft.data["errors"]["non_field_errors"][0].lower())

        self.assertTrue(Project.all_objects.filter(pk=completed_soft.pk).exists())
        self.assertTrue(ClientQuery.all_objects.filter(pk=q_soft.pk, is_deleted=True).exists())
        self.assertTrue(
            ClientQueryComment.all_objects.filter(
                pk=c_visible.pk, visibility=CommentVisibility.CLIENT_VISIBLE
            ).exists()
        )
        self.assertTrue(
            ClientQueryComment.all_objects.filter(
                pk=c_internal.pk, visibility=CommentVisibility.INTERNAL
            ).exists()
        )

    def test_projects_without_client_query_history_retain_permanent_delete_success(self):
        soft_proj = self._create_project(name="Clean Soft Deleted Project")
        soft_proj_id = soft_proj.pk
        soft_delete_project(user=self.founder, project=soft_proj)

        resp = self.client.delete(
            reverse("project-permanent-delete", kwargs={"project_id": soft_proj_id}),
            **self.founder_auth,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertFalse(Project.all_objects.filter(pk=soft_proj_id).exists())

        soft_audit = AuditLog.objects.filter(
            entity_type="Project", entity_id=str(soft_proj_id), action=AuditAction.DELETE
        ).order_by("-created_at", "-id").first()
        self.assertIsNotNone(soft_audit)
        self.assertTrue(soft_audit.old_value.get("permanent_deleted"))

        completed_proj = self._create_project(
            name="Clean Completed Project",
            proj_status=ProjectStatus.COMPLETED,
        )
        completed_proj_id = completed_proj.pk
        self.assertTrue(permanent_delete_project(user=self.founder, project_id=completed_proj_id))
        self.assertFalse(Project.all_objects.filter(pk=completed_proj_id).exists())

        completed_audit = AuditLog.objects.filter(
            entity_type="Project", entity_id=str(completed_proj_id), action=AuditAction.DELETE
        ).order_by("-created_at", "-id").first()
        self.assertIsNotNone(completed_audit)
        self.assertTrue(completed_audit.old_value.get("permanent_deleted"))

