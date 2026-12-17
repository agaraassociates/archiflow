from decimal import Decimal
from unittest.mock import patch

from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.boq.models import BOQ, BOQCategory, BOQFloorArea, BOQItem, calculate_boq_item_amount
from apps.boq.selectors import get_boq_total, get_category_total, get_floor_area_total
from apps.boq.services import (
    create_boq,
    create_boq_item,
    create_category,
    create_floor_area,
    permanent_delete_boq,
    restore_boq,
    soft_delete_boq,
    soft_delete_boq_item,
    soft_delete_category,
    soft_delete_floor_area,
    update_boq_item,
    update_category,
    update_floor_area,
)
from apps.clients.services import create_client
from apps.materials.models import Material
from apps.materials.services import create_category as create_material_category
from apps.materials.services import create_material, create_subcategory
from apps.projects.constants import ProjectStatus
from apps.projects.services import create_project, soft_delete_project


class BoqAPITestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@boq.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "BOQ Client"},
            request=None,
        )
        self.project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "BOQ Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )
        self.boq = create_boq(user=self.admin, project=self.project, request=None)
        self.floor_area = create_floor_area(
            user=self.admin,
            boq=self.boq,
            name="Ground Floor",
            request=None,
        )
        self.category = create_category(
            user=self.admin,
            floor_area=self.floor_area,
            name="Civil",
            request=None,
        )

        material_category = create_material_category(
            user=self.admin,
            name="Civil Construction",
            request=None,
        )
        material_subcategory = create_subcategory(
            user=self.admin,
            category=material_category,
            name="Cement",
            request=None,
        )
        self.material = create_material(
            user=self.admin,
            validated_data={
                "subcategory": material_subcategory,
                "name": "OPC 43 Grade",
                "unit": "bag",
                "rate": Decimal("363.00"),
                "supplier": "UltraTech",
            },
            request=None,
        )

    def _create_item(self, **overrides):
        data = {
            "category": self.category,
            "material": self.material,
            "quantity": Decimal("10.00"),
            "unit": "bag",
            "rate": Decimal("363.00"),
        }
        data.update(overrides)
        return create_boq_item(user=self.admin, request=None, **data)

    def test_boq_create_retrieve_list_delete(self):
        create_response = self.client.post(
            reverse("project-boq-list-create", kwargs={"project_id": self.project.pk}),
            {},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(create_response.data["success"])
        self.assertIn("data", create_response.data)
        self.assertNotIn("project", create_response.data["data"])
        self.assertNotIn("itemsCount", create_response.data["data"])
        self.assertEqual(create_response.data["data"]["projectId"], self.project.pk)
        self.assertEqual(create_response.data["data"]["projectName"], self.project.name)
        self.assertEqual(create_response.data["data"]["projectType"], self.project.type)

        list_response = self.client.get(
            reverse("project-boq-list-create", kwargs={"project_id": self.project.pk}),
            **self.auth_header,
        )
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(list_response.data["count"], 2)

        detail_response = self.client.get(
            reverse("boq-detail", kwargs={"boq_id": self.boq.pk}),
            **self.auth_header,
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)

        delete_response = self.client.delete(
            reverse("boq-detail", kwargs={"boq_id": create_response.data["data"]["id"]}),
            **self.auth_header,
        )
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)

    def test_deleted_project_cannot_receive_new_boq(self):
        soft_delete_project(user=self.admin, project=self.project, request=None)
        response = self.client.post(
            reverse("project-boq-list-create", kwargs={"project_id": self.project.pk}),
            {},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_floor_area_crud(self):
        response = self.client.post(
            reverse("boq-floor-list-create", kwargs={"boq_id": self.boq.pk}),
            {"name": "First Floor"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        floor_id = response.data["data"]["id"]

        patch_response = self.client.patch(
            reverse("boq-floor-detail", kwargs={"floor_id": floor_id}),
            {"name": "First Floor Updated"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)

        delete_response = self.client.delete(
            reverse("boq-floor-detail", kwargs={"floor_id": floor_id}),
            **self.auth_header,
        )
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)

    def test_category_crud(self):
        response = self.client.post(
            reverse("boq-category-list-create", kwargs={"floor_id": self.floor_area.pk}),
            {"name": "Masonry"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        category_id = response.data["data"]["id"]

        patch_response = self.client.patch(
            reverse("boq-category-detail", kwargs={"category_id": category_id}),
            {"name": "Masonry Updated"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)

        delete_response = self.client.delete(
            reverse("boq-category-detail", kwargs={"category_id": category_id}),
            **self.auth_header,
        )
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)

    def test_boq_item_material_required(self):
        response = self.client.post(
            reverse("boq-item-list-create", kwargs={"category_id": self.category.pk}),
            {"quantity": "5", "unit": "bag"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("material_id", response.data["errors"])

    def test_deleted_material_cannot_be_assigned(self):
        self.material.is_deleted = True
        self.material.save(update_fields=["is_deleted"])
        response = self.client.post(
            reverse("boq-item-list-create", kwargs={"category_id": self.category.pk}),
            {
                "material_id": self.material.pk,
                "quantity": "5",
                "unit": "bag",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_boq_item_amount_and_rate_rules(self):
        response = self.client.post(
            reverse("boq-item-list-create", kwargs={"category_id": self.category.pk}),
            {
                "material_id": self.material.pk,
                "quantity": "10",
                "unit": "sqft",
                "rate": "100.00",
                "amount": "9999.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        create_response = self.client.post(
            reverse("boq-item-list-create", kwargs={"category_id": self.category.pk}),
            {
                "material_id": self.material.pk,
                "quantity": "10",
                "unit": "sqft",
                "rate": "100.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_response.data["data"]["amount"], "1000.00")
        self.assertEqual(create_response.data["data"]["unit"], "sqft")

        self.material.rate = Decimal("500.00")
        self.material.save(update_fields=["rate"])
        item = BOQItem.objects.get(pk=create_response.data["data"]["id"])
        self.assertEqual(item.rate, Decimal("100.00"))

        default_rate_response = self.client.post(
            reverse("boq-item-list-create", kwargs={"category_id": self.category.pk}),
            {
                "material_id": self.material.pk,
                "quantity": "2",
                "unit": "bag",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(default_rate_response.data["data"]["rate"], "500.00")

    def test_quantity_and_rate_validation(self):
        bad_quantity = self.client.post(
            reverse("boq-item-list-create", kwargs={"category_id": self.category.pk}),
            {
                "material_id": self.material.pk,
                "quantity": "0",
                "unit": "bag",
                "rate": "10",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(bad_quantity.status_code, status.HTTP_400_BAD_REQUEST)

        bad_rate = self.client.post(
            reverse("boq-item-list-create", kwargs={"category_id": self.category.pk}),
            {
                "material_id": self.material.pk,
                "quantity": "1",
                "unit": "bag",
                "rate": "-1",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(bad_rate.status_code, status.HTTP_400_BAD_REQUEST)

    def test_totals_exclude_deleted_items(self):
        item_one = self._create_item(quantity=Decimal("2"), rate=Decimal("100.00"))
        item_two = self._create_item(quantity=Decimal("3"), rate=Decimal("50.00"))

        self.assertEqual(get_category_total(self.category.pk, user=self.admin), Decimal("350.00"))
        self.assertEqual(get_floor_area_total(self.floor_area.pk, user=self.admin), Decimal("350.00"))
        self.assertEqual(get_boq_total(self.boq.pk, user=self.admin), Decimal("350.00"))

        soft_delete_boq_item(user=self.admin, item=item_two, request=None)
        self.assertEqual(get_category_total(self.category.pk, user=self.admin), Decimal("200.00"))

    def test_unauthenticated_request_rejected(self):
        response = self.client.get(reverse("boq-detail", kwargs={"boq_id": self.boq.pk}))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_non_admin_request_rejected(self):
        regular_user = User.objects.create_user(
            email="user@boq.test",
            password="test-user-password-not-in-source",
        )
        token = Token.objects.create(user=regular_user)
        response = self.client.get(
            reverse("boq-detail", kwargs={"boq_id": self.boq.pk}),
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_boq_audit_logging(self):
        response = self.client.post(
            reverse("project-boq-list-create", kwargs={"project_id": self.project.pk}),
            {},
            format="json",
            **self.auth_header,
        )
        boq_id = response.data["data"]["id"]
        self.client.delete(reverse("boq-detail", kwargs={"boq_id": boq_id}), **self.auth_header)
        actions = list(
            AuditLog.objects.filter(entity_type="BOQ", entity_id=str(boq_id))
            .order_by("id")
            .values_list("action", flat=True)
        )
        self.assertEqual(actions, [AuditAction.CREATE, AuditAction.DELETE])

    def test_audit_logging_for_boq_item(self):
        response = self.client.post(
            reverse("boq-item-list-create", kwargs={"category_id": self.category.pk}),
            {
                "material_id": self.material.pk,
                "quantity": "4",
                "unit": "bag",
                "rate": "25.00",
            },
            format="json",
            **self.auth_header,
        )
        item_id = response.data["data"]["id"]

        self.client.patch(
            reverse("boq-item-detail", kwargs={"item_id": item_id}),
            {"quantity": "5"},
            format="json",
            **self.auth_header,
        )
        self.client.delete(
            reverse("boq-item-detail", kwargs={"item_id": item_id}),
            **self.auth_header,
        )

        actions = list(
            AuditLog.objects.filter(entity_type="BOQItem", entity_id=str(item_id))
            .order_by("id")
            .values_list("action", flat=True)
        )
        self.assertEqual(actions, [AuditAction.CREATE, AuditAction.UPDATE, AuditAction.DELETE])

    def test_calculate_boq_item_amount_helper(self):
        self.assertEqual(
            calculate_boq_item_amount(Decimal("10.5"), Decimal("100")),
            Decimal("1050.00"),
        )

    @patch("apps.materials.selectors.material_is_referenced_by_boq", return_value=True)
    def test_material_boq_reference_guard(self, _mock):
        item = self._create_item()
        from apps.materials.services import assert_material_can_be_hard_deleted, MaterialHardDeleteBlockedError

        with self.assertRaises(MaterialHardDeleteBlockedError):
            assert_material_can_be_hard_deleted(item.material)

    def test_end_to_end_boq_api_smoke(self):
        create_boq_response = self.client.post(
            reverse("project-boq-list-create", kwargs={"project_id": self.project.pk}),
            {},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(create_boq_response.status_code, status.HTTP_201_CREATED)
        boq_id = create_boq_response.data["data"]["id"]

        floor_response = self.client.post(
            reverse("boq-floor-list-create", kwargs={"boq_id": boq_id}),
            {"name": "Basement"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(floor_response.status_code, status.HTTP_201_CREATED)
        floor_id = floor_response.data["data"]["id"]

        category_response = self.client.post(
            reverse("boq-category-list-create", kwargs={"floor_id": floor_id}),
            {"name": "Electrical"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(category_response.status_code, status.HTTP_201_CREATED)
        category_id = category_response.data["data"]["id"]

        item_response = self.client.post(
            reverse("boq-item-list-create", kwargs={"category_id": category_id}),
            {
                "material_id": self.material.pk,
                "quantity": "4",
                "unit": "nos",
                "rate": "250.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(item_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(item_response.data["data"]["amount"], "1000.00")

        detail_response = self.client.get(
            reverse("boq-detail", kwargs={"boq_id": boq_id}),
            **self.auth_header,
        )
        self.assertEqual(detail_response.data["data"]["total"], "1000.00")

        item = self._create_item()
        self.client.delete(
            reverse("boq-item-detail", kwargs={"item_id": item.pk}),
            **self.auth_header,
        )
        list_response = self.client.get(
            reverse("boq-item-list-create", kwargs={"category_id": self.category.pk}),
            **self.auth_header,
        )
        self.assertEqual(list_response.data["count"], 0)

    def test_boq_frontend_contract_and_envelope(self):
        # Create an item under self.boq
        self._create_item()

        # 1. GET /api/boq/
        list_resp = self.client.get(reverse("boq-list-create"), **self.auth_header)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(list_resp.data["success"])
        self.assertIn("data", list_resp.data)
        self.assertIsInstance(list_resp.data["data"], list)
        self.assertGreater(len(list_resp.data["data"]), 0)

        first_boq = list_resp.data["data"][0]
        self.assertIn("title", first_boq)
        self.assertIn("projectName", first_boq)
        self.assertIn("projectId", first_boq)
        self.assertIn("projectType", first_boq)
        self.assertIn("total", first_boq)
        self.assertIn("grandTotal", first_boq)
        self.assertNotIn("itemsCount", first_boq)
        self.assertNotIn("project", first_boq)
        self.assertIn("items", first_boq)

        # 2. GET /api/boq/<id>/
        detail_resp = self.client.get(
            reverse("boq-detail", kwargs={"boq_id": self.boq.id}),
            **self.auth_header,
        )
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(detail_resp.data["success"])
        self.assertIn("data", detail_resp.data)
        self.assertNotIn("boq", detail_resp.data)
        self.assertEqual(set(detail_resp.data.keys()), {"success", "data"})
        boq_data = detail_resp.data["data"]
        self.assertEqual(boq_data["id"], self.boq.id)
        self.assertEqual(boq_data["projectName"], self.project.name)
        self.assertEqual(boq_data["projectId"], self.project.id)
        self.assertEqual(boq_data["projectType"], self.project.type)
        self.assertNotIn("project", boq_data)
        self.assertNotIn("itemsCount", boq_data)
        self.assertGreater(len(boq_data["items"]), 0)

        first_item = boq_data["items"][0]
        self.assertIn("room", first_item)
        self.assertIn("item", first_item)
        self.assertIn("sku", first_item)
        self.assertIn("materialId", first_item)
        self.assertIn("quantity", first_item)
        self.assertIn("rate", first_item)
        self.assertIn("amount", first_item)
        self.assertIn("total", first_item)

        # 3. Client ID filtering: ?client_id= and ?clientId=
        client_filter_resp = self.client.get(
            f"{reverse('boq-list-create')}?clientId={self.client_record.id}",
            **self.auth_header,
        )
        self.assertEqual(client_filter_resp.status_code, status.HTTP_200_OK)
        self.assertGreater(len(client_filter_resp.data["data"]), 0)

    def test_boq_camel_case_input_tolerance(self):
        # 1. POST /api/boq/ with projectId
        create_resp = self.client.post(
            reverse("boq-list-create"),
            {"projectId": self.project.id},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(create_resp.data["success"])
        self.assertIn("data", create_resp.data)
        new_boq_id = create_resp.data["data"]["id"]

        # 2. POST /api/boq/categories/<id>/items/ with materialId
        item_resp = self.client.post(
            reverse("boq-item-list-create", kwargs={"category_id": self.category.id}),
            {
                "materialId": self.material.id,
                "quantity": "5.00",
                "unit": "bag",
                "rate": "363.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(item_resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(item_resp.data["success"])
        self.assertIn("data", item_resp.data)
        self.assertEqual(item_resp.data["data"]["materialId"], self.material.id)

    def test_boq_lifecycle_unauthenticated_requests_return_401(self):
        """Unauthenticated requests to lifecycle endpoints must return HTTP 401."""
        deleted_list_resp = self.client.get(reverse("boq-deleted-list"))
        self.assertEqual(deleted_list_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        restore_resp = self.client.post(
            reverse("boq-restore", kwargs={"boq_id": self.boq.pk})
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        permanent_delete_resp = self.client.delete(
            reverse("boq-permanent-delete", kwargs={"boq_id": self.boq.pk})
        )
        self.assertEqual(permanent_delete_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_boq_lifecycle_non_admin_requests_return_403(self):
        """Authenticated non-admin requests to lifecycle endpoints must return HTTP 403."""
        regular_user = User.objects.create_user(
            email="nonadmin@boq.test",
            password="test-nonadmin-password",
        )
        token = Token.objects.create(user=regular_user)
        non_admin_header = {"HTTP_AUTHORIZATION": f"Token {token.key}"}

        deleted_list_resp = self.client.get(
            reverse("boq-deleted-list"),
            **non_admin_header,
        )
        self.assertEqual(deleted_list_resp.status_code, status.HTTP_403_FORBIDDEN)

        restore_resp = self.client.post(
            reverse("boq-restore", kwargs={"boq_id": self.boq.pk}),
            **non_admin_header,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_403_FORBIDDEN)

        permanent_delete_resp = self.client.delete(
            reverse("boq-permanent-delete", kwargs={"boq_id": self.boq.pk}),
            **non_admin_header,
        )
        self.assertEqual(permanent_delete_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_boq_deleted_listing_and_metadata(self):
        """Deleted BOQ listing returns only soft-deleted BOQs with proper metadata and filtering."""
        # Create an item under self.boq
        self._create_item()

        # Create a second client and project with another BOQ
        client2 = create_client(
            user=self.admin,
            validated_data={"name": "Second Client"},
            request=None,
        )
        project2 = create_project(
            user=self.admin,
            validated_data={
                "client": client2,
                "name": "Second Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )
        boq2 = create_boq(user=self.admin, project=project2, request=None)

        # Before soft-delete, deleted listing is empty
        empty_resp = self.client.get(reverse("boq-deleted-list"), **self.auth_header)
        self.assertEqual(empty_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(empty_resp.data["success"])
        self.assertEqual(empty_resp.data["count"], 0)

        # Soft-delete both BOQs
        soft_delete_boq(user=self.admin, boq=self.boq, request=None)
        soft_delete_boq(user=self.admin, boq=boq2, request=None)

        # List deleted BOQs
        list_resp = self.client.get(reverse("boq-deleted-list"), **self.auth_header)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(list_resp.data["success"])
        self.assertEqual(list_resp.data["count"], 2)

        # Verify deletion metadata on first item
        deleted_boq_data = next(
            item for item in list_resp.data["data"] if item["id"] == self.boq.pk
        )
        self.assertTrue(deleted_boq_data["isDeleted"])
        self.assertIsNotNone(deleted_boq_data["deletedAt"])
        self.assertEqual(deleted_boq_data["deletedBy"], self.admin.pk)
        self.assertEqual(deleted_boq_data["total"], "3630.00")
        self.assertEqual(deleted_boq_data["grandTotal"], 3630.0)

        # Filter by project (camelCase and snake_case)
        p_camel = self.client.get(
            f"{reverse('boq-deleted-list')}?projectId={self.project.pk}",
            **self.auth_header,
        )
        self.assertEqual(p_camel.status_code, status.HTTP_200_OK)
        self.assertEqual(p_camel.data["count"], 1)
        self.assertEqual(p_camel.data["data"][0]["id"], self.boq.pk)

        p_snake = self.client.get(
            f"{reverse('boq-deleted-list')}?project_id={self.project.pk}",
            **self.auth_header,
        )
        self.assertEqual(p_snake.status_code, status.HTTP_200_OK)
        self.assertEqual(p_snake.data["count"], 1)
        self.assertEqual(p_snake.data["data"][0]["id"], self.boq.pk)

        # Filter by client (camelCase and snake_case)
        c_camel = self.client.get(
            f"{reverse('boq-deleted-list')}?clientId={self.client_record.pk}",
            **self.auth_header,
        )
        self.assertEqual(c_camel.status_code, status.HTTP_200_OK)
        self.assertEqual(c_camel.data["count"], 1)
        self.assertEqual(c_camel.data["data"][0]["id"], self.boq.pk)

        c_snake = self.client.get(
            f"{reverse('boq-deleted-list')}?client_id={self.client_record.pk}",
            **self.auth_header,
        )
        self.assertEqual(c_snake.status_code, status.HTTP_200_OK)
        self.assertEqual(c_snake.data["count"], 1)
        self.assertEqual(c_snake.data["data"][0]["id"], self.boq.pk)

        # Invalid query parameters return 400
        bad_p = self.client.get(
            f"{reverse('boq-deleted-list')}?projectId=invalid",
            **self.auth_header,
        )
        self.assertEqual(bad_p.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(bad_p.data["success"])

        bad_c = self.client.get(
            f"{reverse('boq-deleted-list')}?clientId=invalid",
            **self.auth_header,
        )
        self.assertEqual(bad_c.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(bad_c.data["success"])

    def test_boq_restore_active_boq_returns_400(self):
        """Restoring an already-active BOQ returns HTTP 400."""
        self.assertFalse(self.boq.is_deleted)
        resp = self.client.post(
            reverse("boq-restore", kwargs={"boq_id": self.boq.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("Cannot restore an active BOQ.", resp.data["errors"]["non_field_errors"])

    def test_boq_restore_deleted_parent_project_returns_400(self):
        """Restoring a BOQ whose parent project is soft-deleted returns HTTP 400."""
        soft_delete_boq(user=self.admin, boq=self.boq, request=None)
        soft_delete_project(user=self.admin, project=self.project, request=None)

        resp = self.client.post(
            reverse("boq-restore", kwargs={"boq_id": self.boq.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn(
            "BOQ cannot be restored while its project is deleted.",
            resp.data["errors"]["non_field_errors"],
        )
        self.boq.refresh_from_db()
        self.assertTrue(self.boq.is_deleted)

    def test_boq_restore_success_and_audit(self):
        """Restoring a soft-deleted BOQ clears deletion metadata and writes an UPDATE audit log."""
        soft_delete_boq(user=self.admin, boq=self.boq, request=None)
        self.boq.refresh_from_db()
        self.assertTrue(self.boq.is_deleted)
        self.assertIsNotNone(self.boq.deleted_at)
        self.assertEqual(self.boq.deleted_by, self.admin)

        resp = self.client.post(
            reverse("boq-restore", kwargs={"boq_id": self.boq.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertFalse(resp.data["data"]["isDeleted"])
        self.assertIsNone(resp.data["data"]["deletedAt"])
        self.assertIsNone(resp.data["data"]["deletedBy"])

        self.boq.refresh_from_db()
        self.assertFalse(self.boq.is_deleted)
        self.assertIsNone(self.boq.deleted_at)
        self.assertIsNone(self.boq.deleted_by)

        latest_log = (
            AuditLog.objects.filter(entity_type="BOQ", entity_id=str(self.boq.pk))
            .order_by("-id")
            .first()
        )
        self.assertIsNotNone(latest_log)
        self.assertEqual(latest_log.action, AuditAction.UPDATE)
        self.assertTrue(latest_log.old_value.get("is_deleted"))
        self.assertFalse(latest_log.new_value.get("is_deleted"))

    def test_boq_restore_preserves_individually_deleted_child_records(self):
        """Restoring a BOQ does not accidentally un-delete child records that were soft-deleted individually."""
        item1 = self._create_item(quantity=Decimal("10.00"))
        item2 = self._create_item(quantity=Decimal("5.00"))

        # Soft delete item1 individually
        soft_delete_boq_item(user=self.admin, item=item1, request=None)
        item1.refresh_from_db()
        self.assertTrue(item1.is_deleted)
        self.assertFalse(item2.is_deleted)

        # Soft delete the entire BOQ
        soft_delete_boq(user=self.admin, boq=self.boq, request=None)

        # Restore the BOQ
        restore_resp = self.client.post(
            reverse("boq-restore", kwargs={"boq_id": self.boq.pk}),
            **self.auth_header,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_200_OK)

        # item1 must remain soft-deleted
        item1.refresh_from_db()
        self.assertTrue(item1.is_deleted)

        # item2 must remain active
        item2.refresh_from_db()
        self.assertFalse(item2.is_deleted)

        # Detail endpoint response contains only item2
        detail_resp = self.client.get(
            reverse("boq-detail", kwargs={"boq_id": self.boq.pk}),
            **self.auth_header,
        )
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        item_ids = [it["id"] for it in detail_resp.data["data"]["items"]]
        self.assertIn(item2.pk, item_ids)
        self.assertNotIn(item1.pk, item_ids)

    def test_boq_permanent_delete_active_boq_returns_400(self):
        """Permanently deleting an active BOQ returns HTTP 400."""
        self.assertFalse(self.boq.is_deleted)
        resp = self.client.delete(
            reverse("boq-permanent-delete", kwargs={"boq_id": self.boq.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn(
            "Cannot permanently delete an active BOQ. Move it to the Recycle Bin first.",
            resp.data["errors"]["non_field_errors"],
        )
        self.assertTrue(BOQ.objects.filter(pk=self.boq.pk).exists())

    def test_boq_permanent_delete_referenced_by_quotation_line_item_returns_400(self):
        """Permanent deletion is blocked with HTTP 400 when a quotation line item references any BOQ item."""
        from apps.quotations.models import QuotationLineItem
        from apps.quotations.services import (
            add_boq_line_item,
            create_quotation,
            create_quotation_version,
            soft_delete_quotation,
        )

        item = self._create_item()
        quote = create_quotation(
            user=self.admin,
            project=self.project,
            title="Quotation Referencing BOQ",
            tax_rate=Decimal("18.00"),
        )
        version = create_quotation_version(
            user=self.admin,
            quotation=quote,
            revision_notes="v1",
        )
        line_item = add_boq_line_item(
            user=self.admin,
            version=version,
            boq_item_id=item.pk,
        )
        self.assertEqual(line_item.boq_item_id, item.pk)

        # Soft-delete the BOQ
        soft_delete_boq(user=self.admin, boq=self.boq, request=None)

        # Attempt permanent delete while active quotation references it
        resp = self.client.delete(
            reverse("boq-permanent-delete", kwargs={"boq_id": self.boq.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn(
            "Cannot permanently delete BOQ. One or more items are referenced in quotations.",
            resp.data["errors"]["non_field_errors"],
        )

        # Verify all records still exist
        self.assertTrue(BOQ.all_objects.filter(pk=self.boq.pk).exists())
        self.assertTrue(BOQFloorArea.all_objects.filter(pk=self.floor_area.pk).exists())
        self.assertTrue(BOQCategory.all_objects.filter(pk=self.category.pk).exists())
        self.assertTrue(BOQItem.all_objects.filter(pk=item.pk).exists())
        self.assertTrue(QuotationLineItem.objects.filter(pk=line_item.pk).exists())

        # Soft-delete quotation as well and verify permanent deletion remains blocked
        soft_delete_quotation(user=self.admin, quotation=quote)
        quote.refresh_from_db()
        self.assertTrue(quote.is_deleted)

        resp2 = self.client.delete(
            reverse("boq-permanent-delete", kwargs={"boq_id": self.boq.pk}),
            **self.auth_header,
        )
        self.assertEqual(resp2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp2.data["success"])
        self.assertTrue(BOQ.all_objects.filter(pk=self.boq.pk).exists())

    def test_boq_permanent_delete_success_and_hierarchy_removal(self):
        """Permanent deletion of eligible soft-deleted BOQ purges the full hierarchy atomically."""
        boq = create_boq(user=self.admin, project=self.project, request=None)
        floor = create_floor_area(
            user=self.admin,
            boq=boq,
            name="Roof Floor",
            request=None,
        )
        cat = create_category(
            user=self.admin,
            floor_area=floor,
            name="Waterproofing",
            request=None,
        )
        item = create_boq_item(
            user=self.admin,
            category=cat,
            material=self.material,
            quantity=Decimal("3.00"),
            unit="bag",
            rate=Decimal("363.00"),
            request=None,
        )
        boq_id = boq.pk
        floor_id = floor.pk
        cat_id = cat.pk
        item_id = item.pk

        # Soft delete the BOQ
        soft_delete_boq(user=self.admin, boq=boq, request=None)

        # Permanently delete the BOQ
        resp = self.client.delete(
            reverse("boq-permanent-delete", kwargs={"boq_id": boq_id}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])

        # Entire hierarchy must be purged from DB
        self.assertFalse(BOQ.all_objects.filter(pk=boq_id).exists())
        self.assertFalse(BOQFloorArea.all_objects.filter(pk=floor_id).exists())
        self.assertFalse(BOQCategory.all_objects.filter(pk=cat_id).exists())
        self.assertFalse(BOQItem.all_objects.filter(pk=item_id).exists())

        # Audit log persists with permanent_deleted=True
        audit_entry = (
            AuditLog.objects.filter(entity_type="BOQ", entity_id=str(boq_id))
            .order_by("-id")
            .first()
        )
        self.assertIsNotNone(audit_entry)
        self.assertEqual(audit_entry.action, AuditAction.DELETE)
        self.assertTrue(audit_entry.old_value.get("permanent_deleted"))

        # Material master record remains intact
        self.assertTrue(Material.objects.filter(pk=self.material.pk).exists())

        # Parent project remains intact
        self.assertTrue(self.project.__class__.objects.filter(pk=self.project.pk).exists())

        # Other BOQ hierarchies remain completely intact
        self.assertTrue(BOQ.all_objects.filter(pk=self.boq.pk).exists())
        self.assertTrue(BOQFloorArea.all_objects.filter(pk=self.floor_area.pk).exists())
        self.assertTrue(BOQCategory.all_objects.filter(pk=self.category.pk).exists())

    def test_normal_boq_selectors_and_totals_exclude_deleted(self):
        """Active selectors, totals, and endpoints strictly exclude soft-deleted BOQs."""
        from apps.boq.selectors import list_boqs

        self._create_item(quantity=Decimal("4.00"), rate=Decimal("100.00"))
        self.assertEqual(get_boq_total(self.boq.pk, user=self.admin), Decimal("400.00"))

        soft_delete_boq(user=self.admin, boq=self.boq, request=None)

        # Active list_boqs excludes soft-deleted BOQ
        active_boqs = list(list_boqs(project_id=self.project.pk, user=self.admin))
        self.assertNotIn(self.boq, active_boqs)

        # API list endpoint excludes soft-deleted BOQ
        list_resp = self.client.get(
            reverse("project-boq-list-create", kwargs={"project_id": self.project.pk}),
            **self.auth_header,
        )
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        boq_ids = [b["id"] for b in list_resp.data["data"]]
        self.assertNotIn(self.boq.pk, boq_ids)

        # Detail endpoint returns 404
        detail_resp = self.client.get(
            reverse("boq-detail", kwargs={"boq_id": self.boq.pk}),
            **self.auth_header,
        )
        self.assertEqual(detail_resp.status_code, status.HTTP_404_NOT_FOUND)

        # Active total selector returns Decimal("0.00")
        self.assertEqual(get_boq_total(self.boq.pk, user=self.admin), Decimal("0.00"))

    def test_boq_lifecycle_not_found_returns_404(self):
        """Non-existent BOQ IDs return HTTP 404 for restore, permanent-delete, and detail."""
        restore_resp = self.client.post(
            reverse("boq-restore", kwargs={"boq_id": 999999}),
            **self.auth_header,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(restore_resp.data["success"])

        perm_resp = self.client.delete(
            reverse("boq-permanent-delete", kwargs={"boq_id": 999999}),
            **self.auth_header,
        )
        self.assertEqual(perm_resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(perm_resp.data["success"])

        detail_resp = self.client.get(
            reverse("boq-detail", kwargs={"boq_id": 999999}),
            **self.auth_header,
        )
        self.assertEqual(detail_resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(detail_resp.data["success"])

    def test_boq_create_empty_items_compatibility(self):
        """Verify empty BOQ creation works with snake_case and camelCase project IDs."""
        # snake_case project_id
        resp1 = self.client.post(
            reverse("boq-list-create"),
            {"project_id": self.project.pk},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(resp1.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp1.data["success"])
        self.assertEqual(resp1.data["data"]["items"], [])
        self.assertEqual(resp1.data["data"]["total"], "0.00")
        self.assertEqual(resp1.data["data"]["grandTotal"], 0.0)

        # camelCase projectId with empty items list
        resp2 = self.client.post(
            reverse("boq-list-create"),
            {"projectId": self.project.pk, "items": []},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(resp2.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp2.data["success"])
        self.assertEqual(resp2.data["data"]["items"], [])

    def test_boq_create_with_nested_takeoff_items_success(self):
        """Verify full nested takeoff items across multiple rooms and categories are persisted atomically."""
        material_sub = self.material.subcategory
        material2 = create_material(
            user=self.admin,
            validated_data={
                "subcategory": material_sub,
                "name": "Vitrified Tiles",
                "unit": "sqft",
                "rate": Decimal("150.00"),
                "supplier": "Kajaria",
            },
            request=None,
        )

        boq_count = BOQ.all_objects.count()
        floor_count = BOQFloorArea.all_objects.count()
        cat_count = BOQCategory.all_objects.count()
        item_count = BOQItem.all_objects.count()

        payload = {
            "projectId": self.project.pk,
            "title": "Villa Construction Takeoff",
            "projectType": "residential",
            "takeoffSnapshot": {"buildingSummary": {"builtUpArea": 2500}},
            "items": [
                {
                    "materialId": self.material.pk,
                    "quantity": "20.00",
                    "unit": "bag",
                    "rate": "363.00",
                    "room": "Ground Floor",
                    "categoryName": "Civil",
                },
                {
                    "materialId": material2.pk,
                    "quantity": "10.00",
                    "unit": "sqft",
                    "rate": "150.00",
                    "room": "Ground Floor",
                    "categoryName": "Civil",
                },
                {
                    "materialId": material2.pk,
                    "quantity": "15.00",
                    "unit": "sqft",
                    "rate": "150.00",
                    "room": "First Floor",
                    "categoryName": "Finishes",
                },
            ],
        }

        response = self.client.post(
            reverse("boq-list-create"),
            payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["success"])

        data = response.data["data"]
        # Exactly 1 new BOQ, 2 distinct floor areas, 2 distinct categories, 3 items
        self.assertEqual(BOQ.all_objects.count(), boq_count + 1)
        self.assertEqual(BOQFloorArea.all_objects.count(), floor_count + 2)
        self.assertEqual(BOQCategory.all_objects.count(), cat_count + 2)
        self.assertEqual(BOQItem.all_objects.count(), item_count + 3)

        # Expected totals: (20 * 363.00) + (10 * 150.00) + (15 * 150.00) = 7260 + 1500 + 2250 = 11010.00
        self.assertEqual(data["total"], "11010.00")
        self.assertEqual(data["grandTotal"], 11010.0)
        self.assertEqual(len(data["items"]), 3)

        # Verify child item fields and relationships
        first_item = data["items"][0]
        self.assertEqual(first_item["room"], "Ground Floor")
        self.assertEqual(first_item["categoryName"], "Civil")
        self.assertEqual(first_item["materialId"], self.material.pk)
        self.assertEqual(first_item["quantity"], "20.00")
        self.assertEqual(first_item["unit"], "bag")
        self.assertEqual(first_item["rate"], "363.00")
        self.assertEqual(first_item["amount"], "7260.00")
        self.assertEqual(first_item["total"], "7260.00")

        second_item = data["items"][1]
        self.assertEqual(second_item["room"], "Ground Floor")
        self.assertEqual(second_item["categoryName"], "Civil")
        self.assertEqual(second_item["materialId"], material2.pk)
        self.assertEqual(second_item["amount"], "1500.00")

        third_item = data["items"][2]
        self.assertEqual(third_item["room"], "First Floor")
        self.assertEqual(third_item["categoryName"], "Finishes")
        self.assertEqual(third_item["materialId"], material2.pk)
        self.assertEqual(third_item["amount"], "2250.00")

    def test_boq_create_nested_invalid_material_rolls_back_entirely(self):
        """Invalid material ID in nested items must fail with 400 and write zero records."""
        boq_count = BOQ.all_objects.count()
        floor_count = BOQFloorArea.all_objects.count()
        cat_count = BOQCategory.all_objects.count()
        item_count = BOQItem.all_objects.count()
        audit_count = AuditLog.objects.count()

        payload = {
            "projectId": self.project.pk,
            "items": [
                {
                    "materialId": self.material.pk,
                    "quantity": "10.00",
                    "unit": "bag",
                    "rate": "363.00",
                },
                {
                    "materialId": 999999,
                    "quantity": "5.00",
                    "unit": "bag",
                    "rate": "363.00",
                },
            ],
        }

        response = self.client.post(
            reverse("boq-list-create"),
            payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])

        # Strict rollback verification: record counts must be completely unchanged
        self.assertEqual(BOQ.all_objects.count(), boq_count)
        self.assertEqual(BOQFloorArea.all_objects.count(), floor_count)
        self.assertEqual(BOQCategory.all_objects.count(), cat_count)
        self.assertEqual(BOQItem.all_objects.count(), item_count)
        self.assertEqual(AuditLog.objects.count(), audit_count)

    def test_boq_create_nested_soft_deleted_material_rejected_with_rollback(self):
        """Soft-deleted material in nested items must be rejected with 400 and write zero records."""
        material_sub = self.material.subcategory
        deleted_material = create_material(
            user=self.admin,
            validated_data={
                "subcategory": material_sub,
                "name": "Deleted Material",
                "unit": "kg",
                "rate": Decimal("50.00"),
            },
            request=None,
        )
        deleted_material.is_deleted = True
        deleted_material.save(update_fields=["is_deleted"])

        boq_count = BOQ.all_objects.count()
        floor_count = BOQFloorArea.all_objects.count()
        cat_count = BOQCategory.all_objects.count()
        item_count = BOQItem.all_objects.count()

        payload = {
            "projectId": self.project.pk,
            "items": [
                {
                    "materialId": deleted_material.pk,
                    "quantity": "10.00",
                    "unit": "kg",
                },
            ],
        }

        response = self.client.post(
            reverse("boq-list-create"),
            payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])

        # No records written
        self.assertEqual(BOQ.all_objects.count(), boq_count)
        self.assertEqual(BOQFloorArea.all_objects.count(), floor_count)
        self.assertEqual(BOQCategory.all_objects.count(), cat_count)
        self.assertEqual(BOQItem.all_objects.count(), item_count)

    def test_boq_create_nested_invalid_quantity_or_rate_rejected(self):
        """Non-positive quantities and negative rates are rejected with zero database writes."""
        boq_count = BOQ.all_objects.count()

        # Zero quantity
        resp_zero_qty = self.client.post(
            reverse("boq-list-create"),
            {
                "projectId": self.project.pk,
                "items": [{"materialId": self.material.pk, "quantity": "0.00"}],
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(resp_zero_qty.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(BOQ.all_objects.count(), boq_count)

        # Negative quantity
        resp_neg_qty = self.client.post(
            reverse("boq-list-create"),
            {
                "projectId": self.project.pk,
                "items": [{"materialId": self.material.pk, "quantity": "-5.00"}],
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(resp_neg_qty.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(BOQ.all_objects.count(), boq_count)

        # Negative rate
        resp_neg_rate = self.client.post(
            reverse("boq-list-create"),
            {
                "projectId": self.project.pk,
                "items": [
                    {
                        "materialId": self.material.pk,
                        "quantity": "5.00",
                        "rate": "-10.00",
                    }
                ],
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(resp_neg_rate.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(BOQ.all_objects.count(), boq_count)

    def test_boq_create_nested_default_rate_and_unit(self):
        """When rate or unit are omitted, they default to material.rate and material.unit."""
        payload = {
            "projectId": self.project.pk,
            "items": [
                {
                    "materialId": self.material.pk,
                    "quantity": "5.00",
                },
            ],
        }
        response = self.client.post(
            reverse("boq-list-create"),
            payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        item_data = response.data["data"]["items"][0]
        self.assertEqual(item_data["unit"], self.material.unit)
        self.assertEqual(item_data["rate"], f"{self.material.rate:.2f}")
        expected_amount = f"{Decimal('5.00') * self.material.rate:.2f}"
        self.assertEqual(item_data["amount"], expected_amount)

    def test_project_boq_endpoint_with_nested_items(self):
        """Project-scoped BOQ creation endpoint /api/projects/<id>/boq/ also supports nested items."""
        payload = {
            "items": [
                {
                    "materialId": self.material.pk,
                    "quantity": "8.00",
                    "unit": "bag",
                    "rate": "363.00",
                    "room": "Basement",
                    "categoryName": "Structural",
                },
            ],
        }
        response = self.client.post(
            reverse("project-boq-list-create", kwargs={"project_id": self.project.pk}),
            payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(response.data["data"]["items"]), 1)
        self.assertEqual(response.data["data"]["items"][0]["room"], "Basement")
        self.assertEqual(response.data["data"]["items"][0]["categoryName"], "Structural")

    def test_create_boq_with_manual_rate_override_on_material(self):
        """When user enters a manual rate for a library material, manual rate is preserved and used for calculations."""
        payload = {
            "items": [
                {
                    "materialId": self.material.pk,
                    "quantity": "15.00",
                    "unit": "bag",
                    "rate": "450.00",
                    "room": "Living Room",
                    "categoryName": "Civil",
                },
            ],
        }
        response = self.client.post(
            reverse("project-boq-list-create", kwargs={"project_id": self.project.pk}),
            payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        boq_data = response.data["data"]
        item_data = boq_data["items"][0]

        # Verify rate matches manual rate, not library rate (363.00)
        self.assertEqual(item_data["rate"], "450.00")
        # Amount = Quantity * Rate = 15.00 * 450.00 = 6750.00
        self.assertEqual(item_data["amount"], "6750.00")

        # Verify persistence after reopening
        boq_id = boq_data["id"]
        detail_response = self.client.get(
            reverse("boq-detail", kwargs={"boq_id": boq_id}),
            **self.auth_header,
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        detail_item = detail_response.data["data"]["items"][0]
        self.assertEqual(detail_item["rate"], "450.00")
        self.assertEqual(detail_item["amount"], "6750.00")

    def test_create_boq_item_amount_recalculates_when_quantity_changes(self):
        """When quantity changes, amount recalculates using quantity * rate."""
        payload = {
            "items": [
                {
                    "materialId": self.material.pk,
                    "quantity": "20.00",
                    "unit": "bag",
                    "rate": "500.00",
                    "room": "Master Bedroom",
                    "categoryName": "Civil",
                },
            ],
        }
        response = self.client.post(
            reverse("project-boq-list-create", kwargs={"project_id": self.project.pk}),
            payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        item_data = response.data["data"]["items"][0]
        # Amount = 20.00 * 500.00 = 10000.00
        self.assertEqual(item_data["amount"], "10000.00")

    def test_create_boq_rejects_negative_rate(self):
        """Negative manual rate is rejected with 400 Bad Request."""
        payload = {
            "items": [
                {
                    "materialId": self.material.pk,
                    "quantity": "10.00",
                    "unit": "bag",
                    "rate": "-100.00",
                },
            ],
        }
        response = self.client.post(
            reverse("project-boq-list-create", kwargs={"project_id": self.project.pk}),
            payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_boq_rejects_zero_or_negative_quantity(self):
        """Zero or negative quantity is rejected with 400 Bad Request."""
        payload = {
            "items": [
                {
                    "materialId": self.material.pk,
                    "quantity": "0.00",
                    "unit": "bag",
                    "rate": "350.00",
                },
            ],
        }
        response = self.client.post(
            reverse("project-boq-list-create", kwargs={"project_id": self.project.pk}),
            payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_update_boq_item_rate_recalculates_amount_and_total(self):
        """Updating item rate via PATCH recalculates item amount and overall BOQ total."""
        item = self._create_item(quantity=Decimal("10.00"), rate=Decimal("100.00"))
        # Initial amount: 10 * 100 = 1000.00
        self.assertEqual(item.amount, Decimal("1000.00"))

        patch_response = self.client.patch(
            reverse("boq-item-detail", kwargs={"item_id": item.pk}),
            {"rate": "150.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_response.data["data"]["rate"], "150.00")
        # Recalculated amount: 10 * 150 = 1500.00
        self.assertEqual(patch_response.data["data"]["amount"], "1500.00")

        # Verify BOQ total includes the updated amount
        total = get_boq_total(self.boq, user=self.admin)
        self.assertEqual(total, Decimal("1500.00"))


class BoqAdminPermissionMatrixTests(APITestCase):
    """M5 Category B HTTP Admin permission matrix tests across all 13 BOQ routes."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.boq.m5@boq.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_empty = User.objects.create_superuser(
            email="empty.boq.m5@boq.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.admin_view = User.objects.create_superuser(
            email="view.boq.m5@boq.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"boq.view": True},
        )
        self.admin_create = User.objects.create_superuser(
            email="create.boq.m5@boq.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"boq.create": True},
        )
        self.admin_update = User.objects.create_superuser(
            email="update.boq.m5@boq.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"boq.update": True},
        )
        self.admin_delete = User.objects.create_superuser(
            email="delete.boq.m5@boq.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"boq.delete": True},
        )
        self.admin_restore = User.objects.create_superuser(
            email="restore.boq.m5@boq.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"boq.restore": True},
        )
        self.admin_unrelated = User.objects.create_superuser(
            email="projview.boq.m5@boq.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"projects.view": True},
        )
        self.client_record = create_client(user=self.founder, validated_data={"name": "BOQ M5 Client"}, request=None)
        self.client_user = User.objects.create_user(
            email="client.boq.m5@boq.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
        )
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.client_record, "name": "BOQ M5 Project", "status": ProjectStatus.PLANNING},
            request=None,
        )
        self.project_for_create = create_project(
            user=self.founder,
            validated_data={"client": self.client_record, "name": "BOQ M5 Create Project", "status": ProjectStatus.PLANNING},
            request=None,
        )
        self.boq = create_boq(user=self.founder, project=self.project, request=None)
        self.deleted_boq = create_boq(user=self.founder, project=self.project_for_create, request=None)
        soft_delete_boq(user=self.founder, boq=self.deleted_boq, request=None)

        self.floor = create_floor_area(user=self.founder, boq=self.boq, name="First Floor", request=None)
        self.category = create_category(user=self.founder, floor_area=self.floor, name="Flooring", request=None)

        mat_cat = create_material_category(user=self.founder, name="BOQ M5 MatCat", request=None)
        mat_sub = create_subcategory(user=self.founder, category=mat_cat, name="BOQ M5 MatSub", request=None)
        self.material = create_material(
            user=self.founder,
            validated_data={"subcategory": mat_sub, "name": "Italian Marble", "unit": "sqft", "rate": Decimal("500.00")},
            request=None,
        )
        self.item = create_boq_item(
            user=self.founder,
            category=self.category,
            material=self.material,
            quantity=Decimal("10.00"),
            unit="sqft",
            rate=Decimal("500.00"),
            request=None,
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_boq_top_level_and_project_routes_matrix(self):
        proj_floors_url = reverse("project-boq-floor-list", kwargs={"project_id": self.project.pk})
        proj_boq_url = reverse("project-boq-list-create", kwargs={"project_id": self.project.pk})
        list_url = reverse("boq-list-create")
        deleted_url = reverse("boq-deleted-list")
        detail_url = reverse("boq-detail", kwargs={"boq_id": self.boq.pk})
        restore_url = reverse("boq-restore", kwargs={"boq_id": self.deleted_boq.pk})
        perm_url = reverse("boq-permanent-delete", kwargs={"boq_id": self.deleted_boq.pk})

        # Unauthenticated
        for method, url in (
            ("get", proj_floors_url),
            ("get", proj_boq_url),
            ("post", proj_boq_url),
            ("get", list_url),
            ("post", list_url),
            ("get", deleted_url),
            ("get", detail_url),
            ("delete", detail_url),
            ("post", restore_url),
            ("delete", perm_url),
        ):
            self.assertEqual(getattr(self.client, method)(url).status_code, status.HTTP_401_UNAUTHORIZED)

        # GET reads: boq.view succeeds; create/update/delete/restore/unrelated/empty/client -> 403
        for url in (proj_floors_url, proj_boq_url, list_url, detail_url):
            self.assertEqual(self.client.get(url, **self._auth(self.admin_view)).status_code, status.HTTP_200_OK)
            for denied in (
                self.admin_empty,
                self.admin_create,
                self.admin_update,
                self.admin_delete,
                self.admin_restore,
                self.admin_unrelated,
                self.client_user,
            ):
                self.assertEqual(self.client.get(url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # POST create: boq.create succeeds; view/update/delete/empty/client -> 403
        for denied in (self.admin_empty, self.admin_view, self.admin_update, self.admin_delete, self.admin_unrelated, self.client_user):
            self.assertEqual(self.client.post(proj_boq_url, {}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(
                self.client.post(list_url, {"project_id": self.project.pk}, format="json", **self._auth(denied)).status_code,
                status.HTTP_403_FORBIDDEN,
            )

        res_proj_create = self.client.post(proj_boq_url, {}, format="json", **self._auth(self.admin_create))
        self.assertEqual(res_proj_create.status_code, status.HTTP_201_CREATED)
        res_top_create = self.client.post(
            list_url,
            {"project_id": self.project_for_create.pk},
            format="json",
            **self._auth(self.admin_create),
        )
        self.assertEqual(res_top_create.status_code, status.HTTP_201_CREATED)
        created_boq_id = res_top_create.data["data"]["id"]

        # GET /api/boq/deleted/: OR-rule (boq.restore OR boq.delete); view/create/unrelated/empty/client -> 403
        self.assertEqual(self.client.get(deleted_url, **self._auth(self.admin_restore)).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(deleted_url, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)
        for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_unrelated, self.client_user):
            self.assertEqual(self.client.get(deleted_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # DELETE /api/boq/<id>/: boq.delete-only succeeds; view/update/restore/empty/client -> 403
        created_detail_url = reverse("boq-detail", kwargs={"boq_id": created_boq_id})
        for denied in (self.admin_empty, self.admin_view, self.admin_update, self.admin_restore, self.client_user):
            self.assertEqual(self.client.delete(created_detail_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(created_detail_url, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)

        # POST /api/boq/<id>/restore/: boq.restore-only succeeds; delete/view/empty/client -> 403
        created_restore_url = reverse("boq-restore", kwargs={"boq_id": created_boq_id})
        for denied in (self.admin_empty, self.admin_view, self.admin_delete, self.client_user):
            self.assertEqual(self.client.post(created_restore_url, {}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(created_restore_url, {}, format="json", **self._auth(self.admin_restore)).status_code, status.HTTP_200_OK)

        # DELETE /api/boq/<id>/permanent/: Founder-only
        for denied in (self.admin_empty, self.admin_delete, self.admin_restore, self.client_user):
            self.assertEqual(self.client.delete(perm_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(perm_url, **self._auth(self.founder)).status_code, status.HTTP_200_OK)

    def test_boq_nested_floor_category_item_routes_matrix(self):
        floor_list_url = reverse("boq-floor-list-create", kwargs={"boq_id": self.boq.pk})
        floor_detail_url = reverse("boq-floor-detail", kwargs={"floor_id": self.floor.pk})
        cat_list_url = reverse("boq-category-list-create", kwargs={"floor_id": self.floor.pk})
        cat_detail_url = reverse("boq-category-detail", kwargs={"category_id": self.category.pk})
        item_list_url = reverse("boq-item-list-create", kwargs={"category_id": self.category.pk})
        item_detail_url = reverse("boq-item-detail", kwargs={"item_id": self.item.pk})

        # Unauthenticated
        for method, url in (
            ("get", floor_list_url),
            ("post", floor_list_url),
            ("get", floor_detail_url),
            ("patch", floor_detail_url),
            ("delete", floor_detail_url),
            ("get", cat_list_url),
            ("post", cat_list_url),
            ("get", cat_detail_url),
            ("patch", cat_detail_url),
            ("delete", cat_detail_url),
            ("get", item_list_url),
            ("post", item_list_url),
            ("get", item_detail_url),
            ("patch", item_detail_url),
            ("delete", item_detail_url),
        ):
            self.assertEqual(getattr(self.client, method)(url).status_code, status.HTTP_401_UNAUTHORIZED)

        # GET across all 6 nested routes
        for url in (floor_list_url, floor_detail_url, cat_list_url, cat_detail_url, item_list_url, item_detail_url):
            self.assertEqual(self.client.get(url, **self._auth(self.admin_view)).status_code, status.HTTP_200_OK)
            for denied in (self.admin_empty, self.admin_create, self.admin_update, self.admin_delete, self.admin_unrelated, self.client_user):
                self.assertEqual(self.client.get(url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # POST floor, category, item with boq.create only; denied with view/update/delete/empty/client
        post_cases = [
            (floor_list_url, {"name": "Second Floor"}),
            (cat_list_url, {"name": "Electrical"}),
            (item_list_url, {"material_id": self.material.pk, "quantity": "5.00", "unit": "sqft", "rate": "450.00"}),
        ]
        created_ids = []
        for url, payload in post_cases:
            for denied in (self.admin_empty, self.admin_view, self.admin_update, self.admin_delete, self.client_user):
                self.assertEqual(self.client.post(url, payload, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            res = self.client.post(url, payload, format="json", **self._auth(self.admin_create))
            self.assertEqual(res.status_code, status.HTTP_201_CREATED)
            created_ids.append(res.data["data"]["id"])

        created_floor_id, created_cat_id, created_item_id = created_ids
        patch_delete_cases = [
            (reverse("boq-floor-detail", kwargs={"floor_id": created_floor_id}), {"name": "Second Floor Updated"}),
            (reverse("boq-category-detail", kwargs={"category_id": created_cat_id}), {"name": "Electrical Updated"}),
            (reverse("boq-item-detail", kwargs={"item_id": created_item_id}), {"rate": "475.00"}),
        ]
        for detail_url, patch_payload in patch_delete_cases:
            # PATCH requires boq.update (succeeds without boq.view)
            for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_delete, self.client_user):
                self.assertEqual(self.client.patch(detail_url, patch_payload, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.patch(detail_url, patch_payload, format="json", **self._auth(self.admin_update)).status_code, status.HTTP_200_OK)

            # DELETE requires boq.delete (succeeds without boq.view)
            for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_update, self.client_user):
                self.assertEqual(self.client.delete(detail_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.delete(detail_url, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)


class BoqLifecycleL1RegressionTests(APITestCase):
    """L1 regression coverage for deleted-parent BOQ filtering, InvalidParentError handling, and list filter validation."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="l1-founder@boq.test",
            password="test-l1-password",
            role=UserRole.FOUNDER,
        )
        self.token = Token.objects.create(user=self.founder)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

        self.client_one = create_client(
            user=self.founder,
            validated_data={"name": "L1 Client One"},
            request=None,
        )
        self.client_two = create_client(
            user=self.founder,
            validated_data={"name": "L1 Client Two"},
            request=None,
        )
        self.project_one = create_project(
            user=self.founder,
            validated_data={
                "client": self.client_one,
                "name": "L1 Project One",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )
        self.project_two = create_project(
            user=self.founder,
            validated_data={
                "client": self.client_two,
                "name": "L1 Project Two",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )

        self.boq_one = create_boq(user=self.founder, project=self.project_one, request=None)
        self.boq_two = create_boq(user=self.founder, project=self.project_two, request=None)

        self.floor_one = create_floor_area(
            user=self.founder,
            boq=self.boq_one,
            name="Ground Floor",
            request=None,
        )
        self.category_one = create_category(
            user=self.founder,
            floor_area=self.floor_one,
            name="Masonry",
            request=None,
        )

    def test_boq_list_and_detail_exclude_soft_deleted_project(self):
        from apps.boq.selectors import get_active_boq, list_boqs

        soft_delete_project(user=self.founder, project=self.project_one, request=None)

        # Direct selectors fail closed for BOQ under soft-deleted project
        active_ids = list(list_boqs(user=self.founder).values_list("id", flat=True))
        self.assertNotIn(self.boq_one.pk, active_ids)
        self.assertIn(self.boq_two.pk, active_ids)
        self.assertIsNone(get_active_boq(self.boq_one.pk, user=self.founder))

        # GET /api/boq/ and /api/boq/?project_id=... exclude deleted project's BOQ
        list_resp = self.client.get(reverse("boq-list-create"), **self.auth_header)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        returned_ids = [item["id"] for item in list_resp.data["data"]]
        self.assertNotIn(self.boq_one.pk, returned_ids)
        self.assertIn(self.boq_two.pk, returned_ids)

        filtered_resp = self.client.get(
            f"{reverse('boq-list-create')}?project_id={self.project_one.pk}",
            **self.auth_header,
        )
        self.assertEqual(filtered_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(filtered_resp.data["data"], [])

        # Detail GET and DELETE return 404 for BOQ whose project is soft-deleted
        detail_url = reverse("boq-detail", kwargs={"boq_id": self.boq_one.pk})
        self.assertEqual(self.client.get(detail_url, **self.auth_header).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.delete(detail_url, **self.auth_header).status_code, status.HTTP_404_NOT_FOUND)

    def test_floor_area_and_category_detail_and_lists_exclude_deleted_parents(self):
        from apps.boq.selectors import (
            get_active_category,
            get_active_floor_area,
            list_categories,
            list_floor_areas,
        )

        # Create a sibling hierarchy under project_two so we test floor deletion independently
        floor_two = create_floor_area(
            user=self.founder,
            boq=self.boq_two,
            name="First Floor",
            request=None,
        )
        cat_two = create_category(
            user=self.founder,
            floor_area=floor_two,
            name="Flooring",
            request=None,
        )

        # 1) Delete parent BOQ (boq_one) -> floor_one & category_one become inaccessible (404, no 500)
        soft_delete_boq(user=self.founder, boq=self.boq_one, request=None)

        self.assertNotIn(self.floor_one.pk, list(list_floor_areas(user=self.founder).values_list("id", flat=True)))
        self.assertIsNone(get_active_floor_area(self.floor_one.pk, user=self.founder))
        self.assertEqual(list_categories(floor_area_id=self.floor_one.pk, user=self.founder).count(), 0)
        self.assertIsNone(get_active_category(self.category_one.pk, user=self.founder))

        floor_detail_url = reverse("boq-floor-detail", kwargs={"floor_id": self.floor_one.pk})
        cat_list_url = reverse("boq-category-list-create", kwargs={"floor_id": self.floor_one.pk})
        cat_detail_url = reverse("boq-category-detail", kwargs={"category_id": self.category_one.pk})

        self.assertEqual(self.client.get(floor_detail_url, **self.auth_header).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.patch(floor_detail_url, {"name": "Renamed Floor"}, format="json", **self.auth_header).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(self.client.get(cat_list_url, **self.auth_header).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.get(cat_detail_url, **self.auth_header).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.patch(cat_detail_url, {"name": "Renamed Cat"}, format="json", **self.auth_header).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # 2) Delete parent floor area (floor_two) -> cat_two & nested list become inaccessible (404)
        from apps.boq.services import soft_delete_floor_area

        soft_delete_floor_area(user=self.founder, floor_area=floor_two, request=None)
        self.assertEqual(list_categories(floor_area_id=floor_two.pk, user=self.founder).count(), 0)
        self.assertIsNone(get_active_category(cat_two.pk, user=self.founder))

        cat_two_list_url = reverse("boq-category-list-create", kwargs={"floor_id": floor_two.pk})
        cat_two_detail_url = reverse("boq-category-detail", kwargs={"category_id": cat_two.pk})
        self.assertEqual(self.client.get(cat_two_list_url, **self.auth_header).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.get(cat_two_detail_url, **self.auth_header).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.patch(cat_two_detail_url, {"name": "Renamed"}, format="json", **self.auth_header).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # 3) Soft-deleting a Project hides active floor areas & categories directly
        floor_three = create_floor_area(
            user=self.founder,
            boq=self.boq_two,
            name="Terrace",
            request=None,
        )
        cat_three = create_category(
            user=self.founder,
            floor_area=floor_three,
            name="Waterproofing",
            request=None,
        )
        soft_delete_project(user=self.founder, project=self.project_two, request=None)

        self.assertIsNone(get_active_floor_area(floor_three.pk, user=self.founder))
        self.assertIsNone(get_active_category(cat_three.pk, user=self.founder))
        self.assertEqual(list_categories(floor_area_id=floor_three.pk, user=self.founder).count(), 0)
        self.assertEqual(
            self.client.get(reverse("boq-floor-detail", kwargs={"floor_id": floor_three.pk}), **self.auth_header).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(reverse("boq-category-detail", kwargs={"category_id": cat_three.pk}), **self.auth_header).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_patch_floor_and_category_handle_invalid_parent_error_with_400(self):
        """If InvalidParentError reaches detail PATCH handlers (e.g. concurrent parent deletion), return 400 rather than 500."""
        floor_detail_url = reverse("boq-floor-detail", kwargs={"floor_id": self.floor_one.pk})
        cat_detail_url = reverse("boq-category-detail", kwargs={"category_id": self.category_one.pk})

        # Simulate stale floor_one instance after boq_one was deleted concurrently
        soft_delete_boq(user=self.founder, boq=self.boq_one, request=None)
        self.floor_one.boq.refresh_from_db()

        with patch("apps.boq.views.get_active_floor_area", return_value=self.floor_one):
            resp = self.client.patch(
                floor_detail_url,
                {"name": "Concurrent Update"},
                format="json",
                **self.auth_header,
            )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("Cannot create or update under a deleted parent record.", resp.data["errors"]["non_field_errors"])

        # Same defense-in-depth check on BoqCategoryDetailView.patch
        self.category_one.floor_area.boq.refresh_from_db()
        with patch("apps.boq.views.get_active_category", return_value=self.category_one):
            resp_cat = self.client.patch(
                cat_detail_url,
                {"name": "Concurrent Category Update"},
                format="json",
                **self.auth_header,
            )
        self.assertEqual(resp_cat.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp_cat.data["success"])
        self.assertIn("Cannot create or update under a deleted parent record.", resp_cat.data["errors"]["non_field_errors"])

    def test_boq_list_query_parameter_validation_and_valid_filters(self):
        list_url = reverse("boq-list-create")

        # Non-integer project_id / projectId and client_id / clientId must return 400 (not 500)
        for query_key, error_field in (
            ("project_id", "project_id"),
            ("projectId", "project_id"),
            ("client_id", "client_id"),
            ("clientId", "client_id"),
        ):
            resp = self.client.get(f"{list_url}?{query_key}=abc", **self.auth_header)
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertFalse(resp.data["success"])
            self.assertIn(error_field, resp.data["errors"])

        # Valid integer filters (snake_case & camelCase) continue working
        for query_string in (
            f"project_id={self.project_one.pk}",
            f"projectId={self.project_one.pk}",
            f"client_id={self.client_one.pk}",
            f"clientId={self.client_one.pk}",
            f"project_id={self.project_one.pk}&client_id={self.client_one.pk}",
        ):
            resp = self.client.get(f"{list_url}?{query_string}", **self.auth_header)
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertTrue(resp.data["success"])
            ids = [row["id"] for row in resp.data["data"]]
            self.assertEqual(ids, [self.boq_one.pk])


class BoqLifecycleAtomicityL7M1Tests(APITestCase):
    """L7-M1 regression tests proving audit failures roll back BOQ update/soft-delete mutations."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.boq.l7m1@boq.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.client_record = create_client(user=self.founder, validated_data={"name": "BOQ L7 Client"}, request=None)
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.client_record, "name": "BOQ L7 Project", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        self.mat_cat = create_material_category(user=self.founder, name="Tiles L7")
        self.mat_sub = create_subcategory(user=self.founder, category=self.mat_cat, name="Vitrified L7")
        self.material = create_material(
            user=self.founder,
            validated_data={
                "subcategory": self.mat_sub,
                "name": "Marble Slab L7",
                "unit": "sqft",
                "rate": Decimal("120.00"),
            },
        )
        self.boq = create_boq(user=self.founder, project=self.project)
        self.floor = create_floor_area(user=self.founder, boq=self.boq, name="Ground Floor")
        self.category = create_category(user=self.founder, floor_area=self.floor, name="Living Room")
        self.item = create_boq_item(
            user=self.founder,
            category=self.category,
            material=self.material,
            quantity=Decimal("10.00"),
            unit="sqft",
            rate=Decimal("120.00"),
        )

    def test_boq_updates_and_soft_deletes_roll_back_on_audit_failure(self):
        audit_before = AuditLog.objects.count()

        # 1. update_floor_area
        with patch("apps.boq.services.log_update", side_effect=RuntimeError("floor update audit failed")):
            with self.assertRaises(RuntimeError):
                update_floor_area(user=self.founder, floor_area=self.floor, name="Mutated Floor")
        self.floor.refresh_from_db()
        self.assertEqual(self.floor.name, "Ground Floor")

        # 2. update_category
        with patch("apps.boq.services.log_update", side_effect=RuntimeError("category update audit failed")):
            with self.assertRaises(RuntimeError):
                update_category(user=self.founder, category=self.category, name="Mutated Category")
        self.category.refresh_from_db()
        self.assertEqual(self.category.name, "Living Room")

        # 3. update_boq_item
        with patch("apps.boq.services.log_update", side_effect=RuntimeError("item update audit failed")):
            with self.assertRaises(RuntimeError):
                update_boq_item(
                    user=self.founder,
                    item=self.item,
                    validated_data={"quantity": Decimal("50.00"), "rate": Decimal("250.00")},
                )
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, Decimal("10.00"))
        self.assertEqual(self.item.rate, Decimal("120.00"))
        self.assertEqual(self.item.amount, Decimal("1200.00"))

        # 4. soft_delete_boq_item
        with patch("apps.boq.services.log_delete", side_effect=RuntimeError("item delete audit failed")):
            with self.assertRaises(RuntimeError):
                soft_delete_boq_item(user=self.founder, item=self.item)
        self.item.refresh_from_db()
        self.assertFalse(self.item.is_deleted)
        self.assertIsNone(self.item.deleted_at)
        self.assertIsNone(self.item.deleted_by)

        # 5. soft_delete_category
        with patch("apps.boq.services.log_delete", side_effect=RuntimeError("category delete audit failed")):
            with self.assertRaises(RuntimeError):
                soft_delete_category(user=self.founder, category=self.category)
        self.category.refresh_from_db()
        self.assertFalse(self.category.is_deleted)
        self.assertIsNone(self.category.deleted_at)

        # 6. soft_delete_floor_area
        with patch("apps.boq.services.log_delete", side_effect=RuntimeError("floor delete audit failed")):
            with self.assertRaises(RuntimeError):
                soft_delete_floor_area(user=self.founder, floor_area=self.floor)
        self.floor.refresh_from_db()
        self.assertFalse(self.floor.is_deleted)
        self.assertIsNone(self.floor.deleted_at)

        # 7. soft_delete_boq
        with patch("apps.boq.services.log_delete", side_effect=RuntimeError("boq delete audit failed")):
            with self.assertRaises(RuntimeError):
                soft_delete_boq(user=self.founder, boq=self.boq)
        self.boq.refresh_from_db()
        self.assertFalse(self.boq.is_deleted)
        self.assertIsNone(self.boq.deleted_at)

        self.assertEqual(AuditLog.objects.count(), audit_before)


class BoqL7M4LifecycleTests(APITestCase):
    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.l7m4@boq.test",
            password="test-password-l7m4",
            role=UserRole.FOUNDER,
        )
        self.crm_client = create_client(user=self.founder, validated_data={"name": "BOQ L7M4 Client"})
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "BOQ L7M4 Project", "status": ProjectStatus.IN_PROGRESS},
        )
        self.mat_cat = create_material_category(user=self.founder, name="BOQ L7M4 Cat")
        self.mat_sub = create_subcategory(user=self.founder, category=self.mat_cat, name="BOQ L7M4 Sub")
        self.material = create_material(
            user=self.founder,
            validated_data={"subcategory": self.mat_sub, "name": "BOQ L7M4 Tile", "unit": "sqft", "rate": Decimal("100.00")},
        )
        self.boq = create_boq(user=self.founder, project=self.project)
        self.floor = create_floor_area(user=self.founder, boq=self.boq, name="Floor 1")
        self.category = create_category(user=self.founder, floor_area=self.floor, name="Cat 1")
        self.item = create_boq_item(
            user=self.founder,
            category=self.category,
            material=self.material,
            quantity=Decimal("5.00"),
            unit="sqft",
            rate=Decimal("100.00"),
        )

    def test_boq_stale_updates_and_repeated_soft_deletes_fail_closed(self):
        from apps.boq.services import (
            BoqCategoryNotFoundError,
            BoqFloorAreaNotFoundError,
            BoqItemNotFoundError,
            BoqNotFoundError,
        )

        stale_item = BOQItem.all_objects.get(pk=self.item.pk)
        stale_cat = BOQCategory.all_objects.get(pk=self.category.pk)
        stale_floor = BOQFloorArea.all_objects.get(pk=self.floor.pk)
        stale_boq = BOQ.all_objects.get(pk=self.boq.pk)

        soft_delete_boq_item(user=self.founder, item=self.item)
        soft_delete_category(user=self.founder, category=self.category)
        soft_delete_floor_area(user=self.founder, floor_area=self.floor)
        soft_delete_boq(user=self.founder, boq=self.boq)

        audit_before = AuditLog.objects.count()
        for call, exc_cls in (
            (lambda: update_boq_item(user=self.founder, item=stale_item, validated_data={"quantity": Decimal("99.00")}), BoqItemNotFoundError),
            (lambda: soft_delete_boq_item(user=self.founder, item=stale_item), BoqItemNotFoundError),
            (lambda: soft_delete_boq_item(user=self.founder, item=None), BoqItemNotFoundError),
            (lambda: update_category(user=self.founder, category=stale_cat, name="Resurrect?"), BoqCategoryNotFoundError),
            (lambda: soft_delete_category(user=self.founder, category=stale_cat), BoqCategoryNotFoundError),
            (lambda: update_floor_area(user=self.founder, floor_area=stale_floor, name="Resurrect?"), BoqFloorAreaNotFoundError),
            (lambda: soft_delete_floor_area(user=self.founder, floor_area=stale_floor), BoqFloorAreaNotFoundError),
            (lambda: soft_delete_boq(user=self.founder, boq=stale_boq), BoqNotFoundError),
            (lambda: soft_delete_boq(user=self.founder, boq=None), BoqNotFoundError),
        ):
            with self.assertRaises(exc_cls):
                call()

        self.assertTrue(BOQItem.all_objects.get(pk=stale_item.pk).is_deleted)
        self.assertTrue(BOQCategory.all_objects.get(pk=stale_cat.pk).is_deleted)
        self.assertTrue(BOQFloorArea.all_objects.get(pk=stale_floor.pk).is_deleted)
        self.assertTrue(BOQ.all_objects.get(pk=stale_boq.pk).is_deleted)
        self.assertEqual(AuditLog.objects.count(), audit_before)

    def test_boq_stale_deleted_parent_rejected_across_create_and_update_helpers(self):
        from apps.boq.services import InvalidMaterialError, InvalidParentError, InvalidProjectError
        from apps.materials.services import soft_delete_material
        from apps.projects.models import Project

        # Stale active material deleted in DB rejected
        mat2 = create_material(
            user=self.founder,
            validated_data={"subcategory": self.mat_sub, "name": "Deleted Mat", "unit": "unit", "rate": Decimal("10.00")},
        )
        stale_mat2 = Material.objects.get(pk=mat2.pk)
        soft_delete_material(user=self.founder, material=mat2)
        with self.assertRaises(InvalidMaterialError):
            create_boq_item(
                user=self.founder,
                category=self.category,
                material=stale_mat2,
                quantity=Decimal("1.00"),
                unit="unit",
                rate=Decimal("10.00"),
            )

        # Stale active parent floor deleted in DB rejects create_category and update_category
        floor2 = create_floor_area(user=self.founder, boq=self.boq, name="Floor 2")
        cat2 = create_category(user=self.founder, floor_area=floor2, name="Cat On Floor 2")
        stale_floor2 = BOQFloorArea.objects.get(pk=floor2.pk)
        soft_delete_floor_area(user=self.founder, floor_area=floor2)
        with self.assertRaises(InvalidParentError):
            create_category(user=self.founder, floor_area=stale_floor2, name="Blocked Cat")
        with self.assertRaises(InvalidParentError):
            update_category(user=self.founder, category=cat2, name="Blocked Cat Update")

        # Stale active project deleted in DB rejects create_boq and updates
        project_b = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Deleted BOQ Proj", "status": ProjectStatus.PLANNING},
        )
        stale_project_b = Project.objects.get(pk=project_b.pk)
        soft_delete_project(user=self.founder, project=project_b)
        with self.assertRaises(InvalidProjectError):
            create_boq(user=self.founder, project=stale_project_b)

        # Parent project soft-deleted also blocks item update via stale hierarchy
        soft_delete_project(user=self.founder, project=self.project)
        with self.assertRaises(InvalidParentError):
            update_boq_item(user=self.founder, item=self.item, validated_data={"quantity": Decimal("7.00")})






