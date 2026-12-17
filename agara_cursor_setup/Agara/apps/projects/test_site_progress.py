from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.calendar.constants import CalendarEventType, MilestoneStatus
from apps.calendar.models import CalendarEvent, ProjectMilestone
from apps.clients.services import create_client
from apps.projects.constants import ProjectStatus
from apps.projects.selectors import get_project_site_progress
from apps.projects.services import create_project, soft_delete_project


class SiteProgressAPITestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@siteprogress.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Site Progress Client"},
            request=None,
        )
        self.project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Site Progress Project",
                "status": ProjectStatus.IN_PROGRESS,
                "progress_percent": 25,
            },
            request=None,
        )
        self.other_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Other Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )
        self.today = timezone.localdate()

    def _milestone_payload(self, **overrides):
        payload = {
            "title": "Foundation Completed",
            "milestone_date": self.today.isoformat(),
            "status": MilestoneStatus.UPCOMING,
        }
        payload.update(overrides)
        return payload

    def test_progress_read(self):
        response = self.client.get(
            reverse("project-progress", kwargs={"project_id": self.project.pk}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertNotIn("progress", response.data)
        self.assertEqual(response.data["data"]["progress"], 25)
        self.assertEqual(response.data["data"]["milestoneSummary"]["total"], 0)

    def test_project_progress_response_contract_is_clean(self):
        response = self.client.get(
            reverse("project-progress", kwargs={"project_id": self.project.pk}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(set(response.data.keys()), {"success", "data"})
        self.assertNotIn("progress", response.data)
        self.assertTrue(response.data["success"])
        self.assertIsInstance(response.data["data"], dict)

        expected_data_keys = {
            "projectId",
            "projectName",
            "status",
            "isActive",
            "progress",
            "milestoneSummary",
        }
        self.assertEqual(set(response.data["data"].keys()), expected_data_keys)

        expected_summary_keys = {
            "total",
            "upcoming",
            "inProgress",
            "completed",
            "delayed",
        }
        self.assertEqual(
            set(response.data["data"]["milestoneSummary"].keys()),
            expected_summary_keys,
        )

    def test_progress_update(self):
        response = self.client.patch(
            reverse("project-progress", kwargs={"project_id": self.project.pk}),
            {"progress_percent": 60},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(set(response.data.keys()), {"success", "data"})
        self.assertNotIn("progress", response.data)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["data"]["progress"], 60)

        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 60)

    def test_project_progress_patch_response_contract_is_clean(self):
        response = self.client.patch(
            reverse("project-progress", kwargs={"project_id": self.project.pk}),
            {"progress_percent": 40},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(set(response.data.keys()), {"success", "data"})
        self.assertNotIn("progress", response.data)
        self.assertTrue(response.data["success"])
        self.assertIsInstance(response.data["data"], dict)

        expected_data_keys = {
            "projectId",
            "projectName",
            "status",
            "isActive",
            "progress",
            "milestoneSummary",
        }
        self.assertEqual(set(response.data["data"].keys()), expected_data_keys)
        self.assertEqual(response.data["data"]["progress"], 40)
        self.assertEqual(response.data["data"]["projectId"], self.project.pk)

        expected_summary_keys = {
            "total",
            "upcoming",
            "inProgress",
            "completed",
            "delayed",
        }
        self.assertEqual(
            set(response.data["data"]["milestoneSummary"].keys()),
            expected_summary_keys,
        )

    def test_invalid_progress_below_zero(self):
        response = self.client.patch(
            reverse("project-progress", kwargs={"project_id": self.project.pk}),
            {"progress_percent": -1},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("progress_percent", response.data["errors"])

    def test_invalid_progress_above_100(self):
        response = self.client.patch(
            reverse("project-progress", kwargs={"project_id": self.project.pk}),
            {"progress_percent": 101},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("progress_percent", response.data["errors"])

    def test_soft_deleted_project_progress_read_returns_not_found(self):
        soft_delete_project(user=self.admin, project=self.project, request=None)
        response = self.client.get(
            reverse("project-progress", kwargs={"project_id": self.project.pk}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_soft_deleted_project_progress_update_returns_not_found(self):
        soft_delete_project(user=self.admin, project=self.project, request=None)
        response = self.client.patch(
            reverse("project-progress", kwargs={"project_id": self.project.pk}),
            {"progress_percent": 50},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_project_scoped_milestone_create_and_list(self):
        create_response = self.client.post(
            reverse("project-site-milestone-list-create", kwargs={"project_id": self.project.pk}),
            self._milestone_payload(),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_response.data["data"]["projectId"], self.project.pk)
        self.assertEqual(create_response.data["data"]["projectName"], self.project.name)
        self.assertNotIn("project", create_response.data["data"])

        list_response = self.client.get(
            reverse("project-site-milestone-list-create", kwargs={"project_id": self.project.pk}),
            **self.auth_header,
        )
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["count"], 1)
        self.assertEqual(list_response.data["data"][0]["projectId"], self.project.pk)
        self.assertNotIn("project", list_response.data["data"][0])

    def test_top_level_milestone_crud(self):
        create_response = self.client.post(
            reverse("site-milestone-list-create"),
            {
                "project_id": self.project.pk,
                **self._milestone_payload(title="Top Level Milestone"),
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        milestone_id = create_response.data["data"]["id"]
        self.assertEqual(create_response.data["data"]["projectId"], self.project.pk)
        self.assertNotIn("project", create_response.data["data"])

        detail_response = self.client.get(
            reverse("site-milestone-detail", kwargs={"milestone_id": milestone_id}),
            **self.auth_header,
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_response.data["data"]["projectId"], self.project.pk)
        self.assertEqual(detail_response.data["data"]["projectName"], self.project.name)
        self.assertNotIn("project", detail_response.data["data"])

        patch_response = self.client.patch(
            reverse("site-milestone-detail", kwargs={"milestone_id": milestone_id}),
            {"status": MilestoneStatus.COMPLETED},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)

        delete_response = self.client.delete(
            reverse("site-milestone-detail", kwargs={"milestone_id": milestone_id}),
            **self.auth_header,
        )
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertFalse(ProjectMilestone.objects.filter(pk=milestone_id).exists())

    def test_reject_milestones_for_deleted_project(self):
        soft_delete_project(user=self.admin, project=self.project, request=None)
        response = self.client.post(
            reverse("project-site-milestone-list-create", kwargs={"project_id": self.project.pk}),
            self._milestone_payload(),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_invalid_calendar_event_project_relationship(self):
        event = CalendarEvent.objects.create(
            project=self.other_project,
            event_type=CalendarEventType.MILESTONE,
            title="Other Project Event",
            event_date=self.today,
        )

        response = self.client.post(
            reverse("project-site-milestone-list-create", kwargs={"project_id": self.project.pk}),
            self._milestone_payload(calendar_event_id=event.pk),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("calendar_event_id", response.data["errors"])

    def test_valid_calendar_event_project_relationship(self):
        event = CalendarEvent.objects.create(
            project=self.project,
            event_type=CalendarEventType.MILESTONE,
            title="Same Project Event",
            event_date=self.today,
        )

        response = self.client.post(
            reverse("project-site-milestone-list-create", kwargs={"project_id": self.project.pk}),
            self._milestone_payload(calendar_event_id=event.pk),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["data"]["calendarEvent"]["id"], event.pk)
        self.assertEqual(response.data["data"]["calendarEvent"]["projectId"], self.project.pk)
        self.assertEqual(response.data["data"]["calendarEvent"]["projectName"], self.project.name)
        self.assertNotIn("project", response.data["data"]["calendarEvent"])

    def test_progress_selector_includes_milestone_summary(self):
        self.client.post(
            reverse("project-site-milestone-list-create", kwargs={"project_id": self.project.pk}),
            self._milestone_payload(status=MilestoneStatus.COMPLETED),
            format="json",
            **self.auth_header,
        )
        self.client.post(
            reverse("project-site-milestone-list-create", kwargs={"project_id": self.project.pk}),
            self._milestone_payload(title="Delayed Milestone", status=MilestoneStatus.DELAYED),
            format="json",
            **self.auth_header,
        )

        progress = get_project_site_progress(self.project.pk, user=self.admin)
        self.assertEqual(progress["milestone_summary"]["total"], 2)
        self.assertEqual(progress["milestone_summary"]["completed"], 1)
        self.assertEqual(progress["milestone_summary"]["delayed"], 1)

    def test_progress_update_audit_logging(self):
        response = self.client.patch(
            reverse("project-progress", kwargs={"project_id": self.project.pk}),
            {"progress_percent": 75},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        audit_log = AuditLog.objects.filter(
            entity_type="Project",
            entity_id=str(self.project.pk),
            action=AuditAction.UPDATE,
        ).latest("id")
        self.assertEqual(audit_log.old_value["progress_percent"], 25)
        self.assertEqual(audit_log.new_value["progress_percent"], 75)

    def test_milestone_audit_logging(self):
        create_response = self.client.post(
            reverse("project-site-milestone-list-create", kwargs={"project_id": self.project.pk}),
            self._milestone_payload(title="Audited Milestone"),
            format="json",
            **self.auth_header,
        )
        milestone_id = create_response.data["data"]["id"]

        self.client.patch(
            reverse("site-milestone-detail", kwargs={"milestone_id": milestone_id}),
            {"status": MilestoneStatus.IN_PROGRESS},
            format="json",
            **self.auth_header,
        )
        self.client.delete(
            reverse("site-milestone-detail", kwargs={"milestone_id": milestone_id}),
            **self.auth_header,
        )

        actions = list(
            AuditLog.objects.filter(entity_type="ProjectMilestone", entity_id=str(milestone_id))
            .order_by("id")
            .values_list("action", flat=True)
        )
        self.assertEqual(actions, [AuditAction.CREATE, AuditAction.UPDATE, AuditAction.DELETE])

    def test_authentication_required(self):
        response = self.client.get(
            reverse("project-progress", kwargs={"project_id": self.project.pk}),
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_is_admin_user_permission(self):
        user = User.objects.create_user(
            email="user@siteprogress.test",
            password="test-user-password-not-in-source",
        )
        token = Token.objects.create(user=user)
        response = self.client.get(
            reverse("project-progress", kwargs={"project_id": self.project.pk}),
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_progress_not_auto_calculated_from_milestones(self):
        self.client.post(
            reverse("project-site-milestone-list-create", kwargs={"project_id": self.project.pk}),
            self._milestone_payload(status=MilestoneStatus.COMPLETED),
            format="json",
            **self.auth_header,
        )

        response = self.client.get(
            reverse("project-progress", kwargs={"project_id": self.project.pk}),
            **self.auth_header,
        )
        self.assertEqual(response.data["data"]["progress"], 25)
        self.assertEqual(response.data["data"]["milestoneSummary"]["completed"], 1)

    def test_milestone_soft_delete_preserves_record(self):
        create_response = self.client.post(
            reverse("project-site-milestone-list-create", kwargs={"project_id": self.project.pk}),
            self._milestone_payload(),
            format="json",
            **self.auth_header,
        )
        milestone_id = create_response.data["data"]["id"]

        self.client.delete(
            reverse("site-milestone-detail", kwargs={"milestone_id": milestone_id}),
            **self.auth_header,
        )
        self.assertTrue(
            ProjectMilestone.all_objects.filter(pk=milestone_id, is_deleted=True).exists()
        )

    def test_active_project_definition_unchanged(self):
        on_hold_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "On Hold Project",
                "status": ProjectStatus.ON_HOLD,
            },
            request=None,
        )
        response = self.client.get(
            reverse("project-progress", kwargs={"project_id": on_hold_project.pk}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["data"]["isActive"])

        patch_response = self.client.patch(
            reverse("project-progress", kwargs={"project_id": on_hold_project.pk}),
            {"progress_percent": 40},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)


class ProjectProgressPermissionMatrixTests(APITestCase):
    """
    Focused permission matrix tests for GET and PATCH /api/projects/<id>/progress/
    verifying the Admin Security M1 split-brain fix without weakening GET isolation.
    """

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.progress@siteprogress.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.founder_token = Token.objects.create(user=self.founder)
        self.founder_auth = {"HTTP_AUTHORIZATION": f"Token {self.founder_token.key}"}

        self.admin_manage_only = User.objects.create_superuser(
            email="manage.only@siteprogress.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"site_progress.manage": True},
        )
        self.admin_manage_only_token = Token.objects.create(user=self.admin_manage_only)
        self.admin_manage_only_auth = {"HTTP_AUTHORIZATION": f"Token {self.admin_manage_only_token.key}"}

        self.admin_view_only = User.objects.create_superuser(
            email="view.only@siteprogress.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"site_progress.view": True},
        )
        self.admin_view_only_token = Token.objects.create(user=self.admin_view_only)
        self.admin_view_only_auth = {"HTTP_AUTHORIZATION": f"Token {self.admin_view_only_token.key}"}

        self.admin_both = User.objects.create_superuser(
            email="both.perms@siteprogress.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"site_progress.view": True, "site_progress.manage": True},
        )
        self.admin_both_token = Token.objects.create(user=self.admin_both)
        self.admin_both_auth = {"HTTP_AUTHORIZATION": f"Token {self.admin_both_token.key}"}

        self.admin_empty = User.objects.create_superuser(
            email="empty.perms@siteprogress.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.admin_empty_token = Token.objects.create(user=self.admin_empty)
        self.admin_empty_auth = {"HTTP_AUTHORIZATION": f"Token {self.admin_empty_token.key}"}

        self.client_a = create_client(
            user=self.founder,
            validated_data={"name": "Progress Client A"},
            request=None,
        )
        self.client_b = create_client(
            user=self.founder,
            validated_data={"name": "Progress Client B"},
            request=None,
        )
        self.client_user_a = User.objects.create_user(
            email="client.a@siteprogress.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_a,
            is_staff=False,
        )
        self.client_user_a_token = Token.objects.create(user=self.client_user_a)
        self.client_a_auth = {"HTTP_AUTHORIZATION": f"Token {self.client_user_a_token.key}"}

        self.project_a = create_project(
            user=self.founder,
            validated_data={
                "client": self.client_a,
                "name": "Progress Project A",
                "status": ProjectStatus.IN_PROGRESS,
                "progress_percent": 25,
            },
            request=None,
        )
        self.project_b = create_project(
            user=self.founder,
            validated_data={
                "client": self.client_b,
                "name": "Progress Project B",
                "status": ProjectStatus.IN_PROGRESS,
                "progress_percent": 40,
            },
            request=None,
        )
        self.url_a = reverse("project-progress", kwargs={"project_id": self.project_a.pk})
        self.url_b = reverse("project-progress", kwargs={"project_id": self.project_b.pk})

    def test_admin_manage_only_can_patch_progress_and_get_remains_denied(self):
        """
        Admin with site_progress.manage=True and without site_progress.view:
        - PATCH succeeds with HTTP 200, updated progress returned & persisted, UPDATE logged, zero ACCESS_DENIED.
        - Normal GET remains strictly denied (HTTP 403) and direct selector default remains denied.
        """
        initial_denied_count = AuditLog.objects.filter(action=AuditAction.ACCESS_DENIED).count()
        initial_update_count = AuditLog.objects.filter(
            entity_type="Project",
            entity_id=str(self.project_a.pk),
            action=AuditAction.UPDATE,
        ).count()

        patch_resp = self.client.patch(
            self.url_a,
            {"progress_percent": 75},
            format="json",
            **self.admin_manage_only_auth,
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(set(patch_resp.data.keys()), {"success", "data"})
        self.assertTrue(patch_resp.data["success"])
        self.assertEqual(
            set(patch_resp.data["data"].keys()),
            {"projectId", "projectName", "status", "isActive", "progress", "milestoneSummary"},
        )
        self.assertEqual(patch_resp.data["data"]["projectId"], self.project_a.pk)
        self.assertEqual(patch_resp.data["data"]["progress"], 75)

        self.project_a.refresh_from_db()
        self.assertEqual(self.project_a.progress_percent, 75)

        update_logs = AuditLog.objects.filter(
            entity_type="Project",
            entity_id=str(self.project_a.pk),
            action=AuditAction.UPDATE,
        )
        self.assertEqual(update_logs.count(), initial_update_count + 1)
        latest_update = update_logs.latest("id")
        self.assertEqual(latest_update.user_id, self.admin_manage_only.pk)
        self.assertEqual(latest_update.old_value["progress_percent"], 25)
        self.assertEqual(latest_update.new_value["progress_percent"], 75)

        self.assertEqual(
            AuditLog.objects.filter(action=AuditAction.ACCESS_DENIED).count(),
            initial_denied_count,
        )

        # Normal GET must still enforce site_progress.view
        get_resp = self.client.get(self.url_a, **self.admin_manage_only_auth)
        self.assertEqual(get_resp.status_code, status.HTTP_403_FORBIDDEN)
        with self.assertRaises(PermissionDenied):
            get_project_site_progress(self.project_a.pk, user=self.admin_manage_only)

    def test_admin_without_manage_denied_patch_with_no_mutation_or_update_audit(self):
        """Admins without site_progress.manage (empty or view-only) are denied PATCH without DB mutation."""
        for auth_headers in (self.admin_empty_auth, self.admin_view_only_auth):
            initial_updates = AuditLog.objects.filter(
                entity_type="Project",
                entity_id=str(self.project_a.pk),
                action=AuditAction.UPDATE,
            ).count()

            resp = self.client.patch(
                self.url_a,
                {"progress_percent": 90},
                format="json",
                **auth_headers,
            )
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
            self.project_a.refresh_from_db()
            self.assertEqual(self.project_a.progress_percent, 25)
            self.assertEqual(
                AuditLog.objects.filter(
                    entity_type="Project",
                    entity_id=str(self.project_a.pk),
                    action=AuditAction.UPDATE,
                ).count(),
                initial_updates,
            )

    def test_admin_view_only_and_both_permissions_contracts(self):
        """View-only Admin can GET (200) and cannot PATCH (403); full Admin can GET and PATCH (200)."""
        view_get = self.client.get(self.url_a, **self.admin_view_only_auth)
        self.assertEqual(view_get.status_code, status.HTTP_200_OK)
        self.assertEqual(view_get.data["data"]["progress"], 25)

        both_get = self.client.get(self.url_a, **self.admin_both_auth)
        self.assertEqual(both_get.status_code, status.HTTP_200_OK)

        both_patch = self.client.patch(
            self.url_a,
            {"progress_percent": 65},
            format="json",
            **self.admin_both_auth,
        )
        self.assertEqual(both_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(both_patch.data["data"]["progress"], 65)
        self.project_a.refresh_from_db()
        self.assertEqual(self.project_a.progress_percent, 65)

    def test_founder_and_client_progress_contracts_preserved(self):
        """Founder retains full GET/PATCH; Client retains own GET (200), cross-client 404, and PATCH 403."""
        f_get = self.client.get(self.url_a, **self.founder_auth)
        self.assertEqual(f_get.status_code, status.HTTP_200_OK)

        f_patch = self.client.patch(
            self.url_a,
            {"progress_percent": 55},
            format="json",
            **self.founder_auth,
        )
        self.assertEqual(f_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(f_patch.data["data"]["progress"], 55)

        c_get_own = self.client.get(self.url_a, **self.client_a_auth)
        self.assertEqual(c_get_own.status_code, status.HTTP_200_OK)
        self.assertEqual(c_get_own.data["data"]["progress"], 55)

        c_get_other = self.client.get(self.url_b, **self.client_a_auth)
        self.assertEqual(c_get_other.status_code, status.HTTP_404_NOT_FOUND)

        initial_updates = AuditLog.objects.filter(
            entity_type="Project",
            entity_id=str(self.project_a.pk),
            action=AuditAction.UPDATE,
        ).count()
        c_patch = self.client.patch(
            self.url_a,
            {"progress_percent": 99},
            format="json",
            **self.client_a_auth,
        )
        self.assertEqual(c_patch.status_code, status.HTTP_403_FORBIDDEN)
        self.project_a.refresh_from_db()
        self.assertEqual(self.project_a.progress_percent, 55)
        self.assertEqual(
            AuditLog.objects.filter(
                entity_type="Project",
                entity_id=str(self.project_a.pk),
                action=AuditAction.UPDATE,
            ).count(),
            initial_updates,
        )

    def test_invalid_progress_rejected_without_mutation_or_audit(self):
        """Invalid progress_percent payload by permitted Admin fails with 400 and no DB/audit side effects."""
        initial_updates = AuditLog.objects.filter(
            entity_type="Project",
            entity_id=str(self.project_a.pk),
            action=AuditAction.UPDATE,
        ).count()

        resp = self.client.patch(
            self.url_a,
            {"progress_percent": 150},
            format="json",
            **self.admin_manage_only_auth,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.project_a.refresh_from_db()
        self.assertEqual(self.project_a.progress_percent, 25)
        self.assertEqual(
            AuditLog.objects.filter(
                entity_type="Project",
                entity_id=str(self.project_a.pk),
                action=AuditAction.UPDATE,
            ).count(),
            initial_updates,
        )
