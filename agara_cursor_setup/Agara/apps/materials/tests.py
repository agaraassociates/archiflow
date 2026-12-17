import json
import tempfile
from decimal import Decimal
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.boq.models import BOQItem
from apps.boq.services import (
    create_boq,
    create_boq_item,
    create_category as create_boq_category,
    create_floor_area,
    soft_delete_boq_item,
)
from apps.clients.services import create_client
from apps.materials.models import Material, MaterialCategory, MaterialSubcategory
from apps.materials.services import (
    create_category,
    create_material,
    create_subcategory,
    soft_delete_category,
    soft_delete_material,
    soft_delete_subcategory,
)
from apps.projects.constants import ProjectStatus
from apps.projects.services import create_project


class MaterialsAPITestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@materials.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}
        self.category = create_category(user=self.admin, name="Civil Construction", request=None)
        self.subcategory = create_subcategory(
            user=self.admin,
            category=self.category,
            name="Cement",
            request=None,
        )

    def test_category_creation(self):
        response = self.client.post(
            reverse("material-category-list-create"),
            {"name": "Electrical"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(MaterialCategory.objects.filter(name="Electrical").exists())

    def test_duplicate_category_handling(self):
        response = self.client.post(
            reverse("material-category-list-create"),
            {"name": "civil construction"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data["errors"])

    def test_subcategory_creation_and_relationship(self):
        response = self.client.post(
            reverse("material-subcategory-list-create"),
            {"category_id": self.category.pk, "name": "Steel"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["subcategory"]["category"]["name"], "Civil Construction")

    def test_duplicate_subcategory_within_same_category(self):
        response = self.client.post(
            reverse("material-subcategory-list-create"),
            {"category_id": self.category.pk, "name": "cement"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data["errors"])

    def test_material_creation_requires_subcategory(self):
        response = self.client.post(
            reverse("material-list-create"),
            {
                "name": "OPC 43 Grade",
                "unit": "bag",
                "rate": "363.00",
                "supplier": "UltraTech",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("subcategory_id", response.data["errors"])

    def test_material_creation_and_rate_validation(self):
        bad_response = self.client.post(
            reverse("material-list-create"),
            {
                "subcategory_id": self.subcategory.pk,
                "name": "Bad Rate Material",
                "unit": "bag",
                "rate": "-1",
                "supplier": "Vendor",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(bad_response.status_code, status.HTTP_400_BAD_REQUEST)

        good_response = self.client.post(
            reverse("material-list-create"),
            {
                "subcategory_id": self.subcategory.pk,
                "name": "OPC 43 Grade",
                "unit": "bag",
                "rate": "363.00",
                "supplier": "UltraTech",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(good_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(good_response.data["material"]["rate"], "363.00")

    def test_material_list_search_and_filters(self):
        create_material(
            user=self.admin,
            validated_data={
                "subcategory": self.subcategory,
                "name": "OPC 53 Grade",
                "unit": "bag",
                "rate": Decimal("317.00"),
                "supplier": "UltraTech",
            },
            request=None,
        )
        other_category = create_category(user=self.admin, name="Plumbing", request=None)
        other_subcategory = create_subcategory(
            user=self.admin,
            category=other_category,
            name="Pipes",
            request=None,
        )
        create_material(
            user=self.admin,
            validated_data={
                "subcategory": other_subcategory,
                "name": "PVC Pipe",
                "unit": "m",
                "rate": Decimal("120.00"),
                "supplier": "PipeCo",
            },
            request=None,
        )

        search_response = self.client.get(
            reverse("material-list-create"),
            {"search": "OPC"},
            **self.auth_header,
        )
        self.assertEqual(search_response.data["count"], 1)

        category_response = self.client.get(
            reverse("material-list-create"),
            {"category": self.category.pk},
            **self.auth_header,
        )
        self.assertEqual(category_response.data["count"], 1)

        subcategory_response = self.client.get(
            reverse("material-list-create"),
            {"subcategory": self.subcategory.pk},
            **self.auth_header,
        )
        self.assertEqual(subcategory_response.data["count"], 1)

    def test_material_update_soft_delete_and_restore(self):
        material = create_material(
            user=self.admin,
            validated_data={
                "subcategory": self.subcategory,
                "name": "PPC",
                "unit": "bag",
                "rate": Decimal("324.00"),
                "supplier": "ACC",
            },
            request=None,
        )

        update_response = self.client.patch(
            reverse("material-detail", kwargs={"material_id": material.pk}),
            {"rate": "330.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)

        delete_response = self.client.delete(
            reverse("material-detail", kwargs={"material_id": material.pk}),
            **self.auth_header,
        )
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertFalse(Material.objects.filter(pk=material.pk).exists())

        restore_response = self.client.post(
            reverse("material-restore", kwargs={"material_id": material.pk}),
            **self.auth_header,
        )
        self.assertEqual(restore_response.status_code, status.HTTP_200_OK)
        self.assertTrue(Material.objects.filter(pk=material.pk).exists())

    def test_unauthenticated_request_is_rejected(self):
        response = self.client.get(reverse("material-list-create"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_audit_logging_for_material_actions(self):
        create_response = self.client.post(
            reverse("material-list-create"),
            {
                "subcategory_id": self.subcategory.pk,
                "name": "Audit Material",
                "unit": "bag",
                "rate": "100.00",
                "supplier": "Audit Supplier",
            },
            format="json",
            **self.auth_header,
        )
        material_id = create_response.data["material"]["id"]

        self.client.patch(
            reverse("material-detail", kwargs={"material_id": material_id}),
            {"rate": "110.00"},
            format="json",
            **self.auth_header,
        )
        self.client.delete(
            reverse("material-detail", kwargs={"material_id": material_id}),
            **self.auth_header,
        )

        actions = list(
            AuditLog.objects.filter(entity_type="Material", entity_id=str(material_id))
            .order_by("id")
            .values_list("action", flat=True)
        )
        self.assertEqual(actions, [AuditAction.CREATE, AuditAction.UPDATE, AuditAction.DELETE])

    def test_category_delete_blocked_when_subcategories_exist(self):
        response = self.client.delete(
            reverse("material-category-detail", kwargs={"category_id": self.category.pk}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("apps.materials.services.material_is_referenced_by_boq", return_value=True)
    def test_material_hard_delete_guard_exists(self, _mock):
        material = create_material(
            user=self.admin,
            validated_data={
                "subcategory": self.subcategory,
                "name": "Protected Material",
                "unit": "bag",
                "rate": Decimal("10.00"),
                "supplier": "Vendor",
            },
            request=None,
        )
        from apps.materials.services import assert_material_can_be_hard_deleted, MaterialHardDeleteBlockedError

        with self.assertRaises(MaterialHardDeleteBlockedError):
            assert_material_can_be_hard_deleted(material)

    def test_material_frontend_contract_and_envelope(self):
        mat = create_material(
            user=self.admin,
            validated_data={
                "subcategory": self.subcategory,
                "name": "Contract Test Cement",
                "unit": "bag",
                "rate": Decimal("350.00"),
                "supplier": "Ambuja",
            },
            request=None,
        )

        # 1. Test Categories List
        cat_res = self.client.get(reverse("material-category-list-create"), **self.auth_header)
        self.assertEqual(cat_res.status_code, status.HTTP_200_OK)
        self.assertIn("data", cat_res.data)
        self.assertNotIn("results", cat_res.data)

        # 2. Test Subcategories List
        sub_res = self.client.get(reverse("material-subcategory-list-create"), **self.auth_header)
        self.assertEqual(sub_res.status_code, status.HTTP_200_OK)
        self.assertIn("data", sub_res.data)
        self.assertNotIn("results", sub_res.data)

        # 3. Test Materials List & Detail
        mat_res = self.client.get(reverse("material-list-create"), **self.auth_header)
        self.assertEqual(mat_res.status_code, status.HTTP_200_OK)
        self.assertIn("data", mat_res.data)
        self.assertNotIn("results", mat_res.data)
        self.assertEqual(list(mat_res.data.keys()), ["success", "count", "next", "previous", "data"])

        detail_res = self.client.get(reverse("material-detail", kwargs={"material_id": mat.pk}), **self.auth_header)
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertIn("data", detail_res.data)
        self.assertIn("material", detail_res.data)
        item = detail_res.data["data"]
        self.assertEqual(item["name"], "Contract Test Cement")
        self.assertEqual(item["currentPrice"], 350.0)
        self.assertEqual(item["brand"], "Ambuja")
        self.assertEqual(item["sku"], f"MAT-{mat.pk:04d}")
        self.assertEqual(item["categoryId"], self.category.pk)
        self.assertEqual(item["subcategoryId"], self.subcategory.pk)
        self.assertIsNotNone(item["category"])

    def test_material_camel_case_creation_and_filtering(self):
        # Create with camelCase fields: subcategoryId, currentPrice, brand
        create_res = self.client.post(
            reverse("material-list-create"),
            {
                "name": "CamelCase Brand Material",
                "unit": "kg",
                "subcategoryId": self.subcategory.pk,
                "currentPrice": "420.50",
                "brand": "TopBrand",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        self.assertIn("data", create_res.data)
        self.assertEqual(create_res.data["data"]["currentPrice"], 420.50)
        self.assertEqual(create_res.data["data"]["supplier"], "TopBrand")

        # Query with camelCase param categoryId and subcategoryId
        list_res = self.client.get(
            f"{reverse('material-list-create')}?categoryId={self.category.pk}&subcategoryId={self.subcategory.pk}",
            **self.auth_header,
        )
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(list_res.data["data"]), 1)


class ImportMaterialLibraryCommandTestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@import.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )

    def _sample_import_file(self):
        payload = [
            {
                "categoryId": "civil_construction",
                "subcategoryId": "cement",
                "excelSubcategory": "Cement",
                "name": "OPC 43 Grade",
                "unit": "bag",
                "supplier": "UltraTech",
                "currentPrice": 363,
            },
            {
                "categoryId": "civil_construction",
                "subcategoryId": "cement",
                "excelSubcategory": "Cement",
                "name": "OPC 53 Grade",
                "unit": "bag",
                "supplier": "UltraTech",
                "currentPrice": 317,
            },
        ]
        temp = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(payload, temp)
        temp.close()
        return Path(temp.name)

    def test_import_command_and_idempotent_behavior(self):
        import_file = self._sample_import_file()
        try:
            out = StringIO()
            call_command("import_material_library", file=str(import_file), stdout=out)
            first_output = out.getvalue()
            self.assertIn("categories_created: 1", first_output)
            self.assertIn("materials_created: 2", first_output)
            self.assertEqual(MaterialCategory.objects.count(), 1)
            self.assertEqual(MaterialSubcategory.objects.count(), 1)
            self.assertEqual(Material.objects.count(), 2)

            out = StringIO()
            call_command("import_material_library", file=str(import_file), stdout=out)
            second_output = out.getvalue()
            self.assertIn("categories_existing: 1", second_output)
            self.assertIn("materials_skipped: 2", second_output)
            self.assertEqual(Material.objects.count(), 2)
        finally:
            import_file.unlink(missing_ok=True)


class MaterialLifecycleAPITestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="lifecycle_admin@materials.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.admin_token = Token.objects.create(user=self.admin)
        self.admin_auth = {"HTTP_AUTHORIZATION": f"Token {self.admin_token.key}"}

        self.user = User.objects.create_user(
            email="regular_user@materials.test",
            password="test-user-password-not-in-source",
        )
        self.user_token = Token.objects.create(user=self.user)
        self.user_auth = {"HTTP_AUTHORIZATION": f"Token {self.user_token.key}"}

        self.category = create_category(user=self.admin, name="Finishes", request=None)
        self.subcategory = create_subcategory(
            user=self.admin,
            category=self.category,
            name="Paint",
            request=None,
        )
        self.material = create_material(
            user=self.admin,
            validated_data={
                "subcategory": self.subcategory,
                "name": "Acrylic Emulsion",
                "unit": "litre",
                "rate": Decimal("250.00"),
                "supplier": "Asian Paints",
            },
            request=None,
        )

    def test_anonymous_access_rejected(self):
        endpoints = [
            ("get", reverse("material-category-deleted-list")),
            ("post", reverse("material-category-restore", kwargs={"category_id": self.category.pk})),
            ("delete", reverse("material-category-permanent-delete", kwargs={"category_id": self.category.pk})),
            ("get", reverse("material-subcategory-deleted-list")),
            ("post", reverse("material-subcategory-restore", kwargs={"subcategory_id": self.subcategory.pk})),
            ("delete", reverse("material-subcategory-permanent-delete", kwargs={"subcategory_id": self.subcategory.pk})),
            ("get", reverse("material-deleted-list")),
            ("post", reverse("material-restore", kwargs={"material_id": self.material.pk})),
            ("delete", reverse("material-permanent-delete", kwargs={"material_id": self.material.pk})),
        ]
        for method, url in endpoints:
            with self.subTest(method=method, url=url):
                client_method = getattr(self.client, method)
                res = client_method(url)
                self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_non_admin_access_rejected(self):
        endpoints = [
            ("get", reverse("material-category-deleted-list")),
            ("post", reverse("material-category-restore", kwargs={"category_id": self.category.pk})),
            ("delete", reverse("material-category-permanent-delete", kwargs={"category_id": self.category.pk})),
            ("get", reverse("material-subcategory-deleted-list")),
            ("post", reverse("material-subcategory-restore", kwargs={"subcategory_id": self.subcategory.pk})),
            ("delete", reverse("material-subcategory-permanent-delete", kwargs={"subcategory_id": self.subcategory.pk})),
            ("get", reverse("material-deleted-list")),
            ("post", reverse("material-restore", kwargs={"material_id": self.material.pk})),
            ("delete", reverse("material-permanent-delete", kwargs={"material_id": self.material.pk})),
        ]
        for method, url in endpoints:
            with self.subTest(method=method, url=url):
                client_method = getattr(self.client, method)
                res = client_method(url, **self.user_auth)
                self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_deleted_listing_returns_only_deleted_and_includes_metadata(self):
        # Create second category and soft delete it
        cat_deleted = create_category(user=self.admin, name="Woodwork", request=None)
        soft_delete_category(user=self.admin, category=cat_deleted, request=None)

        # Category deleted listing
        cat_res = self.client.get(reverse("material-category-deleted-list"), **self.admin_auth)
        self.assertEqual(cat_res.status_code, status.HTTP_200_OK)
        self.assertEqual(cat_res.data["count"], 1)
        cat_item = cat_res.data["data"][0]
        self.assertEqual(cat_item["id"], cat_deleted.pk)
        self.assertTrue(cat_item["isDeleted"])
        self.assertIsNotNone(cat_item["deletedAt"])
        self.assertEqual(cat_item["deletedBy"], self.admin.pk)

        # Active category listing continues to exclude deleted
        active_cat_res = self.client.get(reverse("material-category-list-create"), **self.admin_auth)
        self.assertEqual(active_cat_res.status_code, status.HTTP_200_OK)
        active_ids = [c["id"] for c in active_cat_res.data["data"]]
        self.assertIn(self.category.pk, active_ids)
        self.assertNotIn(cat_deleted.pk, active_ids)

        # Create second subcategory and soft delete it
        sub_deleted = create_subcategory(user=self.admin, category=self.category, name="Primer", request=None)
        soft_delete_subcategory(user=self.admin, subcategory=sub_deleted, request=None)

        # Subcategory deleted listing
        sub_res = self.client.get(reverse("material-subcategory-deleted-list"), **self.admin_auth)
        self.assertEqual(sub_res.status_code, status.HTTP_200_OK)
        self.assertEqual(sub_res.data["count"], 1)
        sub_item = sub_res.data["data"][0]
        self.assertEqual(sub_item["id"], sub_deleted.pk)
        self.assertTrue(sub_item["isDeleted"])
        self.assertIsNotNone(sub_item["deletedAt"])
        self.assertEqual(sub_item["deletedBy"], self.admin.pk)

        # Filter subcategory deleted listing by categoryId
        sub_filt_res = self.client.get(
            f"{reverse('material-subcategory-deleted-list')}?categoryId={self.category.pk}",
            **self.admin_auth,
        )
        self.assertEqual(sub_filt_res.status_code, status.HTTP_200_OK)
        self.assertEqual(sub_filt_res.data["count"], 1)

        # Active subcategory listing excludes deleted
        active_sub_res = self.client.get(reverse("material-subcategory-list-create"), **self.admin_auth)
        active_sub_ids = [s["id"] for s in active_sub_res.data["data"]]
        self.assertIn(self.subcategory.pk, active_sub_ids)
        self.assertNotIn(sub_deleted.pk, active_sub_ids)

        # Create second material and soft delete it
        mat_deleted = create_material(
            user=self.admin,
            validated_data={
                "subcategory": self.subcategory,
                "name": "Enamel Gloss",
                "unit": "litre",
                "rate": Decimal("310.00"),
                "supplier": "Berger",
            },
            request=None,
        )
        soft_delete_material(user=self.admin, material=mat_deleted, request=None)

        # Material deleted listing
        mat_res = self.client.get(reverse("material-deleted-list"), **self.admin_auth)
        self.assertEqual(mat_res.status_code, status.HTTP_200_OK)
        self.assertEqual(mat_res.data["count"], 1)
        mat_item = mat_res.data["data"][0]
        self.assertEqual(mat_item["id"], mat_deleted.pk)
        self.assertTrue(mat_item["isDeleted"])
        self.assertIsNotNone(mat_item["deletedAt"])
        self.assertEqual(mat_item["deletedBy"], self.admin.pk)

        # Search filter on deleted listing
        mat_search_res = self.client.get(
            f"{reverse('material-deleted-list')}?search=Enamel",
            **self.admin_auth,
        )
        self.assertEqual(mat_search_res.status_code, status.HTTP_200_OK)
        self.assertEqual(mat_search_res.data["count"], 1)

        # Filter deleted materials by subcategoryId (both camelCase and snake_case)
        mat_sub_res = self.client.get(
            f"{reverse('material-deleted-list')}?subcategoryId={self.subcategory.pk}",
            **self.admin_auth,
        )
        self.assertEqual(mat_sub_res.status_code, status.HTTP_200_OK)
        self.assertEqual(mat_sub_res.data["count"], 1)
        self.assertEqual(mat_sub_res.data["data"][0]["id"], mat_deleted.pk)

        mat_sub_snake_res = self.client.get(
            f"{reverse('material-deleted-list')}?subcategory={self.subcategory.pk}",
            **self.admin_auth,
        )
        self.assertEqual(mat_sub_snake_res.status_code, status.HTTP_200_OK)
        self.assertEqual(mat_sub_snake_res.data["count"], 1)

        # Unmatched subcategory returns 0
        mat_empty_sub_res = self.client.get(
            f"{reverse('material-deleted-list')}?subcategoryId=999999",
            **self.admin_auth,
        )
        self.assertEqual(mat_empty_sub_res.status_code, status.HTTP_200_OK)
        self.assertEqual(mat_empty_sub_res.data["count"], 0)

        # Active material listing excludes deleted
        active_mat_res = self.client.get(reverse("material-list-create"), **self.admin_auth)
        active_mat_ids = [m["id"] for m in active_mat_res.data["data"]]
        self.assertIn(self.material.pk, active_mat_ids)
        self.assertNotIn(mat_deleted.pk, active_mat_ids)

    def test_category_restore_and_validation(self):
        # 1. Restore active category -> 400
        res = self.client.post(
            reverse("material-category-restore", kwargs={"category_id": self.category.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. Restore missing category -> 404
        res = self.client.post(
            reverse("material-category-restore", kwargs={"category_id": 999999}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

        # 3. Soft delete an empty category, then restore it -> 200
        cat_to_restore = create_category(user=self.admin, name="Masonry", request=None)
        soft_delete_category(user=self.admin, category=cat_to_restore, request=None)
        self.assertTrue(MaterialCategory.all_objects.get(pk=cat_to_restore.pk).is_deleted)

        res = self.client.post(
            reverse("material-category-restore", kwargs={"category_id": cat_to_restore.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data["success"])
        cat_to_restore.refresh_from_db()
        self.assertFalse(cat_to_restore.is_deleted)
        self.assertIsNone(cat_to_restore.deleted_at)
        self.assertIsNone(cat_to_restore.deleted_by)

        # AuditLog recorded
        audit = AuditLog.objects.filter(entity_type="MaterialCategory", entity_id=str(cat_to_restore.pk), action=AuditAction.UPDATE).last()
        self.assertIsNotNone(audit)

    def test_subcategory_restore_and_parent_validation(self):
        # 1. Restore active subcategory -> 400
        res = self.client.post(
            reverse("material-subcategory-restore", kwargs={"subcategory_id": self.subcategory.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. Restore missing subcategory -> 404
        res = self.client.post(
            reverse("material-subcategory-restore", kwargs={"subcategory_id": 999999}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

        # 3. Restore subcategory when parent category is deleted -> 400
        iso_cat = create_category(user=self.admin, name="Isolated Cat", request=None)
        iso_sub = create_subcategory(user=self.admin, category=iso_cat, name="Iso Sub", request=None)
        soft_delete_subcategory(user=self.admin, subcategory=iso_sub, request=None)
        soft_delete_category(user=self.admin, category=iso_cat, request=None)

        res = self.client.post(
            reverse("material-subcategory-restore", kwargs={"subcategory_id": iso_sub.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # Restore parent category first, then subcategory succeeds
        soft_delete_res = self.client.post(
            reverse("material-category-restore", kwargs={"category_id": iso_cat.pk}),
            **self.admin_auth,
        )
        self.assertEqual(soft_delete_res.status_code, status.HTTP_200_OK)

        res = self.client.post(
            reverse("material-subcategory-restore", kwargs={"subcategory_id": iso_sub.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        iso_sub.refresh_from_db()
        self.assertFalse(iso_sub.is_deleted)
        self.assertIsNone(iso_sub.deleted_at)
        self.assertIsNone(iso_sub.deleted_by)

    def test_material_restore_and_parent_validation(self):
        # 1. Restore active material -> 400
        res = self.client.post(
            reverse("material-restore", kwargs={"material_id": self.material.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. Restore missing material -> 404
        res = self.client.post(
            reverse("material-restore", kwargs={"material_id": 999999}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

        # 3. Restore material when subcategory is deleted -> 400
        iso_cat = create_category(user=self.admin, name="Roofing", request=None)
        iso_sub = create_subcategory(user=self.admin, category=iso_cat, name="Sheets", request=None)
        mat = create_material(
            user=self.admin,
            validated_data={
                "subcategory": iso_sub,
                "name": "Corrugated Sheet",
                "unit": "sqm",
                "rate": Decimal("450.00"),
                "supplier": "Tata",
            },
            request=None,
        )
        soft_delete_material(user=self.admin, material=mat, request=None)
        soft_delete_subcategory(user=self.admin, subcategory=iso_sub, request=None)

        res = self.client.post(
            reverse("material-restore", kwargs={"material_id": mat.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # Restore subcategory, then material restore succeeds -> 200
        self.client.post(
            reverse("material-subcategory-restore", kwargs={"subcategory_id": iso_sub.pk}),
            **self.admin_auth,
        )
        res = self.client.post(
            reverse("material-restore", kwargs={"material_id": mat.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        mat.refresh_from_db()
        self.assertFalse(mat.is_deleted)
        self.assertIsNone(mat.deleted_at)
        self.assertIsNone(mat.deleted_by)

    def test_category_permanent_delete_and_guards(self):
        # 1. Permanent delete active category -> 400
        res = self.client.delete(
            reverse("material-category-permanent-delete", kwargs={"category_id": self.category.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. Missing category -> 404
        res = self.client.delete(
            reverse("material-category-permanent-delete", kwargs={"category_id": 999999}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

        # 3. Blocked when subcategory exists (even if subcategory is soft-deleted) -> 400
        cat = create_category(user=self.admin, name="Plumbing Supplies", request=None)
        sub = create_subcategory(user=self.admin, category=cat, name="Fittings", request=None)
        soft_delete_subcategory(user=self.admin, subcategory=sub, request=None)
        soft_delete_category(user=self.admin, category=cat, request=None)

        res = self.client.delete(
            reverse("material-category-permanent-delete", kwargs={"category_id": cat.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        # All rows preserved
        self.assertTrue(MaterialCategory.all_objects.filter(pk=cat.pk).exists())
        self.assertTrue(MaterialSubcategory.all_objects.filter(pk=sub.pk).exists())

        # 4. Successful permanent deletion of standalone soft-deleted category
        cat_standalone = create_category(user=self.admin, name="Standalone Cat", request=None)
        cat_id = cat_standalone.pk
        soft_delete_category(user=self.admin, category=cat_standalone, request=None)

        res = self.client.delete(
            reverse("material-category-permanent-delete", kwargs={"category_id": cat_id}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(MaterialCategory.all_objects.filter(pk=cat_id).exists())

        # AuditLog entry preserved with permanent_deleted: true
        audit = AuditLog.objects.filter(entity_type="MaterialCategory", entity_id=str(cat_id), action=AuditAction.DELETE).order_by("id").last()
        self.assertIsNotNone(audit)
        self.assertTrue(audit.old_value.get("permanent_deleted"))

    def test_subcategory_permanent_delete_and_guards(self):
        # 1. Permanent delete active subcategory -> 400
        res = self.client.delete(
            reverse("material-subcategory-permanent-delete", kwargs={"subcategory_id": self.subcategory.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. Missing subcategory -> 404
        res = self.client.delete(
            reverse("material-subcategory-permanent-delete", kwargs={"subcategory_id": 999999}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

        # 3. Blocked when material exists (even if soft-deleted) -> 400
        cat = create_category(user=self.admin, name="HVAC", request=None)
        sub = create_subcategory(user=self.admin, category=cat, name="Ducting", request=None)
        mat = create_material(
            user=self.admin,
            validated_data={
                "subcategory": sub,
                "name": "Aluminium Duct",
                "unit": "sqm",
                "rate": Decimal("180.00"),
                "supplier": "DuctCo",
            },
            request=None,
        )
        soft_delete_material(user=self.admin, material=mat, request=None)
        soft_delete_subcategory(user=self.admin, subcategory=sub, request=None)

        res = self.client.delete(
            reverse("material-subcategory-permanent-delete", kwargs={"subcategory_id": sub.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        # Rows preserved
        self.assertTrue(MaterialSubcategory.all_objects.filter(pk=sub.pk).exists())
        self.assertTrue(Material.all_objects.filter(pk=mat.pk).exists())

        # 4. Successful permanent deletion of empty soft-deleted subcategory
        sub_empty = create_subcategory(user=self.admin, category=cat, name="Filters", request=None)
        sub_id = sub_empty.pk
        soft_delete_subcategory(user=self.admin, subcategory=sub_empty, request=None)

        res = self.client.delete(
            reverse("material-subcategory-permanent-delete", kwargs={"subcategory_id": sub_id}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(MaterialSubcategory.all_objects.filter(pk=sub_id).exists())

        # AuditLog entry preserved with permanent_deleted: true
        audit = AuditLog.objects.filter(entity_type="MaterialSubcategory", entity_id=str(sub_id), action=AuditAction.DELETE).order_by("id").last()
        self.assertIsNotNone(audit)
        self.assertTrue(audit.old_value.get("permanent_deleted"))

    def test_material_permanent_delete_blocked_by_active_and_soft_deleted_boq_item(self):
        # 1. Permanent delete active material -> 400
        res = self.client.delete(
            reverse("material-permanent-delete", kwargs={"material_id": self.material.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. Missing material -> 404
        res = self.client.delete(
            reverse("material-permanent-delete", kwargs={"material_id": 999999}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

        # Set up real BOQItem in DB referencing self.material
        client_obj = create_client(user=self.admin, validated_data={"name": "Lifecycle Client"}, request=None)
        project_obj = create_project(
            user=self.admin,
            validated_data={"client": client_obj, "name": "Lifecycle Project", "status": ProjectStatus.PLANNING},
            request=None,
        )
        boq_obj = create_boq(user=self.admin, project=project_obj, request=None)
        floor_area = create_floor_area(user=self.admin, boq=boq_obj, name="First Floor", request=None)
        boq_cat = create_boq_category(user=self.admin, floor_area=floor_area, name="Painting Work", request=None)
        boq_item = create_boq_item(
            user=self.admin,
            category=boq_cat,
            material=self.material,
            quantity=Decimal("50.00"),
            unit="litre",
            rate=Decimal("250.00"),
            request=None,
        )

        # Soft-delete material
        soft_delete_material(user=self.admin, material=self.material, request=None)

        # 3. Attempt permanent delete while active BOQItem references it -> 400
        res = self.client.delete(
            reverse("material-permanent-delete", kwargs={"material_id": self.material.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(Material.all_objects.filter(pk=self.material.pk).exists())
        self.assertTrue(BOQItem.all_objects.filter(pk=boq_item.pk).exists())

        # 4. Soft delete BOQItem and attempt permanent delete again -> still 400
        soft_delete_boq_item(user=self.admin, item=boq_item, request=None)
        self.assertTrue(BOQItem.all_objects.get(pk=boq_item.pk).is_deleted)

        res = self.client.delete(
            reverse("material-permanent-delete", kwargs={"material_id": self.material.pk}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        # Material and BOQItem preserved in DB
        self.assertTrue(Material.all_objects.filter(pk=self.material.pk).exists())
        self.assertTrue(BOQItem.all_objects.filter(pk=boq_item.pk).exists())

        # 5. Create unreferenced material and permanently delete it -> 200
        unreferenced_mat = create_material(
            user=self.admin,
            validated_data={
                "subcategory": self.subcategory,
                "name": "Disposable Primer",
                "unit": "litre",
                "rate": Decimal("120.00"),
                "supplier": "Local",
            },
            request=None,
        )
        mat_id = unreferenced_mat.pk
        soft_delete_material(user=self.admin, material=unreferenced_mat, request=None)

        res = self.client.delete(
            reverse("material-permanent-delete", kwargs={"material_id": mat_id}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(Material.all_objects.filter(pk=mat_id).exists())

        # AuditLog entry preserved with permanent_deleted: true
        audit = AuditLog.objects.filter(entity_type="Material", entity_id=str(mat_id), action=AuditAction.DELETE).order_by("id").last()
        self.assertIsNotNone(audit)
        self.assertTrue(audit.old_value.get("permanent_deleted"))

        # Blocked material and BOQItem still intact
        self.assertTrue(Material.all_objects.filter(pk=self.material.pk).exists())
        self.assertTrue(BOQItem.all_objects.filter(pk=boq_item.pk).exists())

    def test_unrelated_records_preserved_on_permanent_delete(self):
        cat_to_delete = create_category(user=self.admin, name="Temp Cat", request=None)
        cat_id = cat_to_delete.pk
        soft_delete_category(user=self.admin, category=cat_to_delete, request=None)

        res = self.client.delete(
            reverse("material-category-permanent-delete", kwargs={"category_id": cat_id}),
            **self.admin_auth,
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(MaterialCategory.all_objects.filter(pk=cat_id).exists())

        # Unrelated self.category, self.subcategory, and self.material remain active and intact
        self.assertTrue(MaterialCategory.objects.filter(pk=self.category.pk).exists())
        self.assertTrue(MaterialSubcategory.objects.filter(pk=self.subcategory.pk).exists())
        self.assertTrue(Material.objects.filter(pk=self.material.pk).exists())


class MaterialAdminPermissionMatrixTests(APITestCase):
    """M5 Category B HTTP Admin permission matrix tests across all 15 Material routes."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.mat.m5@materials.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_empty = User.objects.create_superuser(
            email="empty.mat.m5@materials.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.admin_view = User.objects.create_superuser(
            email="view.mat.m5@materials.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"materials.view": True},
        )
        self.admin_create = User.objects.create_superuser(
            email="create.mat.m5@materials.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"materials.create": True},
        )
        self.admin_update = User.objects.create_superuser(
            email="update.mat.m5@materials.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"materials.update": True},
        )
        self.admin_delete = User.objects.create_superuser(
            email="delete.mat.m5@materials.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"materials.delete": True},
        )
        self.admin_restore = User.objects.create_superuser(
            email="restore.mat.m5@materials.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"materials.restore": True},
        )
        self.admin_unrelated = User.objects.create_superuser(
            email="boqview.mat.m5@materials.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"boq.view": True},
        )
        self.client_record = create_client(user=self.founder, validated_data={"name": "Mat M5 Client"}, request=None)
        self.client_user = User.objects.create_user(
            email="client.mat.m5@materials.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
        )
        self.category = create_category(user=self.founder, name="M5 Stones", request=None)
        self.subcategory = create_subcategory(user=self.founder, category=self.category, name="M5 Marble", request=None)
        self.material = create_material(
            user=self.founder,
            validated_data={"subcategory": self.subcategory, "name": "Makrana", "unit": "sqft", "rate": Decimal("400.00")},
            request=None,
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_all_fifteen_material_routes_admin_matrix(self):
        # 1. List & Detail GET/POST/PATCH/DELETE across categories, subcategories, materials
        cat_list = reverse("material-category-list-create")
        sub_list = reverse("material-subcategory-list-create")
        mat_list = reverse("material-list-create")
        cat_detail = reverse("material-category-detail", kwargs={"category_id": self.category.pk})
        sub_detail = reverse("material-subcategory-detail", kwargs={"subcategory_id": self.subcategory.pk})
        mat_detail = reverse("material-detail", kwargs={"material_id": self.material.pk})

        for url in (cat_list, sub_list, mat_list, cat_detail, sub_detail, mat_detail):
            self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)
            self.assertEqual(self.client.get(url, **self._auth(self.admin_view)).status_code, status.HTTP_200_OK)
            for denied in (self.admin_empty, self.admin_create, self.admin_update, self.admin_delete, self.admin_unrelated, self.client_user):
                self.assertEqual(self.client.get(url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # POST create category -> subcategory -> material with materials.create only
        for url, payload in (
            (cat_list, {"name": "M5 Timber"}),
            (sub_list, {"category_id": self.category.pk, "name": "M5 Granite"}),
            (mat_list, {"subcategory_id": self.subcategory.pk, "name": "Kota", "unit": "sqft", "rate": "120.00"}),
        ):
            self.assertEqual(self.client.post(url, payload, format="json").status_code, status.HTTP_401_UNAUTHORIZED)
            for denied in (self.admin_empty, self.admin_view, self.admin_update, self.admin_delete, self.client_user):
                self.assertEqual(self.client.post(url, payload, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        c2 = self.client.post(cat_list, {"name": "M5 Timber"}, format="json", **self._auth(self.admin_create))
        self.assertEqual(c2.status_code, status.HTTP_201_CREATED)
        c2_id = c2.data["data"]["id"]

        s2 = self.client.post(sub_list, {"category_id": c2_id, "name": "M5 Plywood"}, format="json", **self._auth(self.admin_create))
        self.assertEqual(s2.status_code, status.HTTP_201_CREATED)
        s2_id = s2.data["data"]["id"]

        m2 = self.client.post(
            mat_list,
            {"subcategory_id": s2_id, "name": "Marine Ply", "unit": "sheet", "rate": "2500.00"},
            format="json",
            **self._auth(self.admin_create),
        )
        self.assertEqual(m2.status_code, status.HTTP_201_CREATED)
        m2_id = m2.data["data"]["id"]

        # PATCH, DELETE, /deleted/, /restore/, /permanent/ for Material -> Subcategory -> Category
        for detail_url, patch_payload, deleted_url, restore_url, perm_url in (
            (
                reverse("material-detail", kwargs={"material_id": m2_id}),
                {"rate": "2600.00"},
                reverse("material-deleted-list"),
                reverse("material-restore", kwargs={"material_id": m2_id}),
                reverse("material-permanent-delete", kwargs={"material_id": m2_id}),
            ),
            (
                reverse("material-subcategory-detail", kwargs={"subcategory_id": s2_id}),
                {"name": "M5 Marine Ply Sub"},
                reverse("material-subcategory-deleted-list"),
                reverse("material-subcategory-restore", kwargs={"subcategory_id": s2_id}),
                reverse("material-subcategory-permanent-delete", kwargs={"subcategory_id": s2_id}),
            ),
            (
                reverse("material-category-detail", kwargs={"category_id": c2_id}),
                {"name": "M5 Timber Updated"},
                reverse("material-category-deleted-list"),
                reverse("material-category-restore", kwargs={"category_id": c2_id}),
                reverse("material-category-permanent-delete", kwargs={"category_id": c2_id}),
            ),
        ):
            # PATCH: materials.update only
            for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_delete, self.client_user):
                self.assertEqual(self.client.patch(detail_url, patch_payload, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.patch(detail_url, patch_payload, format="json", **self._auth(self.admin_update)).status_code, status.HTTP_200_OK)

            # DELETE (soft): materials.delete only
            for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_update, self.admin_restore, self.client_user):
                self.assertEqual(self.client.delete(detail_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.delete(detail_url, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)

            # GET /deleted/: restore OR delete
            self.assertEqual(self.client.get(deleted_url, **self._auth(self.admin_restore)).status_code, status.HTTP_200_OK)
            self.assertEqual(self.client.get(deleted_url, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)
            for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_update, self.client_user):
                self.assertEqual(self.client.get(deleted_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

            # POST /restore/: materials.restore only
            for denied in (self.admin_empty, self.admin_view, self.admin_delete, self.admin_update, self.client_user):
                self.assertEqual(self.client.post(restore_url, {}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.post(restore_url, {}, format="json", **self._auth(self.admin_restore)).status_code, status.HTTP_200_OK)

            # Re-soft-delete and test Founder-only permanent delete
            self.assertEqual(self.client.delete(detail_url, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)
            for denied in (self.admin_empty, self.admin_delete, self.admin_restore, self.client_user):
                self.assertEqual(self.client.delete(perm_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.delete(perm_url, **self._auth(self.founder)).status_code, status.HTTP_200_OK)


class MaterialsL7M4LifecycleTests(APITestCase):
    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.l7m4@materials.test",
            password="test-password-l7m4",
            role=UserRole.FOUNDER,
        )
        self.auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.founder).key}"}
        self.category = create_category(user=self.founder, name="L7M4 Category")
        self.subcategory = create_subcategory(user=self.founder, category=self.category, name="L7M4 Subcategory")
        self.material = create_material(
            user=self.founder,
            validated_data={"subcategory": self.subcategory, "name": "L7M4 Material", "unit": "unit", "rate": Decimal("100.00")},
        )

    def test_subcategory_creation_and_parent_checks_reject_deleted_category_and_subcategory(self):
        from apps.materials.services import (
            InvalidCategoryError,
            InvalidSubcategoryError,
            update_material,
            update_subcategory,
        )

        cat_to_delete = create_category(user=self.founder, name="Deleted Parent Cat")
        stale_deleted_cat = MaterialCategory.objects.get(pk=cat_to_delete.pk)
        soft_delete_category(user=self.founder, category=cat_to_delete)

        # L7-09: Direct service and HTTP creation under soft-deleted category rejected
        with self.assertRaises(InvalidCategoryError):
            create_subcategory(user=self.founder, category=stale_deleted_cat, name="Blocked Subcat")
        with self.assertRaises(InvalidCategoryError):
            create_subcategory(user=self.founder, category=None, name="None Subcat")

        resp = self.client.post(
            reverse("material-subcategory-list-create"),
            {"category_id": cat_to_delete.pk, "name": "HTTP Blocked Subcat"},
            format="json",
            **self.auth,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Stale deleted category rejected in update_subcategory
        with self.assertRaises(InvalidCategoryError):
            update_subcategory(
                user=self.founder,
                subcategory=self.subcategory,
                validated_data={"category": stale_deleted_cat},
            )

        # L7-15: Stale deleted subcategory rejected in create_material and update_material
        sub_to_delete = create_subcategory(user=self.founder, category=self.category, name="Deleted Parent Subcat")
        stale_deleted_sub = MaterialSubcategory.objects.get(pk=sub_to_delete.pk)
        soft_delete_subcategory(user=self.founder, subcategory=sub_to_delete)

        with self.assertRaises(InvalidSubcategoryError):
            create_material(
                user=self.founder,
                validated_data={"subcategory": stale_deleted_sub, "name": "Blocked Material", "unit": "unit", "rate": Decimal("50.00")},
            )
        with self.assertRaises(InvalidSubcategoryError):
            update_material(
                user=self.founder,
                material=self.material,
                validated_data={"subcategory": stale_deleted_sub},
            )

    def test_materials_stale_updates_and_repeated_soft_deletes_fail_closed(self):
        from apps.materials.services import (
            MaterialCategoryNotFoundError,
            MaterialNotFoundError,
            MaterialSubcategoryNotFoundError,
            update_category,
            update_material,
            update_subcategory,
        )

        stale_mat = Material.objects.get(pk=self.material.pk)
        stale_sub = MaterialSubcategory.objects.get(pk=self.subcategory.pk)
        stale_cat = MaterialCategory.objects.get(pk=self.category.pk)

        soft_delete_material(user=self.founder, material=self.material)
        soft_delete_subcategory(user=self.founder, subcategory=self.subcategory)
        soft_delete_category(user=self.founder, category=self.category)

        audit_before = AuditLog.objects.count()
        for call, exc_cls in (
            (lambda: update_material(user=self.founder, material=stale_mat, validated_data={"name": "Resurrect?"}), MaterialNotFoundError),
            (lambda: soft_delete_material(user=self.founder, material=stale_mat), MaterialNotFoundError),
            (lambda: update_material(user=self.founder, material=None, validated_data={"name": "None"}), MaterialNotFoundError),
            (lambda: update_subcategory(user=self.founder, subcategory=stale_sub, validated_data={"name": "Resurrect?"}), MaterialSubcategoryNotFoundError),
            (lambda: soft_delete_subcategory(user=self.founder, subcategory=stale_sub), MaterialSubcategoryNotFoundError),
            (lambda: soft_delete_subcategory(user=self.founder, subcategory=None), MaterialSubcategoryNotFoundError),
            (lambda: update_category(user=self.founder, category=stale_cat, name="Resurrect?"), MaterialCategoryNotFoundError),
            (lambda: soft_delete_category(user=self.founder, category=stale_cat), MaterialCategoryNotFoundError),
            (lambda: soft_delete_category(user=self.founder, category=None), MaterialCategoryNotFoundError),
        ):
            with self.assertRaises(exc_cls):
                call()

        self.assertTrue(Material.all_objects.get(pk=stale_mat.pk).is_deleted)
        self.assertTrue(MaterialSubcategory.all_objects.get(pk=stale_sub.pk).is_deleted)
        self.assertTrue(MaterialCategory.all_objects.get(pk=stale_cat.pk).is_deleted)
        self.assertEqual(AuditLog.objects.count(), audit_before)


class MaterialsExcelImportTests(APITestCase):
    def setUp(self):
        from django.core.cache import cache

        cache.clear()
        self.founder = User.objects.create_superuser(
            email="founder-import@materials.test",
            password="test-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.other_founder = User.objects.create_superuser(
            email="founder2-import@materials.test",
            password="test-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_view = User.objects.create_user(
            email="view-import@materials.test",
            password="test-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"materials.view": True},
        )
        self.admin_create = User.objects.create_user(
            email="create-import@materials.test",
            password="test-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"materials.view": True, "materials.create": True},
        )
        self.admin_update = User.objects.create_user(
            email="update-import@materials.test",
            password="test-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"materials.view": True, "materials.update": True},
        )
        self.admin_both = User.objects.create_user(
            email="both-import@materials.test",
            password="test-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"materials.view": True, "materials.create": True, "materials.update": True},
        )
        self.client_user = User.objects.create_user(
            email="client-import@materials.test",
            password="test-password-not-in-source",
            role=UserRole.CLIENT,
        )
        self.admin_unrelated = User.objects.create_user(
            email="unrelated-import@materials.test",
            password="test-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"boq.view": True},
        )

        self.category = create_category(user=self.founder, name="Civil Construction", request=None)
        self.subcategory = create_subcategory(
            user=self.founder,
            category=self.category,
            name="Cement",
            request=None,
        )
        self.existing_material = create_material(
            user=self.founder,
            validated_data={
                "subcategory": self.subcategory,
                "name": "OPC 53 Cement",
                "unit": "bag",
                "rate": Decimal("363.00"),
                "supplier": "UltraTech",
            },
            request=None,
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def _make_xlsx(self, rows, headers=None, filename="materials.xlsx"):
        from io import BytesIO
        from django.core.files.uploadedfile import SimpleUploadedFile
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.title = "Materials"
        ws.append(headers if headers is not None else ["category", "subcategory", "name", "unit", "rate", "supplier"])
        for row in rows:
            ws.append(row)
        buf = BytesIO()
        wb.save(buf)
        wb.close()
        return SimpleUploadedFile(
            filename,
            buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    def test_template_download_returns_valid_xlsx_and_enforces_permissions(self):
        from io import BytesIO
        from openpyxl import load_workbook

        url = reverse("material-import-template")
        self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)
        for denied in (self.client_user, self.admin_unrelated):
            self.assertEqual(self.client.get(url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        for allowed in (self.admin_view, self.admin_create, self.founder):
            resp = self.client.get(url, **self._auth(allowed))
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertIn("materials-import-template.xlsx", resp["Content-Disposition"])
            wb = load_workbook(BytesIO(resp.content), data_only=True)
            rows = list(wb.active.iter_rows(values_only=True))
            wb.close()
            self.assertEqual(list(rows[0]), ["category", "subcategory", "name", "unit", "rate", "supplier"])
            self.assertGreaterEqual(len(rows), 2)
            self.assertTrue(str(rows[1][2]).startswith("Example -"))

    def test_valid_preview_has_zero_db_and_audit_side_effects(self):
        upload = self._make_xlsx([
            ["civil construction", "cement", "opc 53 cement", "bag", "380.50", "ultratech"],
            ["Electrical", "Wiring", "Copper Cable 2.5mm", "m", "45.00", "Polycab"],
            ["Civil Construction", "Cement", "OPC 53 Cement", "bag", "363.00", "ACC"],
        ])
        audit_before = AuditLog.objects.count()
        cat_before = MaterialCategory.all_objects.count()
        sub_before = MaterialSubcategory.all_objects.count()
        mat_before = Material.all_objects.count()

        resp = self.client.post(
            reverse("material-import-preview"),
            {"file": upload},
            format="multipart",
            **self._auth(self.founder),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        payload = resp.data["data"]
        self.assertTrue(payload["previewToken"])
        self.assertEqual(payload["summary"]["totalRows"], 3)
        self.assertEqual(payload["summary"]["errorCount"], 0)
        self.assertEqual(payload["summary"]["updateCount"], 1)
        self.assertEqual(payload["summary"]["createCount"], 2)
        self.assertTrue(payload["summary"]["canConfirm"])
        self.assertEqual(payload["rows"][0]["action"], "update")
        self.assertEqual(payload["rows"][0]["existingMaterialId"], self.existing_material.pk)
        self.assertEqual(payload["rows"][0]["existingRate"], "363.00")
        self.assertEqual(payload["rows"][1]["action"], "create")

        self.assertEqual(AuditLog.objects.count(), audit_before)
        self.assertEqual(MaterialCategory.all_objects.count(), cat_before)
        self.assertEqual(MaterialSubcategory.all_objects.count(), sub_before)
        self.assertEqual(Material.all_objects.count(), mat_before)
        self.existing_material.refresh_from_db()
        self.assertEqual(self.existing_material.rate, Decimal("363.00"))

    def test_invalid_file_types_corrupt_xlsx_headers_and_limits_rejected(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        preview_url = reverse("material-import-preview")

        csv_file = SimpleUploadedFile("materials.csv", b"category,subcategory,name,unit,rate\n", content_type="text/csv")
        resp_csv = self.client.post(preview_url, {"file": csv_file}, format="multipart", **self._auth(self.founder))
        self.assertEqual(resp_csv.status_code, status.HTTP_400_BAD_REQUEST)

        corrupt_file = SimpleUploadedFile("bad.xlsx", b"not-a-valid-zip-xlsx", content_type="application/octet-stream")
        resp_corrupt = self.client.post(preview_url, {"file": corrupt_file}, format="multipart", **self._auth(self.founder))
        self.assertEqual(resp_corrupt.status_code, status.HTTP_400_BAD_REQUEST)

        missing_header = self._make_xlsx(
            [["Civil", "Cement", "X", "bag", "100"]],
            headers=["category", "subcategory", "name", "unit"],
        )
        resp_hdr = self.client.post(preview_url, {"file": missing_header}, format="multipart", **self._auth(self.founder))
        self.assertEqual(resp_hdr.status_code, status.HTTP_400_BAD_REQUEST)

        extra_col = self._make_xlsx(
            [["Civil", "Cement", "X", "bag", "100", "S", "extra"]],
            headers=["category", "subcategory", "name", "unit", "rate", "supplier", "discount"],
        )
        resp_extra = self.client.post(preview_url, {"file": extra_col}, format="multipart", **self._auth(self.founder))
        self.assertEqual(resp_extra.status_code, status.HTTP_400_BAD_REQUEST)

        small_valid = self._make_xlsx([["Civil", "Cement", "Tile A", "sqft", "100.00", "Kajaria"]])
        with patch("apps.materials.excel_import.MAX_IMPORT_FILE_BYTES", 128):
            resp_big = self.client.post(preview_url, {"file": small_valid}, format="multipart", **self._auth(self.founder))
        self.assertEqual(resp_big.status_code, status.HTTP_400_BAD_REQUEST)

        three_rows = self._make_xlsx([
            ["Civil", "Cement", "M1", "bag", "10.00", "S1"],
            ["Civil", "Cement", "M2", "bag", "20.00", "S1"],
            ["Civil", "Cement", "M3", "bag", "30.00", "S1"],
        ])
        with patch("apps.materials.excel_import.MAX_IMPORT_ROWS", 2):
            resp_rows = self.client.post(preview_url, {"file": three_rows}, format="multipart", **self._auth(self.founder))
        self.assertEqual(resp_rows.status_code, status.HTTP_400_BAD_REQUEST)

    def test_preview_rate_errors_and_manual_rate_overrides_on_confirm(self):
        upload = self._make_xlsx([
            ["Civil Construction", "Cement", "Blank Rate Mat", "bag", "", "Supplier A"],
            ["Civil Construction", "Cement", "Neg Rate Mat", "bag", "-10", "Supplier A"],
            ["Civil Construction", "Cement", "Three DP Mat", "bag", "12.345", "Supplier A"],
            ["Civil Construction", "Cement", "Huge Rate Mat", "bag", "10000000000.00", "Supplier A"],
        ])
        prev_resp = self.client.post(
            reverse("material-import-preview"),
            {"file": upload},
            format="multipart",
            **self._auth(self.founder),
        )
        self.assertEqual(prev_resp.status_code, status.HTTP_200_OK)
        data = prev_resp.data["data"]
        self.assertEqual(data["summary"]["errorCount"], 4)
        self.assertFalse(data["summary"]["canConfirm"])
        for row in data["rows"]:
            self.assertEqual(row["action"], "error")
            self.assertIn("rate", row["errors"])

        confirm_url = reverse("material-import-confirm")
        token = data["previewToken"]

        # Unfixed errors block confirm
        bad_confirm = self.client.post(
            confirm_url,
            {"previewToken": token, "rateOverrides": {}},
            format="json",
            **self._auth(self.founder),
        )
        self.assertEqual(bad_confirm.status_code, status.HTTP_400_BAD_REQUEST)

        # Unknown row override or negative override rejected without consuming token
        bad_override = self.client.post(
            confirm_url,
            {"previewToken": token, "rateOverrides": {"2": "-5", "99": "10.00"}},
            format="json",
            **self._auth(self.founder),
        )
        self.assertEqual(bad_override.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid manual rateOverrides fix all 4 rows and confirm atomically
        good_confirm = self.client.post(
            confirm_url,
            {
                "previewToken": token,
                "rateOverrides": {"2": "120.50", "3": "220", "4": "330.25", "5": "440.00"},
            },
            format="json",
            **self._auth(self.founder),
        )
        self.assertEqual(good_confirm.status_code, status.HTTP_200_OK)
        self.assertEqual(good_confirm.data["data"]["createdCount"], 4)
        self.assertEqual(Material.objects.get(name="Blank Rate Mat").rate, Decimal("120.50"))
        self.assertEqual(Material.objects.get(name="Three DP Mat").rate, Decimal("330.25"))

    def test_duplicate_rows_in_workbook_rejected_consistently(self):
        upload = self._make_xlsx([
            ["Flooring", "Marble", "Italian Carrara", "sqft", "450.00", "StoneCo"],
            ["flooring", "marble", "italian carrara", "sqft", "460.00", "stoneco"],
        ])
        prev_resp = self.client.post(
            reverse("material-import-preview"),
            {"file": upload},
            format="multipart",
            **self._auth(self.founder),
        )
        self.assertEqual(prev_resp.status_code, status.HTTP_200_OK)
        data = prev_resp.data["data"]
        self.assertEqual(data["summary"]["errorCount"], 2)
        self.assertFalse(data["summary"]["canConfirm"])

        confirm_resp = self.client.post(
            reverse("material-import-confirm"),
            {"previewToken": data["previewToken"]},
            format="json",
            **self._auth(self.founder),
        )
        self.assertEqual(confirm_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Material.objects.filter(name__iexact="Italian Carrara").exists())

    def test_soft_deleted_category_subcategory_and_material_rejected_without_resurrection(self):
        del_cat = create_category(user=self.founder, name="DeletedCat", request=None)
        del_sub_in_active_cat = create_subcategory(
            user=self.founder,
            category=self.category,
            name="DeletedSub",
            request=None,
        )
        del_mat = create_material(
            user=self.founder,
            validated_data={
                "subcategory": self.subcategory,
                "name": "DeletedMat",
                "unit": "bag",
                "rate": Decimal("111.00"),
                "supplier": "VendorD",
            },
            request=None,
        )
        soft_delete_category(user=self.founder, category=del_cat, request=None)
        soft_delete_subcategory(user=self.founder, subcategory=del_sub_in_active_cat, request=None)
        soft_delete_material(user=self.founder, material=del_mat, request=None)

        upload = self._make_xlsx([
            ["deletedcat", "SomeSub", "Mat1", "bag", "100.00", "S"],
            ["Civil Construction", "deletedsub", "Mat2", "bag", "100.00", "S"],
            ["Civil Construction", "Cement", "deletedmat", "bag", "150.00", "vendord"],
        ])
        prev_resp = self.client.post(
            reverse("material-import-preview"),
            {"file": upload},
            format="multipart",
            **self._auth(self.founder),
        )
        self.assertEqual(prev_resp.status_code, status.HTTP_200_OK)
        data = prev_resp.data["data"]
        self.assertEqual(data["summary"]["errorCount"], 3)
        self.assertEqual(data["summary"]["createCount"], 0)
        self.assertEqual(data["summary"]["updateCount"], 0)
        self.assertFalse(data["summary"]["canConfirm"])

        confirm_resp = self.client.post(
            reverse("material-import-confirm"),
            {"previewToken": data["previewToken"]},
            format="json",
            **self._auth(self.founder),
        )
        self.assertEqual(confirm_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(MaterialCategory.all_objects.get(pk=del_cat.pk).is_deleted)
        self.assertTrue(MaterialSubcategory.all_objects.get(pk=del_sub_in_active_cat.pk).is_deleted)
        self.assertTrue(Material.all_objects.get(pk=del_mat.pk).is_deleted)

    def test_preview_token_security_tamper_wrong_user_expiry_and_replay(self):
        upload = self._make_xlsx([
            ["Civil Construction", "Cement", "OPC 53 Cement", "bag", "399.00", "UltraTech"],
        ])
        prev_resp = self.client.post(
            reverse("material-import-preview"),
            {"file": upload},
            format="multipart",
            **self._auth(self.founder),
        )
        token = prev_resp.data["data"]["previewToken"]
        confirm_url = reverse("material-import-confirm")

        # Tampered token
        tampered = token[:-4] + ("AAAA" if not token.endswith("AAAA") else "BBBB")
        self.assertEqual(
            self.client.post(confirm_url, {"previewToken": tampered}, format="json", **self._auth(self.founder)).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Wrong user token
        self.assertEqual(
            self.client.post(confirm_url, {"previewToken": token}, format="json", **self._auth(self.other_founder)).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Expired token
        with patch("apps.materials.excel_import.IMPORT_TOKEN_TTL_SECONDS", -1):
            exp_resp = self.client.post(confirm_url, {"previewToken": token}, format="json", **self._auth(self.founder))
        self.assertEqual(exp_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # First valid confirm succeeds
        with self.captureOnCommitCallbacks(execute=True):
            ok_resp = self.client.post(confirm_url, {"previewToken": token}, format="json", **self._auth(self.founder))
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_resp.data["data"]["updatedCount"], 1)

        # Replay fails
        audit_after_first = AuditLog.objects.count()
        replay_resp = self.client.post(confirm_url, {"previewToken": token}, format="json", **self._auth(self.founder))
        self.assertEqual(replay_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(AuditLog.objects.count(), audit_after_first)

    def test_granular_rbac_for_preview_and_confirm(self):
        preview_url = reverse("material-import-preview")
        confirm_url = reverse("material-import-confirm")

        mixed_file = lambda: self._make_xlsx([
            ["Civil Construction", "Cement", "OPC 53 Cement", "bag", "401.00", "UltraTech"],
            ["Civil Construction", "Cement", "PPC Cement", "bag", "350.00", "UltraTech"],
        ])
        create_only_file = lambda: self._make_xlsx([
            ["Civil Construction", "Cement", "PPC Cement New", "bag", "350.00", "UltraTech"],
        ])
        update_only_file = lambda: self._make_xlsx([
            ["Civil Construction", "Cement", "OPC 53 Cement", "bag", "405.00", "UltraTech"],
        ])

        for denied in (self.admin_view, self.client_user, self.admin_unrelated):
            self.assertEqual(
                self.client.post(preview_url, {"file": mixed_file()}, format="multipart", **self._auth(denied)).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.post(confirm_url, {"previewToken": "dummy"}, format="json", **self._auth(denied)).status_code,
                status.HTTP_403_FORBIDDEN,
            )
        self.assertEqual(self.client.post(preview_url, {"file": mixed_file()}, format="multipart").status_code, status.HTTP_401_UNAUTHORIZED)

        # admin_create alone cannot confirm mixed creates+updates
        p_create_mixed = self.client.post(preview_url, {"file": mixed_file()}, format="multipart", **self._auth(self.admin_create))
        self.assertEqual(p_create_mixed.status_code, status.HTTP_200_OK)
        c_create_mixed = self.client.post(
            confirm_url,
            {"previewToken": p_create_mixed.data["data"]["previewToken"]},
            format="json",
            **self._auth(self.admin_create),
        )
        self.assertEqual(c_create_mixed.status_code, status.HTTP_403_FORBIDDEN)

        # admin_update alone cannot confirm mixed creates+updates
        p_upd_mixed = self.client.post(preview_url, {"file": mixed_file()}, format="multipart", **self._auth(self.admin_update))
        self.assertEqual(p_upd_mixed.status_code, status.HTTP_200_OK)
        c_upd_mixed = self.client.post(
            confirm_url,
            {"previewToken": p_upd_mixed.data["data"]["previewToken"]},
            format="json",
            **self._auth(self.admin_update),
        )
        self.assertEqual(c_upd_mixed.status_code, status.HTTP_403_FORBIDDEN)

        # admin_create succeeds on create-only workbook
        p_co = self.client.post(preview_url, {"file": create_only_file()}, format="multipart", **self._auth(self.admin_create))
        c_co = self.client.post(
            confirm_url,
            {"previewToken": p_co.data["data"]["previewToken"]},
            format="json",
            **self._auth(self.admin_create),
        )
        self.assertEqual(c_co.status_code, status.HTTP_200_OK)
        self.assertEqual(c_co.data["data"]["createdCount"], 1)

        # admin_update succeeds on update-only workbook
        p_uo = self.client.post(preview_url, {"file": update_only_file()}, format="multipart", **self._auth(self.admin_update))
        c_uo = self.client.post(
            confirm_url,
            {"previewToken": p_uo.data["data"]["previewToken"]},
            format="json",
            **self._auth(self.admin_update),
        )
        self.assertEqual(c_uo.status_code, status.HTTP_200_OK)
        self.assertEqual(c_uo.data["data"]["updatedCount"], 1)

        # admin_both succeeds on mixed workbook
        p_both = self.client.post(
            preview_url,
            {
                "file": self._make_xlsx([
                    ["Civil Construction", "Cement", "OPC 53 Cement", "bag", "415.00", "UltraTech"],
                    ["Civil Construction", "Cement", "OPC 43 Cement", "bag", "345.00", "UltraTech"],
                ])
            },
            format="multipart",
            **self._auth(self.admin_both),
        )
        c_both = self.client.post(
            confirm_url,
            {"previewToken": p_both.data["data"]["previewToken"]},
            format="json",
            **self._auth(self.admin_both),
        )
        self.assertEqual(c_both.status_code, status.HTTP_200_OK)
        self.assertEqual(c_both.data["data"]["createdCount"], 1)
        self.assertEqual(c_both.data["data"]["updatedCount"], 1)

    def test_atomic_rollback_on_mid_batch_audit_failure(self):
        upload = self._make_xlsx([
            ["NewRollbackCat", "NewRollbackSub", "New Rollback Mat", "nos", "50.00", "V1"],
            ["Civil Construction", "Cement", "OPC 53 Cement", "bag", "999.00", "UltraTech"],
        ])
        prev_resp = self.client.post(
            reverse("material-import-preview"),
            {"file": upload},
            format="multipart",
            **self._auth(self.founder),
        )
        token = prev_resp.data["data"]["previewToken"]
        audit_before = AuditLog.objects.count()
        cat_before = MaterialCategory.all_objects.count()
        sub_before = MaterialSubcategory.all_objects.count()
        mat_before = Material.all_objects.count()

        with patch("apps.materials.services.log_update", side_effect=RuntimeError("Audit write failed")):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    reverse("material-import-confirm"),
                    {"previewToken": token},
                    format="json",
                    **self._auth(self.founder),
                )

        self.assertEqual(AuditLog.objects.count(), audit_before)
        self.assertEqual(MaterialCategory.all_objects.count(), cat_before)
        self.assertEqual(MaterialSubcategory.all_objects.count(), sub_before)
        self.assertEqual(Material.all_objects.count(), mat_before)
        self.existing_material.refresh_from_db()
        self.assertEqual(self.existing_material.rate, Decimal("363.00"))

        # Retry succeeds after rollback because token was not consumed
        retry_resp = self.client.post(
            reverse("material-import-confirm"),
            {"previewToken": token},
            format="json",
            **self._auth(self.founder),
        )
        self.assertEqual(retry_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(retry_resp.data["data"]["createdCount"], 1)
        self.assertEqual(retry_resp.data["data"]["updatedCount"], 1)

    def test_unchanged_rows_produce_zero_db_writes_and_audit_logs(self):
        upload = self._make_xlsx([
            ["Civil Construction", "Cement", "OPC 53 Cement", "bag", "363.00", "UltraTech"],
        ])
        prev_resp = self.client.post(
            reverse("material-import-preview"),
            {"file": upload},
            format="multipart",
            **self._auth(self.founder),
        )
        self.assertEqual(prev_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(prev_resp.data["data"]["summary"]["unchangedCount"], 1)
        audit_before = AuditLog.objects.count()

        confirm_resp = self.client.post(
            reverse("material-import-confirm"),
            {"previewToken": prev_resp.data["data"]["previewToken"]},
            format="json",
            **self._auth(self.founder),
        )
        self.assertEqual(confirm_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(confirm_resp.data["data"]["unchangedCount"], 1)
        self.assertEqual(confirm_resp.data["data"]["createdCount"], 0)
        self.assertEqual(confirm_resp.data["data"]["updatedCount"], 0)
        self.assertEqual(AuditLog.objects.count(), audit_before)

    def test_existing_pk_and_historical_boq_and_frozen_quotation_rates_preserved(self):
        from apps.quotations.constants import LineItemSource, QuotationStatus
        from apps.quotations.models import Quotation, QuotationLineItem, QuotationVersion

        cli = create_client(user=self.founder, validated_data={"name": "Import Client", "email": "impcli@materials.test"}, request=None)
        project = create_project(user=self.founder, validated_data={"client": cli, "name": "Import Villa", "status": ProjectStatus.PLANNING}, request=None)
        boq = create_boq(user=self.founder, project=project, request=None)
        fa = create_floor_area(user=self.founder, boq=boq, name="Ground", request=None)
        bcat = create_boq_category(user=self.founder, floor_area=fa, name="Civil", request=None)
        boq_item = create_boq_item(
            user=self.founder,
            category=bcat,
            material=self.existing_material,
            unit="bag",
            quantity=Decimal("10.00"),
            rate=Decimal("363.00"),
            request=None,
        )
        quotation = Quotation.objects.create(project=project, title="Frozen Q", status=QuotationStatus.SENT)
        q_ver = QuotationVersion.objects.create(
            quotation=quotation,
            version_number=1,
            subtotal=Decimal("3630.00"),
            grand_total=Decimal("3630.00"),
            is_frozen=True,
        )
        q_item = QuotationLineItem.objects.create(
            version=q_ver,
            source=LineItemSource.BOQ,
            boq_item=boq_item,
            description="OPC 53 Cement",
            quantity=Decimal("10.00"),
            unit="bag",
            rate=Decimal("363.00"),
            amount=Decimal("3630.00"),
        )

        original_pk = self.existing_material.pk
        upload = self._make_xlsx([
            ["Civil Construction", "Cement", "OPC 53 Cement", "bag", "410.00", "UltraTech"],
        ])
        prev_resp = self.client.post(
            reverse("material-import-preview"),
            {"file": upload},
            format="multipart",
            **self._auth(self.founder),
        )
        confirm_resp = self.client.post(
            reverse("material-import-confirm"),
            {"previewToken": prev_resp.data["data"]["previewToken"]},
            format="json",
            **self._auth(self.founder),
        )
        self.assertEqual(confirm_resp.status_code, status.HTTP_200_OK)

        self.existing_material.refresh_from_db()
        boq_item.refresh_from_db()
        q_item.refresh_from_db()
        self.assertEqual(self.existing_material.pk, original_pk)
        self.assertEqual(self.existing_material.rate, Decimal("410.00"))
        self.assertEqual(boq_item.material_id, original_pk)
        self.assertEqual(boq_item.rate, Decimal("363.00"))
        self.assertEqual(q_item.rate, Decimal("363.00"))
        self.assertTrue(
            AuditLog.objects.filter(
                entity_id=original_pk,
                action=AuditAction.UPDATE,
            ).exists()
        )


class MaterialsF5B1LifecyclePolishTests(APITestCase):
    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder-f5b1@materials.test",
            password="test-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_restore = User.objects.create_user(
            email="restore-f5b1@materials.test",
            password="test-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"materials.view": True, "materials.restore": True},
        )
        self.category = create_category(user=self.founder, name="F5B1 Tiles", request=None)
        self.subcategory = create_subcategory(
            user=self.founder,
            category=self.category,
            name="Vitrified",
            request=None,
        )
        self.material = create_material(
            user=self.founder,
            validated_data={
                "subcategory": self.subcategory,
                "name": "GVT Tile 600x600",
                "unit": "sqft",
                "rate": Decimal("95.00"),
                "supplier": "Kajaria",
            },
            request=None,
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_restore_audit_failure_rolls_back_category_subcategory_and_material(self):
        from apps.materials.services import restore_category, restore_material, restore_subcategory

        cat2 = create_category(user=self.founder, name="F5B1 Rollback Cat", request=None)
        sub2 = create_subcategory(user=self.founder, category=self.category, name="F5B1 Rollback Sub", request=None)
        mat2 = create_material(
            user=self.founder,
            validated_data={
                "subcategory": self.subcategory,
                "name": "F5B1 Rollback Mat",
                "unit": "nos",
                "rate": Decimal("50.00"),
                "supplier": "VendorR",
            },
            request=None,
        )
        soft_delete_category(user=self.founder, category=cat2, request=None)
        soft_delete_subcategory(user=self.founder, subcategory=sub2, request=None)
        soft_delete_material(user=self.founder, material=mat2, request=None)

        audit_before = AuditLog.objects.count()
        with patch("apps.materials.services.log_update", side_effect=RuntimeError("Restore audit failed")):
            with self.assertRaises(RuntimeError):
                restore_category(user=self.founder, category_id=cat2.pk, request=None)
            with self.assertRaises(RuntimeError):
                restore_subcategory(user=self.founder, subcategory_id=sub2.pk, request=None)
            with self.assertRaises(RuntimeError):
                restore_material(user=self.founder, material_id=mat2.pk, request=None)

        cat2.refresh_from_db()
        sub2.refresh_from_db()
        mat2.refresh_from_db()
        self.assertTrue(cat2.is_deleted)
        self.assertTrue(sub2.is_deleted)
        self.assertTrue(mat2.is_deleted)
        self.assertIsNotNone(cat2.deleted_at)
        self.assertIsNotNone(sub2.deleted_at)
        self.assertIsNotNone(mat2.deleted_at)
        self.assertEqual(AuditLog.objects.count(), audit_before)

    def test_permanent_delete_audit_failure_rolls_back_category_subcategory_and_material(self):
        from apps.materials.services import (
            permanent_delete_category,
            permanent_delete_material,
            permanent_delete_subcategory,
        )

        cat2 = create_category(user=self.founder, name="F5B1 Perm Cat", request=None)
        sub2 = create_subcategory(user=self.founder, category=self.category, name="F5B1 Perm Sub", request=None)
        mat2 = create_material(
            user=self.founder,
            validated_data={
                "subcategory": self.subcategory,
                "name": "F5B1 Perm Mat",
                "unit": "nos",
                "rate": Decimal("75.00"),
                "supplier": "VendorP",
            },
            request=None,
        )
        soft_delete_category(user=self.founder, category=cat2, request=None)
        soft_delete_subcategory(user=self.founder, subcategory=sub2, request=None)
        soft_delete_material(user=self.founder, material=mat2, request=None)

        audit_before = AuditLog.objects.count()
        with patch("apps.materials.services.log_delete", side_effect=RuntimeError("Permanent delete audit failed")):
            with self.assertRaises(RuntimeError):
                permanent_delete_category(user=self.founder, category_id=cat2.pk, request=None)
            with self.assertRaises(RuntimeError):
                permanent_delete_subcategory(user=self.founder, subcategory_id=sub2.pk, request=None)
            with self.assertRaises(RuntimeError):
                permanent_delete_material(user=self.founder, material_id=mat2.pk, request=None)

        self.assertTrue(MaterialCategory.all_objects.filter(pk=cat2.pk, is_deleted=True).exists())
        self.assertTrue(MaterialSubcategory.all_objects.filter(pk=sub2.pk, is_deleted=True).exists())
        self.assertTrue(Material.all_objects.filter(pk=mat2.pk, is_deleted=True).exists())
        self.assertEqual(AuditLog.objects.count(), audit_before)

    def test_duplicate_active_material_blocks_restore_without_modifying_either_record(self):
        from apps.materials.services import DuplicateNameError, restore_material

        deleted_dup = create_material(
            user=self.founder,
            validated_data={
                "subcategory": self.subcategory,
                "name": " gvt tile 600x600 ",
                "unit": "box",
                "rate": Decimal("88.00"),
                "supplier": " KAJARIA ",
            },
            request=None,
        )
        soft_delete_material(user=self.founder, material=deleted_dup, request=None)
        audit_before = AuditLog.objects.count()

        with self.assertRaises(DuplicateNameError):
            restore_material(user=self.admin_restore, material_id=deleted_dup.pk, request=None)

        resp = self.client.post(
            reverse("material-restore", kwargs={"material_id": deleted_dup.pk}),
            {},
            format="json",
            **self._auth(self.admin_restore),
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", resp.data["errors"])

        self.material.refresh_from_db()
        deleted_dup.refresh_from_db()
        self.assertFalse(self.material.is_deleted)
        self.assertEqual(self.material.rate, Decimal("95.00"))
        self.assertTrue(deleted_dup.is_deleted)
        self.assertEqual(deleted_dup.rate, Decimal("88.00"))
        self.assertEqual(AuditLog.objects.count(), audit_before)

    def test_active_selectors_exclude_records_with_deleted_parents(self):
        from apps.materials.selectors import (
            get_active_material,
            get_active_subcategory,
            list_materials,
            list_subcategories,
        )

        # Simulate orphan deleted-parent rows in DB
        orphan_cat = create_category(user=self.founder, name="F5B1 Orphan Cat", request=None)
        orphan_sub_under_del_cat = create_subcategory(
            user=self.founder,
            category=orphan_cat,
            name="Orphan Subcat",
            request=None,
        )
        mat_under_del_cat = create_material(
            user=self.founder,
            validated_data={
                "subcategory": orphan_sub_under_del_cat,
                "name": "Mat Under Del Cat",
                "unit": "bag",
                "rate": Decimal("300.00"),
                "supplier": "S1",
            },
            request=None,
        )
        del_sub_under_active_cat = create_subcategory(
            user=self.founder,
            category=self.category,
            name="Orphan Sub Only",
            request=None,
        )
        mat_under_del_sub = create_material(
            user=self.founder,
            validated_data={
                "subcategory": del_sub_under_active_cat,
                "name": "Mat Under Del Sub",
                "unit": "bag",
                "rate": Decimal("310.00"),
                "supplier": "S2",
            },
            request=None,
        )

        MaterialCategory.all_objects.filter(pk=orphan_cat.pk).update(is_deleted=True)
        MaterialSubcategory.all_objects.filter(pk=del_sub_under_active_cat.pk).update(is_deleted=True)

        active_subs = list_subcategories(user=self.founder)
        self.assertFalse(active_subs.filter(pk=orphan_sub_under_del_cat.pk).exists())
        self.assertTrue(active_subs.filter(pk=self.subcategory.pk).exists())
        self.assertIsNone(get_active_subcategory(orphan_sub_under_del_cat.pk, user=self.founder))

        active_mats = list_materials(user=self.founder)
        self.assertFalse(active_mats.filter(pk=mat_under_del_cat.pk).exists())
        self.assertFalse(active_mats.filter(pk=mat_under_del_sub.pk).exists())
        self.assertTrue(active_mats.filter(pk=self.material.pk).exists())
        self.assertIsNone(get_active_material(mat_under_del_cat.pk, user=self.founder))
        self.assertIsNone(get_active_material(mat_under_del_sub.pk, user=self.founder))

        self.assertEqual(
            self.client.get(reverse("material-detail", kwargs={"material_id": mat_under_del_sub.pk}), **self._auth(self.founder)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(reverse("material-subcategory-detail", kwargs={"subcategory_id": orphan_sub_under_del_cat.pk}), **self._auth(self.founder)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_manual_pricing_and_sqlite_locking_compatibility(self):
        from django.db import transaction
        from apps.materials.services import _lock_queryset

        with transaction.atomic():
            qs = _lock_queryset(Material.all_objects.filter(pk=self.material.pk))
            self.assertEqual(qs.first().pk, self.material.pk)

        patch_resp = self.client.patch(
            reverse("material-detail", kwargs={"material_id": self.material.pk}),
            {"rate": "112.50"},
            format="json",
            **self._auth(self.founder),
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["material"]["rate"], "112.50")

    def test_single_import_view_definitions_in_views_module(self):
        from pathlib import Path
        import apps.materials.views as views_mod

        src = Path(views_mod.__file__).read_text(encoding="utf-8")
        for cls_name in ("MaterialImportTemplateView", "MaterialImportPreviewView", "MaterialImportConfirmView"):
            self.assertEqual(src.count(f"class {cls_name}("), 1, f"Expected single definition of {cls_name}")




