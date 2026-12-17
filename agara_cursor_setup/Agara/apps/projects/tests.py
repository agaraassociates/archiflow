from datetime import date
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.boq.models import BOQ
from apps.calendar.models import ProjectMilestone
from apps.clients.models import Client
from apps.clients.services import create_client
from apps.designs.models import Design
from apps.documents.models import Document
from apps.projects.constants import ProjectStatus
from apps.projects.models import Invoice, Payment, Project
from apps.projects.selectors import is_active_project_status, list_active_projects
from apps.projects.services import create_project, soft_delete_project
from apps.quotations.models import Quotation


class ProjectAPITestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@projects.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}
        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Project Client", "email": "client@projects.test"},
            request=None,
        )

    def _project_payload(self, **overrides):
        payload = {
            "client_id": self.client_record.pk,
            "name": "Skyline Villa",
            "type": "residential",
            "status": ProjectStatus.PLANNING,
            "progress_percent": 10,
            "construction_metadata": {"floors": 3, "foundation": "raft"},
        }
        payload.update(overrides)
        return payload

    def test_authenticated_admin_can_create_project(self):
        response = self.client.post(
            reverse("project-list-create"),
            self._project_payload(),
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["success"])
        self.assertNotIn("project", response.data)
        self.assertEqual(response.data["data"]["name"], "Skyline Villa")

    def test_project_create_response_contract_is_clean(self):
        response = self.client.post(
            reverse("project-list-create"),
            self._project_payload(),
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(set(response.data.keys()), {"success", "data"})
        self.assertNotIn("project", response.data)
        self.assertTrue(response.data["success"])
        self.assertIsInstance(response.data["data"], dict)

        expected_keys = {
            "id",
            "name",
            "clientId",
            "clientName",
            "status",
            "type",
            "progress",
            "budget",
            "expectedTotalBudget",
            "location",
            "city",
            "serviceTypes",
            "description",
            "startDate",
            "expectedCompletion",
            "expectedDate",
            "team",
            "constructionDetails",
            "createdAt",
            "isDeleted",
            "deletedAt",
            "deletedBy",
        }
        self.assertEqual(set(response.data["data"].keys()), expected_keys)
        self.assertFalse(response.data["data"]["isDeleted"])
        self.assertIsNone(response.data["data"]["deletedAt"])
        self.assertEqual(response.data["data"]["deletedBy"], "")

    def test_unauthenticated_request_is_rejected(self):
        response = self.client.get(reverse("project-list-create"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_project_must_reference_existing_client(self):
        response = self.client.post(
            reverse("project-list-create"),
            self._project_payload(client_id=99999),
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("client_id", response.data["errors"])

    def test_project_cannot_use_soft_deleted_client(self):
        self.client_record.is_deleted = True
        self.client_record.save(update_fields=["is_deleted"])

        response = self.client.post(
            reverse("project-list-create"),
            self._project_payload(),
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("client_id", response.data["errors"])

    def test_project_creation_with_required_fields(self):
        response = self.client.post(
            reverse("project-list-create"),
            {"client_id": self.client_record.pk, "name": "Minimal Project"},
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["data"]["status"], ProjectStatus.PLANNING)

    def test_project_creation_with_existing_client_name_links_without_duplicate(self):
        existing_client = create_client(
            user=self.admin,
            validated_data={"name": "Apex Enterprises", "email": "apex@example.com", "city": "Bengaluru"},
            request=None,
        )
        client_count_before = Client.objects.count()

        payload = {
            "name": "Apex Tower Commercial",
            "clientName": "  apex enterprises  ",
            "type": "commercial",
        }
        response = self.client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["data"]["clientId"], existing_client.pk)
        self.assertEqual(response.data["data"]["clientName"], "Apex Enterprises")
        self.assertEqual(Client.objects.count(), client_count_before)

        project = Project.objects.get(pk=response.data["data"]["id"])
        self.assertEqual(project.client_id, existing_client.pk)

    def test_project_creation_with_new_client_name_auto_creates_client(self):
        client_count_before = Client.objects.count()
        self.assertFalse(Client.objects.filter(name="Kavita Rao").exists())

        payload = {
            "name": "Lotus Lakefront Residence",
            "clientName": "Kavita Rao",
            "type": "residential",
            "city": "Bengaluru",
        }
        response = self.client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["success"])
        self.assertEqual(Client.objects.count(), client_count_before + 1)

        new_client = Client.objects.get(name="Kavita Rao")
        self.assertEqual(new_client.city, "Bengaluru")
        self.assertEqual(response.data["data"]["clientId"], new_client.pk)
        self.assertEqual(response.data["data"]["clientName"], "Kavita Rao")

        project = Project.objects.get(pk=response.data["data"]["id"])
        self.assertEqual(project.client_id, new_client.pk)

    def test_project_creation_packs_root_metadata_fields(self):
        payload = {
            "client_id": self.client_record.pk,
            "name": "Highland Luxury Villa",
            "type": "villa",
            "location": "Plot 42, Jubilee Hills, Hyderabad",
            "city": "Hyderabad",
            "description": "Contemporary luxury villa design",
            "startDate": "2026-04-01",
            "expectedCompletion": "2027-03-31",
            "serviceTypes": ["architecture", "construction", "interior"],
            "constructionDetails": {
                "package": "premium",
                "builtUpArea": 7500,
                "agreementNumber": "AGR-2026-0042",
                "advanceAmount": 250000,
            },
            "team": ["Ar. Priya Sharma", "Er. Vikram Nair"],
            "budget": 35000000,
        }
        response = self.client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["success"])

        project = Project.objects.get(pk=response.data["data"]["id"])
        meta = project.construction_metadata
        self.assertIsInstance(meta, dict)
        self.assertEqual(meta.get("location"), "Plot 42, Jubilee Hills, Hyderabad")
        self.assertEqual(meta.get("city"), "Hyderabad")
        self.assertEqual(meta.get("description"), "Contemporary luxury villa design")
        self.assertEqual(meta.get("startDate"), "2026-04-01")
        self.assertEqual(meta.get("expectedCompletion"), "2027-03-31")
        self.assertEqual(meta.get("serviceTypes"), ["architecture", "construction", "interior"])
        self.assertEqual(meta.get("constructionDetails", {}).get("package"), "premium")
        self.assertEqual(meta.get("constructionDetails", {}).get("builtUpArea"), 7500)
        self.assertEqual(meta.get("team"), ["Ar. Priya Sharma", "Er. Vikram Nair"])
        self.assertEqual(meta.get("budget"), 35000000)

        data = response.data["data"]
        self.assertEqual(data["location"], "Plot 42, Jubilee Hills, Hyderabad")
        self.assertEqual(data["city"], "Hyderabad")
        self.assertEqual(data["description"], "Contemporary luxury villa design")
        self.assertEqual(data["startDate"], "2026-04-01")
        self.assertEqual(data["expectedCompletion"], "2027-03-31")
        self.assertEqual(data["serviceTypes"], ["architecture", "construction", "interior"])
        self.assertEqual(data["constructionDetails"]["package"], "premium")
        self.assertEqual(data["constructionDetails"]["builtUpArea"], 7500)
        self.assertEqual(data["team"], ["Ar. Priya Sharma", "Er. Vikram Nair"])
        self.assertEqual(data["budget"], 35000000)


    def test_project_update_works(self):
        project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Before Update",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )

        response = self.client.patch(
            reverse("project-detail", kwargs={"project_id": project.pk}),
            {"name": "After Update", "progress_percent": 45},
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(set(response.data.keys()), {"success", "data"})
        self.assertNotIn("project", response.data)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["data"]["name"], "After Update")
        self.assertEqual(response.data["data"]["progress"], 45)
        project.refresh_from_db()
        self.assertEqual(project.name, "After Update")
        self.assertEqual(project.progress_percent, 45)

    def test_project_update_response_contract_is_clean(self):
        project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Patch Contract Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )

        response = self.client.patch(
            reverse("project-detail", kwargs={"project_id": project.pk}),
            {"name": "Patched Name", "status": ProjectStatus.IN_PROGRESS},
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(set(response.data.keys()), {"success", "data"})
        self.assertNotIn("project", response.data)
        self.assertTrue(response.data["success"])
        self.assertIsInstance(response.data["data"], dict)

        expected_keys = {
            "id",
            "name",
            "clientId",
            "clientName",
            "status",
            "type",
            "progress",
            "budget",
            "expectedTotalBudget",
            "location",
            "city",
            "serviceTypes",
            "description",
            "startDate",
            "expectedCompletion",
            "expectedDate",
            "team",
            "constructionDetails",
            "createdAt",
            "isDeleted",
            "deletedAt",
            "deletedBy",
        }
        self.assertEqual(set(response.data["data"].keys()), expected_keys)
        self.assertEqual(response.data["data"]["name"], "Patched Name")
        self.assertEqual(response.data["data"]["status"], ProjectStatus.IN_PROGRESS)

    def test_all_documented_statuses_are_accepted(self):
        for project_status in [
            ProjectStatus.PLANNING,
            ProjectStatus.IN_PROGRESS,
            ProjectStatus.ON_HOLD,
            ProjectStatus.COMPLETED,
            ProjectStatus.CANCELLED,
        ]:
            response = self.client.post(
                reverse("project-list-create"),
                self._project_payload(
                    name=f"Project {project_status}",
                    status=project_status,
                ),
                format="json",
                **self.auth_header,
            )
            self.assertEqual(response.status_code, status.HTTP_201_CREATED, project_status)

    def test_invalid_status_is_rejected(self):
        response = self.client.post(
            reverse("project-list-create"),
            self._project_payload(status="execution"),
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.data["errors"])

    def test_progress_percent_validation_works(self):
        response = self.client.post(
            reverse("project-list-create"),
            self._project_payload(progress_percent=150),
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("progress_percent", response.data["errors"])

    def test_construction_metadata_accepts_json(self):
        metadata = {
            "constructionType": "villa",
            "numberOfFloors": 3,
            "contractor": {"name": "Patil Constructions"},
        }
        response = self.client.post(
            reverse("project-list-create"),
            self._project_payload(construction_metadata=metadata),
            format="json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["data"]["constructionDetails"], metadata)
        project = Project.objects.get(pk=response.data["data"]["id"])
        self.assertEqual(project.construction_metadata, metadata)

    def test_project_list_works(self):
        create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Listed Project"},
            request=None,
        )

        response = self.client.get(reverse("project-list-create"), **self.auth_header)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["count"], 1)
        self.assertIn("data", response.data)
        self.assertNotIn("results", response.data)

    def test_project_list_response_contract_is_clean(self):
        meta = {
            "seed_mock_id": "proj-mock",
            "kanban_tasks": [{"id": 1}],
            "site_photos": [{"id": 1}],
            "daily_logs": [{"id": 1}],
            "issues": [{"id": 1}],
            "risks": [{"id": 1}],
            "location": "Bandra",
            "city": "Mumbai",
            "budget": 5000000,
            "constructionDetails": {
                "constructionDetails": {
                    "builtUpArea": 6000,
                    "plotArea": 8000,
                    "seed_mock_id": "nested-mock",
                    "contractor": {"company": "Test Co"},
                }
            },
        }
        create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Contract Test Project",
                "construction_metadata": meta,
            },
            request=None,
        )

        response = self.client.get(reverse("project-list-create"), **self.auth_header)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # 1. Top-level keys
        self.assertEqual(set(response.data.keys()), {"success", "count", "next", "previous", "data"})
        self.assertNotIn("results", response.data)
        self.assertIsInstance(response.data["data"], list)

        # 2. Canonical project keys
        item = response.data["data"][0]
        expected_keys = {
            "id",
            "name",
            "clientId",
            "clientName",
            "status",
            "type",
            "progress",
            "budget",
            "expectedTotalBudget",
            "location",
            "city",
            "serviceTypes",
            "description",
            "startDate",
            "expectedCompletion",
            "expectedDate",
            "team",
            "constructionDetails",
            "createdAt",
            "isDeleted",
            "deletedAt",
            "deletedBy",
        }
        self.assertEqual(set(item.keys()), expected_keys)

        # 3. Removed fields verification
        removed_fields = [
            "client",
            "client_id",
            "client_name",
            "projectType",
            "progress_percent",
            "construction_metadata",
            "created_at",
            "updated_at",
            "is_active",
        ]
        for fld in removed_fields:
            self.assertNotIn(fld, item)

        # 4. Clean constructionDetails
        cd = item["constructionDetails"]
        self.assertEqual(cd["builtUpArea"], 6000)
        self.assertEqual(cd["plotArea"], 8000)
        self.assertEqual(cd["contractor"]["company"], "Test Co")
        self.assertNotIn("seed_mock_id", cd)
        self.assertNotIn("kanban_tasks", cd)
        self.assertNotIn("site_photos", cd)
        self.assertNotIn("daily_logs", cd)
        self.assertNotIn("issues", cd)
        self.assertNotIn("risks", cd)
        self.assertNotIn("constructionDetails", cd)

    def test_project_detail_works(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Detail Project"},
            request=None,
        )

        response = self.client.get(
            reverse("project-detail", kwargs={"project_id": project.pk}),
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(set(response.data.keys()), {"success", "data"})
        self.assertNotIn("project", response.data)
        self.assertEqual(response.data["data"]["name"], "Detail Project")

    def test_project_soft_delete_works(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Delete Project"},
            request=None,
        )

        response = self.client.delete(
            reverse("project-detail", kwargs={"project_id": project.pk}),
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(Project.all_objects.filter(pk=project.pk, is_deleted=True).exists())

    def test_soft_deleted_projects_excluded_from_normal_queries(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Hidden Project"},
            request=None,
        )
        soft_delete_project(user=self.admin, project=project, request=None)

        self.assertFalse(Project.objects.filter(pk=project.pk).exists())

        detail_response = self.client.get(
            reverse("project-detail", kwargs={"project_id": project.pk}),
            **self.auth_header,
        )
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_project_restore_works(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Restored Project"},
            request=None,
        )
        soft_delete_project(user=self.admin, project=project, request=None)
        self.assertFalse(Project.objects.filter(pk=project.pk).exists())

        response = self.client.post(
            reverse("project-restore", kwargs={"project_id": project.pk}),
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(set(response.data.keys()), {"success", "data"})
        self.assertNotIn("project", response.data)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["data"]["id"], project.pk)
        self.assertEqual(response.data["data"]["name"], "Restored Project")
        self.assertTrue(Project.objects.filter(pk=project.pk).exists())

    def test_project_restore_response_contract_is_clean(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Restore Contract Project"},
            request=None,
        )
        soft_delete_project(user=self.admin, project=project, request=None)

        response = self.client.post(
            reverse("project-restore", kwargs={"project_id": project.pk}),
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(set(response.data.keys()), {"success", "data"})
        self.assertNotIn("project", response.data)
        self.assertTrue(response.data["success"])
        self.assertIsInstance(response.data["data"], dict)

        expected_keys = {
            "id",
            "name",
            "clientId",
            "clientName",
            "status",
            "type",
            "progress",
            "budget",
            "expectedTotalBudget",
            "location",
            "city",
            "serviceTypes",
            "description",
            "startDate",
            "expectedCompletion",
            "expectedDate",
            "team",
            "constructionDetails",
            "createdAt",
            "isDeleted",
            "deletedAt",
            "deletedBy",
        }
        self.assertEqual(set(response.data["data"].keys()), expected_keys)

    def test_audit_create_update_delete_recorded(self):
        create_response = self.client.post(
            reverse("project-list-create"),
            self._project_payload(name="Audit Project"),
            format="json",
            **self.auth_header,
        )
        project_id = create_response.data["data"]["id"]

        self.client.patch(
            reverse("project-detail", kwargs={"project_id": project_id}),
            {"status": ProjectStatus.IN_PROGRESS},
            format="json",
            **self.auth_header,
        )

        self.client.delete(
            reverse("project-detail", kwargs={"project_id": project_id}),
            **self.auth_header,
        )

        actions = list(
            AuditLog.objects.filter(entity_type="Project", entity_id=str(project_id))
            .order_by("id")
            .values_list("action", flat=True)
        )
        self.assertEqual(actions, [AuditAction.CREATE, AuditAction.UPDATE, AuditAction.DELETE])

    def test_active_project_selector_includes_planning_and_in_progress(self):
        create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Planning Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )
        create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "In Progress Project",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )

        active_names = set(list_active_projects(user=self.admin).values_list("name", flat=True))
        self.assertIn("Planning Project", active_names)
        self.assertIn("In Progress Project", active_names)
        self.assertTrue(is_active_project_status(ProjectStatus.PLANNING))
        self.assertTrue(is_active_project_status(ProjectStatus.IN_PROGRESS))

    def test_active_project_selector_excludes_other_statuses(self):
        create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "On Hold Project",
                "status": ProjectStatus.ON_HOLD,
            },
            request=None,
        )
        create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Completed Project",
                "status": ProjectStatus.COMPLETED,
            },
            request=None,
        )
        create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Cancelled Project",
                "status": ProjectStatus.CANCELLED,
            },
            request=None,
        )

        active_names = set(list_active_projects(user=self.admin).values_list("name", flat=True))
        self.assertNotIn("On Hold Project", active_names)
        self.assertNotIn("Completed Project", active_names)
        self.assertNotIn("Cancelled Project", active_names)

    def test_client_delete_blocked_when_active_project_exists(self):
        create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Blocking Project"},
            request=None,
        )

        response = self.client.delete(
            reverse("client-detail", kwargs={"client_id": self.client_record.pk}),
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(Client.objects.filter(pk=self.client_record.pk).exists())

    def test_client_delete_blocked_when_only_soft_deleted_project_exists(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Deleted Blocking Project"},
            request=None,
        )
        soft_delete_project(user=self.admin, project=project, request=None)

        response = self.client.delete(
            reverse("client-detail", kwargs={"client_id": self.client_record.pk}),
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(Client.objects.filter(pk=self.client_record.pk).exists())

    def test_client_delete_still_works_without_projects(self):
        response = self.client.delete(
            reverse("client-detail", kwargs={"client_id": self.client_record.pk}),
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(Client.objects.filter(pk=self.client_record.pk).exists())

    def test_admin_can_soft_delete_project_via_api(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "API Delete Project"},
            request=None,
        )

        response = self.client.delete(
            reverse("project-detail", kwargs={"project_id": project.pk}),
            **self.auth_header,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"success": True})

        # Excluded from active manager
        self.assertFalse(Project.objects.filter(pk=project.pk).exists())

        # Preserved in all_objects with soft-delete metadata
        soft_deleted = Project.all_objects.get(pk=project.pk)
        self.assertTrue(soft_deleted.is_deleted)
        self.assertIsNotNone(soft_deleted.deleted_at)
        self.assertEqual(soft_deleted.deleted_by, self.admin)

        # Audit log entry created
        audit_entry = AuditLog.objects.filter(
            entity_type="Project",
            entity_id=project.pk,
            action=AuditAction.DELETE,
        ).first()
        self.assertIsNotNone(audit_entry)
        self.assertEqual(audit_entry.user, self.admin)

        # Associated client is NOT deleted
        self.assertTrue(Client.objects.filter(pk=self.client_record.pk).exists())

    def test_delete_nonexistent_or_already_deleted_project_returns_404(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "404 Delete Project"},
            request=None,
        )

        # First delete succeeds
        res1 = self.client.delete(
            reverse("project-detail", kwargs={"project_id": project.pk}),
            **self.auth_header,
        )
        self.assertEqual(res1.status_code, status.HTTP_200_OK)

        # Repeated delete returns 404
        res2 = self.client.delete(
            reverse("project-detail", kwargs={"project_id": project.pk}),
            **self.auth_header,
        )
        self.assertEqual(res2.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(res2.data["success"])
        self.assertIn("non_field_errors", res2.data["errors"])

        # Completely invalid ID returns 404
        res3 = self.client.delete(
            reverse("project-detail", kwargs={"project_id": 999999}),
            **self.auth_header,
        )
        self.assertEqual(res3.status_code, status.HTTP_404_NOT_FOUND)

    def test_unauthenticated_cannot_delete_project(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Unauth Delete Project"},
            request=None,
        )

        response = self.client.delete(
            reverse("project-detail", kwargs={"project_id": project.pk}),
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertTrue(Project.objects.filter(pk=project.pk).exists())

    def test_non_admin_cannot_delete_project(self):
        regular_user = User.objects.create_user(
            email="staff@projects.test",
            password="test-staff-password-not-in-source",
            is_staff=False,
        )
        staff_token = Token.objects.create(user=regular_user)
        staff_auth = {"HTTP_AUTHORIZATION": f"Token {staff_token.key}"}

        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Forbidden Delete Project"},
            request=None,
        )

        response = self.client.delete(
            reverse("project-detail", kwargs={"project_id": project.pk}),
            **staff_auth,
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Project.objects.filter(pk=project.pk).exists())

    def test_admin_can_restore_project_via_api(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Restore Project Test"},
            request=None,
        )
        proj_id = project.pk

        del_resp = self.client.delete(
            reverse("project-detail", kwargs={"project_id": proj_id}),
            **self.auth_header,
        )
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(Project.objects.filter(pk=proj_id).exists())

        restore_resp = self.client.post(
            reverse("project-restore", kwargs={"project_id": proj_id}),
            **self.auth_header,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(restore_resp.data["success"])
        self.assertEqual(restore_resp.data["data"]["id"], proj_id)
        self.assertFalse(restore_resp.data["data"]["isDeleted"])
        self.assertIsNone(restore_resp.data["data"]["deletedAt"])
        self.assertEqual(restore_resp.data["data"]["deletedBy"], "")

        restored = Project.objects.filter(pk=proj_id).first()
        self.assertIsNotNone(restored)
        self.assertFalse(restored.is_deleted)
        self.assertIsNone(restored.deleted_at)
        self.assertIsNone(restored.deleted_by)

        log = AuditLog.objects.filter(
            entity_type="Project",
            entity_id=proj_id,
            action=AuditAction.UPDATE,
        ).order_by("-id").first()
        self.assertIsNotNone(log)
        self.assertFalse(log.new_value["is_deleted"])
        self.assertTrue(log.old_value["is_deleted"])

    def test_restore_nonexistent_project_returns_404(self):
        resp = self.client.post(
            reverse("project-restore", kwargs={"project_id": 999999}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(resp.data["success"])
        self.assertIn("non_field_errors", resp.data["errors"])

    def test_restore_already_active_project_returns_400(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Active Project Restore"},
            request=None,
        )
        resp = self.client.post(
            reverse("project-restore", kwargs={"project_id": project.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("Project is already active.", resp.data["errors"]["non_field_errors"])

    def test_restore_blocked_when_client_deleted(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Blocked Client Project"},
            request=None,
        )
        proj_id = project.pk

        self.client.delete(
            reverse("project-detail", kwargs={"project_id": proj_id}),
            **self.auth_header,
        )

        self.client_record.is_deleted = True
        self.client_record.save(update_fields=["is_deleted"])

        resp = self.client.post(
            reverse("project-restore", kwargs={"project_id": proj_id}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("client_id", resp.data["errors"])

    def test_unauthenticated_and_non_admin_cannot_restore_or_list_deleted(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Auth Test Project"},
            request=None,
        )
        proj_id = project.pk
        self.client.delete(
            reverse("project-detail", kwargs={"project_id": proj_id}),
            **self.auth_header,
        )

        resp_anon_restore = self.client.post(reverse("project-restore", kwargs={"project_id": proj_id}))
        self.assertEqual(resp_anon_restore.status_code, status.HTTP_401_UNAUTHORIZED)

        resp_anon_list = self.client.get(reverse("project-deleted-list"))
        self.assertEqual(resp_anon_list.status_code, status.HTTP_401_UNAUTHORIZED)

        regular_user = User.objects.create_user(
            email="staff_restore@projects.test",
            password="test-staff-password-restore",
            is_staff=False,
        )
        staff_token = Token.objects.create(user=regular_user)
        staff_auth = {"HTTP_AUTHORIZATION": f"Token {staff_token.key}"}

        resp_user_restore = self.client.post(
            reverse("project-restore", kwargs={"project_id": proj_id}),
            **staff_auth,
        )
        self.assertEqual(resp_user_restore.status_code, status.HTTP_403_FORBIDDEN)

        resp_user_list = self.client.get(reverse("project-deleted-list"), **staff_auth)
        self.assertEqual(resp_user_list.status_code, status.HTTP_403_FORBIDDEN)

    def test_deleted_listing_endpoint_returns_only_deleted_projects(self):
        proj_active = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Active Project Item"},
            request=None,
        )
        proj_deleted = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Deleted Project Item"},
            request=None,
        )
        self.client.delete(
            reverse("project-detail", kwargs={"project_id": proj_deleted.pk}),
            **self.auth_header,
        )

        resp_active = self.client.get(reverse("project-list-create"), **self.auth_header)
        self.assertEqual(resp_active.status_code, status.HTTP_200_OK)
        active_ids = [p["id"] for p in resp_active.data["data"]]
        self.assertIn(proj_active.pk, active_ids)
        self.assertNotIn(proj_deleted.pk, active_ids)

        resp_del = self.client.get(reverse("project-deleted-list"), **self.auth_header)
        self.assertEqual(resp_del.status_code, status.HTTP_200_OK)
        del_ids = [p["id"] for p in resp_del.data["data"]]
        self.assertNotIn(proj_active.pk, del_ids)
        self.assertIn(proj_deleted.pk, del_ids)

        resp_query = self.client.get(reverse("project-list-create") + "?deleted=true", **self.auth_header)
        self.assertEqual(resp_query.status_code, status.HTTP_200_OK)
        query_ids = [p["id"] for p in resp_query.data["data"]]
        self.assertNotIn(proj_active.pk, query_ids)
        self.assertIn(proj_deleted.pk, query_ids)


class ProjectPermanentDeleteAPITests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin.perm@projects.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

        self.staff_user = User.objects.create_user(
            email="staff.perm@projects.test",
            password="test-staff-password-not-in-source",
            is_staff=False,
            is_superuser=False,
        )
        self.staff_token = Token.objects.create(user=self.staff_user)
        self.staff_auth = {"HTTP_AUTHORIZATION": f"Token {self.staff_token.key}"}

        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Perm Delete Client", "email": "perm.client@projects.test"},
            request=None,
        )

    def test_permanent_delete_soft_deleted_project_success(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Project to Perm Delete"},
            request=None,
        )
        proj_id = project.pk

        # First soft-delete
        del_resp = self.client.delete(
            reverse("project-detail", kwargs={"project_id": proj_id}),
            **self.auth_header,
        )
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)

        # Permanent delete
        resp = self.client.delete(
            reverse("project-permanent-delete", kwargs={"project_id": proj_id}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])

        # Confirm removed from database completely
        self.assertFalse(Project.all_objects.filter(pk=proj_id).exists())

        # Audit log verification
        latest_audit = AuditLog.objects.filter(
            entity_type="Project",
            entity_id=str(proj_id),
            action=AuditAction.DELETE,
        ).order_by("-created_at", "-id").first()
        self.assertIsNotNone(latest_audit)
        self.assertTrue(latest_audit.old_value.get("permanent_deleted"))

    def test_permanent_delete_rejects_active_project(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Active Project Perm Delete"},
            request=None,
        )
        proj_id = project.pk

        resp = self.client.delete(
            reverse("project-permanent-delete", kwargs={"project_id": proj_id}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("Move it to Completed first", resp.data["errors"]["non_field_errors"][0])
        self.assertTrue(Project.objects.filter(pk=proj_id).exists())

    def test_permanent_delete_blocked_when_related_invoice_exists(self):
        from decimal import Decimal
        from django.utils import timezone
        from apps.projects.models import Invoice

        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Project With Invoice"},
            request=None,
        )
        proj_id = project.pk

        Invoice.objects.create(
            project=project,
            invoice_number="INV-001",
            amount=Decimal("5000.00"),
            issued_date=timezone.now().date(),
            due_date=timezone.now().date(),
        )

        # Soft delete project
        self.client.delete(
            reverse("project-detail", kwargs={"project_id": proj_id}),
            **self.auth_header,
        )

        resp = self.client.delete(
            reverse("project-permanent-delete", kwargs={"project_id": proj_id}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Related invoice records exist", resp.data["errors"]["non_field_errors"][0])
        self.assertTrue(Project.all_objects.filter(pk=proj_id).exists())

    def test_permanent_delete_requires_admin_permissions(self):
        project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Perm Delete Auth Test"},
            request=None,
        )
        proj_id = project.pk

        # Soft delete
        self.client.delete(
            reverse("project-detail", kwargs={"project_id": proj_id}),
            **self.auth_header,
        )

        # Unauthenticated
        resp_unauth = self.client.delete(
            reverse("project-permanent-delete", kwargs={"project_id": proj_id}),
        )
        self.assertEqual(resp_unauth.status_code, status.HTTP_401_UNAUTHORIZED)

        # Non-admin
        resp_staff = self.client.delete(
            reverse("project-permanent-delete", kwargs={"project_id": proj_id}),
            **self.staff_auth,
        )
        self.assertEqual(resp_staff.status_code, status.HTTP_403_FORBIDDEN)

    def test_permanent_delete_non_existent_project_returns_404(self):
        resp = self.client.delete(
            reverse("project-permanent-delete", kwargs={"project_id": 999999}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)


class ProjectActivitiesAPITests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin.act@projects.test",
            password="test-admin-password-not-in-source",
            first_name="Admin",
            last_name="Architect",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

        self.staff_user = User.objects.create_user(
            email="staff.act@projects.test",
            password="test-staff-password-not-in-source",
            is_staff=False,
            is_superuser=False,
        )
        self.staff_token = Token.objects.create(user=self.staff_user)
        self.staff_auth = {"HTTP_AUTHORIZATION": f"Token {self.staff_token.key}"}

        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Activity Test Client", "email": "act.client@projects.test"},
            request=None,
        )
        self.project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Activity Villa"},
            request=None,
        )
        self.other_project = create_project(
            user=self.admin,
            validated_data={"client": self.client_record, "name": "Other Residence"},
            request=None,
        )

    def test_authenticated_admin_can_fetch_activities_success(self):
        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertIsInstance(resp.data["data"], list)
        self.assertGreaterEqual(len(resp.data["data"]), 1)

    def test_activities_scoped_strictly_to_requested_project(self):
        AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="Invoice",
            entity_id=str(self.project.pk),
            new_value={"amount": "1000"},
        )
        AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.UPDATE,
            entity_type="Project",
            entity_id=str(self.other_project.pk),
            new_value={"name": "Modified Other"},
        )

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        project_ids = {a["projectId"] for a in resp.data["data"]}
        self.assertEqual(project_ids, {self.project.pk})
        for act in resp.data["data"]:
            self.assertEqual(act["projectId"], self.project.pk)
            self.assertNotEqual(act["title"], "Modified Other")

    def test_activity_serialization_fields_and_user_resolution(self):
        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        first = resp.data["data"][0]

        self.assertIn("id", first)
        self.assertEqual(first["projectId"], self.project.pk)
        self.assertEqual(first["user"], "Admin Architect")
        self.assertEqual(first["userName"], "Admin Architect")
        self.assertEqual(first["action"], "Project created")
        self.assertEqual(first["title"], "Project created")
        self.assertIn("T", first["timestamp"])
        self.assertIn("Activity Villa", first["details"])
        self.assertIn("Activity Villa", first["description"])

    def test_activities_sorted_newest_first_and_capped_at_50(self):
        for i in range(60):
            AuditLog.objects.create(
                user=self.admin,
                action=AuditAction.UPDATE,
                entity_type="Project",
                entity_id=str(self.project.pk),
                new_value={"name": f"Name {i}"},
            )

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data["data"]), 50)
        ids = [a["id"] for a in resp.data["data"]]
        self.assertEqual(ids, sorted(ids, reverse=True))

    def test_unknown_project_returns_404(self):
        url = reverse("project-activity-list", kwargs={"project_id": 999999})
        resp = self.client.get(url, **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(resp.data["success"])
        self.assertEqual(resp.data["errors"]["non_field_errors"][0], "Project not found.")

    def test_deleted_project_returns_404(self):
        self.client.delete(
            reverse("project-detail", kwargs={"project_id": self.project.pk}),
            **self.auth_header,
        )
        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(resp.data["success"])

    def test_unauthenticated_request_returns_401(self):
        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_non_admin_request_returns_403(self):
        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.staff_auth)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_endpoint_is_read_only_and_does_not_mutate_audit_logs(self):
        initial_count = AuditLog.objects.filter(entity_type="Project", entity_id=str(self.project.pk)).count()
        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})

        self.client.get(url, **self.auth_header)
        self.assertEqual(
            AuditLog.objects.filter(entity_type="Project", entity_id=str(self.project.pk)).count(),
            initial_count,
        )

        post_resp = self.client.post(url, {"action": "HACK"}, **self.auth_header)
        self.assertEqual(post_resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(
            AuditLog.objects.filter(entity_type="Project", entity_id=str(self.project.pk)).count(),
            initial_count,
        )

    def test_activity_aggregation_includes_documents(self):
        doc = Document.objects.create(
            client=self.client_record,
            project=self.project,
            name="Structural Drawing",
            document_type="drawing",
            status="active",
            cloudinary_public_id="doc_123",
            secure_url="https://res.cloudinary.com/test/doc.pdf",
            resource_type="raw",
            original_filename="structural.pdf",
            file_type="application/pdf",
            file_size=2048,
            uploaded_by=self.admin,
            uploaded_at=timezone.now(),
        )
        AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="Document",
            entity_id=str(doc.pk),
            new_value={"name": "Structural Drawing", "document_type": "drawing", "original_filename": "structural.pdf"},
        )

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        actions = [a["action"] for a in resp.data["data"]]
        self.assertIn("Document uploaded", actions)
        doc_act = next(a for a in resp.data["data"] if a["action"] == "Document uploaded")
        self.assertEqual(doc_act["projectId"], self.project.pk)
        self.assertIn("Structural Drawing", doc_act["details"])

    def test_activity_aggregation_includes_site_photos(self):
        photo = Document.objects.create(
            client=self.client_record,
            project=self.project,
            name="Foundation Excavation",
            document_type="site_photo",
            status="active",
            cloudinary_public_id="photo_123",
            secure_url="https://res.cloudinary.com/test/photo.jpg",
            resource_type="image",
            original_filename="excavation.jpg",
            file_type="image/jpeg",
            file_size=4096,
            uploaded_by=self.admin,
            uploaded_at=timezone.now(),
        )
        AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="Document",
            entity_id=str(photo.pk),
            new_value={"name": "Foundation Excavation", "document_type": "site_photo", "original_filename": "excavation.jpg"},
        )

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        actions = [a["action"] for a in resp.data["data"]]
        self.assertIn("Site photo uploaded", actions)
        photo_act = next(a for a in resp.data["data"] if a["action"] == "Site photo uploaded")
        self.assertEqual(photo_act["projectId"], self.project.pk)
        self.assertIn("Foundation Excavation", photo_act["details"])

    def test_activity_aggregation_includes_designs(self):
        design = Design.objects.create(
            project=self.project,
            name="Main Elevation",
            design_type="architectural",
            status="in_review",
            version_label="2",
            cloudinary_public_id="des_123",
            secure_url="https://res.cloudinary.com/test/des.jpg",
            resource_type="image",
            original_filename="elevation_v2.jpg",
            file_type="image/jpeg",
            file_size=1024,
            uploaded_by=self.admin,
            uploaded_at=timezone.now(),
        )
        AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="Design",
            entity_id=str(design.pk),
            new_value={"name": "Main Elevation", "version_label": "2"},
        )

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        actions = [a["action"] for a in resp.data["data"]]
        self.assertIn("Design drawing added", actions)
        design_act = next(a for a in resp.data["data"] if a["action"] == "Design drawing added")
        self.assertEqual(design_act["projectId"], self.project.pk)
        self.assertIn("Main Elevation", design_act["details"])
        self.assertIn("v2", design_act["details"])

    def test_activity_aggregation_includes_invoices_and_payments(self):
        inv = Invoice.objects.create(
            project=self.project,
            invoice_number="INV-TEST-001",
            amount=Decimal("50000.00"),
            issued_date=date.today(),
            due_date=date.today(),
            status="pending",
        )
        AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="Invoice",
            entity_id=str(inv.pk),
            new_value={"invoice_number": "INV-TEST-001", "amount": "50000.00"},
        )

        pay = Payment.objects.create(
            project=self.project,
            invoice=inv,
            amount=Decimal("25000.00"),
            payment_date=date.today(),
            reference="TXN-98765",
        )
        AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="Payment",
            entity_id=str(pay.pk),
            new_value={"amount": "25000.00", "reference": "TXN-98765"},
        )

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        actions = [a["action"] for a in resp.data["data"]]
        self.assertIn("Invoice issued", actions)
        self.assertIn("Payment recorded", actions)

        inv_act = next(a for a in resp.data["data"] if a["action"] == "Invoice issued")
        self.assertEqual(inv_act["projectId"], self.project.pk)
        self.assertIn("INV-TEST-001", inv_act["details"])

        pay_act = next(a for a in resp.data["data"] if a["action"] == "Payment recorded")
        self.assertEqual(pay_act["projectId"], self.project.pk)
        self.assertIn("25000.00", pay_act["details"])

    def test_activity_aggregation_includes_milestones(self):
        ms = ProjectMilestone.objects.create(
            project=self.project,
            title="Roof Slab Casting",
            milestone_date=date.today(),
            status="pending",
        )
        AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="ProjectMilestone",
            entity_id=str(ms.pk),
            new_value={"title": "Roof Slab Casting", "status": "pending"},
        )

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        actions = [a["action"] for a in resp.data["data"]]
        self.assertIn("Milestone created", actions)
        ms_act = next(a for a in resp.data["data"] if a["action"] == "Milestone created")
        self.assertEqual(ms_act["projectId"], self.project.pk)
        self.assertIn("Roof Slab Casting", ms_act["details"])

    def test_activity_aggregation_includes_boq_and_quotation_for_admin(self):
        boq = BOQ.objects.create(project=self.project)
        AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="BOQ",
            entity_id=str(boq.pk),
            new_value={"id": boq.pk, "project_id": self.project.pk},
        )

        quote = Quotation.objects.create(
            project=self.project,
            title="Initial Budget Estimate",
            tax_rate=Decimal("18.00"),
        )
        AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="Quotation",
            entity_id=str(quote.pk),
            new_value={"title": "Initial Budget Estimate"},
        )

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        actions = [a["action"] for a in resp.data["data"]]
        self.assertIn("BOQ created", actions)
        self.assertIn("Quotation created", actions)

    def test_cross_project_isolation_excludes_other_project_entities(self):
        other_doc = Document.objects.create(
            client=self.client_record,
            project=self.other_project,
            name="Confidential Other Doc",
            document_type="contract",
            status="active",
            cloudinary_public_id="other_doc_123",
            secure_url="https://res.cloudinary.com/test/other.pdf",
            resource_type="raw",
            original_filename="other.pdf",
            file_type="application/pdf",
            file_size=1024,
            uploaded_by=self.admin,
            uploaded_at=timezone.now(),
        )
        AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="Document",
            entity_id=str(other_doc.pk),
            new_value={"name": "Confidential Other Doc"},
        )

        other_inv = Invoice.objects.create(
            project=self.other_project,
            invoice_number="INV-OTHER-999",
            amount=Decimal("99999.00"),
            issued_date=date.today(),
            due_date=date.today(),
        )
        AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="Invoice",
            entity_id=str(other_inv.pk),
            new_value={"invoice_number": "INV-OTHER-999", "amount": "99999.00"},
        )

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        for act in resp.data["data"]:
            self.assertEqual(act["projectId"], self.project.pk)
            self.assertNotIn("Confidential Other Doc", str(act.get("details", "")))
            self.assertNotIn("INV-OTHER-999", str(act.get("details", "")))

    def test_client_access_to_own_project_activities(self):
        client_user = User.objects.create_user(
            email="client.user@projects.test",
            password="test-client-password-not-in-source",
            first_name="Client",
            last_name="Owner",
            role=UserRole.CLIENT,
            client_id=self.client_record.pk,
            is_staff=False,
        )
        client_token = Token.objects.create(user=client_user)
        client_auth = {"HTTP_AUTHORIZATION": f"Token {client_token.key}"}

        doc = Document.objects.create(
            client=self.client_record,
            project=self.project,
            name="Client Visible Spec",
            document_type="drawing",
            status="active",
            is_internal=False,
            cloudinary_public_id="doc_spec",
            secure_url="https://res.cloudinary.com/test/spec.pdf",
            resource_type="raw",
            original_filename="spec.pdf",
            file_type="application/pdf",
            file_size=2048,
            uploaded_by=self.admin,
            uploaded_at=timezone.now(),
        )
        AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="Document",
            entity_id=str(doc.pk),
            new_value={"name": "Client Visible Spec", "document_type": "drawing"},
            ip_address="192.168.1.100",
        )

        boq = BOQ.objects.create(project=self.project)
        AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="BOQ",
            entity_id=str(boq.pk),
            new_value={"id": boq.pk},
        )

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(url, **client_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])

        actions = [a["action"] for a in resp.data["data"]]
        self.assertIn("Document uploaded", actions)
        self.assertNotIn("BOQ created", actions)

        for act in resp.data["data"]:
            self.assertNotIn("192.168.1.100", str(act))
            self.assertNotIn("admin.act@projects.test", str(act.get("user", "")))
            self.assertNotIn("admin.act@projects.test", str(act.get("userName", "")))
            if act["user"] != "System":
                self.assertIn("Studio Team", act["user"])

    def test_client_cannot_access_other_client_project_activities_returns_404(self):
        other_client_record = create_client(
            user=self.admin,
            validated_data={"name": "Second Client", "email": "client2@projects.test"},
            request=None,
        )
        other_client_project = create_project(
            user=self.admin,
            validated_data={"client": other_client_record, "name": "Second Client Villa"},
            request=None,
        )

        client_user = User.objects.create_user(
            email="client.isolated@projects.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client_id=self.client_record.pk,
            is_staff=False,
        )
        client_token = Token.objects.create(user=client_user)
        client_auth = {"HTTP_AUTHORIZATION": f"Token {client_token.key}"}

        url = reverse("project-activity-list", kwargs={"project_id": other_client_project.pk})
        resp = self.client.get(url, **client_auth)
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(resp.data["success"])
        self.assertEqual(resp.data["errors"]["non_field_errors"][0], "Project not found.")

    def test_client_mutation_methods_blocked(self):
        client_user = User.objects.create_user(
            email="client.post@projects.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client_id=self.client_record.pk,
            is_staff=False,
        )
        client_token = Token.objects.create(user=client_user)
        client_auth = {"HTTP_AUTHORIZATION": f"Token {client_token.key}"}

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        for method_name in ["post", "put", "patch", "delete"]:
            method = getattr(self.client, method_name)
            resp = method(url, {"data": "test"}, **client_auth)
            self.assertIn(resp.status_code, [status.HTTP_403_FORBIDDEN, status.HTTP_405_METHOD_NOT_ALLOWED])

    def test_custom_limit_parameter(self):
        for i in range(10):
            AuditLog.objects.create(
                user=self.admin,
                action=AuditAction.UPDATE,
                entity_type="Project",
                entity_id=str(self.project.pk),
                new_value={"name": f"Project Update {i}"},
            )

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})
        resp = self.client.get(f"{url}?limit=5", **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data["data"]), 5)

    def test_access_denied_hidden_from_client_visible_to_staff(self):
        """Case A: Internal Co-Founder restriction events (action=ACCESS_DENIED) are hidden from Clients, visible to Staff."""
        client_user = User.objects.create_user(
            email="client.accessdenied@projects.test",
            password="test-client-password-not-in-source",
            first_name="Client",
            last_name="Owner",
            role=UserRole.CLIENT,
            client_id=self.client_record.pk,
            is_staff=False,
        )
        client_token = Token.objects.create(user=client_user)
        client_auth = {"HTTP_AUTHORIZATION": f"Token {client_token.key}"}

        # Ordinary project activity
        normal_log = AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.UPDATE,
            entity_type="Project",
            entity_id=str(self.project.pk),
            new_value={"name": "Timeline Progress Update"},
        )

        # ACCESS_DENIED event on project
        access_log = AuditLog.objects.create(
            user=self.staff_user,
            action=AuditAction.ACCESS_DENIED,
            entity_type="Project",
            entity_id=str(self.project.pk),
            new_value={"permission": "can_delete_projects", "detail": "Restricted Co-Founder attempt"},
        )

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})

        # Client request: ACCESS_DENIED excluded, ordinary update present
        client_resp = self.client.get(url, **client_auth)
        self.assertEqual(client_resp.status_code, status.HTTP_200_OK)
        client_ids = [a["id"] for a in client_resp.data["data"]]
        client_actions = [a["action"] for a in client_resp.data["data"]]
        self.assertNotIn(access_log.pk, client_ids)
        self.assertNotIn("Project access_denied", client_actions)
        self.assertNotIn("Restricted Co-Founder attempt", str(client_resp.data["data"]))
        self.assertIn(normal_log.pk, client_ids)
        self.assertIn("Project updated", client_actions)

        # Staff/Admin request: ACCESS_DENIED included
        admin_resp = self.client.get(url, **self.auth_header)
        self.assertEqual(admin_resp.status_code, status.HTTP_200_OK)
        admin_ids = [a["id"] for a in admin_resp.data["data"]]
        self.assertIn(access_log.pk, admin_ids)
        self.assertIn(normal_log.pk, admin_ids)
        self.assertIn("Project access_denied", [a["action"] for a in admin_resp.data["data"]])

    def test_client_quotation_exclusion_visible_to_staff(self):
        """Case B: Quotation audit events associated with client project: Client cannot see them; Staff can."""
        client_user = User.objects.create_user(
            email="client.quote@projects.test",
            password="test-client-password-not-in-source",
            first_name="Client",
            last_name="Owner",
            role=UserRole.CLIENT,
            client_id=self.client_record.pk,
            is_staff=False,
        )
        client_token = Token.objects.create(user=client_user)
        client_auth = {"HTTP_AUTHORIZATION": f"Token {client_token.key}"}

        quote = Quotation.objects.create(
            project=self.project,
            title="Confidential Client Estimate",
            tax_rate=Decimal("18.00"),
        )
        quote_log = AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="Quotation",
            entity_id=str(quote.pk),
            new_value={"title": "Confidential Client Estimate"},
        )

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})

        # Client: cannot see Quotation events
        client_resp = self.client.get(url, **client_auth)
        self.assertEqual(client_resp.status_code, status.HTTP_200_OK)
        client_ids = [a["id"] for a in client_resp.data["data"]]
        client_actions = [a["action"] for a in client_resp.data["data"]]
        self.assertNotIn(quote_log.pk, client_ids)
        self.assertNotIn("Quotation created", client_actions)
        self.assertNotIn("Confidential Client Estimate", str(client_resp.data["data"]))

        # Staff/Admin: can see Quotation events
        admin_resp = self.client.get(url, **self.auth_header)
        self.assertEqual(admin_resp.status_code, status.HTTP_200_OK)
        admin_ids = [a["id"] for a in admin_resp.data["data"]]
        admin_actions = [a["action"] for a in admin_resp.data["data"]]
        self.assertIn(quote_log.pk, admin_ids)
        self.assertIn("Quotation created", admin_actions)
        self.assertIn("Confidential Client Estimate", str(admin_resp.data["data"]))

    def test_soft_deleted_child_entity_history_retained(self):
        """Case C: Historical audit events for soft-deleted child entities remain in timeline; no permanent deletion."""
        from apps.documents.services import soft_delete_document

        client_user = User.objects.create_user(
            email="client.softdel@projects.test",
            password="test-client-password-not-in-source",
            first_name="Client",
            last_name="Owner",
            role=UserRole.CLIENT,
            client_id=self.client_record.pk,
            is_staff=False,
        )
        client_token = Token.objects.create(user=client_user)
        client_auth = {"HTTP_AUTHORIZATION": f"Token {client_token.key}"}

        doc = Document.objects.create(
            client=self.client_record,
            project=self.project,
            name="Superseded Floor Plan",
            document_type="drawing",
            status="active",
            is_internal=False,
            cloudinary_public_id="doc_superseded",
            secure_url="https://res.cloudinary.com/test/plan.pdf",
            resource_type="raw",
            original_filename="plan.pdf",
            file_type="application/pdf",
            file_size=2048,
            uploaded_by=self.admin,
            uploaded_at=timezone.now(),
        )
        create_log = AuditLog.objects.create(
            user=self.admin,
            action=AuditAction.CREATE,
            entity_type="Document",
            entity_id=str(doc.pk),
            new_value={"name": "Superseded Floor Plan", "document_type": "drawing"},
        )

        # Soft delete the document through service lifecycle (no permanent deletion)
        soft_delete_document(user=self.admin, document=doc)
        doc.refresh_from_db()
        self.assertTrue(doc.is_deleted)

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})

        # Client timeline: soft-deleted document events are not exposed to clients
        client_resp = self.client.get(url, **client_auth)
        self.assertEqual(client_resp.status_code, status.HTTP_200_OK)
        client_ids = [a["id"] for a in client_resp.data["data"]]
        client_actions = [a["action"] for a in client_resp.data["data"]]
        self.assertNotIn(create_log.pk, client_ids)
        self.assertNotIn("Document uploaded", client_actions)
        self.assertNotIn("Superseded Floor Plan", str(client_resp.data["data"]))

        # Staff/Admin timeline: historical creation event remains visible
        admin_resp = self.client.get(url, **self.auth_header)
        self.assertEqual(admin_resp.status_code, status.HTTP_200_OK)
        admin_ids = [a["id"] for a in admin_resp.data["data"]]
        admin_actions = [a["action"] for a in admin_resp.data["data"]]
        self.assertIn(create_log.pk, admin_ids)
        self.assertIn("Document uploaded", admin_actions)
        self.assertIn("Superseded Floor Plan", str(admin_resp.data["data"]))

    def test_limit_boundary_clamping_and_fallback(self):
        """Case D: Limit boundary validation: ?limit=1000 capped at 100, ?limit=abc falls back to default 50."""
        bulk_logs = [
            AuditLog(
                user=self.admin,
                action=AuditAction.UPDATE,
                entity_type="Project",
                entity_id=str(self.project.pk),
                new_value={"name": f"Batch Update {i}"},
            )
            for i in range(110)
        ]
        AuditLog.objects.bulk_create(bulk_logs)

        url = reverse("project-activity-list", kwargs={"project_id": self.project.pk})

        # 1. ?limit=1000 capped at 100
        resp_1000 = self.client.get(f"{url}?limit=1000", **self.auth_header)
        self.assertEqual(resp_1000.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_1000.data["data"]), 100)

        # 2. ?limit=abc falls back to default 50
        resp_abc = self.client.get(f"{url}?limit=abc", **self.auth_header)
        self.assertEqual(resp_abc.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_abc.data["data"]), 50)

        # 3. Valid limit ?limit=15 returns exactly 15
        resp_15 = self.client.get(f"{url}?limit=15", **self.auth_header)
        self.assertEqual(resp_15.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_15.data["data"]), 15)

        # 4. Negative limit ?limit=-5 clamped to 1
        resp_neg = self.client.get(f"{url}?limit=-5", **self.auth_header)
        self.assertEqual(resp_neg.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_neg.data["data"]), 1)

    def test_move_project_to_completed(self):
        """Moving an eligible project to Completed updates status to completed without soft-deleting."""
        project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Tower Alpha",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )
        url = reverse("project-detail", kwargs={"project_id": project.pk})
        response = self.client.patch(url, {"status": ProjectStatus.COMPLETED}, format="json", **self.auth_header)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["status"], ProjectStatus.COMPLETED)
        self.assertFalse(response.data["data"]["isDeleted"])

        project.refresh_from_db()
        self.assertEqual(project.status, ProjectStatus.COMPLETED)
        self.assertFalse(project.is_deleted)

    def test_completed_projects_appear_in_completed_list_endpoint(self):
        """Completed projects appear in /api/projects/completed/ and do not appear in deleted list."""
        completed_proj = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Completed Tower",
                "status": ProjectStatus.COMPLETED,
            },
            request=None,
        )
        active_proj = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Active Planning Tower",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )

        completed_url = reverse("project-completed-list")
        res = self.client.get(completed_url, **self.auth_header)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        ids = [p["id"] for p in res.data["data"]]
        self.assertIn(completed_proj.pk, ids)
        self.assertNotIn(active_proj.pk, ids)

        # Ensure completed projects do NOT appear in deleted list
        deleted_url = reverse("project-deleted-list")
        del_res = self.client.get(deleted_url, **self.auth_header)
        self.assertEqual(del_res.status_code, status.HTTP_200_OK)
        del_ids = [p["id"] for p in del_res.data["data"]]
        self.assertNotIn(completed_proj.pk, del_ids)

    def test_completed_projects_excluded_from_active_list_when_requested(self):
        """Active list can exclude completed projects using exclude_status=completed."""
        completed_proj = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Completed Villa",
                "status": ProjectStatus.COMPLETED,
            },
            request=None,
        )
        planning_proj = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Planning Villa",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )

        url = f"{reverse('project-list-create')}?exclude_status=completed"
        res = self.client.get(url, **self.auth_header)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        ids = [p["id"] for p in res.data["data"]]
        self.assertIn(planning_proj.pk, ids)
        self.assertNotIn(completed_proj.pk, ids)

    def test_completed_project_retains_details_and_records(self):
        """Completed project details endpoint returns full details and records."""
        completed_proj = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Retained Details Project",
                "status": ProjectStatus.COMPLETED,
                "type": "commercial",
                "construction_metadata": {"budget": 5000000, "city": "Mumbai"},
            },
            request=None,
        )
        url = reverse("project-detail", kwargs={"project_id": completed_proj.pk})
        res = self.client.get(url, **self.auth_header)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["data"]["name"], "Retained Details Project")
        self.assertEqual(res.data["data"]["status"], ProjectStatus.COMPLETED)
        self.assertEqual(res.data["data"]["type"], "commercial")
        self.assertFalse(res.data["data"]["isDeleted"])

    def test_permanent_delete_permitted_from_completed_without_related_records(self):
        """A completed project with no linked records can be permanently deleted."""
        completed_proj = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "To Be Deleted Forever",
                "status": ProjectStatus.COMPLETED,
            },
            request=None,
        )
        url = reverse("project-permanent-delete", kwargs={"project_id": completed_proj.pk})
        res = self.client.delete(url, **self.auth_header)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(Project.all_objects.filter(pk=completed_proj.pk).exists())

    def test_permanent_delete_blocked_when_related_records_exist(self):
        """A completed project cannot be permanently deleted if protected records (e.g. Invoices) exist."""
        from datetime import date
        from decimal import Decimal
        from apps.projects.models import Invoice

        completed_proj = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Project With Invoice",
                "status": ProjectStatus.COMPLETED,
            },
            request=None,
        )
        Invoice.objects.create(
            project=completed_proj,
            invoice_number="INV-2026-001",
            amount=Decimal("15000.00"),
            issued_date=date.today(),
            due_date=date.today(),
        )

        url = reverse("project-permanent-delete", kwargs={"project_id": completed_proj.pk})
        res = self.client.delete(url, **self.auth_header)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("invoice", res.data["errors"]["non_field_errors"][0].lower())
        self.assertTrue(Project.all_objects.filter(pk=completed_proj.pk).exists())

    def test_permanent_delete_blocked_for_active_non_completed_project(self):
        """Active projects (planning, in_progress) cannot be permanently deleted."""
        active_proj = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Active Planning Cannot Die",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )
        url = reverse("project-permanent-delete", kwargs={"project_id": active_proj.pk})
        res = self.client.delete(url, **self.auth_header)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(Project.all_objects.filter(pk=active_proj.pk).exists())


class ImplicitClientCreationAuthorizationTests(APITestCase):
    """
    Focused regression tests for Admin Security M2:
    Implicit CRM Client creation via ProjectCreateSerializer + create_project().
    """

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.m2@projects.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.founder_token = Token.objects.create(user=self.founder)
        self.founder_auth = {"HTTP_AUTHORIZATION": f"Token {self.founder_token.key}"}

        self.admin_projects_only = User.objects.create_superuser(
            email="projonly.m2@projects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"projects.create": True, "projects.view": True},
        )
        self.admin_projects_only_token = Token.objects.create(user=self.admin_projects_only)
        self.admin_projects_only_auth = {
            "HTTP_AUTHORIZATION": f"Token {self.admin_projects_only_token.key}"
        }

        self.admin_both = User.objects.create_superuser(
            email="projclient.m2@projects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={
                "projects.create": True,
                "projects.view": True,
                "clients.create": True,
            },
        )
        self.admin_both_token = Token.objects.create(user=self.admin_both)
        self.admin_both_auth = {"HTTP_AUTHORIZATION": f"Token {self.admin_both_token.key}"}

        self.existing_client = create_client(
            user=self.founder,
            validated_data={"name": "Existing Architecture Client", "city": "Mumbai"},
            request=None,
        )
        self.url = reverse("project-list-create")

    def test_admin_with_projects_create_and_clients_create_can_create_new_client_with_audit(self):
        client_count_before = Client.objects.count()
        audit_count_before = AuditLog.objects.filter(
            entity_type="Client", action=AuditAction.CREATE
        ).count()

        res = self.client.post(
            self.url,
            {
                "name": "Dual Permitted Project",
                "clientName": "Brand New Dual Client",
                "city": "Pune",
                "type": "residential",
            },
            format="json",
            **self.admin_both_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Client.objects.count(), client_count_before + 1)

        created_client = Client.objects.get(name="Brand New Dual Client")
        self.assertEqual(created_client.city, "Pune")
        self.assertEqual(res.data["data"]["clientId"], created_client.pk)
        self.assertEqual(
            AuditLog.objects.filter(
                entity_type="Client",
                entity_id=str(created_client.pk),
                action=AuditAction.CREATE,
                user=self.admin_both,
            ).count(),
            1,
        )
        self.assertEqual(
            AuditLog.objects.filter(entity_type="Client", action=AuditAction.CREATE).count(),
            audit_count_before + 1,
        )

    def test_admin_without_clients_create_cannot_implicitly_create_new_client(self):
        client_count_before = Client.objects.count()
        project_count_before = Project.objects.count()

        res = self.client.post(
            self.url,
            {
                "name": "Unauthorized Client Creation Project",
                "clientName": "Stealth Client Co",
                "city": "Delhi",
            },
            format="json",
            **self.admin_projects_only_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Client.objects.count(), client_count_before)
        self.assertEqual(Project.objects.count(), project_count_before)
        self.assertFalse(Client.objects.filter(name="Stealth Client Co").exists())

    def test_admin_with_projects_create_only_can_link_existing_matching_client(self):
        client_count_before = Client.objects.count()

        res = self.client.post(
            self.url,
            {
                "name": "Linked Existing Client Project",
                "clientName": "  existing architecture client  ",
                "type": "commercial",
            },
            format="json",
            **self.admin_projects_only_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Client.objects.count(), client_count_before)
        self.assertEqual(res.data["data"]["clientId"], self.existing_client.pk)
        self.assertEqual(res.data["data"]["clientName"], "Existing Architecture Client")

    def test_failed_project_validation_does_not_persist_new_client(self):
        client_count_before = Client.objects.count()

        # Missing required project name -> 400 validation error
        res_missing_name = self.client.post(
            self.url,
            {"clientName": "Orphan On 400 Client", "city": "Chennai"},
            format="json",
            **self.founder_auth,
        )
        self.assertEqual(res_missing_name.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Client.objects.count(), client_count_before)
        self.assertFalse(Client.objects.filter(name="Orphan On 400 Client").exists())

        # Invalid progress -> 400 validation error
        res_bad_progress = self.client.post(
            self.url,
            {
                "name": "Bad Progress Proj",
                "clientName": "Orphan Bad Progress Client",
                "progress_percent": 200,
            },
            format="json",
            **self.admin_both_auth,
        )
        self.assertEqual(res_bad_progress.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Client.objects.count(), client_count_before)
        self.assertFalse(Client.objects.filter(name="Orphan Bad Progress Client").exists())

    def test_founder_quick_create_records_client_audit_and_links_project(self):
        res = self.client.post(
            self.url,
            {
                "name": "Founder Quick Create Project",
                "clientName": "Founder New Client",
                "city": "Hyderabad",
            },
            format="json",
            **self.founder_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        created_client = Client.objects.get(name="Founder New Client")
        self.assertEqual(res.data["data"]["clientId"], created_client.pk)
        self.assertEqual(
            AuditLog.objects.filter(
                entity_type="Client",
                entity_id=str(created_client.pk),
                action=AuditAction.CREATE,
                user=self.founder,
            ).count(),
            1,
        )

    def test_soft_deleted_client_id_still_rejected_on_project_create(self):
        self.existing_client.is_deleted = True
        self.existing_client.save(update_fields=["is_deleted"])

        res = self.client.post(
            self.url,
            {"name": "Deleted Client Proj", "client_id": self.existing_client.pk},
            format="json",
            **self.founder_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)


class ProjectActivityModuleAuthorizationTests(APITestCase):
    """
    Focused regression tests for Admin Security M3:
    Per-module Admin permission filtering & Founder-only security audit visibility
    in ProjectActivityListView.
    """

    def setUp(self):
        from apps.audit.services import log_audit, log_create
        from apps.designs.constants import DesignType
        from apps.documents.constants import DocumentType
        from apps.projects.constants import QueryStatus
        from apps.projects.models import ClientQuery

        self.founder = User.objects.create_superuser(
            email="founder.m3@projects.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.founder_token = Token.objects.create(user=self.founder)
        self.founder_auth = {"HTTP_AUTHORIZATION": f"Token {self.founder_token.key}"}

        self.client_a = create_client(
            user=self.founder,
            validated_data={"name": "Activity Client A"},
            request=None,
        )
        self.client_b = create_client(
            user=self.founder,
            validated_data={"name": "Activity Client B"},
            request=None,
        )
        self.client_user_a = User.objects.create_user(
            email="client.m3@projects.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_a,
            is_staff=False,
        )
        self.client_a_token = Token.objects.create(user=self.client_user_a)
        self.client_a_auth = {"HTTP_AUTHORIZATION": f"Token {self.client_a_token.key}"}

        self.project_a = create_project(
            user=self.founder,
            validated_data={"client": self.client_a, "name": "Activity Project A"},
            request=None,
        )
        self.project_b = create_project(
            user=self.founder,
            validated_data={"client": self.client_b, "name": "Activity Project B"},
            request=None,
        )
        self.url_a = reverse("project-activity-list", kwargs={"project_id": self.project_a.pk})
        self.url_b = reverse("project-activity-list", kwargs={"project_id": self.project_b.pk})

        # Seed audit entries for every module under project_a
        self.inv = Invoice.objects.create(
            project=self.project_a,
            invoice_number="INV-M3-001",
            amount=Decimal("25000.00"),
            issued_date=date(2026, 6, 1),
            due_date=date(2026, 6, 15),
        )
        self.inv_log = AuditLog.objects.create(
            user=self.founder,
            action=AuditAction.CREATE,
            entity_type="Invoice",
            entity_id=str(self.inv.pk),
            new_value={"invoice_number": "INV-M3-001", "amount": "25000.00"},
        )
        self.payment = Payment.objects.create(
            project=self.project_a,
            invoice=self.inv,
            amount=Decimal("10000.00"),
            payment_date=date(2026, 6, 5),
            reference="UTR-M3",
        )
        self.pmt_log = AuditLog.objects.create(
            user=self.founder,
            action=AuditAction.CREATE,
            entity_type="Payment",
            entity_id=str(self.payment.pk),
            new_value={"amount": "10000.00", "reference": "UTR-M3"},
        )
        self.public_doc = Document.objects.create(
            client=self.client_a,
            project=self.project_a,
            name="Public Drawing Packet",
            document_type=DocumentType.DRAWING,
            is_internal=False,
            cloudinary_public_id="doc/pub",
            secure_url="https://res.cloudinary.com/demo/raw/upload/pub.pdf",
            resource_type="raw",
            original_filename="pub.pdf",
            file_type="application/pdf",
            file_size=1024,
            uploaded_by=self.founder,
            uploaded_at=timezone.now(),
        )
        self.public_doc_log = AuditLog.objects.create(
            user=self.founder,
            action=AuditAction.CREATE,
            entity_type="Document",
            entity_id=str(self.public_doc.pk),
            new_value={"name": "Public Drawing Packet", "document_type": DocumentType.DRAWING},
        )
        self.report_doc = Document.objects.create(
            client=self.client_a,
            project=self.project_a,
            name="Confidential Financial Report",
            document_type=DocumentType.REPORT,
            is_internal=True,
            cloudinary_public_id="doc/rep",
            secure_url="https://res.cloudinary.com/demo/raw/upload/rep.pdf",
            resource_type="raw",
            original_filename="rep.pdf",
            file_type="application/pdf",
            file_size=2048,
            uploaded_by=self.founder,
            uploaded_at=timezone.now(),
        )
        self.report_doc_log = AuditLog.objects.create(
            user=self.founder,
            action=AuditAction.CREATE,
            entity_type="Document",
            entity_id=str(self.report_doc.pk),
            new_value={"name": "Confidential Financial Report", "document_type": DocumentType.REPORT},
        )
        self.design = Design.objects.create(
            project=self.project_a,
            name="Elevation Render M3",
            design_type=DesignType.FLOOR_PLAN,
            cloudinary_public_id="des/1",
            secure_url="https://res.cloudinary.com/demo/raw/upload/des.pdf",
            resource_type="raw",
            original_filename="des.pdf",
            file_type="application/pdf",
            file_size=512,
            uploaded_by=self.founder,
            uploaded_at=timezone.now(),
        )
        self.design_log = AuditLog.objects.create(
            user=self.founder,
            action=AuditAction.CREATE,
            entity_type="Design",
            entity_id=str(self.design.pk),
            new_value={"name": "Elevation Render M3"},
        )
        self.boq = BOQ.objects.create(project=self.project_a)
        self.boq_log = AuditLog.objects.create(
            user=self.founder,
            action=AuditAction.CREATE,
            entity_type="BOQ",
            entity_id=str(self.boq.pk),
            new_value={"id": self.boq.pk},
        )
        self.quotation = Quotation.objects.create(
            project=self.project_a,
            title="Sensitive Quotation M3",
            tax_rate=Decimal("18.00"),
        )
        self.quotation_log = AuditLog.objects.create(
            user=self.founder,
            action=AuditAction.CREATE,
            entity_type="Quotation",
            entity_id=str(self.quotation.pk),
            new_value={"title": "Sensitive Quotation M3"},
        )
        self.query = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.client_user_a,
            subject="Tile Sample Query",
            description="Checking sample.",
            status=QueryStatus.OPEN,
        )
        self.query_log = AuditLog.objects.create(
            user=self.client_user_a,
            action=AuditAction.CREATE,
            entity_type="ClientQuery",
            entity_id=str(self.query.pk),
            new_value={"subject": "Tile Sample Query"},
        )
        self.milestone = ProjectMilestone.objects.create(
            project=self.project_a,
            title="Roof Slab M3",
            milestone_date=date(2026, 7, 1),
        )
        self.milestone_log = AuditLog.objects.create(
            user=self.founder,
            action=AuditAction.CREATE,
            entity_type="ProjectMilestone",
            entity_id=str(self.milestone.pk),
            new_value={"title": "Roof Slab M3"},
        )
        self.access_denied_log = AuditLog.objects.create(
            user=self.founder,
            action=AuditAction.ACCESS_DENIED,
            entity_type="Project",
            entity_id=str(self.project_a.pk),
            new_value={"permission": "finance.view"},
        )
        self.founder_block_log = AuditLog.objects.create(
            user=self.founder,
            action="FOUNDER_PROTECTION_BLOCKED",
            entity_type="Project",
            entity_id=str(self.project_a.pk),
            new_value={"reason": "test founder block"},
        )
        self.unknown_action_log = AuditLog.objects.create(
            user=self.founder,
            action="INTERNAL_SYSTEM_PROBE",
            entity_type="Project",
            entity_id=str(self.project_a.pk),
            new_value={"secret": "internal"},
        )

    def _auth_for_admin(self, email, restrictions):
        u = User.objects.create_superuser(
            email=email,
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions=restrictions,
        )
        t = Token.objects.create(user=u)
        return {"HTTP_AUTHORIZATION": f"Token {t.key}"}

    def test_projects_view_only_sees_only_project_lifecycle_and_hides_all_other_modules_and_security_audits(self):
        headers = self._auth_for_admin("projview.m3@projects.test", {"projects.view": True})
        res = self.client.get(self.url_a, **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        ids = {item["id"] for item in res.data["data"]}
        serialized_blob = str(res.data["data"])

        for hidden_id in (
            self.inv_log.pk,
            self.pmt_log.pk,
            self.public_doc_log.pk,
            self.report_doc_log.pk,
            self.design_log.pk,
            self.boq_log.pk,
            self.quotation_log.pk,
            self.query_log.pk,
            self.milestone_log.pk,
            self.access_denied_log.pk,
            self.founder_block_log.pk,
            self.unknown_action_log.pk,
        ):
            self.assertNotIn(hidden_id, ids)

        for leaked_text in (
            "INV-M3-001",
            "UTR-M3",
            "Public Drawing Packet",
            "Confidential Financial Report",
            "Elevation Render M3",
            "Sensitive Quotation M3",
            "Tile Sample Query",
            "Roof Slab M3",
            "access_denied",
            "FOUNDER_PROTECTION_BLOCKED",
            "internal_system_probe",
        ):
            self.assertNotIn(leaked_text.lower(), serialized_blob.lower())

        # Base Project CREATE activity remains visible
        self.assertTrue(any(item["action"] == "Project created" for item in res.data["data"]))

    def test_each_module_permission_exposes_only_its_own_category(self):
        # 1. finance.view -> Invoice & Payment only (not REPORT documents without documents.view)
        h_fin = self._auth_for_admin("fin.m3@projects.test", {"projects.view": True, "finance.view": True})
        ids_fin = {i["id"] for i in self.client.get(self.url_a, **h_fin).data["data"]}
        self.assertIn(self.inv_log.pk, ids_fin)
        self.assertIn(self.pmt_log.pk, ids_fin)
        self.assertNotIn(self.report_doc_log.pk, ids_fin)
        self.assertNotIn(self.public_doc_log.pk, ids_fin)
        self.assertNotIn(self.boq_log.pk, ids_fin)
        self.assertNotIn(self.quotation_log.pk, ids_fin)

        # 2. documents.view alone -> non-REPORT documents only; REPORT document hidden
        h_doc = self._auth_for_admin("doc.m3@projects.test", {"projects.view": True, "documents.view": True})
        ids_doc = {i["id"] for i in self.client.get(self.url_a, **h_doc).data["data"]}
        self.assertIn(self.public_doc_log.pk, ids_doc)
        self.assertNotIn(self.report_doc_log.pk, ids_doc)
        self.assertNotIn(self.inv_log.pk, ids_doc)

        # 3. documents.view AND finance.view -> both normal & REPORT documents + finance
        h_doc_fin = self._auth_for_admin(
            "docfin.m3@projects.test",
            {"projects.view": True, "documents.view": True, "finance.view": True},
        )
        ids_doc_fin = {i["id"] for i in self.client.get(self.url_a, **h_doc_fin).data["data"]}
        self.assertIn(self.public_doc_log.pk, ids_doc_fin)
        self.assertIn(self.report_doc_log.pk, ids_doc_fin)
        self.assertIn(self.inv_log.pk, ids_doc_fin)
        self.assertNotIn(self.boq_log.pk, ids_doc_fin)

        # 4. designs.view, boq.view, quotations.view, queries.view individually
        single_checks = [
            ("des.m3@projects.test", {"projects.view": True, "designs.view": True}, self.design_log.pk),
            ("boq.m3@projects.test", {"projects.view": True, "boq.view": True}, self.boq_log.pk),
            ("quo.m3@projects.test", {"projects.view": True, "quotations.view": True}, self.quotation_log.pk),
            ("qry.m3@projects.test", {"projects.view": True, "queries.view": True}, self.query_log.pk),
        ]
        all_module_ids = {
            self.inv_log.pk,
            self.pmt_log.pk,
            self.public_doc_log.pk,
            self.report_doc_log.pk,
            self.design_log.pk,
            self.boq_log.pk,
            self.quotation_log.pk,
            self.query_log.pk,
            self.milestone_log.pk,
        }
        for email, perms, expected_id in single_checks:
            h = self._auth_for_admin(email, perms)
            ids = {i["id"] for i in self.client.get(self.url_a, **h).data["data"]}
            self.assertIn(expected_id, ids)
            for other_id in all_module_ids - {expected_id}:
                self.assertNotIn(other_id, ids)
            self.assertNotIn(self.access_denied_log.pk, ids)
            self.assertNotIn(self.founder_block_log.pk, ids)

    def test_milestone_activity_or_permission_rule(self):
        # calendar.view alone allows milestones
        h_cal = self._auth_for_admin("cal.m3@projects.test", {"projects.view": True, "calendar.view": True})
        ids_cal = {i["id"] for i in self.client.get(self.url_a, **h_cal).data["data"]}
        self.assertIn(self.milestone_log.pk, ids_cal)
        self.assertNotIn(self.inv_log.pk, ids_cal)

        # site_progress.view alone allows milestones
        h_sp = self._auth_for_admin("sp.m3@projects.test", {"projects.view": True, "site_progress.view": True})
        ids_sp = {i["id"] for i in self.client.get(self.url_a, **h_sp).data["data"]}
        self.assertIn(self.milestone_log.pk, ids_sp)
        self.assertNotIn(self.inv_log.pk, ids_sp)

    def test_founder_only_audit_and_full_admin_restriction(self):
        # Founder sees security audit logs + all modules
        res_f = self.client.get(self.url_a, **self.founder_auth)
        self.assertEqual(res_f.status_code, status.HTTP_200_OK)
        ids_f = {i["id"] for i in res_f.data["data"]}
        self.assertIn(self.access_denied_log.pk, ids_f)
        self.assertIn(self.founder_block_log.pk, ids_f)
        self.assertIn(self.report_doc_log.pk, ids_f)
        self.assertIn(self.quotation_log.pk, ids_f)

        # Even an Admin with all view permissions MUST NOT see ACCESS_DENIED / FOUNDER_PROTECTION_BLOCKED / unknown action
        h_full_admin = self._auth_for_admin(
            "fulladmin.m3@projects.test",
            {
                "projects.view": True,
                "finance.view": True,
                "documents.view": True,
                "designs.view": True,
                "boq.view": True,
                "quotations.view": True,
                "queries.view": True,
                "calendar.view": True,
                "site_progress.view": True,
            },
        )
        ids_a = {i["id"] for i in self.client.get(self.url_a, **h_full_admin).data["data"]}
        self.assertIn(self.report_doc_log.pk, ids_a)
        self.assertNotIn(self.access_denied_log.pk, ids_a)
        self.assertNotIn(self.founder_block_log.pk, ids_a)
        self.assertNotIn(self.unknown_action_log.pk, ids_a)

    def test_client_isolation_and_exclusion_preserved(self):
        res_own = self.client.get(self.url_a, **self.client_a_auth)
        self.assertEqual(res_own.status_code, status.HTTP_200_OK)
        ids_c = {i["id"] for i in res_own.data["data"]}
        self.assertIn(self.public_doc_log.pk, ids_c)
        self.assertIn(self.inv_log.pk, ids_c)
        self.assertNotIn(self.report_doc_log.pk, ids_c)
        self.assertNotIn(self.boq_log.pk, ids_c)
        self.assertNotIn(self.quotation_log.pk, ids_c)
        self.assertNotIn(self.access_denied_log.pk, ids_c)
        self.assertNotIn(self.founder_block_log.pk, ids_c)

        res_other = self.client.get(self.url_b, **self.client_a_auth)
        self.assertEqual(res_other.status_code, status.HTTP_404_NOT_FOUND)


class ProjectLifecycleAdminPermissionMatrixTests(APITestCase):
    """M5 Category B HTTP Admin permission matrix tests for Projects completed/deleted/detail/restore routes."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.proj.m5@projects.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_empty = User.objects.create_superuser(
            email="empty.proj.m5@projects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.admin_view = User.objects.create_superuser(
            email="view.proj.m5@projects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"projects.view": True},
        )
        self.admin_create = User.objects.create_superuser(
            email="create.proj.m5@projects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"projects.create": True},
        )
        self.admin_update = User.objects.create_superuser(
            email="update.proj.m5@projects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"projects.update": True},
        )
        self.admin_delete = User.objects.create_superuser(
            email="delete.proj.m5@projects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"projects.delete": True},
        )
        self.admin_restore = User.objects.create_superuser(
            email="restore.proj.m5@projects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"projects.restore": True},
        )
        self.admin_unrelated = User.objects.create_superuser(
            email="clientsview.proj.m5@projects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"clients.view": True},
        )
        self.crm_client = create_client(user=self.founder, validated_data={"name": "Proj M5 Client"}, request=None)
        self.client_user = User.objects.create_user(
            email="client.proj.m5@projects.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.crm_client,
            is_staff=False,
        )
        self.active_project = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Active M5 Project", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        self.completed_project = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Completed M5 Project", "status": ProjectStatus.COMPLETED},
            request=None,
        )
        self.deleted_project = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Deleted M5 Project", "status": ProjectStatus.PLANNING},
            request=None,
        )
        soft_delete_project(user=self.founder, project=self.deleted_project, request=None)

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_project_completed_deleted_detail_restore_and_progress_get_matrix(self):
        list_url = reverse("project-list-create")
        completed_url = reverse("project-completed-list")
        deleted_url = reverse("project-deleted-list")
        detail_url = reverse("project-detail", kwargs={"project_id": self.active_project.pk})
        del_restore_url = reverse("project-restore", kwargs={"project_id": self.deleted_project.pk})
        progress_url = reverse("project-progress", kwargs={"project_id": self.active_project.pk})

        # Unauthenticated
        for method, url in (
            ("get", completed_url),
            ("get", deleted_url),
            ("get", detail_url),
            ("patch", detail_url),
            ("put", detail_url),
            ("delete", detail_url),
            ("post", del_restore_url),
        ):
            self.assertEqual(getattr(self.client, method)(url).status_code, status.HTTP_401_UNAUTHORIZED)

        # GET /api/projects/completed/: projects.view only; create/update/delete/restore/unrelated/empty/client -> 403
        self.assertEqual(self.client.get(completed_url, **self._auth(self.admin_view)).status_code, status.HTTP_200_OK)
        for denied in (self.admin_empty, self.admin_create, self.admin_update, self.admin_delete, self.admin_restore, self.admin_unrelated, self.client_user):
            self.assertEqual(self.client.get(completed_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # GET /api/projects/deleted/: OR-rule (projects.restore OR projects.delete); view/create/unrelated/empty/client -> 403
        self.assertEqual(self.client.get(deleted_url, **self._auth(self.admin_restore)).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(deleted_url, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)
        for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_update, self.admin_unrelated, self.client_user):
            self.assertEqual(self.client.get(deleted_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # POST /api/projects/: denied for empty & projects.view-only
        for denied in (self.admin_empty, self.admin_view, self.admin_update, self.admin_delete, self.client_user):
            self.assertEqual(
                self.client.post(list_url, {"client_id": self.crm_client.pk, "name": "Blocked"}, format="json", **self._auth(denied)).status_code,
                status.HTTP_403_FORBIDDEN,
            )

        # GET / PATCH / PUT / DELETE /api/projects/<id>/ single-perm checks
        self.assertEqual(self.client.get(detail_url, **self._auth(self.admin_view)).status_code, status.HTTP_200_OK)
        for denied in (self.admin_empty, self.admin_create, self.admin_update, self.admin_delete, self.admin_unrelated):
            self.assertEqual(self.client.get(detail_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.patch(detail_url, {"name": "Blocked"}, format="json", **self._auth(denied)) if denied != self.admin_update else None, ...) if False else None

        for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_delete, self.admin_unrelated, self.client_user):
            self.assertEqual(self.client.patch(detail_url, {"name": "Blocked"}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.put(detail_url, {"name": "Blocked"}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.put(detail_url, {"name": "Updated Via PUT M5"}, format="json", **self._auth(self.admin_update)).status_code, status.HTTP_200_OK)

        # POST /api/projects/<id>/restore/: single-perm projects.restore only; delete/view/empty/client -> 403
        for denied in (self.admin_empty, self.admin_view, self.admin_delete, self.admin_update, self.client_user):
            self.assertEqual(self.client.post(del_restore_url, {}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(del_restore_url, {}, format="json", **self._auth(self.admin_restore)).status_code, status.HTTP_200_OK)

        # DELETE /api/projects/<id>/: projects.delete-only succeeds; view/restore/empty/client -> 403
        for denied in (self.admin_empty, self.admin_view, self.admin_update, self.admin_restore, self.client_user):
            self.assertEqual(self.client.delete(detail_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(detail_url, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)

        # GET /api/projects/<id>/progress/: empty Admin receives 403
        self.assertEqual(self.client.get(progress_url, **self._auth(self.admin_empty)).status_code, status.HTTP_403_FORBIDDEN)


class ProjectAndSubentityL7M4Tests(APITestCase):
    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.l7m4@projects.test",
            password="test-password-l7m4",
            role=UserRole.FOUNDER,
        )
        token = Token.objects.create(user=self.founder)
        self.auth = {"HTTP_AUTHORIZATION": f"Token {token.key}"}
        self.crm_client = create_client(user=self.founder, validated_data={"name": "L7M4 Client"})
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "L7M4 Project", "status": ProjectStatus.IN_PROGRESS},
        )

    def test_project_update_progress_and_soft_delete_stale_and_client_guards(self):
        from apps.clients.models import Client
        from apps.clients.services import soft_delete_client
        from apps.projects.services import (
            InvalidClientError,
            ProjectNotFoundError,
            update_project,
            update_project_progress,
        )

        # Stale active client soft-deleted in DB rejected by create_project / update_project
        client_b = create_client(user=self.founder, validated_data={"name": "Client To Delete"})
        stale_client_b = Client.objects.get(pk=client_b.pk)
        soft_delete_client(user=self.founder, client=client_b)

        with self.assertRaises(InvalidClientError):
            create_project(
                user=self.founder,
                validated_data={"client": stale_client_b, "name": "Blocked Project", "status": ProjectStatus.PLANNING},
            )
        with self.assertRaises(InvalidClientError):
            update_project(
                user=self.founder,
                project=self.project,
                validated_data={"client": stale_client_b},
            )

        # Stale project after soft-delete cannot be updated, progressed, or soft-deleted again
        stale_project = Project.objects.get(pk=self.project.pk)
        soft_delete_project(user=self.founder, project=self.project)
        audit_before = AuditLog.objects.count()

        for call in (
            lambda: update_project(user=self.founder, project=stale_project, validated_data={"name": "Resurrect?"}),
            lambda: soft_delete_project(user=self.founder, project=stale_project),
            lambda: update_project_progress(user=self.founder, project=stale_project, progress_percent=50),
            lambda: update_project(user=self.founder, project=None, validated_data={"name": "None"}),
            lambda: soft_delete_project(user=self.founder, project=Project(client=self.crm_client, name="Unsaved")),
            lambda: update_project_progress(user=self.founder, project=None, progress_percent=10),
        ):
            with self.assertRaises(ProjectNotFoundError):
                call()

        refreshed = Project.all_objects.get(pk=self.project.pk)
        self.assertTrue(refreshed.is_deleted)
        self.assertEqual(refreshed.name, "L7M4 Project")
        self.assertEqual(AuditLog.objects.count(), audit_before)

    def test_query_task_issue_and_daily_log_stale_parent_and_lifecycle_guards(self):
        from apps.projects.constants import IssuePriority, QueryStatus, TaskColumn
        from apps.projects.models import ClientQuery, DailyLog, ProjectTask, SiteIssue
        from apps.projects.services import (
            DailyLogNotFoundError,
            InactiveProjectQueryError,
            InvalidProjectError,
            ProjectNotFoundError,
            ProjectTaskNotFoundError,
            QueryNotFoundError,
            SiteIssueNotFoundError,
            create_daily_log,
            create_project_task,
            create_query,
            create_query_comment,
            create_site_issue,
            soft_delete_daily_log,
            soft_delete_project_task,
            soft_delete_site_issue,
            update_daily_log,
            update_project_task,
            update_query_status,
            update_site_issue,
        )

        query = create_query(
            user=self.founder,
            project_id=self.project.pk,
            subject="Initial Query",
            description="Details",
        )
        task = create_project_task(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={"title": "Initial Task", "column": TaskColumn.TODO},
        )
        issue = create_site_issue(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={"title": "Initial Issue", "priority": IssuePriority.HIGH},
        )
        daily_log = create_daily_log(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={"date": date(2026, 7, 1), "workers": 4, "summary": "Initial log"},
        )

        # 1. Soft-deleted Task / Issue / DailyLog: update fails with *NotFoundError without resurrection;
        # soft_delete on None/unsaved fails with *NotFoundError while stale repeated soft_delete stays idempotent.
        stale_task = ProjectTask.objects.get(pk=task.pk)
        stale_issue = SiteIssue.objects.get(pk=issue.pk)
        stale_log = DailyLog.objects.get(pk=daily_log.pk)

        soft_delete_project_task(user=self.founder, task=task)
        soft_delete_site_issue(user=self.founder, issue=issue)
        soft_delete_daily_log(user=self.founder, daily_log=daily_log)

        audit_before = AuditLog.objects.filter(
            entity_type__in=["ProjectTask", "SiteIssue", "DailyLog"],
        ).count()

        with self.assertRaises(ProjectTaskNotFoundError):
            update_project_task(user=self.founder, task=stale_task, validated_data={"title": "Resurrect?"})
        with self.assertRaises(SiteIssueNotFoundError):
            update_site_issue(user=self.founder, issue=stale_issue, validated_data={"title": "Resurrect?"})
        with self.assertRaises(DailyLogNotFoundError):
            update_daily_log(user=self.founder, daily_log=stale_log, validated_data={"workers": 99})

        for missing_call, exc_cls in (
            (lambda: soft_delete_project_task(user=self.founder, task=None), ProjectTaskNotFoundError),
            (lambda: soft_delete_site_issue(user=self.founder, issue=None), SiteIssueNotFoundError),
            (lambda: soft_delete_daily_log(user=self.founder, daily_log=None), DailyLogNotFoundError),
        ):
            with self.assertRaises(exc_cls):
                missing_call()

        # Idempotent repeated soft_delete via stale instances succeeds without extra DELETE audits
        soft_delete_project_task(user=self.founder, task=stale_task)
        soft_delete_site_issue(user=self.founder, issue=stale_issue)
        soft_delete_daily_log(user=self.founder, daily_log=stale_log)
        self.assertEqual(
            AuditLog.objects.filter(entity_type__in=["ProjectTask", "SiteIssue", "DailyLog"]).count(),
            audit_before,
        )

        # Deleted Query rejected by update_query_status / create_query_comment
        query.is_deleted = True
        query.save(update_fields=["is_deleted"])
        with self.assertRaises(QueryNotFoundError):
            update_query_status(user=self.founder, query_id=query.pk, new_status=QueryStatus.RESOLVED)
        with self.assertRaises(QueryNotFoundError):
            create_query_comment(user=self.founder, query_id=query.pk, content="Blocked", visibility="client_visible")

        query.is_deleted = False
        query.save(update_fields=["is_deleted"])
        task2 = create_project_task(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={"title": "Active Task", "column": TaskColumn.TODO},
        )
        issue2 = create_site_issue(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={"title": "Active Issue", "priority": IssuePriority.MEDIUM},
        )
        log2 = create_daily_log(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={"date": date(2026, 7, 2), "workers": 6, "summary": "Second log"},
        )

        # 2. Soft-delete parent Project -> direct services fail closed against DB state
        soft_delete_project(user=self.founder, project=self.project)

        with self.assertRaises(ProjectNotFoundError):
            create_query(user=self.founder, project_id=self.project.pk, subject="Blocked", description="Deleted proj")
        with self.assertRaises(QueryNotFoundError):
            update_query_status(user=self.founder, query_id=query.pk, new_status=QueryStatus.RESOLVED)
        with self.assertRaises(QueryNotFoundError):
            create_query_comment(user=self.founder, query_id=query.pk, content="Blocked", visibility="client_visible")

        with self.assertRaises(InvalidProjectError):
            update_project_task(user=self.founder, task=task2, validated_data={"title": "Blocked"})
        with self.assertRaises(InvalidProjectError):
            update_site_issue(user=self.founder, issue=issue2, validated_data={"title": "Blocked"})
        with self.assertRaises(InvalidProjectError):
            update_daily_log(user=self.founder, daily_log=log2, validated_data={"workers": 8})

        # Soft delete on active Task / Issue / DailyLog whose parent Project is deleted must raise InvalidProjectError
        with self.assertRaises(InvalidProjectError):
            soft_delete_project_task(user=self.founder, task=task2)
        with self.assertRaises(InvalidProjectError):
            soft_delete_site_issue(user=self.founder, issue=issue2)
        with self.assertRaises(InvalidProjectError):
            soft_delete_daily_log(user=self.founder, daily_log=log2)

        task2.refresh_from_db()
        issue2.refresh_from_db()
        log2.refresh_from_db()
        self.assertFalse(task2.is_deleted)
        self.assertFalse(issue2.is_deleted)
        self.assertFalse(log2.is_deleted)

    def test_update_services_strip_lifecycle_controlled_fields_from_generic_setattr(self):
        from apps.projects.constants import IssuePriority, TaskColumn
        from apps.projects.services import (
            create_project_task,
            create_site_issue,
            update_project,
            update_project_task,
            update_site_issue,
        )

        task = create_project_task(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={"title": "Safe Task", "column": TaskColumn.TODO},
        )
        issue = create_site_issue(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={"title": "Safe Issue", "priority": IssuePriority.LOW},
        )
        now = timezone.now()

        update_project(
            user=self.founder,
            project=self.project,
            validated_data={"name": "Safe Proj Name", "is_deleted": True, "deleted_at": now, "deleted_by": self.founder},
        )
        update_project_task(
            user=self.founder,
            task=task,
            validated_data={"title": "Safe Task Updated", "is_deleted": True, "deleted_at": now, "deleted_by": self.founder},
        )
        update_site_issue(
            user=self.founder,
            issue=issue,
            validated_data={"title": "Safe Issue Updated", "is_deleted": True, "deleted_at": now, "deleted_by": self.founder},
        )

        self.project.refresh_from_db()
        task.refresh_from_db()
        issue.refresh_from_db()
        self.assertFalse(self.project.is_deleted)
        self.assertIsNone(self.project.deleted_at)
        self.assertFalse(task.is_deleted)
        self.assertIsNone(task.deleted_at)
        self.assertFalse(issue.is_deleted)
        self.assertIsNone(issue.deleted_at)







