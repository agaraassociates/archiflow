from datetime import timedelta
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.boq.services import create_boq, create_boq_item, create_category, create_floor_area, soft_delete_boq_item
from apps.calendar.constants import CalendarEventType
from apps.calendar.models import CalendarEvent
from apps.calendar.services import create_calendar_event, soft_delete_calendar_event
from apps.clients.services import create_client, soft_delete_client
from apps.dashboard.selectors import get_active_boq_value, get_dashboard_data
from apps.materials.services import create_category as create_material_category
from apps.materials.services import create_material, create_subcategory
from apps.projects.constants import ProjectStatus
from apps.projects.services import create_project, soft_delete_project, update_project


class DashboardAPITestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@dashboard.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}
        self.today = timezone.localdate()

    def _create_client(self, name="Dashboard Client"):
        return create_client(
            user=self.admin,
            validated_data={"name": name},
            request=None,
        )

    def _create_project(self, client, name, status=ProjectStatus.PLANNING):
        return create_project(
            user=self.admin,
            validated_data={"client": client, "name": name, "status": status},
            request=None,
        )

    def _seed_boq(self, project, amount=Decimal("4000.00")):
        boq = create_boq(user=self.admin, project=project, request=None)
        floor = create_floor_area(user=self.admin, boq=boq, name="Ground Floor", request=None)
        category = create_category(user=self.admin, floor_area=floor, name="Civil", request=None)
        material_category = create_material_category(
            user=self.admin,
            name="Construction",
            request=None,
        )
        subcategory = create_subcategory(
            user=self.admin,
            category=material_category,
            name="Cement",
            request=None,
        )
        material = create_material(
            user=self.admin,
            validated_data={
                "subcategory": subcategory,
                "name": "OPC Cement",
                "unit": "bag",
                "rate": Decimal("400.00"),
                "supplier": "UltraTech",
            },
            request=None,
        )
        return create_boq_item(
            user=self.admin,
            category=category,
            material=material,
            quantity=Decimal("10.00"),
            unit="bag",
            rate=Decimal("400.00"),
            request=None,
        )

    def test_authentication_required(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_is_admin_user_permission(self):
        user = User.objects.create_user(
            email="user@dashboard.test",
            password="test-user-password-not-in-source",
        )
        token = Token.objects.create(user=user)
        response = self.client.get(reverse("dashboard"), HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_empty_dashboard(self):
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        dashboard = response.data["data"]
        self.assertEqual(dashboard["totalClients"], 0)
        self.assertEqual(dashboard["totalProjects"], 0)
        self.assertEqual(dashboard["activeProjects"], 0)
        self.assertEqual(dashboard["completedProjects"], 0)
        self.assertEqual(dashboard["activeBoqValue"], "0.00")
        self.assertEqual(dashboard["kpis"]["activeProjects"], 0)
        self.assertEqual(dashboard["kpis"]["pendingApprovals"], 0)
        self.assertEqual(dashboard["kpis"]["revenue"], "0.00")
        self.assertEqual(dashboard["kpis"]["executionPercent"], 0)
        self.assertEqual(dashboard["kpis"]["approvalsPercent"], 0)
        self.assertEqual(dashboard["approvalQueue"], [])
        self.assertEqual(dashboard["upcomingEvents"], [])
        self.assertEqual(dashboard["businessAlerts"], [])

    def test_total_client_count(self):
        self._create_client("Client A")
        self._create_client("Client B")
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        self.assertEqual(response.data["data"]["totalClients"], 2)

    def test_soft_deleted_clients_excluded(self):
        client = self._create_client()
        soft_delete_client(user=self.admin, client=client, request=None)
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        self.assertEqual(response.data["data"]["totalClients"], 0)

    def test_total_project_count(self):
        client = self._create_client()
        self._create_project(client, "Project A")
        self._create_project(client, "Project B", status=ProjectStatus.COMPLETED)
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        self.assertEqual(response.data["data"]["totalProjects"], 2)

    def test_soft_deleted_projects_excluded(self):
        client = self._create_client()
        project = self._create_project(client, "Deleted Project")
        soft_delete_project(user=self.admin, project=project, request=None)
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        self.assertEqual(response.data["data"]["totalProjects"], 0)

    def test_active_project_count(self):
        client = self._create_client()
        self._create_project(client, "Planning Project", status=ProjectStatus.PLANNING)
        self._create_project(client, "In Progress Project", status=ProjectStatus.IN_PROGRESS)
        self._create_project(client, "On Hold Project", status=ProjectStatus.ON_HOLD)
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        self.assertEqual(response.data["data"]["activeProjects"], 2)

    def test_on_hold_excluded_from_active(self):
        client = self._create_client()
        self._create_project(client, "On Hold Only", status=ProjectStatus.ON_HOLD)
        dashboard = get_dashboard_data(user=self.admin)
        self.assertEqual(dashboard["active_projects"], 0)

    def test_completed_project_count(self):
        client = self._create_client()
        self._create_project(client, "Completed Project", status=ProjectStatus.COMPLETED)
        self._create_project(client, "Planning Project", status=ProjectStatus.PLANNING)
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        self.assertEqual(response.data["data"]["completedProjects"], 1)

    def test_active_boq_value(self):
        client = self._create_client()
        project = self._create_project(client, "BOQ Project")
        self._seed_boq(project)
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        self.assertEqual(response.data["data"]["activeBoqValue"], "4000.00")
        self.assertEqual(get_active_boq_value(user=self.admin), Decimal("4000.00"))

    def test_soft_deleted_boq_chain_excluded(self):
        client = self._create_client()
        project = self._create_project(client, "BOQ Project")
        item = self._seed_boq(project)
        soft_delete_boq_item(user=self.admin, item=item, request=None)
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        self.assertEqual(response.data["data"]["activeBoqValue"], "0.00")

    def test_decimal_serialization(self):
        client = self._create_client()
        project = self._create_project(client, "BOQ Project")
        self._seed_boq(project)
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        self.assertIsInstance(response.data["data"]["activeBoqValue"], str)

    def test_upcoming_events(self):
        client = self._create_client()
        project = self._create_project(client, "Active Project", status=ProjectStatus.IN_PROGRESS)
        event = create_calendar_event(
            user=self.admin,
            validated_data={
                "project": project,
                "event_type": CalendarEventType.SITE_VISIT,
                "title": "Upcoming Visit",
                "event_date": self.today + timedelta(days=5),
            },
            request=None,
        )
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        event_ids = [item["id"] for item in response.data["data"]["upcomingEvents"]]
        self.assertIn(event.pk, event_ids)

    def test_completed_project_events_excluded(self):
        client = self._create_client()
        project = self._create_project(client, "Completed Project", status=ProjectStatus.COMPLETED)
        create_calendar_event(
            user=self.admin,
            validated_data={
                "project": project,
                "event_type": CalendarEventType.CLIENT_MEETING,
                "title": "Completed Project Event",
                "event_date": self.today + timedelta(days=3),
            },
            request=None,
        )
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        self.assertEqual(response.data["data"]["upcomingEvents"], [])

    def test_cancelled_project_events_excluded(self):
        client = self._create_client()
        project = self._create_project(client, "Cancelled Project", status=ProjectStatus.CANCELLED)
        create_calendar_event(
            user=self.admin,
            validated_data={
                "project": project,
                "event_type": CalendarEventType.SITE_VISIT,
                "title": "Cancelled Project Event",
                "event_date": self.today + timedelta(days=3),
            },
            request=None,
        )
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        self.assertEqual(response.data["data"]["upcomingEvents"], [])

    def test_on_hold_project_events_excluded(self):
        client = self._create_client()
        project = self._create_project(client, "On Hold Project", status=ProjectStatus.ON_HOLD)
        create_calendar_event(
            user=self.admin,
            validated_data={
                "project": project,
                "event_type": CalendarEventType.SITE_VISIT,
                "title": "On Hold Project Event",
                "event_date": self.today + timedelta(days=3),
            },
            request=None,
        )
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        self.assertEqual(response.data["data"]["upcomingEvents"], [])

    def test_soft_deleted_events_excluded(self):
        client = self._create_client()
        project = self._create_project(client, "Active Project", status=ProjectStatus.PLANNING)
        event = CalendarEvent.objects.create(
            project=project,
            event_type=CalendarEventType.SITE_VISIT,
            title="Deleted Event",
            event_date=self.today + timedelta(days=2),
        )
        soft_delete_calendar_event(user=self.admin, event=event, request=None)
        response = self.client.get(reverse("dashboard"), **self.auth_header)
        event_ids = [item["id"] for item in response.data["data"]["upcomingEvents"]]
        self.assertNotIn(event.pk, event_ids)

    def test_existing_report_apis_still_work(self):
        response = self.client.get(reverse("report-types"), **self.auth_header)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["report_types"]), 4)

        summary_response = self.client.get(reverse("report-project-summary"), **self.auth_header)
        self.assertEqual(summary_response.status_code, status.HTTP_200_OK)

    def test_dashboard_kpis_and_approval_queue(self):
        from apps.designs.constants import DesignStatus, DesignType
        from apps.designs.models import Design
        from apps.projects.services import create_invoice, create_payment
        from apps.quotations.services import create_quotation, update_quotation_status
        from django.utils import timezone

        client = self._create_client()
        project = self._create_project(
            client,
            "Execution Project",
            status=ProjectStatus.IN_PROGRESS,
        )
        update_project(
            user=self.admin,
            project=project,
            validated_data={"progress_percent": 68},
            request=None,
        )

        invoice = create_invoice(
            user=self.admin,
            project_id=project.pk,
            validated_data={
                "invoice_number": "INV-DASH-1",
                "amount": Decimal("2500000.00"),
                "issued_date": self.today,
                "due_date": self.today,
                "status": "paid",
            },
            request=None,
        )
        create_payment(
            user=self.admin,
            project_id=project.pk,
            validated_data={
                "invoice": invoice,
                "amount": Decimal("2500000.00"),
                "payment_date": self.today,
                "reference": "INV-DASH-1",
            },
            request=None,
        )

        quotation = create_quotation(
            user=self.admin,
            project=project,
            title="Kitchen Package",
            request=None,
        )
        update_quotation_status(
            user=self.admin,
            quotation=quotation,
            status="sent",
            request=None,
        )

        Design.objects.create(
            project=project,
            name="Ground Floor Plan",
            design_type=DesignType.FLOOR_PLAN,
            status=DesignStatus.UNDER_REVIEW,
            version_label="v1",
            cloudinary_public_id="seed/designs/test",
            secure_url="https://example.com/design.svg",
            resource_type="image",
            original_filename="design.svg",
            file_type="image/svg+xml",
            file_size=1024,
            uploaded_by=self.admin,
            uploaded_at=timezone.now(),
        )

        response = self.client.get(reverse("dashboard"), **self.auth_header)
        dashboard = response.data["data"]

        self.assertEqual(dashboard["kpis"]["activeProjects"], 1)
        self.assertEqual(dashboard["kpis"]["pendingApprovals"], 2)
        self.assertEqual(dashboard["kpis"]["revenue"], "2500000.00")
        self.assertEqual(dashboard["kpis"]["executionPercent"], 68)
        self.assertEqual(dashboard["kpis"]["approvalsPercent"], 20)
        self.assertEqual(len(dashboard["approvalQueue"]), 2)
