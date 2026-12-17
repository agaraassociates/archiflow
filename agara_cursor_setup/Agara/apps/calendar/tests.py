from datetime import timedelta
from unittest.mock import patch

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
from apps.calendar.selectors import (
    get_active_calendar_event,
    get_active_project_milestone,
    get_upcoming_calendar_events,
    list_calendar_events,
    list_project_milestones,
)
from apps.calendar.services import (
    CalendarEventNotDeletedError,
    ProjectMilestoneNotDeletedError,
    create_project_milestone,
    permanent_delete_calendar_event,
    permanent_delete_project_milestone,
    soft_delete_calendar_event,
    soft_delete_project_milestone,
    update_project_milestone,
)
from apps.clients.services import create_client
from apps.projects.constants import ProjectStatus
from apps.projects.models import Project
from apps.projects.services import create_project, permanent_delete_project, soft_delete_project, update_project


class CalendarAPITestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@calendar.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Calendar Client"},
            request=None,
        )
        self.active_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Active Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )
        self.completed_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Completed Project",
                "status": ProjectStatus.COMPLETED,
            },
            request=None,
        )
        self.on_hold_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "On Hold Project",
                "status": ProjectStatus.ON_HOLD,
            },
            request=None,
        )
        self.today = timezone.localdate()

    def _event_payload(self, **overrides):
        data = {
            "project_id": self.active_project.pk,
            "event_type": CalendarEventType.SITE_VISIT,
            "title": "Site Inspection",
            "event_date": self.today.isoformat(),
            "start_time": "10:00:00",
            "end_time": "11:00:00",
            "location": "Site A",
            "description": "Foundation review",
        }
        data.update(overrides)
        return data

    def _milestone_payload(self, **overrides):
        data = {
            "project_id": self.active_project.pk,
            "title": "Foundation Completed",
            "milestone_date": self.today.isoformat(),
            "status": MilestoneStatus.UPCOMING,
        }
        data.update(overrides)
        return data

    def test_calendar_event_crud_and_filtering(self):
        create_response = self.client.post(
            reverse("calendar-event-list-create"),
            self._event_payload(),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        event_id = create_response.data["event"]["id"]
        self.assertEqual(create_response.data["event"]["project"]["id"], self.active_project.pk)

        detail_response = self.client.get(
            reverse("calendar-event-detail", kwargs={"event_id": event_id}),
            **self.auth_header,
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)

        list_response = self.client.get(
            reverse("calendar-event-list-create"),
            {
                "project_id": self.active_project.pk,
                "event_type": CalendarEventType.SITE_VISIT,
                "date_from": self.today.isoformat(),
                "date_to": self.today.isoformat(),
            },
            **self.auth_header,
        )
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["count"], 1)

        patch_response = self.client.patch(
            reverse("calendar-event-detail", kwargs={"event_id": event_id}),
            {"title": "Updated Site Inspection"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)

        delete_response = self.client.delete(
            reverse("calendar-event-detail", kwargs={"event_id": event_id}),
            **self.auth_header,
        )
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertFalse(CalendarEvent.objects.filter(pk=event_id).exists())

    def test_event_type_validation(self):
        response = self.client.post(
            reverse("calendar-event-list-create"),
            self._event_payload(event_type="approval"),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_reject_deleted_project_for_calendar_event(self):
        soft_delete_project(user=self.admin, project=self.active_project, request=None)
        response = self.client.post(
            reverse("calendar-event-list-create"),
            self._event_payload(),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_time_range_rejected(self):
        response = self.client.post(
            reverse("calendar-event-list-create"),
            self._event_payload(start_time="12:00:00", end_time="11:00:00"),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_project_milestone_crud(self):
        create_response = self.client.post(
            reverse("project-milestone-list-create"),
            self._milestone_payload(),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        milestone_id = create_response.data["data"]["id"]

        detail_response = self.client.get(
            reverse("project-milestone-detail", kwargs={"milestone_id": milestone_id}),
            **self.auth_header,
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)

        patch_response = self.client.patch(
            reverse("project-milestone-detail", kwargs={"milestone_id": milestone_id}),
            {"status": MilestoneStatus.IN_PROGRESS},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)

        delete_response = self.client.delete(
            reverse("project-milestone-detail", kwargs={"milestone_id": milestone_id}),
            **self.auth_header,
        )
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertFalse(ProjectMilestone.objects.filter(pk=milestone_id).exists())

    def test_milestone_linked_to_calendar_event(self):
        event_response = self.client.post(
            reverse("calendar-event-list-create"),
            self._event_payload(event_type=CalendarEventType.MILESTONE, title="Milestone Event"),
            format="json",
            **self.auth_header,
        )
        event_id = event_response.data["event"]["id"]

        milestone_response = self.client.post(
            reverse("project-milestone-list-create"),
            self._milestone_payload(calendar_event_id=event_id),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(milestone_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(milestone_response.data["data"]["calendarEvent"]["id"], event_id)

    def test_audit_logging(self):
        event_response = self.client.post(
            reverse("calendar-event-list-create"),
            self._event_payload(),
            format="json",
            **self.auth_header,
        )
        event_id = event_response.data["event"]["id"]
        self.client.patch(
            reverse("calendar-event-detail", kwargs={"event_id": event_id}),
            {"title": "Audited Event"},
            format="json",
            **self.auth_header,
        )
        self.client.delete(
            reverse("calendar-event-detail", kwargs={"event_id": event_id}),
            **self.auth_header,
        )

        milestone_response = self.client.post(
            reverse("project-milestone-list-create"),
            self._milestone_payload(title="Audited Milestone"),
            format="json",
            **self.auth_header,
        )
        milestone_id = milestone_response.data["data"]["id"]
        self.client.delete(
            reverse("project-milestone-detail", kwargs={"milestone_id": milestone_id}),
            **self.auth_header,
        )

        event_actions = list(
            AuditLog.objects.filter(entity_type="CalendarEvent", entity_id=str(event_id))
            .order_by("id")
            .values_list("action", flat=True)
        )
        self.assertEqual(event_actions, [AuditAction.CREATE, AuditAction.UPDATE, AuditAction.DELETE])

        milestone_actions = list(
            AuditLog.objects.filter(entity_type="ProjectMilestone", entity_id=str(milestone_id))
            .order_by("id")
            .values_list("action", flat=True)
        )
        self.assertEqual(milestone_actions, [AuditAction.CREATE, AuditAction.DELETE])

    def test_authentication_and_admin_permissions(self):
        response = self.client.get(reverse("calendar-event-list-create"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        regular_user = User.objects.create_user(
            email="user@calendar.test",
            password="test-user-password-not-in-source",
        )
        token = Token.objects.create(user=regular_user)
        response = self.client.get(
            reverse("calendar-event-list-create"),
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_upcoming_events_query_rules(self):
        in_range_date = (self.today + timedelta(days=10)).isoformat()
        out_of_range_date = (self.today + timedelta(days=40)).isoformat()

        self.client.post(
            reverse("calendar-event-list-create"),
            self._event_payload(event_date=in_range_date, title="Active Upcoming"),
            format="json",
            **self.auth_header,
        )
        self.client.post(
            reverse("calendar-event-list-create"),
            self._event_payload(
                project_id=self.completed_project.pk,
                event_date=in_range_date,
                title="Completed Project Event",
            ),
            format="json",
            **self.auth_header,
        )
        self.client.post(
            reverse("calendar-event-list-create"),
            self._event_payload(
                project_id=self.on_hold_project.pk,
                event_date=in_range_date,
                title="On Hold Project Event",
            ),
            format="json",
            **self.auth_header,
        )
        self.client.post(
            reverse("calendar-event-list-create"),
            self._event_payload(event_date=out_of_range_date, title="Too Far Out"),
            format="json",
            **self.auth_header,
        )

        upcoming = list(get_upcoming_calendar_events(days=30, user=self.admin))
        titles = [event.title for event in upcoming]
        self.assertIn("Active Upcoming", titles)
        self.assertNotIn("Completed Project Event", titles)
        self.assertNotIn("On Hold Project Event", titles)
        self.assertNotIn("Too Far Out", titles)

        api_response = self.client.get(reverse("calendar-upcoming-events"), **self.auth_header)
        self.assertEqual(api_response.status_code, status.HTTP_200_OK)
        self.assertEqual(api_response.data["count"], 1)

    def test_in_progress_project_included_in_upcoming(self):
        update_project(
            user=self.admin,
            project=self.active_project,
            validated_data={"status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        event_date = (self.today + timedelta(days=5)).isoformat()
        self.client.post(
            reverse("calendar-event-list-create"),
            self._event_payload(event_date=event_date, title="In Progress Event"),
            format="json",
            **self.auth_header,
        )
        upcoming = list(get_upcoming_calendar_events(days=30, user=self.admin))
        self.assertEqual(len(upcoming), 1)
        self.assertEqual(upcoming[0].title, "In Progress Event")

    def test_frontend_contract_fields_and_type_mappings(self):
        # Create a client meeting event in the database
        event = CalendarEvent.objects.create(
            project=self.active_project,
            event_type=CalendarEventType.CLIENT_MEETING,
            title="Design Review Meeting",
            event_date=self.today,
            start_time="14:30:00",
            location="Studio Office",
            description="Review concept sketches",
        )

        response = self.client.get(
            reverse("calendar-event-detail", kwargs={"event_id": event.pk}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["event"]

        # Verify frontend flat fields
        self.assertEqual(data["id"], event.pk)
        self.assertEqual(data["title"], "Design Review Meeting")
        self.assertEqual(data["date"], self.today.isoformat())
        self.assertEqual(data["time"], "14:30:00")
        self.assertEqual(data["type"], "meeting")  # client_meeting mapped to meeting
        self.assertEqual(data["projectId"], self.active_project.pk)
        self.assertEqual(data["projectName"], self.active_project.name)
        self.assertEqual(data["location"], "Studio Office")

        # Verify camelCase fields
        self.assertEqual(data["eventType"], CalendarEventType.CLIENT_MEETING)
        self.assertEqual(data["eventDate"], self.today.isoformat())
        self.assertEqual(data["project"]["id"], self.active_project.pk)

    def test_camel_case_query_params_and_meeting_filter(self):
        CalendarEvent.objects.create(
            project=self.active_project,
            event_type=CalendarEventType.CLIENT_MEETING,
            title="Client Discussion",
            event_date=self.today,
        )
        CalendarEvent.objects.create(
            project=self.active_project,
            event_type=CalendarEventType.SITE_VISIT,
            title="Site Walkthrough",
            event_date=self.today,
        )

        # Filter by camelCase projectId and eventType="meeting"
        response = self.client.get(
            reverse("calendar-event-list-create"),
            {
                "projectId": self.active_project.pk,
                "eventType": "meeting",
                "dateFrom": self.today.isoformat(),
                "dateTo": self.today.isoformat(),
            },
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["data"][0]["type"], "meeting")

    def test_upcoming_limit_query_param(self):
        for i in range(5):
            CalendarEvent.objects.create(
                project=self.active_project,
                event_type=CalendarEventType.SITE_VISIT,
                title=f"Upcoming Visit {i}",
                event_date=self.today + timedelta(days=i + 1),
            )

        response = self.client.get(
            reverse("calendar-upcoming-events"),
            {"days": 30, "limit": 3},
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 3)

    def test_calendar_event_soft_delete_state_and_exclusion(self):
        """
        CalendarEvent soft-delete sets is_deleted/deleted_at/deleted_by,
        excludes record from get_upcoming_calendar_events and list views,
        and repeated delete returns 404.
        """
        in_range_date = (self.today + timedelta(days=5)).isoformat()
        create_resp = self.client.post(
            reverse("calendar-event-list-create"),
            self._event_payload(event_date=in_range_date, title="Event to Delete"),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        event_id = create_resp.data["event"]["id"]

        # Confirm event is included in upcoming events before deletion
        upcoming_before = list(get_upcoming_calendar_events(days=30, user=self.admin))
        self.assertTrue(any(e.pk == event_id for e in upcoming_before))

        # Soft delete the calendar event
        del_resp = self.client.delete(
            reverse("calendar-event-detail", kwargs={"event_id": event_id}),
            **self.auth_header,
        )
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(del_resp.data, {"success": True})

        # Excluded from active queries
        self.assertFalse(CalendarEvent.objects.filter(pk=event_id).exists())

        # Excluded from upcoming events
        upcoming_after = list(get_upcoming_calendar_events(days=30, user=self.admin))
        self.assertFalse(any(e.pk == event_id for e in upcoming_after))

        # Verified in all_objects with soft delete flags
        event_obj = CalendarEvent.all_objects.get(pk=event_id)
        self.assertTrue(event_obj.is_deleted)
        self.assertIsNotNone(event_obj.deleted_at)
        self.assertEqual(event_obj.deleted_by, self.admin)

        # Repeated delete returns 404
        repeat_del = self.client.delete(
            reverse("calendar-event-detail", kwargs={"event_id": event_id}),
            **self.auth_header,
        )
        self.assertEqual(repeat_del.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(repeat_del.data["success"])

    def test_project_permanent_delete_after_calendar_records_soft_deleted(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Project With Calendar Lifecycle"},
            request=None,
        )
        event = CalendarEvent.objects.create(
            project=project,
            event_type=CalendarEventType.SITE_VISIT,
            title="Pre-construction Site Visit",
            event_date=self.today,
        )
        milestone = ProjectMilestone.objects.create(
            project=project,
            title="Pre-construction Milestone",
            milestone_date=self.today,
            status=MilestoneStatus.UPCOMING,
            calendar_event=event,
        )
        proj_id = project.pk
        event_id = event.pk
        milestone_id = milestone.pk

        # Soft delete milestone and calendar event
        soft_delete_project_milestone(user=self.admin, milestone=milestone)
        soft_delete_calendar_event(user=self.admin, event=event)

        # Soft delete project
        soft_delete_project(user=self.admin, project=project)

        # Project permanent delete via API
        resp = self.client.delete(
            reverse("project-permanent-delete", kwargs={"project_id": proj_id}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])

        # Confirm all are purged from database
        self.assertFalse(Project.all_objects.filter(pk=proj_id).exists())
        self.assertFalse(CalendarEvent.all_objects.filter(pk=event_id).exists())
        self.assertFalse(ProjectMilestone.all_objects.filter(pk=milestone_id).exists())

        # Verify audit logs for permanent deletion
        proj_audit = AuditLog.objects.filter(
            entity_type="Project", entity_id=str(proj_id), action=AuditAction.DELETE
        ).order_by("-created_at", "-id").first()
        self.assertIsNotNone(proj_audit)
        self.assertTrue(proj_audit.old_value.get("permanent_deleted"))

        event_audit = AuditLog.objects.filter(
            entity_type="CalendarEvent", entity_id=str(event_id), action=AuditAction.DELETE
        ).order_by("-created_at", "-id").first()
        self.assertIsNotNone(event_audit)
        self.assertTrue(event_audit.old_value.get("permanent_deleted"))

        milestone_audit = AuditLog.objects.filter(
            entity_type="ProjectMilestone", entity_id=str(milestone_id), action=AuditAction.DELETE
        ).order_by("-created_at", "-id").first()
        self.assertIsNotNone(milestone_audit)
        self.assertTrue(milestone_audit.old_value.get("permanent_deleted"))

    def test_project_permanent_delete_blocked_when_active_calendar_event_exists(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Project With Active Event"},
            request=None,
        )
        CalendarEvent.objects.create(
            project=project,
            event_type=CalendarEventType.SITE_VISIT,
            title="Active Event Guard",
            event_date=self.today,
        )
        soft_delete_project(user=self.admin, project=project)

        resp = self.client.delete(
            reverse("project-permanent-delete", kwargs={"project_id": project.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Related calendar event records exist", resp.data["errors"]["non_field_errors"][0])
        self.assertTrue(Project.all_objects.filter(pk=project.pk).exists())

    def test_project_permanent_delete_blocked_when_active_milestone_exists(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Project With Active Milestone"},
            request=None,
        )
        ProjectMilestone.objects.create(
            project=project,
            title="Active Milestone Guard",
            milestone_date=self.today,
        )
        soft_delete_project(user=self.admin, project=project)

        resp = self.client.delete(
            reverse("project-permanent-delete", kwargs={"project_id": project.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Related project milestone records exist", resp.data["errors"]["non_field_errors"][0])
        self.assertTrue(Project.all_objects.filter(pk=project.pk).exists())

    def test_soft_delete_calendar_event_rollback_on_audit_failure(self):
        event = CalendarEvent.objects.create(
            project=self.active_project,
            event_type=CalendarEventType.SITE_VISIT,
            title="Atomicity Event Test",
            event_date=self.today,
        )
        with patch("apps.calendar.services.log_delete", side_effect=RuntimeError("Audit database error")):
            with self.assertRaises(RuntimeError):
                soft_delete_calendar_event(user=self.admin, event=event)

        event.refresh_from_db()
        self.assertFalse(event.is_deleted)
        self.assertIsNone(event.deleted_at)
        self.assertIsNone(event.deleted_by)

    def test_soft_delete_project_milestone_rollback_on_audit_failure(self):
        milestone = ProjectMilestone.objects.create(
            project=self.active_project,
            title="Atomicity Milestone Test",
            milestone_date=self.today,
        )
        with patch("apps.calendar.services.log_delete", side_effect=RuntimeError("Audit database error")):
            with self.assertRaises(RuntimeError):
                soft_delete_project_milestone(user=self.admin, milestone=milestone)

        milestone.refresh_from_db()
        self.assertFalse(milestone.is_deleted)
        self.assertIsNone(milestone.deleted_at)
        self.assertIsNone(milestone.deleted_by)

    def test_soft_deleted_project_excludes_events_and_milestones_from_active_queries(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Project To Soft Delete"},
            request=None,
        )
        event = CalendarEvent.objects.create(
            project=project,
            event_type=CalendarEventType.SITE_VISIT,
            title="Event on Deleted Project",
            event_date=self.today,
        )
        milestone = ProjectMilestone.objects.create(
            project=project,
            title="Milestone on Deleted Project",
            milestone_date=self.today,
        )

        # Before soft delete, records appear in selectors
        self.assertIn(event, list_calendar_events(project_id=project.pk, user=self.admin))
        self.assertIn(milestone, list_project_milestones(project_id=project.pk, user=self.admin))

        # Soft delete the project
        soft_delete_project(user=self.admin, project=project)

        # Selectors exclude them
        self.assertNotIn(event, list_calendar_events(project_id=project.pk, user=self.admin))
        self.assertNotIn(event, list_calendar_events(user=self.admin))
        self.assertIsNone(get_active_calendar_event(event.pk, user=self.admin))

        self.assertNotIn(milestone, list_project_milestones(project_id=project.pk, user=self.admin))
        self.assertNotIn(milestone, list_project_milestones(user=self.admin))
        self.assertIsNone(get_active_project_milestone(milestone.pk, user=self.admin))

        # API endpoints return 404 for detail views
        event_resp = self.client.get(
            reverse("calendar-event-detail", kwargs={"event_id": event.pk}),
            **self.auth_header,
        )
        self.assertEqual(event_resp.status_code, status.HTTP_404_NOT_FOUND)

        milestone_resp = self.client.get(
            reverse("project-milestone-detail", kwargs={"milestone_id": milestone.pk}),
            **self.auth_header,
        )
        self.assertEqual(milestone_resp.status_code, status.HTTP_404_NOT_FOUND)

        site_milestone_resp = self.client.get(
            reverse("site-milestone-detail", kwargs={"milestone_id": milestone.pk}),
            **self.auth_header,
        )
        self.assertEqual(site_milestone_resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_soft_deleted_linked_calendar_event_not_serialized_as_active_in_milestone(self):
        event = CalendarEvent.objects.create(
            project=self.active_project,
            event_type=CalendarEventType.MILESTONE,
            title="Linked Event",
            event_date=self.today,
        )
        milestone = ProjectMilestone.objects.create(
            project=self.active_project,
            title="Milestone With Linked Event",
            milestone_date=self.today,
            calendar_event=event,
        )

        # Before event soft delete: calendarEvent is serialized
        resp_before = self.client.get(
            reverse("project-milestone-detail", kwargs={"milestone_id": milestone.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp_before.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(resp_before.data["data"]["calendarEvent"])
        self.assertEqual(resp_before.data["data"]["calendarEvent"]["id"], event.pk)

        # Soft delete the calendar event
        soft_delete_calendar_event(user=self.admin, event=event)

        # After event soft delete: calendarEvent is None across all milestone endpoints
        resp_after = self.client.get(
            reverse("project-milestone-detail", kwargs={"milestone_id": milestone.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp_after.status_code, status.HTTP_200_OK)
        self.assertIsNone(resp_after.data["data"]["calendarEvent"])

        # Also check site-progress project milestone endpoint
        resp_proj_scoped = self.client.get(
            reverse("project-site-milestone-list-create", kwargs={"project_id": self.active_project.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp_proj_scoped.status_code, status.HTTP_200_OK)
        matched_ms = next(m for m in resp_proj_scoped.data["data"] if m["id"] == milestone.pk)
        self.assertIsNone(matched_ms["calendarEvent"])

        # DB foreign key is preserved (not wiped unexpectedly)
        milestone.refresh_from_db()
        self.assertEqual(milestone.calendar_event_id, event.pk)

    def test_explicit_permanent_delete_services_reject_active_records_and_purge_deleted(self):
        event = CalendarEvent.objects.create(
            project=self.active_project,
            event_type=CalendarEventType.SITE_VISIT,
            title="Service Perm Delete Event",
            event_date=self.today,
        )
        milestone = ProjectMilestone.objects.create(
            project=self.active_project,
            title="Service Perm Delete Milestone",
            milestone_date=self.today,
            calendar_event=event,
        )

        # Active rejection
        with self.assertRaises(CalendarEventNotDeletedError):
            permanent_delete_calendar_event(user=self.admin, event_id=event.pk)

        with self.assertRaises(ProjectMilestoneNotDeletedError):
            permanent_delete_project_milestone(user=self.admin, milestone_id=milestone.pk)

        # Soft delete both
        soft_delete_project_milestone(user=self.admin, milestone=milestone)
        soft_delete_calendar_event(user=self.admin, event=event)

        # Permanent delete milestone
        res_ms = permanent_delete_project_milestone(user=self.admin, milestone_id=milestone.pk)
        self.assertTrue(res_ms)
        self.assertFalse(ProjectMilestone.all_objects.filter(pk=milestone.pk).exists())

        # Permanent delete event
        res_ev = permanent_delete_calendar_event(user=self.admin, event_id=event.pk)
        self.assertTrue(res_ev)
        self.assertFalse(CalendarEvent.all_objects.filter(pk=event.pk).exists())


class MilestoneNamespaceAuthorizationTests(APITestCase):
    """
    M4.2 authorization tests confirming Calendar and Site Progress Milestone endpoints,
    selectors, and services enforce strict namespace isolation.
    """

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.ms.m4@calendar.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_cal_view = User.objects.create_superuser(
            email="cal.view.ms.m4@calendar.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"calendar.view": True},
        )
        self.admin_cal_manage = User.objects.create_superuser(
            email="cal.manage.ms.m4@calendar.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"calendar.manage": True},
        )
        self.admin_sp_view = User.objects.create_superuser(
            email="sp.view.ms.m4@calendar.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"site_progress.view": True},
        )
        self.admin_sp_manage = User.objects.create_superuser(
            email="sp.manage.ms.m4@calendar.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"site_progress.manage": True},
        )
        self.client_a = create_client(user=self.founder, validated_data={"name": "MS Client A"}, request=None)
        self.client_b = create_client(user=self.founder, validated_data={"name": "MS Client B"}, request=None)
        self.client_user_a = User.objects.create_user(
            email="client.a.ms.m4@calendar.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_a,
            is_staff=False,
        )
        self.today = timezone.localdate()
        self.project_a = create_project(
            user=self.founder,
            validated_data={"client": self.client_a, "name": "MS Project A", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        self.project_b = create_project(
            user=self.founder,
            validated_data={"client": self.client_b, "name": "MS Project B", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        self.milestone_a = ProjectMilestone.objects.create(
            project=self.project_a,
            title="Milestone A",
            milestone_date=self.today,
            status=MilestoneStatus.UPCOMING,
        )
        self.milestone_b = ProjectMilestone.objects.create(
            project=self.project_b,
            title="Milestone B",
            milestone_date=self.today,
            status=MilestoneStatus.UPCOMING,
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def _business_audit_count(self):
        return AuditLog.objects.filter(
            entity_type="ProjectMilestone",
            action__in=[AuditAction.CREATE, AuditAction.UPDATE, AuditAction.DELETE],
        ).count()

    def test_calendar_and_site_progress_milestone_http_namespace_isolation(self):
        cal_list_url = reverse("project-milestone-list-create")
        cal_detail_url = reverse("project-milestone-detail", kwargs={"milestone_id": self.milestone_a.pk})
        sp_proj_list_url = reverse("project-site-milestone-list-create", kwargs={"project_id": self.project_a.pk})
        sp_proj_b_list_url = reverse("project-site-milestone-list-create", kwargs={"project_id": self.project_b.pk})
        sp_list_url = reverse("site-milestone-list-create")
        sp_detail_url = reverse("site-milestone-detail", kwargs={"milestone_id": self.milestone_a.pk})

        # 1. Calendar-only Admins succeed on Calendar routes and are denied (403) on Site Progress routes
        self.assertEqual(self.client.get(cal_list_url, **self._auth(self.admin_cal_view)).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(cal_detail_url, **self._auth(self.admin_cal_view)).status_code, status.HTTP_200_OK)

        before_audit = self._business_audit_count()
        before_count = ProjectMilestone.objects.count()
        for cal_user in (self.admin_cal_view, self.admin_cal_manage):
            h = self._auth(cal_user)
            self.assertEqual(self.client.get(sp_proj_list_url, **h).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.head(sp_proj_list_url, **h).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.get(sp_list_url, **h).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.get(sp_detail_url, **h).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(
                self.client.post(
                    sp_proj_list_url,
                    {"title": "Blocked Cal->SP", "milestone_date": self.today.isoformat(), "status": MilestoneStatus.UPCOMING},
                    format="json",
                    **h,
                ).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.post(
                    sp_list_url,
                    {"project_id": self.project_a.pk, "title": "Blocked Cal->SP", "milestone_date": self.today.isoformat(), "status": MilestoneStatus.UPCOMING},
                    format="json",
                    **h,
                ).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(self.client.patch(sp_detail_url, {"title": "No"}, format="json", **h).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.delete(sp_detail_url, **h).status_code, status.HTTP_403_FORBIDDEN)

        # 2. Site Progress-only Admins succeed on Site Progress routes and are denied (403) on Calendar routes
        for method in ("get", "head", "options"):
            self.assertEqual(getattr(self.client, method)(sp_proj_list_url, **self._auth(self.admin_sp_view)).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(sp_list_url, **self._auth(self.admin_sp_view)).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(sp_detail_url, **self._auth(self.admin_sp_view)).status_code, status.HTTP_200_OK)

        for sp_user in (self.admin_sp_view, self.admin_sp_manage):
            h = self._auth(sp_user)
            self.assertEqual(self.client.get(cal_list_url, **h).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.get(cal_detail_url, **h).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(
                self.client.post(
                    cal_list_url,
                    {"project_id": self.project_a.pk, "title": "Blocked SP->Cal", "milestone_date": self.today.isoformat(), "status": MilestoneStatus.UPCOMING},
                    format="json",
                    **h,
                ).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(self.client.patch(cal_detail_url, {"title": "No"}, format="json", **h).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.delete(cal_detail_url, **h).status_code, status.HTTP_403_FORBIDDEN)

        self.milestone_a.refresh_from_db()
        self.assertEqual(self.milestone_a.title, "Milestone A")
        self.assertFalse(self.milestone_a.is_deleted)
        self.assertEqual(ProjectMilestone.objects.count(), before_count)
        self.assertEqual(self._business_audit_count(), before_audit)


class CalendarEventAdminPermissionMatrixTests(APITestCase):
    """M5 Category B HTTP Admin permission matrix tests across Calendar Event & Upcoming routes."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.ce.m5@calendar.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_empty = User.objects.create_superuser(
            email="empty.ce.m5@calendar.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.admin_cal_view = User.objects.create_superuser(
            email="cal.view.ce.m5@calendar.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"calendar.view": True},
        )
        self.admin_cal_manage = User.objects.create_superuser(
            email="cal.manage.ce.m5@calendar.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"calendar.manage": True},
        )
        self.admin_sp_both = User.objects.create_superuser(
            email="sp.both.ce.m5@calendar.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"site_progress.view": True, "site_progress.manage": True},
        )
        self.client_record = create_client(user=self.founder, validated_data={"name": "CE Client M5"}, request=None)
        self.client_user = User.objects.create_user(
            email="client.ce.m5@calendar.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
        )
        self.today = timezone.localdate()
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.client_record, "name": "CE Project M5", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        self.event = CalendarEvent.objects.create(
            project=self.project,
            event_type=CalendarEventType.SITE_VISIT,
            title="Initial Site Visit",
            event_date=self.today + timedelta(days=2),
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_calendar_event_and_upcoming_routes_admin_matrix(self):
        list_url = reverse("calendar-event-list-create")
        detail_url = reverse("calendar-event-detail", kwargs={"event_id": self.event.pk})
        upcoming_url = reverse("calendar-upcoming-events")

        # Unauthenticated
        for method, url in (
            ("get", list_url),
            ("post", list_url),
            ("get", detail_url),
            ("patch", detail_url),
            ("delete", detail_url),
            ("get", upcoming_url),
        ):
            self.assertEqual(getattr(self.client, method)(url).status_code, status.HTTP_401_UNAUTHORIZED)

        # GET reads: calendar.view succeeds; calendar.manage-only, site_progress.*, empty, Client -> 403
        for url in (list_url, detail_url, upcoming_url):
            self.assertEqual(self.client.get(url, **self._auth(self.admin_cal_view)).status_code, status.HTTP_200_OK)
            for denied in (self.admin_empty, self.admin_cal_manage, self.admin_sp_both, self.client_user):
                self.assertEqual(self.client.get(url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # POST / PATCH / DELETE: calendar.manage-only succeeds (without calendar.view); others -> 403
        ev_payload = {
            "project_id": self.project.pk,
            "event_type": CalendarEventType.SITE_VISIT,
            "title": "Admin Created Event",
            "event_date": (self.today + timedelta(days=3)).isoformat(),
        }
        for denied in (self.admin_empty, self.admin_cal_view, self.admin_sp_both, self.client_user):
            self.assertEqual(self.client.post(list_url, ev_payload, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.patch(detail_url, {"title": "No"}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.delete(detail_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        created = self.client.post(list_url, ev_payload, format="json", **self._auth(self.admin_cal_manage))
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        ev2_detail = reverse("calendar-event-detail", kwargs={"event_id": created.data["event"]["id"]})
        self.assertEqual(
            self.client.patch(ev2_detail, {"title": "Admin Updated Event"}, format="json", **self._auth(self.admin_cal_manage)).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(self.client.delete(ev2_detail, **self._auth(self.admin_cal_manage)).status_code, status.HTTP_200_OK)


        # 3. Manage-only Admins succeed within their own namespace (without needing *.view)
        cal_created = self.client.post(
            cal_list_url,
            {"project_id": self.project_a.pk, "title": "Cal Managed", "milestone_date": self.today.isoformat(), "status": MilestoneStatus.UPCOMING},
            format="json",
            **self._auth(self.admin_cal_manage),
        )
        self.assertEqual(cal_created.status_code, status.HTTP_201_CREATED)
        cal_ms_id = cal_created.data["data"]["id"]
        self.assertEqual(
            self.client.patch(
                reverse("project-milestone-detail", kwargs={"milestone_id": cal_ms_id}),
                {"title": "Cal Managed Updated"},
                format="json",
                **self._auth(self.admin_cal_manage),
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.delete(
                reverse("project-milestone-detail", kwargs={"milestone_id": cal_ms_id}),
                **self._auth(self.admin_cal_manage),
            ).status_code,
            status.HTTP_200_OK,
        )

        sp_created = self.client.post(
            sp_proj_list_url,
            {"title": "SP Managed", "milestone_date": self.today.isoformat(), "status": MilestoneStatus.UPCOMING},
            format="json",
            **self._auth(self.admin_sp_manage),
        )
        self.assertEqual(sp_created.status_code, status.HTTP_201_CREATED)
        sp_ms_id = sp_created.data["data"]["id"]
        self.assertEqual(
            self.client.patch(
                reverse("site-milestone-detail", kwargs={"milestone_id": sp_ms_id}),
                {"title": "SP Managed Updated"},
                format="json",
                **self._auth(self.admin_sp_manage),
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.delete(
                reverse("site-milestone-detail", kwargs={"milestone_id": sp_ms_id}),
                **self._auth(self.admin_sp_manage),
            ).status_code,
            status.HTTP_200_OK,
        )

        # 4. Founder and Client contracts preserved
        self.assertEqual(self.client.get(cal_list_url, **self._auth(self.founder)).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(sp_list_url, **self._auth(self.founder)).status_code, status.HTTP_200_OK)

        client_h = self._auth(self.client_user_a)
        self.assertEqual(self.client.get(cal_list_url, **client_h).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(cal_detail_url, **client_h).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(sp_list_url, **client_h).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(sp_detail_url, **client_h).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(sp_proj_list_url, **client_h).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.head(sp_proj_list_url, **client_h).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(sp_proj_b_list_url, **client_h).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.post(
                sp_proj_list_url,
                {"title": "Client Blocked", "milestone_date": self.today.isoformat(), "status": MilestoneStatus.UPCOMING},
                format="json",
                **client_h,
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_milestone_selectors_and_services_enforce_namespace_isolation(self):
        # Selectors: Calendar default vs Site Progress explicit
        self.assertIn(self.milestone_a, list(list_project_milestones(user=self.admin_cal_view)))
        self.assertEqual(get_active_project_milestone(self.milestone_a.pk, user=self.admin_cal_view), self.milestone_a)
        self.assertIn(
            self.milestone_a,
            list(list_project_milestones(user=self.admin_sp_view, required_permission="site_progress.view")),
        )
        self.assertEqual(
            get_active_project_milestone(
                self.milestone_a.pk, user=self.admin_sp_view, required_permission="site_progress.view"
            ),
            self.milestone_a,
        )

        # Cross-namespace selector denials
        with self.assertRaises(PermissionDenied):
            list_project_milestones(user=self.admin_sp_view)
        with self.assertRaises(PermissionDenied):
            get_active_project_milestone(self.milestone_a.pk, user=self.admin_sp_view)
        with self.assertRaises(PermissionDenied):
            list_project_milestones(user=self.admin_cal_view, required_permission="site_progress.view")
        with self.assertRaises(PermissionDenied):
            get_active_project_milestone(
                self.milestone_a.pk, user=self.admin_cal_view, required_permission="site_progress.view"
            )

        # Tuples/invalid permissions rejected even for Founder
        for bad_perm in (("calendar.view", "site_progress.view"), "projects.view"):
            with self.assertRaises(PermissionDenied):
                list_project_milestones(user=self.founder, required_permission=bad_perm)
        for bad_perm in (("calendar.manage", "site_progress.manage"), "projects.update"):
            with self.assertRaises(PermissionDenied):
                get_active_project_milestone(self.milestone_a.pk, user=self.founder, required_permission=bad_perm)
            with self.assertRaises(PermissionDenied):
                create_project_milestone(
                    user=self.founder,
                    validated_data={"project": self.project_a, "title": "Bad", "milestone_date": self.today},
                    required_permission=bad_perm,
                )

        # Services: Calendar-only vs Site Progress-only cross-namespace denials produce zero DB/audit mutations
        before_audit = self._business_audit_count()
        before_count = ProjectMilestone.objects.count()
        with self.assertRaises(PermissionDenied):
            create_project_milestone(
                user=self.admin_sp_manage,
                validated_data={"project": self.project_a, "title": "SP->Cal Blocked", "milestone_date": self.today},
            )
        with self.assertRaises(PermissionDenied):
            create_project_milestone(
                user=self.admin_cal_manage,
                validated_data={"project": self.project_a, "title": "Cal->SP Blocked", "milestone_date": self.today},
                required_permission="site_progress.manage",
            )
        with self.assertRaises(PermissionDenied):
            update_project_milestone(
                user=self.admin_sp_manage,
                milestone=self.milestone_a,
                validated_data={"title": "Blocked"},
                required_permission="calendar.manage",
            )
        with self.assertRaises(PermissionDenied):
            soft_delete_project_milestone(
                user=self.admin_cal_manage,
                milestone=self.milestone_a,
                required_permission="site_progress.manage",
            )

        self.milestone_a.refresh_from_db()
        self.assertEqual(self.milestone_a.title, "Milestone A")
        self.assertFalse(self.milestone_a.is_deleted)
        self.assertEqual(ProjectMilestone.objects.count(), before_count)
        self.assertEqual(self._business_audit_count(), before_audit)


class CalendarEventAdminPermissionMatrixTests(APITestCase):
    """M5 Category B HTTP Admin permission matrix tests across Calendar Event & Upcoming routes."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.ce.m5@calendar.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_empty = User.objects.create_superuser(
            email="empty.ce.m5@calendar.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.admin_cal_view = User.objects.create_superuser(
            email="cal.view.ce.m5@calendar.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"calendar.view": True},
        )
        self.admin_cal_manage = User.objects.create_superuser(
            email="cal.manage.ce.m5@calendar.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"calendar.manage": True},
        )
        self.admin_sp_both = User.objects.create_superuser(
            email="sp.both.ce.m5@calendar.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"site_progress.view": True, "site_progress.manage": True},
        )
        self.client_record = create_client(user=self.founder, validated_data={"name": "CE Client M5"}, request=None)
        self.client_user = User.objects.create_user(
            email="client.ce.m5@calendar.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
        )
        self.today = timezone.localdate()
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.client_record, "name": "CE Project M5", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        self.event = CalendarEvent.objects.create(
            project=self.project,
            event_type=CalendarEventType.SITE_VISIT,
            title="Initial Site Visit",
            event_date=self.today + timedelta(days=2),
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_calendar_event_and_upcoming_routes_admin_matrix(self):
        list_url = reverse("calendar-event-list-create")
        detail_url = reverse("calendar-event-detail", kwargs={"event_id": self.event.pk})
        upcoming_url = reverse("calendar-upcoming-events")

        # Unauthenticated
        for method, url in (
            ("get", list_url),
            ("post", list_url),
            ("get", detail_url),
            ("patch", detail_url),
            ("delete", detail_url),
            ("get", upcoming_url),
        ):
            self.assertEqual(getattr(self.client, method)(url).status_code, status.HTTP_401_UNAUTHORIZED)

        # GET reads: calendar.view succeeds; calendar.manage-only, site_progress.*, empty, Client -> 403
        for url in (list_url, detail_url, upcoming_url):
            self.assertEqual(self.client.get(url, **self._auth(self.admin_cal_view)).status_code, status.HTTP_200_OK)
            for denied in (self.admin_empty, self.admin_cal_manage, self.admin_sp_both, self.client_user):
                self.assertEqual(self.client.get(url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # POST / PATCH / DELETE: calendar.manage-only succeeds (without calendar.view); others -> 403
        ev_payload = {
            "project_id": self.project.pk,
            "event_type": CalendarEventType.SITE_VISIT,
            "title": "Admin Created Event",
            "event_date": (self.today + timedelta(days=3)).isoformat(),
        }
        for denied in (self.admin_empty, self.admin_cal_view, self.admin_sp_both, self.client_user):
            self.assertEqual(self.client.post(list_url, ev_payload, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.patch(detail_url, {"title": "No"}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.delete(detail_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        created = self.client.post(list_url, ev_payload, format="json", **self._auth(self.admin_cal_manage))
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        ev2_detail = reverse("calendar-event-detail", kwargs={"event_id": created.data["event"]["id"]})
        self.assertEqual(
            self.client.patch(ev2_detail, {"title": "Admin Updated Event"}, format="json", **self._auth(self.admin_cal_manage)).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(self.client.delete(ev2_detail, **self._auth(self.admin_cal_manage)).status_code, status.HTTP_200_OK)


class CalendarL7M4IntegrityTests(APITestCase):
    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.l7m4@calendar.test",
            password="test-password-l7m4",
            role=UserRole.FOUNDER,
        )
        self.auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.founder).key}"}
        self.crm_client = create_client(user=self.founder, validated_data={"name": "Calendar L7M4 Client"})
        self.project_a = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Calendar Project A", "status": ProjectStatus.IN_PROGRESS},
        )
        self.project_b = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Calendar Project B", "status": ProjectStatus.IN_PROGRESS},
        )
        self.today = timezone.localdate()

    def test_milestone_calendar_event_cross_project_and_deleted_event_guards(self):
        from apps.calendar.services import (
            InvalidCalendarEventError,
            create_calendar_event,
        )

        event_a = create_calendar_event(
            user=self.founder,
            validated_data={
                "project": self.project_a,
                "event_type": CalendarEventType.SITE_VISIT,
                "title": "Event A",
                "event_date": self.today,
            },
        )
        event_b = create_calendar_event(
            user=self.founder,
            validated_data={
                "project": self.project_b,
                "event_type": CalendarEventType.SITE_VISIT,
                "title": "Event B",
                "event_date": self.today + timedelta(days=1),
            },
        )
        milestone_a = create_project_milestone(
            user=self.founder,
            validated_data={
                "project": self.project_a,
                "title": "Milestone A",
                "milestone_date": self.today,
                "calendar_event": event_a,
            },
        )

        # Create milestone on project_a linked to event_b -> InvalidCalendarEventError
        with self.assertRaises(InvalidCalendarEventError):
            create_project_milestone(
                user=self.founder,
                validated_data={
                    "project": self.project_a,
                    "title": "Cross-project Milestone",
                    "milestone_date": self.today,
                    "calendar_event": event_b,
                },
            )

        # Update milestone_a's calendar_event to event_b -> InvalidCalendarEventError
        with self.assertRaises(InvalidCalendarEventError):
            update_project_milestone(
                user=self.founder,
                milestone=milestone_a,
                validated_data={"calendar_event": event_b},
            )

        # Update milestone_a's project to project_b while linked to event_a -> InvalidCalendarEventError
        with self.assertRaises(InvalidCalendarEventError):
            update_project_milestone(
                user=self.founder,
                milestone=milestone_a,
                validated_data={"project": self.project_b},
            )

        # L7-08: Update event_a's project to project_b while linked milestone_a belongs to project_a -> InvalidCalendarEventError
        from apps.calendar.services import update_calendar_event

        audit_before_event_move = AuditLog.objects.count()
        with self.assertRaises(InvalidCalendarEventError):
            update_calendar_event(
                user=self.founder,
                event=event_a,
                validated_data={"project": self.project_b},
            )
        resp_event_move = self.client.patch(
            reverse("calendar-event-detail", kwargs={"event_id": event_a.pk}),
            {"project_id": self.project_b.pk},
            format="json",
            **self.auth,
        )
        self.assertEqual(resp_event_move.status_code, status.HTTP_400_BAD_REQUEST)
        event_a.refresh_from_db()
        self.assertEqual(event_a.project_id, self.project_a.pk)
        self.assertEqual(AuditLog.objects.count(), audit_before_event_move)

        # HTTP POST / PATCH cross-project linkage returns 400
        resp_create = self.client.post(
            reverse("project-milestone-list-create"),
            {
                "project_id": self.project_a.pk,
                "title": "HTTP Cross-project",
                "milestone_date": self.today.isoformat(),
                "calendar_event_id": event_b.pk,
            },
            format="json",
            **self.auth,
        )
        self.assertEqual(resp_create.status_code, status.HTTP_400_BAD_REQUEST)

        # Soft-deleted event via stale in-memory CalendarEvent rejected
        stale_event_a = CalendarEvent.objects.get(pk=event_a.pk)
        soft_delete_calendar_event(user=self.founder, event=event_a)
        with self.assertRaises(InvalidCalendarEventError):
            create_project_milestone(
                user=self.founder,
                validated_data={
                    "project": self.project_a,
                    "title": "Deleted Event Link",
                    "milestone_date": self.today,
                    "calendar_event": stale_event_a,
                },
            )

    def test_calendar_deleted_project_stale_updates_and_repeated_soft_deletes(self):
        from apps.calendar.services import (
            CalendarEventNotFoundError,
            InvalidProjectError,
            ProjectMilestoneNotFoundError,
            create_calendar_event,
            update_calendar_event,
        )

        event = create_calendar_event(
            user=self.founder,
            validated_data={
                "project": self.project_a,
                "event_type": CalendarEventType.SITE_VISIT,
                "title": "Initial Event",
                "event_date": self.today,
            },
        )
        milestone = create_project_milestone(
            user=self.founder,
            validated_data={
                "project": self.project_a,
                "title": "Initial Milestone",
                "milestone_date": self.today + timedelta(days=2),
            },
        )

        # Deleted/stale project rejected by create & update services
        stale_deleted_proj = Project.objects.get(pk=self.project_b.pk)
        soft_delete_project(user=self.founder, project=self.project_b)

        with self.assertRaises(InvalidProjectError):
            create_calendar_event(
                user=self.founder,
                validated_data={
                    "project": stale_deleted_proj,
                    "event_type": CalendarEventType.SITE_VISIT,
                    "title": "Blocked Event",
                    "event_date": self.today,
                },
            )
        with self.assertRaises(InvalidProjectError):
            update_calendar_event(user=self.founder, event=event, validated_data={"project": stale_deleted_proj})
        with self.assertRaises(InvalidProjectError):
            create_project_milestone(
                user=self.founder,
                validated_data={
                    "project": stale_deleted_proj,
                    "title": "Blocked Milestone",
                    "milestone_date": self.today,
                },
            )
        with self.assertRaises(InvalidProjectError):
            update_project_milestone(
                user=self.founder,
                milestone=milestone,
                validated_data={"project": stale_deleted_proj},
            )

        # Already soft-deleted CalendarEvent / ProjectMilestone via stale instance fails closed
        stale_event = CalendarEvent.objects.get(pk=event.pk)
        stale_milestone = ProjectMilestone.objects.get(pk=milestone.pk)
        soft_delete_calendar_event(user=self.founder, event=event)
        soft_delete_project_milestone(user=self.founder, milestone=milestone)

        # L7-10: Active event/milestone whose project is soft-deleted cannot be soft-deleted directly
        event_under_del_proj = create_calendar_event(
            user=self.founder,
            validated_data={
                "project": self.project_a,
                "event_type": CalendarEventType.SITE_VISIT,
                "title": "Event Under Deleted Proj",
                "event_date": self.today,
            },
        )
        milestone_under_del_proj = create_project_milestone(
            user=self.founder,
            validated_data={
                "project": self.project_a,
                "title": "Milestone Under Deleted Proj",
                "milestone_date": self.today + timedelta(days=3),
            },
        )
        soft_delete_project(user=self.founder, project=self.project_a)
        with self.assertRaises(InvalidProjectError):
            soft_delete_calendar_event(user=self.founder, event=event_under_del_proj)
        with self.assertRaises(InvalidProjectError):
            soft_delete_project_milestone(user=self.founder, milestone=milestone_under_del_proj)
        self.assertFalse(CalendarEvent.all_objects.get(pk=event_under_del_proj.pk).is_deleted)
        self.assertFalse(ProjectMilestone.all_objects.get(pk=milestone_under_del_proj.pk).is_deleted)

        audit_before = AuditLog.objects.count()
        for call, exc_cls in (
            (lambda: update_calendar_event(user=self.founder, event=stale_event, validated_data={"title": "Resurrect?"}), CalendarEventNotFoundError),
            (lambda: soft_delete_calendar_event(user=self.founder, event=stale_event), CalendarEventNotFoundError),
            (lambda: update_calendar_event(user=self.founder, event=None, validated_data={"title": "None"}), CalendarEventNotFoundError),
            (lambda: update_project_milestone(user=self.founder, milestone=stale_milestone, validated_data={"title": "Resurrect?"}), ProjectMilestoneNotFoundError),
            (lambda: soft_delete_project_milestone(user=self.founder, milestone=stale_milestone), ProjectMilestoneNotFoundError),
            (lambda: soft_delete_project_milestone(user=self.founder, milestone=None), ProjectMilestoneNotFoundError),
        ):
            with self.assertRaises(exc_cls):
                call()

        self.assertTrue(CalendarEvent.all_objects.get(pk=stale_event.pk).is_deleted)
        self.assertTrue(ProjectMilestone.all_objects.get(pk=stale_milestone.pk).is_deleted)
        self.assertEqual(AuditLog.objects.count(), audit_before)


