from datetime import date, time, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.calendar.constants import CalendarEventType, MilestoneStatus
from apps.calendar.models import CalendarEvent, ProjectMilestone
from apps.calendar.services import (
    create_calendar_event,
    create_project_milestone,
    soft_delete_calendar_event,
    soft_delete_project_milestone,
)
from apps.clients.services import create_client
from apps.dashboard.business_alerts import ALERT_TYPE_PRIORITY, dedupe_business_alerts, get_business_alerts
from apps.designs.constants import DesignStatus, DesignType
from apps.designs.models import Design
from apps.projects.constants import InvoiceStatus, ProjectStatus
from apps.projects.models import Invoice, Project
from apps.projects.services import create_invoice, create_project, soft_delete_invoice, soft_delete_project
from apps.quotations.constants import QuotationStatus
from apps.quotations.services import create_quotation, soft_delete_quotation, update_quotation_status


class BusinessAlertsTestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@business-alerts.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}
        self.today = timezone.localdate()

        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Alerts Client"},
            request=None,
        )
        self.active_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Active Project",
                "status": ProjectStatus.IN_PROGRESS,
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
        self.completed_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Completed Project",
                "status": ProjectStatus.COMPLETED,
            },
            request=None,
        )

    def _dashboard_alerts(self):
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data["data"]["businessAlerts"]

    def _alert_by_id(self, alerts, alert_id):
        matches = [alert for alert in alerts if alert["id"] == alert_id]
        self.assertEqual(len(matches), 1, f"Expected one alert with id {alert_id}")
        return matches[0]

    def _create_design(self, project=None, **overrides):
        project = project or self.active_project
        data = {
            "project": project,
            "name": "Master Layout",
            "design_type": DesignType.FLOOR_PLAN,
            "status": DesignStatus.UNDER_REVIEW,
            "version_label": "v1",
            "cloudinary_public_id": f"designs/{project.pk}/layout",
            "secure_url": "https://res.cloudinary.com/test/raw/upload/v1/layout.pdf",
            "resource_type": "raw",
            "original_filename": "layout.pdf",
            "file_type": "application/pdf",
            "file_size": 1024,
            "uploaded_by": self.admin,
            "uploaded_at": timezone.now(),
        }
        data.update(overrides)
        return Design.objects.create(**data)

    def _parse_due_at(self, value):
        if isinstance(value, str):
            return timezone.localtime(timezone.datetime.fromisoformat(value.replace("Z", "+00:00")))
        return timezone.localtime(value)

    def _create_quotation(self, project=None, **overrides):
        project = project or self.active_project
        quotation = create_quotation(
            user=self.admin,
            project=project,
            title=overrides.pop("title", "Kitchen Quote"),
            tax_rate=overrides.pop("tax_rate", Decimal("18.00")),
            request=None,
        )
        status_value = overrides.pop("status", QuotationStatus.SENT)
        if status_value != QuotationStatus.DRAFT:
            quotation = update_quotation_status(
                user=self.admin,
                quotation=quotation,
                status=status_value,
                request=None,
            )
        return quotation

    def _create_milestone(self, project=None, **overrides):
        project = project or self.active_project
        return create_project_milestone(
            user=self.admin,
            validated_data={
                "project": project,
                "title": overrides.pop("title", "Foundation Complete"),
                "milestone_date": overrides.pop("milestone_date", self.today + timedelta(days=5)),
                "status": overrides.pop("status", MilestoneStatus.UPCOMING),
                **overrides,
            },
            request=None,
        )

    def _create_event(self, project=None, **overrides):
        project = project or self.active_project
        return create_calendar_event(
            user=self.admin,
            validated_data={
                "project": project,
                "event_type": overrides.pop("event_type", CalendarEventType.SITE_VISIT),
                "title": overrides.pop("title", "Site Visit"),
                "event_date": overrides.pop("event_date", self.today + timedelta(days=3)),
                **overrides,
            },
            request=None,
        )

    def _create_invoice(self, project=None, **overrides):
        project = project or self.active_project
        return create_invoice(
            user=self.admin,
            project_id=project.pk,
            validated_data={
                "invoice_number": overrides.pop("invoice_number", "INV-001"),
                "amount": overrides.pop("amount", Decimal("850000.00")),
                "issued_date": overrides.pop("issued_date", self.today - timedelta(days=30)),
                "due_date": overrides.pop("due_date", self.today - timedelta(days=1)),
                "status": overrides.pop("status", InvoiceStatus.PENDING),
                "notes": "",
                **overrides,
            },
            request=None,
        )

    def test_dashboard_includes_business_alerts(self):
        alerts = self._dashboard_alerts()
        self.assertIsInstance(alerts, list)

    def test_empty_business_alerts(self):
        Project.objects.all().delete()
        alerts = self._dashboard_alerts()
        self.assertEqual(alerts, [])

    def test_response_shape(self):
        milestone = self._create_milestone(title="Shape Milestone")
        alerts = self._dashboard_alerts()
        alert = self._alert_by_id(alerts, f"project_milestone:{milestone.pk}")
        self.assertEqual(
            set(alert.keys()),
            {
                "id",
                "type",
                "title",
                "description",
                "project",
                "severity",
                "dueAt",
                "sourceType",
                "sourceId",
                "href",
            },
        )
        self.assertEqual(
            set(alert["project"].keys()),
            {"id", "name", "clientId", "clientName"},
        )

    def test_deadline_alert_future_milestone(self):
        milestone = self._create_milestone(
            title="Future Milestone",
            milestone_date=self.today + timedelta(days=10),
        )
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"project_milestone:{milestone.pk}")
        self.assertEqual(alert["type"], "deadline")
        self.assertEqual(alert["severity"], "info")
        self.assertEqual(alert["href"], "/site-progress")
        self.assertEqual(alert["source_type"], "project_milestone")

    def test_deadline_alert_today_milestone(self):
        milestone = self._create_milestone(
            title="Today Milestone",
            milestone_date=self.today,
        )
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"project_milestone:{milestone.pk}")
        self.assertEqual(alert["severity"], "warning")

    def test_deadline_alert_overdue_milestone(self):
        milestone = self._create_milestone(
            title="Overdue Milestone",
            milestone_date=self.today - timedelta(days=3),
            status=MilestoneStatus.DELAYED,
        )
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"project_milestone:{milestone.pk}")
        self.assertEqual(alert["severity"], "critical")

    def test_deadline_alert_old_delayed_milestone(self):
        milestone = self._create_milestone(
            title="Old Delayed Milestone",
            milestone_date=self.today - timedelta(days=45),
            status=MilestoneStatus.DELAYED,
        )
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"project_milestone:{milestone.pk}")
        self.assertEqual(alert["severity"], "critical")

    def test_deadline_excludes_completed_milestones(self):
        milestone = self._create_milestone(status=MilestoneStatus.COMPLETED)
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"project_milestone:{milestone.pk}", alert_ids)

    def test_deadline_excludes_milestones_beyond_window(self):
        milestone = self._create_milestone(milestone_date=self.today + timedelta(days=31))
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"project_milestone:{milestone.pk}", alert_ids)

    def test_deadline_excludes_inactive_project(self):
        milestone = create_project_milestone(
            user=self.admin,
            validated_data={
                "project": self.completed_project,
                "title": "Completed Project Milestone",
                "milestone_date": self.today + timedelta(days=2),
                "status": MilestoneStatus.UPCOMING,
            },
            request=None,
        )
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"project_milestone:{milestone.pk}", alert_ids)

    def test_deadline_excludes_soft_deleted_milestone(self):
        milestone = self._create_milestone()
        soft_delete_project_milestone(user=self.admin, milestone=milestone, request=None)
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"project_milestone:{milestone.pk}", alert_ids)

    def test_approval_design_alert(self):
        design = self._create_design()
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"design:{design.pk}")
        self.assertEqual(alert["type"], "approval")
        self.assertEqual(alert["severity"], "warning")
        self.assertEqual(alert["href"], f"/app/projects/{self.active_project.pk}/designs")

    def test_approval_quotation_alert(self):
        quotation = self._create_quotation(title="Sent Quote")
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"quotation:{quotation.pk}")
        self.assertEqual(alert["type"], "approval")
        self.assertEqual(alert["severity"], "warning")
        self.assertEqual(alert["href"], f"/quotations/{quotation.pk}")

    def test_approval_excludes_draft_design(self):
        design = self._create_design(status=DesignStatus.DRAFT)
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"design:{design.pk}", alert_ids)

    def test_approval_excludes_draft_quotation(self):
        quotation = self._create_quotation(status=QuotationStatus.DRAFT)
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"quotation:{quotation.pk}", alert_ids)

    def test_approval_excludes_inactive_project(self):
        design = self._create_design(project=self.completed_project)
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"design:{design.pk}", alert_ids)

    def test_approval_excludes_soft_deleted_design(self):
        design = self._create_design()
        design.is_deleted = True
        design.deleted_at = timezone.now()
        design.deleted_by = self.admin
        design.save(update_fields=["is_deleted", "deleted_at", "deleted_by"])
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"design:{design.pk}", alert_ids)

    def test_approval_excludes_soft_deleted_quotation(self):
        quotation = self._create_quotation()
        soft_delete_quotation(user=self.admin, quotation=quotation, request=None)
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"quotation:{quotation.pk}", alert_ids)

    def test_site_visit_alert(self):
        event = self._create_event(
            title="Foundation Inspection",
            event_type=CalendarEventType.SITE_VISIT,
            event_date=self.today + timedelta(days=3),
        )
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"calendar_event:{event.pk}")
        self.assertEqual(alert["type"], "site_visit")
        self.assertEqual(alert["severity"], "warning")
        self.assertEqual(alert["href"], "/site-progress")

    def test_site_visit_alert_today(self):
        event = self._create_event(
            event_type=CalendarEventType.SITE_VISIT,
            event_date=self.today,
        )
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"calendar_event:{event.pk}")
        self.assertEqual(alert["severity"], "critical")

    def test_site_visit_alert_info_severity(self):
        event = self._create_event(
            event_type=CalendarEventType.SITE_VISIT,
            event_date=self.today + timedelta(days=20),
        )
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"calendar_event:{event.pk}")
        self.assertEqual(alert["severity"], "info")

    def test_site_visit_uses_start_time_for_due_at(self):
        event = self._create_event(
            event_type=CalendarEventType.SITE_VISIT,
            event_date=self.today,
            start_time=time(15, 30),
        )
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"calendar_event:{event.pk}")
        local_due_at = self._parse_due_at(alert["due_at"])
        self.assertEqual(local_due_at.date(), self.today)
        self.assertEqual(local_due_at.time(), time(15, 30))

    def test_site_visit_fallback_time(self):
        event = self._create_event(
            event_type=CalendarEventType.SITE_VISIT,
            event_date=self.today,
            start_time=None,
        )
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"calendar_event:{event.pk}")
        local_due_at = self._parse_due_at(alert["due_at"])
        self.assertEqual(local_due_at.time(), time(9, 0))

    def test_site_visit_excludes_inactive_project(self):
        event = create_calendar_event(
            user=self.admin,
            validated_data={
                "project": self.on_hold_project,
                "event_type": CalendarEventType.SITE_VISIT,
                "title": "On Hold Visit",
                "event_date": self.today + timedelta(days=2),
            },
            request=None,
        )
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"calendar_event:{event.pk}", alert_ids)

    def test_site_visit_excludes_soft_deleted_event(self):
        event = self._create_event(event_type=CalendarEventType.SITE_VISIT)
        soft_delete_calendar_event(user=self.admin, event=event, request=None)
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"calendar_event:{event.pk}", alert_ids)

    def test_project_status_on_hold_alert(self):
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"project:{self.on_hold_project.pk}")
        self.assertEqual(alert["type"], "project_status")
        self.assertEqual(alert["severity"], "warning")
        self.assertEqual(alert["href"], f"/app/projects/{self.on_hold_project.pk}")

    def test_project_status_excludes_active_project(self):
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"project:{self.active_project.pk}", alert_ids)

    def test_project_status_excludes_soft_deleted_project(self):
        soft_delete_project(user=self.admin, project=self.on_hold_project, request=None)
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"project:{self.on_hold_project.pk}", alert_ids)

    def test_payment_overdue_invoice_alert(self):
        invoice = self._create_invoice(invoice_number="INV-OVERDUE")
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"invoice:{invoice.pk}")
        self.assertEqual(alert["type"], "payment")
        self.assertEqual(alert["severity"], "critical")
        self.assertEqual(alert["href"], "/finance")
        self.assertIn("INV-OVERDUE", alert["description"])

    def test_payment_excludes_pending_not_overdue(self):
        invoice = self._create_invoice(due_date=self.today + timedelta(days=5))
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"invoice:{invoice.pk}", alert_ids)

    def test_payment_excludes_paid_invoice(self):
        invoice = self._create_invoice(status=InvoiceStatus.PAID)
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"invoice:{invoice.pk}", alert_ids)

    def test_payment_includes_overdue_invoice_for_completed_project(self):
        invoice = create_invoice(
            user=self.admin,
            project_id=self.completed_project.pk,
            validated_data={
                "invoice_number": "INV-COMPLETED",
                "amount": Decimal("100000.00"),
                "issued_date": self.today - timedelta(days=20),
                "due_date": self.today - timedelta(days=2),
                "status": InvoiceStatus.PENDING,
                "notes": "",
            },
            request=None,
        )
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"invoice:{invoice.pk}")
        self.assertEqual(alert["type"], "payment")

    def test_payment_excludes_soft_deleted_invoice(self):
        invoice = self._create_invoice()
        soft_delete_invoice(user=self.admin, invoice=invoice, request=None)
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"invoice:{invoice.pk}", alert_ids)

    def test_payment_excludes_soft_deleted_project(self):
        project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Deleted Invoice Project",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )
        invoice = create_invoice(
            user=self.admin,
            project_id=project.pk,
            validated_data={
                "invoice_number": "INV-DELETED-PROJECT",
                "amount": Decimal("1000.00"),
                "issued_date": self.today - timedelta(days=10),
                "due_date": self.today - timedelta(days=1),
                "status": InvoiceStatus.PENDING,
                "notes": "",
            },
            request=None,
        )
        soft_delete_project(user=self.admin, project=project, request=None)
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"invoice:{invoice.pk}", alert_ids)

    def test_calendar_client_meeting_alert(self):
        event = self._create_event(
            title="Client Presentation",
            event_type=CalendarEventType.CLIENT_MEETING,
            event_date=self.today + timedelta(days=4),
        )
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"calendar_event:{event.pk}")
        self.assertEqual(alert["type"], "calendar")
        self.assertEqual(alert["severity"], "warning")
        self.assertEqual(alert["href"], "/calendar")

    def test_calendar_excludes_site_visit_events(self):
        event = self._create_event(event_type=CalendarEventType.SITE_VISIT)
        alerts = get_business_alerts(user=self.admin)
        matching = [alert for alert in alerts if alert["id"] == f"calendar_event:{event.pk}"]
        self.assertEqual(len(matching), 1)
        self.assertEqual(matching[0]["type"], "site_visit")

    def test_calendar_excludes_milestone_events(self):
        event = self._create_event(
            event_type=CalendarEventType.MILESTONE,
            event_date=self.today + timedelta(days=2),
        )
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"calendar_event:{event.pk}", alert_ids)

    def test_calendar_excludes_events_beyond_window(self):
        event = self._create_event(
            event_type=CalendarEventType.CLIENT_MEETING,
            event_date=self.today + timedelta(days=31),
        )
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertNotIn(f"calendar_event:{event.pk}", alert_ids)

    def test_thirty_day_window_for_calendar_events(self):
        inside = self._create_event(
            event_type=CalendarEventType.CLIENT_MEETING,
            event_date=self.today + timedelta(days=30),
        )
        outside = self._create_event(
            title="Outside Window",
            event_type=CalendarEventType.CLIENT_MEETING,
            event_date=self.today + timedelta(days=31),
        )
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertIn(f"calendar_event:{inside.pk}", alert_ids)
        self.assertNotIn(f"calendar_event:{outside.pk}", alert_ids)

    def test_deduplication_prefers_payment(self):
        alerts = [
            {
                "id": "invoice:1",
                "type": "approval",
                "due_at": timezone.now(),
            },
            {
                "id": "invoice:1",
                "type": "payment",
                "due_at": timezone.now(),
            },
        ]
        deduped = dedupe_business_alerts(alerts)
        self.assertEqual(len(deduped), 1)
        self.assertEqual(deduped[0]["type"], "payment")

    def test_deduplication_priority_order(self):
        self.assertGreater(ALERT_TYPE_PRIORITY["payment"], ALERT_TYPE_PRIORITY["deadline"])
        self.assertGreater(ALERT_TYPE_PRIORITY["deadline"], ALERT_TYPE_PRIORITY["site_visit"])
        self.assertGreater(ALERT_TYPE_PRIORITY["site_visit"], ALERT_TYPE_PRIORITY["calendar"])
        self.assertGreater(ALERT_TYPE_PRIORITY["calendar"], ALERT_TYPE_PRIORITY["project_status"])
        self.assertGreater(ALERT_TYPE_PRIORITY["project_status"], ALERT_TYPE_PRIORITY["approval"])

    def test_excluded_alert_types_not_generated(self):
        alerts = get_business_alerts(user=self.admin)
        excluded_types = {"active_project", "activity", "budget", "material", "workload"}
        generated_types = {alert["type"] for alert in alerts}
        self.assertTrue(generated_types.isdisjoint(excluded_types))

    @patch("apps.dashboard.business_alerts.timezone.localdate")
    def test_overdue_invoice_uses_existing_logic(self, mock_localdate):
        mock_localdate.return_value = date(2026, 7, 3)
        invoice = create_invoice(
            user=self.admin,
            project_id=self.active_project.pk,
            validated_data={
                "invoice_number": "INV-PATCH",
                "amount": Decimal("5000.00"),
                "issued_date": date(2026, 6, 1),
                "due_date": date(2026, 7, 2),
                "status": InvoiceStatus.PENDING,
                "notes": "",
            },
            request=None,
        )
        invoice.refresh_from_db()
        self.assertTrue(invoice.due_date < mock_localdate.return_value)
        alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertIn(f"invoice:{invoice.pk}", alert_ids)

    def test_milestone_due_at_end_of_day(self):
        milestone = self._create_milestone(milestone_date=self.today + timedelta(days=2))
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"project_milestone:{milestone.pk}")
        local_due_at = self._parse_due_at(alert["due_at"])
        self.assertEqual(local_due_at.date(), self.today + timedelta(days=2))
        self.assertEqual(local_due_at.time(), time(23, 59, 59))

    def test_payment_due_at_end_of_day(self):
        due_date = self.today - timedelta(days=1)
        invoice = self._create_invoice(due_date=due_date)
        alert = self._alert_by_id(get_business_alerts(user=self.admin), f"invoice:{invoice.pk}")
        local_due_at = self._parse_due_at(alert["due_at"])
        self.assertEqual(local_due_at.date(), due_date)
        self.assertEqual(local_due_at.time(), time(23, 59, 59))

    def test_client_alerts_exclude_sent_quotation_while_staff_keeps_it(self):
        quotation = self._create_quotation(title="Confidential Sent Quote")
        design = self._create_design(name="Visible Design Review")
        client_user = User.objects.create_user(
            email="client-alerts-isolation@test.com",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
            is_active=True,
        )

        client_alerts = get_business_alerts(user=client_user)
        client_alert_ids = {alert["id"] for alert in client_alerts}
        self.assertIn(f"design:{design.pk}", client_alert_ids)
        self.assertNotIn(f"quotation:{quotation.pk}", client_alert_ids)
        for alert in client_alerts:
            self.assertNotEqual(alert.get("source_type"), "quotation")
            self.assertNotIn("Confidential Sent Quote", alert.get("title", ""))
            self.assertNotIn(f"/quotations/{quotation.pk}", alert.get("href", ""))

        staff_alert_ids = {alert["id"] for alert in get_business_alerts(user=self.admin)}
        self.assertIn(f"quotation:{quotation.pk}", staff_alert_ids)
