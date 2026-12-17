from decimal import Decimal
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.clients.models import Client
from apps.projects.constants import ProjectStatus
from apps.projects.models import Project


class ProjectImprovementsTestCase(APITestCase):
    def setUp(self):
        # Admin / Staff user
        self.admin = User.objects.create_superuser(
            email="admin_improv@projects.test",
            password="test-admin-password-secure",
            role="founder",
        )
        self.admin_token = Token.objects.create(user=self.admin)
        self.admin_auth = {"HTTP_AUTHORIZATION": f"Token {self.admin_token.key}"}

        # Client user
        self.client_user = User.objects.create_user(
            email="client_improv@projects.test",
            password="test-client-password-secure",
            role=UserRole.CLIENT,
        )
        self.client_token = Token.objects.create(user=self.client_user)
        self.client_auth = {"HTTP_AUTHORIZATION": f"Token {self.client_token.key}"}

        # Client record
        self.client_record = Client.objects.create(
            name="Improv Test Client",
            email="client_record@projects.test",
            city="Hyderabad",
        )
        self.client_user.client = self.client_record
        self.client_user.save(update_fields=["client"])

    def _base_payload(self, **overrides):
        payload = {
            "client_id": self.client_record.pk,
            "name": "ArchiFlow Innovation Hub",
            "type": "commercial",
            "status": ProjectStatus.PLANNING,
            "location": "Banjara Hills Road 12",
            "city": "Hyderabad",
            "description": "Modern green commercial architectural project.",
        }
        payload.update(overrides)
        return payload

    # 1. Project creation without either optional field
    def test_01_create_without_optional_fields(self):
        payload = self._base_payload()
        response = self.client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data["data"]
        self.assertEqual(data["name"], "ArchiFlow Innovation Hub")
        self.assertIsNone(data.get("expectedDate"))
        self.assertEqual(data.get("expectedTotalBudget"), 0)

    # 2. Project creation with both optional fields
    def test_02_create_with_both_optional_fields(self):
        payload = self._base_payload(
            expectedDate="2027-04-15",
            expectedTotalBudget=7500000,
        )
        response = self.client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data["data"]
        self.assertEqual(data["expectedDate"], "2027-04-15")
        self.assertEqual(data["expectedCompletion"], "2027-04-15")
        self.assertEqual(data["expectedTotalBudget"], 7500000)
        self.assertEqual(data["budget"], 7500000)

    # 3. Project creation with only Expected Date
    def test_03_create_with_only_expected_date(self):
        payload = self._base_payload(
            expectedDate="2026-11-30",
        )
        response = self.client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data["data"]
        self.assertEqual(data["expectedDate"], "2026-11-30")
        self.assertEqual(data["expectedCompletion"], "2026-11-30")
        self.assertEqual(data["expectedTotalBudget"], 0)

    # 4. Project creation with only Expected Total Budget
    def test_04_create_with_only_expected_total_budget(self):
        payload = self._base_payload(
            expectedTotalBudget=4200000,
        )
        response = self.client.post(
            reverse("project-list-create"),
            payload,
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data["data"]
        self.assertIsNone(data.get("expectedDate"))
        self.assertEqual(data["expectedTotalBudget"], 4200000)
        self.assertEqual(data["budget"], 4200000)

    # 5. Project update via Edit functionality (PATCH and PUT)
    def test_05_update_project_via_patch_and_put(self):
        create_res = self.client.post(
            reverse("project-list-create"),
            self._base_payload(),
            format="json",
            **self.admin_auth,
        )
        project_id = create_res.data["data"]["id"]

        # PATCH update
        patch_payload = {
            "name": "ArchiFlow Hub Updated",
            "expectedDate": "2027-08-20",
            "expectedTotalBudget": 9800000,
            "status": ProjectStatus.IN_PROGRESS,
            "location": "Jubilee Hills Checkpost",
        }
        patch_res = self.client.patch(
            reverse("project-detail", kwargs={"project_id": project_id}),
            patch_payload,
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        patched_data = patch_res.data["data"]
        self.assertEqual(patched_data["id"], project_id)
        self.assertEqual(patched_data["name"], "ArchiFlow Hub Updated")
        self.assertEqual(patched_data["expectedDate"], "2027-08-20")
        self.assertEqual(patched_data["expectedTotalBudget"], 9800000)
        self.assertEqual(patched_data["status"], ProjectStatus.IN_PROGRESS)
        self.assertEqual(patched_data["location"], "Jubilee Hills Checkpost")

        # PUT update
        put_payload = {
            "name": "ArchiFlow Hub Full Put Update",
            "expectedDate": "2028-01-10",
            "expectedTotalBudget": 11500000,
        }
        put_res = self.client.put(
            reverse("project-detail", kwargs={"project_id": project_id}),
            put_payload,
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(put_res.status_code, status.HTTP_200_OK)
        put_data = put_res.data["data"]
        self.assertEqual(put_data["name"], "ArchiFlow Hub Full Put Update")
        self.assertEqual(put_data["expectedDate"], "2028-01-10")
        self.assertEqual(put_data["expectedTotalBudget"], 11500000)

    # 6. Verification that optional field values persist after re-fetching the project
    def test_06_optional_fields_persist_on_refetch(self):
        create_res = self.client.post(
            reverse("project-list-create"),
            self._base_payload(
                expectedDate="2027-12-31",
                expectedTotalBudget=5500000,
            ),
            format="json",
            **self.admin_auth,
        )
        project_id = create_res.data["data"]["id"]

        # Re-fetch via GET /api/projects/:id/
        get_res = self.client.get(
            reverse("project-detail", kwargs={"project_id": project_id}),
            **self.admin_auth,
        )
        self.assertEqual(get_res.status_code, status.HTTP_200_OK)
        fetched = get_res.data["data"]
        self.assertEqual(fetched["expectedDate"], "2027-12-31")
        self.assertEqual(fetched["expectedCompletion"], "2027-12-31")
        self.assertEqual(fetched["expectedTotalBudget"], 5500000)
        self.assertEqual(fetched["budget"], 5500000)

    # 7. Validation for invalid budget inputs
    def test_07_validation_for_invalid_budget(self):
        # Negative budget on creation
        res_neg = self.client.post(
            reverse("project-list-create"),
            self._base_payload(expectedTotalBudget=-5000),
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(res_neg.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(res_neg.data["success"])
        self.assertTrue(
            "expectedTotalBudget" in res_neg.data["errors"] or "budget" in res_neg.data["errors"]
        )

        # Non-numeric budget
        res_nan = self.client.post(
            reverse("project-list-create"),
            self._base_payload(expectedTotalBudget="not_a_number"),
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(res_nan.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(res_nan.data["success"])

        # Negative budget on update
        create_res = self.client.post(
            reverse("project-list-create"),
            self._base_payload(expectedTotalBudget=100000),
            format="json",
            **self.admin_auth,
        )
        project_id = create_res.data["data"]["id"]
        res_update_neg = self.client.patch(
            reverse("project-detail", kwargs={"project_id": project_id}),
            {"expectedTotalBudget": -1},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(res_update_neg.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(res_update_neg.data["success"])

    # 8. Verification that existing project records remain fully compatible
    def test_08_existing_project_records_compatibility(self):
        # Create a legacy-style project with expectedCompletion and budget in construction_metadata
        legacy_project = Project.objects.create(
            client=self.client_record,
            name="Legacy Project Skyline",
            type="residential",
            status=ProjectStatus.PLANNING,
            progress_percent=25,
            construction_metadata={
                "location": "Gachibowli",
                "city": "Hyderabad",
                "expectedCompletion": "2026-12-15",
                "budget": 8500000,
            },
        )
        res = self.client.get(
            reverse("project-detail", kwargs={"project_id": legacy_project.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        data = res.data["data"]
        self.assertEqual(data["expectedCompletion"], "2026-12-15")
        self.assertEqual(data["expectedDate"], "2026-12-15")
        self.assertEqual(data["budget"], 8500000)
        self.assertEqual(data["expectedTotalBudget"], 8500000)

    # 9. Authentication and permission enforcement
    def test_09_auth_and_permissions(self):
        project = Project.objects.create(
            client=self.client_record,
            name="Protected Project",
            type="residential",
            status=ProjectStatus.PLANNING,
        )

        # Unauthenticated create rejected
        res_unauth_create = self.client.post(
            reverse("project-list-create"),
            self._base_payload(),
            format="json",
        )
        self.assertEqual(res_unauth_create.status_code, status.HTTP_401_UNAUTHORIZED)

        # Unauthenticated update rejected
        res_unauth_patch = self.client.patch(
            reverse("project-detail", kwargs={"project_id": project.pk}),
            {"name": "Hacked Name"},
            format="json",
        )
        self.assertEqual(res_unauth_patch.status_code, status.HTTP_401_UNAUTHORIZED)

        # Client user cannot update/edit project
        res_client_patch = self.client.patch(
            reverse("project-detail", kwargs={"project_id": project.pk}),
            {"name": "Client Edited Name"},
            format="json",
            **self.client_auth,
        )
        self.assertEqual(res_client_patch.status_code, status.HTTP_403_FORBIDDEN)

