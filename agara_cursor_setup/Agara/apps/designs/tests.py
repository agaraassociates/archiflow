from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.clients.services import create_client
from apps.designs.constants import DesignStatus, DesignType
from apps.designs.models import Design
from apps.designs.selectors import get_active_design
from apps.designs.serializers import DesignCreateSerializer, DesignUpdateSerializer
from apps.designs.services import create_design
from apps.projects.constants import ProjectStatus
from apps.projects.services import create_project, soft_delete_project
from integrations.cloudinary.service import CloudinaryUploadError, MAX_DESIGN_FILE_SIZE_BYTES

MOCK_UPLOAD_RESULT = {
    "cloudinary_public_id": "designs/project_1/plan",
    "secure_url": "https://res.cloudinary.com/test/raw/upload/v1/designs/project_1/plan.pdf",
    "resource_type": "raw",
    "original_filename": "plan.pdf",
    "file_type": "application/pdf",
    "file_size": 1024,
}


def sample_file(name="plan.pdf", content=b"pdf-content", content_type="application/pdf"):
    return SimpleUploadedFile(name, content, content_type=content_type)


class DesignAPITestCase(APITestCase):
    def setUp(self):
        super().setUp()
        # Safeguard: prevent any unmocked call from reaching real Cloudinary
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: unmocked call attempted to connect to real Cloudinary!"),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.admin = User.objects.create_superuser(
            email="admin@designs.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Design Client"},
            request=None,
        )
        self.project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Design Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )

    def _create_payload(self, **overrides):
        data = {
            "project_id": self.project.pk,
            "name": "Ground Floor Plan",
            "design_type": DesignType.FLOOR_PLAN,
            "status": DesignStatus.DRAFT,
            "version_label": "v1.0",
        }
        data.update(overrides)
        return data

    def _create_design(self, **overrides):
        payload = self._create_payload(**overrides)
        file = overrides.pop("file", sample_file())
        response = self.client.post(
            reverse("design-list-create"),
            {**payload, "file": file},
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("design", response.data)
        self.assertIn("data", response.data)
        return response.data["data"]

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_create_design_response_contract(self, _mock_upload):
        response = self.client.post(
            reverse("design-list-create"),
            {**self._create_payload(), "file": sample_file()},
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(list(response.data.keys()), ["success", "data"])
        self.assertNotIn("design", response.data)
        self.assertTrue(response.data["success"])
        item = response.data["data"]
        expected_fields = [
            "id",
            "project",
            "projectId",
            "projectName",
            "name",
            "type",
            "status",
            "version",
            "cloudinaryPublicId",
            "secureUrl",
            "thumbnail",
            "resourceType",
            "originalFilename",
            "fileType",
            "fileSize",
            "uploadedBy",
            "createdAt",
            "updatedAt",
            "isDeleted",
            "deletedAt",
            "deletedBy",
        ]
        self.assertEqual(list(item.keys()), expected_fields)

        self.assertIsInstance(item["project"], dict)
        self.assertEqual(item["cloudinaryPublicId"], MOCK_UPLOAD_RESULT["cloudinary_public_id"])
        self.assertEqual(item["secureUrl"], MOCK_UPLOAD_RESULT["secure_url"])
        self.assertEqual(item["thumbnail"], MOCK_UPLOAD_RESULT["secure_url"])
        self.assertEqual(item["resourceType"], MOCK_UPLOAD_RESULT["resource_type"])
        self.assertEqual(item["originalFilename"], MOCK_UPLOAD_RESULT["original_filename"])
        self.assertEqual(item["fileType"], MOCK_UPLOAD_RESULT["file_type"])
        self.assertEqual(item["fileSize"], MOCK_UPLOAD_RESULT["file_size"])

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_design_belongs_to_project(self, _mock_upload):
        design = self._create_design()
        self.assertEqual(design["project"]["id"], self.project.pk)

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_deleted_project_rejected(self, _mock_upload):
        soft_delete_project(user=self.admin, project=self.project, request=None)
        response = self.client.post(
            reverse("design-list-create"),
            {**self._create_payload(), "file": sample_file()},
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("project_id", response.data["errors"])

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_design_types(self, _mock_upload):
        for design_type, _label in DesignType.CHOICES:
            with self.subTest(design_type=design_type):
                design = self._create_design(
                    name=f"Design {design_type}",
                    design_type=design_type,
                )
                self.assertEqual(design["type"], design_type)

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_design_statuses(self, _mock_upload):
        for design_status, _label in DesignStatus.CHOICES:
            with self.subTest(status=design_status):
                design = self._create_design(
                    name=f"Design {design_status}",
                    status=design_status,
                )
                self.assertEqual(design["status"], design_status)

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    @patch("apps.designs.services.delete_file", return_value=True)
    def test_design_crud(self, _mock_delete, _mock_upload):
        design = self._create_design()

        detail_response = self.client.get(
            reverse("design-detail", kwargs={"design_id": design["id"]}),
            **self.auth_header,
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list(detail_response.data.keys()), ["success", "data"])
        self.assertNotIn("design", detail_response.data)
        self.assertTrue(detail_response.data["success"])
        self.assertEqual(detail_response.data["data"]["id"], design["id"])

        list_response = self.client.get(
            reverse("design-list-create"),
            {"project_id": self.project.pk},
            **self.auth_header,
        )
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["count"], 1)

        patch_response = self.client.patch(
            reverse("design-detail", kwargs={"design_id": design["id"]}),
            {"name": "Updated Plan", "status": DesignStatus.REVIEWED},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list(patch_response.data.keys()), ["success", "data"])
        self.assertNotIn("design", patch_response.data)
        self.assertEqual(patch_response.data["data"]["name"], "Updated Plan")
        self.assertEqual(patch_response.data["data"]["status"], DesignStatus.REVIEWED)

        delete_response = self.client.delete(
            reverse("design-detail", kwargs={"design_id": design["id"]}),
            **self.auth_header,
        )
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        _mock_delete.assert_not_called()


    def test_invalid_type_and_status_rejected(self):
        with patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT):
            bad_type = self.client.post(
                reverse("design-list-create"),
                {
                    **self._create_payload(design_type="invalid_type"),
                    "file": sample_file(),
                },
                format="multipart",
                **self.auth_header,
            )
            self.assertEqual(bad_type.status_code, status.HTTP_400_BAD_REQUEST)

            bad_status = self.client.post(
                reverse("design-list-create"),
                {
                    **self._create_payload(status="invalid_status"),
                    "file": sample_file(),
                },
                format="multipart",
                **self.auth_header,
            )
            self.assertEqual(bad_status.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_required_fields_rejected(self):
        response = self.client.post(
            reverse("design-list-create"),
            {"project_id": self.project.pk},
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_cloudinary_upload_called_on_create(self, mock_upload):
        self._create_design()
        mock_upload.assert_called_once()
        _, kwargs = mock_upload.call_args
        self.assertIn("designs/project_", kwargs["folder"])

    def test_unmocked_cloudinary_call_aborts_with_safety_violation(self):
        """Verify that an unmocked call attempting to reach Cloudinary raises RuntimeError."""
        from integrations.cloudinary.service import delete_file

        with self.assertRaises(RuntimeError) as ctx:
            delete_file(public_id="unmocked_safety_test_id")
        self.assertIn("Test safety violation", str(ctx.exception))

    @patch("apps.designs.services.delete_file", return_value=True)
    @patch("apps.designs.services.upload_file")
    def test_file_replacement_behavior(self, mock_upload, mock_delete):
        mock_upload.side_effect = [
            MOCK_UPLOAD_RESULT,
            {
                **MOCK_UPLOAD_RESULT,
                "cloudinary_public_id": "designs/project_1/plan-v2",
                "secure_url": "https://res.cloudinary.com/test/raw/upload/v1/designs/project_1/plan-v2.pdf",
                "original_filename": "plan-v2.pdf",
            },
        ]
        design = self._create_design()
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.patch(
                reverse("design-detail", kwargs={"design_id": design["id"]}),
                {"file": sample_file(name="plan-v2.pdf")},
                format="multipart",
                **self.auth_header,
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(mock_upload.call_count, 2)
        mock_delete.assert_called_once()

    @patch("apps.designs.services.upload_file", side_effect=CloudinaryUploadError())
    def test_cloudinary_failure_handling(self, _mock_upload):
        response = self.client.post(
            reverse("design-list-create"),
            {**self._create_payload(), "file": sample_file()},
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("file", response.data["errors"])
        self.assertFalse(Design.objects.exists())

    def test_design_upload_below_500mb_accepted(self):
        file_below = sample_file("below.pdf")
        file_below.size = MAX_DESIGN_FILE_SIZE_BYTES - 1024
        serializer = DesignCreateSerializer(
            data={
                **self._create_payload(),
                "file": file_below,
            }
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

        with patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT):
            response = self.client.post(
                reverse("design-list-create"),
                {**self._create_payload(), "file": sample_file()},
                format="multipart",
                **self.auth_header,
            )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_design_upload_exactly_at_500mb_accepted(self):
        file_exact = sample_file("exact_500mb.pdf")
        file_exact.size = MAX_DESIGN_FILE_SIZE_BYTES
        serializer = DesignCreateSerializer(
            data={
                **self._create_payload(),
                "file": file_exact,
            }
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_design_upload_above_500mb_rejected(self):
        file_above = sample_file("above_500mb.pdf")
        file_above.size = MAX_DESIGN_FILE_SIZE_BYTES + 1
        serializer = DesignCreateSerializer(
            data={
                **self._create_payload(),
                "file": file_above,
            }
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("file", serializer.errors)
        self.assertEqual(
            serializer.errors["file"],
            ["Uploaded file exceeds the maximum allowed size of 500 MB."],
        )

    def test_patch_design_with_oversized_file_rejected(self):
        oversized_file = sample_file("oversized.pdf")
        oversized_file.size = MAX_DESIGN_FILE_SIZE_BYTES + 1
        serializer = DesignUpdateSerializer(
            data={"file": oversized_file},
            partial=True,
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("file", serializer.errors)
        self.assertEqual(
            serializer.errors["file"],
            ["Uploaded file exceeds the maximum allowed size of 500 MB."],
        )

    def test_validate_upload_file_above_500mb_rejected(self):
        from integrations.cloudinary.service import InvalidUploadFileError, validate_upload_file
        file_above = sample_file("above_500mb.pdf")
        file_above.size = MAX_DESIGN_FILE_SIZE_BYTES + 1
        with self.assertRaises(InvalidUploadFileError) as ctx:
            validate_upload_file(file_above)
        self.assertEqual(
            str(ctx.exception),
            "Uploaded file exceeds the maximum allowed size of 500 MB.",
        )

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_audit_logging(self, _mock_upload):
        design = self._create_design()
        design_id = design["id"]

        self.client.patch(
            reverse("design-detail", kwargs={"design_id": design_id}),
            {"status": DesignStatus.UNDER_REVIEW},
            format="json",
            **self.auth_header,
        )
        with patch("apps.designs.services.delete_file", return_value=True):
            self.client.delete(
                reverse("design-detail", kwargs={"design_id": design_id}),
                **self.auth_header,
            )

        actions = list(
            AuditLog.objects.filter(entity_type="Design", entity_id=str(design_id))
            .order_by("id")
            .values_list("action", flat=True)
        )
        self.assertEqual(actions, [AuditAction.CREATE, AuditAction.UPDATE, AuditAction.DELETE])

    def test_unauthenticated_request_rejected(self):
        response = self.client.get(reverse("design-list-create"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_non_admin_request_rejected(self):
        regular_user = User.objects.create_user(
            email="user@designs.test",
            password="test-user-password-not-in-source",
        )
        token = Token.objects.create(user=regular_user)
        response = self.client.get(
            reverse("design-list-create"),
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    @patch("apps.designs.services.delete_file", return_value=True)
    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_end_to_end_design_api_smoke(self, _mock_upload, _mock_delete):
        design = self._create_design(
            name="Living Room Render",
            design_type=DesignType.THREE_D_RENDER,
            status=DesignStatus.UNDER_REVIEW,
            version_label="v3.0",
        )
        self.assertEqual(design["secureUrl"], MOCK_UPLOAD_RESULT["secure_url"])
        self.assertEqual(design["version"], "v3.0")

        list_response = self.client.get(
            reverse("design-list-create"),
            {"project_id": self.project.pk, "design_type": DesignType.THREE_D_RENDER},
            **self.auth_header,
        )
        self.assertEqual(list_response.data["count"], 1)

        self.client.delete(
            reverse("design-detail", kwargs={"design_id": design["id"]}),
            **self.auth_header,
        )
        after_delete = self.client.get(
            reverse("design-list-create"),
            {"project_id": self.project.pk},
            **self.auth_header,
        )
        self.assertEqual(after_delete.data["count"], 0)

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_soft_deleted_design_excluded_from_queries(self, _mock_upload):
        design = self._create_design()
        record = Design.objects.get(pk=design["id"])
        record.is_deleted = True
        record.save(update_fields=["is_deleted"])

        self.assertIsNone(get_active_design(design["id"], user=self.admin))

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_service_create_without_request(self, _mock_upload):
        design = create_design(
            user=self.admin,
            project=self.project,
            validated_data={
                "name": "Service Created",
                "design_type": DesignType.CAD,
                "status": DesignStatus.DRAFT,
                "version_label": "v1",
            },
            uploaded_file=sample_file(name="cad.dwg", content=b"cad", content_type="application/octet-stream"),
            request=None,
        )
        self.assertEqual(design.project_id, self.project.pk)
        self.assertEqual(design.name, "Service Created")
        self.assertEqual(design.design_type, DesignType.CAD)

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_frontend_contract_envelope_and_aliases(self, _mock_upload):
        design = self._create_design(
            name="Living Room 3D Render",
            design_type=DesignType.THREE_D_RENDER,
            status=DesignStatus.APPROVED,
            version_label="v3.0",
        )
        expected_keys = {
            "id",
            "project",
            "projectId",
            "projectName",
            "name",
            "type",
            "status",
            "version",
            "cloudinaryPublicId",
            "secureUrl",
            "thumbnail",
            "resourceType",
            "originalFilename",
            "fileType",
            "fileSize",
            "uploadedBy",
            "createdAt",
            "updatedAt",
            "isDeleted",
            "deletedAt",
            "deletedBy",
        }
        self.assertEqual(set(design.keys()), expected_keys)

        self.assertEqual(design["projectId"], self.project.pk)
        self.assertNotIn("project_id", design)
        self.assertNotIn("design_type", design)
        self.assertNotIn("version_label", design)
        self.assertEqual(design["projectName"], self.project.name)
        self.assertEqual(design["type"], DesignType.THREE_D_RENDER)
        self.assertEqual(design["version"], "v3.0")
        self.assertEqual(design["thumbnail"], MOCK_UPLOAD_RESULT["secure_url"])
        self.assertEqual(design["secureUrl"], MOCK_UPLOAD_RESULT["secure_url"])
        self.assertEqual(design["cloudinaryPublicId"], MOCK_UPLOAD_RESULT["cloudinary_public_id"])
        self.assertIn("updatedAt", design)
        self.assertIn("createdAt", design)
        self.assertIn("uploadedBy", design)

        # GET detail envelope
        detail_res = self.client.get(
            reverse("design-detail", kwargs={"design_id": design["id"]}),
            **self.auth_header,
        )
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertTrue(detail_res.data["success"])
        self.assertIn("data", detail_res.data)
        self.assertEqual(detail_res.data["data"]["id"], design["id"])

        # GET list envelope
        list_res = self.client.get(
            reverse("design-list-create"),
            **self.auth_header,
        )
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertTrue(list_res.data["success"])
        self.assertIn("data", list_res.data)
        self.assertNotIn("results", list_res.data)
        self.assertEqual(list_res.data["count"], 1)
        self.assertIsNone(list_res.data["next"])
        self.assertIsNone(list_res.data["previous"])
        self.assertIsInstance(list_res.data["data"], list)

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_camel_case_input_tolerance_post_and_patch(self, _mock_upload):
        # POST with projectId, type, version
        post_res = self.client.post(
            reverse("design-list-create"),
            {
                "projectId": self.project.pk,
                "name": "CamelCase Floor Plan",
                "type": DesignType.FLOOR_PLAN,
                "version": "v1.2",
                "status": DesignStatus.PENDING_CLIENT,
                "file": sample_file(),
            },
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(post_res.status_code, status.HTTP_201_CREATED)
        self.assertIn("data", post_res.data)
        item = post_res.data["data"]
        self.assertEqual(item["projectId"], self.project.pk)
        self.assertEqual(item["type"], DesignType.FLOOR_PLAN)
        self.assertEqual(item["version"], "v1.2")
        self.assertEqual(item["status"], DesignStatus.PENDING_CLIENT)

        # PATCH with type, version
        patch_res = self.client.patch(
            reverse("design-detail", kwargs={"design_id": item["id"]}),
            {
                "type": DesignType.CAD,
                "version": "v2.0",
                "status": DesignStatus.REVISION_REQUIRED,
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertIn("data", patch_res.data)
        updated = patch_res.data["data"]
        self.assertEqual(updated["type"], DesignType.CAD)
        self.assertEqual(updated["version"], "v2.0")
        self.assertEqual(updated["status"], DesignStatus.REVISION_REQUIRED)

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_client_id_and_clientId_filtering(self, _mock_upload):
        self._create_design(name="Client Design 1")

        # Create another client and project
        other_client = create_client(
            user=self.admin,
            validated_data={"name": "Other Client"},
            request=None,
        )
        other_project = create_project(
            user=self.admin,
            validated_data={"client": other_client, "name": "Other Project", "status": ProjectStatus.PLANNING},
            request=None,
        )
        self._create_design(project_id=other_project.pk, name="Other Client Design")

        # Filter by client_id
        res_snake = self.client.get(
            reverse("design-list-create"),
            {"client_id": self.client_record.pk},
            **self.auth_header,
        )
        self.assertEqual(res_snake.status_code, status.HTTP_200_OK)
        self.assertEqual(res_snake.data["count"], 1)
        self.assertEqual(res_snake.data["data"][0]["projectName"], self.project.name)

        # Filter by clientId
        res_camel = self.client.get(
            reverse("design-list-create"),
            {"clientId": self.client_record.pk},
            **self.auth_header,
        )
        self.assertEqual(res_camel.status_code, status.HTTP_200_OK)
        self.assertEqual(res_camel.data["count"], 1)

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_project_id_and_projectId_filtering(self, _mock_upload):
        self._create_design(name="Project Design 1")

        res_snake = self.client.get(
            reverse("design-list-create"),
            {"project_id": self.project.pk},
            **self.auth_header,
        )
        self.assertEqual(res_snake.status_code, status.HTTP_200_OK)
        self.assertEqual(res_snake.data["count"], 1)

        res_camel = self.client.get(
            reverse("design-list-create"),
            {"projectId": self.project.pk},
            **self.auth_header,
        )
        self.assertEqual(res_camel.status_code, status.HTTP_200_OK)
        self.assertEqual(res_camel.data["count"], 1)

    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_frontend_confirmed_statuses_allowed(self, _mock_upload):
        for status_val in [DesignStatus.APPROVED, DesignStatus.PENDING_CLIENT, DesignStatus.REVISION_REQUIRED, DesignStatus.REVIEW]:
            with self.subTest(status=status_val):
                res = self.client.post(
                    reverse("design-list-create"),
                    {
                        **self._create_payload(status=status_val),
                        "file": sample_file(),
                    },
                    format="multipart",
                    **self.auth_header,
                )
                self.assertEqual(res.status_code, status.HTTP_201_CREATED)
                self.assertEqual(res.data["data"]["status"], status_val)


class DesignLifecycleAPITestCase(APITestCase):
    def setUp(self):
        super().setUp()
        # Safeguard: prevent any unmocked call from reaching real Cloudinary
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: unmocked call attempted to connect to real Cloudinary!"),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.admin = User.objects.create_superuser(
            email="admin.lifecycle@designs.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.admin_token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.admin_token.key}"}

        self.regular_user = User.objects.create_user(
            email="regular.lifecycle@designs.test",
            password="test-user-password-not-in-source",
            is_staff=False,
            is_superuser=False,
        )
        self.user_token = Token.objects.create(user=self.regular_user)
        self.user_auth = {"HTTP_AUTHORIZATION": f"Token {self.user_token.key}"}

        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Lifecycle Client"},
            request=None,
        )
        self.project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Lifecycle Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )

    def _create_design(self, **overrides):
        data = {
            "project_id": self.project.pk,
            "name": "Floor Plan",
            "design_type": DesignType.FLOOR_PLAN,
            "status": DesignStatus.DRAFT,
            "version_label": "v1.0",
        }
        data.update(overrides)
        file = overrides.pop("file", sample_file())
        with patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT):
            resp = self.client.post(
                reverse("design-list-create"),
                {**data, "file": file},
                format="multipart",
                **self.auth_header,
            )
            self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
            return resp.data["data"]

    def _create_and_soft_delete_design(self, **overrides):
        design = self._create_design(**overrides)
        with patch("apps.designs.services.delete_file") as mock_delete:
            del_resp = self.client.delete(
                reverse("design-detail", kwargs={"design_id": design["id"]}),
                **self.auth_header,
            )
            self.assertEqual(del_resp.status_code, status.HTTP_200_OK)
            mock_delete.assert_not_called()
        return design["id"]

    # 1. Permissions
    def test_unauthenticated_lifecycle_endpoints_return_401(self):
        resp_list = self.client.get(reverse("design-deleted-list"))
        self.assertEqual(resp_list.status_code, status.HTTP_401_UNAUTHORIZED)

        resp_restore = self.client.post(reverse("design-restore", kwargs={"design_id": 1}))
        self.assertEqual(resp_restore.status_code, status.HTTP_401_UNAUTHORIZED)

        resp_perm = self.client.delete(reverse("design-permanent-delete", kwargs={"design_id": 1}))
        self.assertEqual(resp_perm.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_non_admin_lifecycle_endpoints_return_403(self):
        resp_list = self.client.get(reverse("design-deleted-list"), **self.user_auth)
        self.assertEqual(resp_list.status_code, status.HTTP_403_FORBIDDEN)

        resp_restore = self.client.post(reverse("design-restore", kwargs={"design_id": 1}), **self.user_auth)
        self.assertEqual(resp_restore.status_code, status.HTTP_403_FORBIDDEN)

        resp_perm = self.client.delete(reverse("design-permanent-delete", kwargs={"design_id": 1}), **self.user_auth)
        self.assertEqual(resp_perm.status_code, status.HTTP_403_FORBIDDEN)

    # 2. Deleted listing
    def test_deleted_listing_returns_only_deleted_designs(self):
        active_design = self._create_design(name="Active Design")
        del_design_id = self._create_and_soft_delete_design(name="Deleted Design")

        resp = self.client.get(reverse("design-deleted-list"), **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["count"], 1)
        items = resp.data["data"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], del_design_id)
        self.assertEqual(items[0]["name"], "Deleted Design")
        self.assertTrue(items[0]["isDeleted"])
        self.assertIsNotNone(items[0]["deletedAt"])
        self.assertEqual(items[0]["deletedBy"], self.admin.email)

        # Active design list does not contain deleted design
        active_resp = self.client.get(reverse("design-list-create"), **self.auth_header)
        active_ids = [d["id"] for d in active_resp.data["data"]]
        self.assertIn(active_design["id"], active_ids)
        self.assertNotIn(del_design_id, active_ids)

    def test_deleted_listing_filters(self):
        other_client = create_client(
            user=self.admin,
            validated_data={"name": "Second Client"},
            request=None,
        )
        other_project = create_project(
            user=self.admin,
            validated_data={"client": other_client, "name": "Second Project", "status": ProjectStatus.PLANNING},
            request=None,
        )
        del_1 = self._create_and_soft_delete_design(
            name="Plan P1",
            design_type=DesignType.FLOOR_PLAN,
            status=DesignStatus.DRAFT,
        )
        del_2 = self._create_and_soft_delete_design(
            project_id=other_project.pk,
            name="Render P2",
            design_type=DesignType.THREE_D_RENDER,
            status=DesignStatus.APPROVED,
        )

        # Filter by project_id / projectId
        res = self.client.get(reverse("design-deleted-list"), {"project_id": self.project.pk}, **self.auth_header)
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["data"][0]["id"], del_1)

        res_camel = self.client.get(reverse("design-deleted-list"), {"projectId": other_project.pk}, **self.auth_header)
        self.assertEqual(res_camel.data["count"], 1)
        self.assertEqual(res_camel.data["data"][0]["id"], del_2)

        # Filter by client_id / clientId
        res_client = self.client.get(reverse("design-deleted-list"), {"client_id": self.client_record.pk}, **self.auth_header)
        self.assertEqual(res_client.data["count"], 1)
        self.assertEqual(res_client.data["data"][0]["id"], del_1)

        res_client_camel = self.client.get(reverse("design-deleted-list"), {"clientId": other_client.pk}, **self.auth_header)
        self.assertEqual(res_client_camel.data["count"], 1)
        self.assertEqual(res_client_camel.data["data"][0]["id"], del_2)

        # Filter by design_type / type
        res_type = self.client.get(reverse("design-deleted-list"), {"type": DesignType.THREE_D_RENDER}, **self.auth_header)
        self.assertEqual(res_type.data["count"], 1)
        self.assertEqual(res_type.data["data"][0]["id"], del_2)

        # Filter by status
        res_status = self.client.get(reverse("design-deleted-list"), {"status": DesignStatus.APPROVED}, **self.auth_header)
        self.assertEqual(res_status.data["count"], 1)
        self.assertEqual(res_status.data["data"][0]["id"], del_2)

        # Invalid filters return 400
        res_bad_proj = self.client.get(reverse("design-deleted-list"), {"project_id": "abc"}, **self.auth_header)
        self.assertEqual(res_bad_proj.status_code, status.HTTP_400_BAD_REQUEST)

        res_bad_client = self.client.get(reverse("design-deleted-list"), {"client_id": "xyz"}, **self.auth_header)
        self.assertEqual(res_bad_client.status_code, status.HTTP_400_BAD_REQUEST)

    # 3. Soft Delete Behavior
    def test_soft_delete_preserves_cloudinary_asset(self):
        design = self._create_design(name="Preserved Cloudinary Asset")
        design_id = design["id"]

        with patch("apps.designs.services.delete_file") as mock_delete:
            resp = self.client.delete(
                reverse("design-detail", kwargs={"design_id": design_id}),
                **self.auth_header,
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            mock_delete.assert_not_called()

        record = Design.all_objects.get(pk=design_id)
        self.assertTrue(record.is_deleted)
        self.assertIsNotNone(record.deleted_at)
        self.assertEqual(record.deleted_by, self.admin)
        self.assertEqual(record.cloudinary_public_id, MOCK_UPLOAD_RESULT["cloudinary_public_id"])
        self.assertEqual(record.secure_url, MOCK_UPLOAD_RESULT["secure_url"])

        # Audit log written
        audit = AuditLog.objects.filter(entity_type="Design", entity_id=str(design_id), action=AuditAction.DELETE).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.user, self.admin)

    # 4. Restore
    def test_restore_successful_clears_deletion_metadata(self):
        del_design_id = self._create_and_soft_delete_design(name="Restore Target")

        with patch("apps.designs.services.check_file_exists", return_value={
            "available": True,
            "status": "available",
            "detail": "Asset confirmed available in Cloudinary.",
            "confirmed_missing": False,
        }) as mock_check:
            resp = self.client.post(
                reverse("design-restore", kwargs={"design_id": del_design_id}),
                **self.auth_header,
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertTrue(resp.data["success"])
            mock_check.assert_called_once()

            data = resp.data["data"]
            self.assertFalse(data["isDeleted"])
            self.assertIsNone(data["deletedAt"])
            self.assertEqual(data["deletedBy"], "")
            self.assertTrue(resp.data["fileAvailable"])
            self.assertEqual(resp.data["fileStatus"], "available")

        record = Design.objects.get(pk=del_design_id)
        self.assertFalse(record.is_deleted)
        self.assertIsNone(record.deleted_at)
        self.assertIsNone(record.deleted_by)

        # Audit update log written
        audit = AuditLog.objects.filter(entity_type="Design", entity_id=str(del_design_id), action=AuditAction.UPDATE).order_by("-id").first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.user, self.admin)

    def test_restore_active_design_returns_400(self):
        active = self._create_design(name="Active Design Cannot Restore")
        resp = self.client.post(
            reverse("design-restore", kwargs={"design_id": active["id"]}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("already active", resp.data["errors"]["non_field_errors"][0].lower())

    def test_restore_missing_design_returns_404(self):
        resp = self.client.post(
            reverse("design-restore", kwargs={"design_id": 999999}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_restore_design_with_deleted_project_returns_400(self):
        del_design_id = self._create_and_soft_delete_design(name="Parent Project Deleted")
        soft_delete_project(user=self.admin, project=self.project, request=None)

        resp = self.client.post(
            reverse("design-restore", kwargs={"design_id": del_design_id}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("project_id", resp.data["errors"])
        self.assertIn("project is deleted", resp.data["errors"]["project_id"][0].lower())

    def test_restore_when_cloudinary_asset_confirmed_missing(self):
        del_design_id = self._create_and_soft_delete_design(name="Missing Cloud Asset")

        with patch("apps.designs.services.check_file_exists", return_value={
            "available": False,
            "status": "missing",
            "detail": "Asset was not found in Cloudinary (permanently deleted or never existed).",
            "confirmed_missing": True,
        }):
            resp = self.client.post(
                reverse("design-restore", kwargs={"design_id": del_design_id}),
                **self.auth_header,
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertTrue(resp.data["success"])
            self.assertFalse(resp.data["fileAvailable"])
            self.assertEqual(resp.data["fileStatus"], "missing")
            self.assertIn("Asset was not found", resp.data["fileDetail"])

    # 5. Permanent Delete
    def test_permanent_delete_active_design_returns_400(self):
        active = self._create_design(name="Active Design Cannot Perm Delete")
        resp = self.client.delete(
            reverse("design-permanent-delete", kwargs={"design_id": active["id"]}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("recycle bin", resp.data["errors"]["non_field_errors"][0].lower())
        self.assertTrue(Design.objects.filter(pk=active["id"]).exists())

    def test_permanent_delete_missing_design_returns_404(self):
        resp = self.client.delete(
            reverse("design-permanent-delete", kwargs={"design_id": 999999}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_permanent_delete_soft_deleted_design_success(self):
        del_design_id = self._create_and_soft_delete_design(name="To Perm Delete")

        with patch("apps.designs.services.delete_file", return_value=True) as mock_delete:
            resp = self.client.delete(
                reverse("design-permanent-delete", kwargs={"design_id": del_design_id}),
                **self.auth_header,
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertTrue(resp.data["success"])
            mock_delete.assert_called_once_with(
                public_id=MOCK_UPLOAD_RESULT["cloudinary_public_id"],
                resource_type="raw",
            )

        self.assertFalse(Design.all_objects.filter(pk=del_design_id).exists())

        audit = AuditLog.objects.filter(
            entity_type="Design",
            entity_id=str(del_design_id),
            action=AuditAction.DELETE,
        ).order_by("-id").first()
        self.assertIsNotNone(audit)
        self.assertTrue(audit.old_value.get("permanent_deleted"))

    def test_permanent_delete_aborted_when_cloudinary_fails(self):
        from integrations.cloudinary.service import CloudinaryDeleteError

        del_design_id = self._create_and_soft_delete_design(name="Cloudinary Error Target")

        with patch("apps.designs.services.delete_file", side_effect=CloudinaryDeleteError("Remote deletion timeout")):
            resp = self.client.delete(
                reverse("design-permanent-delete", kwargs={"design_id": del_design_id}),
                **self.auth_header,
            )
            self.assertEqual(resp.status_code, status.HTTP_502_BAD_GATEWAY)
            self.assertFalse(resp.data["success"])
            self.assertIn("Failed to delete remote file from cloud storage", resp.data["errors"]["non_field_errors"][0])

        # Verify SQLite row was NOT deleted
        self.assertTrue(Design.all_objects.filter(pk=del_design_id).exists())

    def test_permanent_delete_when_cloudinary_not_configured(self):
        from integrations.cloudinary.service import CloudinaryNotConfiguredError

        del_design_id = self._create_and_soft_delete_design(name="Unconfigured Cloudinary Target")

        with patch("apps.designs.services.delete_file", side_effect=CloudinaryNotConfiguredError("Not configured")):
            resp = self.client.delete(
                reverse("design-permanent-delete", kwargs={"design_id": del_design_id}),
                **self.auth_header,
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertTrue(resp.data["success"])

        self.assertFalse(Design.all_objects.filter(pk=del_design_id).exists())

    def test_permanent_delete_design_without_cloudinary_id(self):
        design = self._create_design(name="No Cloudinary ID")
        record = Design.objects.get(pk=design["id"])
        record.cloudinary_public_id = ""
        record.is_deleted = True
        record.deleted_at = timezone.now()
        record.deleted_by = self.admin
        record.save(update_fields=["cloudinary_public_id", "is_deleted", "deleted_at", "deleted_by"])

        with patch("apps.designs.services.delete_file") as mock_delete:
            resp = self.client.delete(
                reverse("design-permanent-delete", kwargs={"design_id": record.pk}),
                **self.auth_header,
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            mock_delete.assert_not_called()

        self.assertFalse(Design.all_objects.filter(pk=record.pk).exists())

    def test_project_permanent_delete_dependency_guard(self):
        from apps.projects.services import permanent_delete_project, ProjectPermanentDeleteBlockedError

        design = self._create_design(name="Blocking Project Delete")
        soft_delete_project(user=self.admin, project=self.project, request=None)

        # Active design blocks project permanent delete
        with self.assertRaises(ProjectPermanentDeleteBlockedError) as ctx:
            permanent_delete_project(user=self.admin, project_id=self.project.pk, request=None)
        self.assertIn("design", str(ctx.exception).lower())

        # Soft-deleted design ALSO blocks project permanent delete
        self.client.delete(
            reverse("design-detail", kwargs={"design_id": design["id"]}),
            **self.auth_header,
        )
        with self.assertRaises(ProjectPermanentDeleteBlockedError) as ctx:
            permanent_delete_project(user=self.admin, project_id=self.project.pk, request=None)
        self.assertIn("design", str(ctx.exception).lower())

        # Once permanently deleted, project can be permanently deleted
        with patch("apps.designs.services.delete_file", return_value=True):
            self.client.delete(
                reverse("design-permanent-delete", kwargs={"design_id": design["id"]}),
                **self.auth_header,
            )

        perm_result = permanent_delete_project(user=self.admin, project_id=self.project.pk, request=None)
        self.assertTrue(perm_result)


class DesignAdminPermissionMatrixTests(APITestCase):
    """M5 Category B HTTP Admin permission matrix tests across all Design routes."""

    def setUp(self):
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: unmocked Cloudinary call!"),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.founder = User.objects.create_superuser(
            email="founder.des.m5@designs.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_empty = User.objects.create_superuser(
            email="empty.des.m5@designs.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.admin_view = User.objects.create_superuser(
            email="view.des.m5@designs.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"designs.view": True},
        )
        self.admin_upload = User.objects.create_superuser(
            email="upload.des.m5@designs.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"designs.upload": True},
        )
        self.admin_update = User.objects.create_superuser(
            email="update.des.m5@designs.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"designs.update": True},
        )
        self.admin_delete = User.objects.create_superuser(
            email="delete.des.m5@designs.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"designs.delete": True},
        )
        self.admin_restore = User.objects.create_superuser(
            email="restore.des.m5@designs.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"designs.restore": True},
        )
        self.admin_unrelated = User.objects.create_superuser(
            email="docsview.des.m5@designs.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"documents.view": True},
        )
        self.client_record = create_client(user=self.founder, validated_data={"name": "Design M5 Client"}, request=None)
        self.client_user = User.objects.create_user(
            email="client.des.m5@designs.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
        )
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.client_record, "name": "Design M5 Project", "status": ProjectStatus.PLANNING},
            request=None,
        )
        with patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT):
            self.design = create_design(
                user=self.founder,
                project=self.project,
                validated_data={
                    "name": "Existing Plan",
                    "design_type": DesignType.FLOOR_PLAN,
                    "status": DesignStatus.DRAFT,
                    "version_label": "v1.0",
                },
                uploaded_file=sample_file(),
                request=None,
            )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    @patch("apps.designs.services.delete_file", return_value=True)
    @patch(
        "apps.designs.services.check_file_exists",
        return_value={"available": True, "status": "available", "detail": "ok", "confirmed_missing": False},
    )
    @patch("apps.designs.services.upload_file", return_value=MOCK_UPLOAD_RESULT)
    def test_design_routes_admin_matrix(self, mock_upload, _mock_check, _mock_delete):
        list_url = reverse("design-list-create")
        deleted_url = reverse("design-deleted-list")
        detail_url = reverse("design-detail", kwargs={"design_id": self.design.pk})
        detail_no_slash = reverse("design-detail-no-slash", kwargs={"design_id": self.design.pk})
        restore_url = reverse("design-restore", kwargs={"design_id": self.design.pk})
        perm_url = reverse("design-permanent-delete", kwargs={"design_id": self.design.pk})

        # Unauthenticated
        for method, url in (
            ("get", list_url),
            ("post", list_url),
            ("get", deleted_url),
            ("get", detail_url),
            ("patch", detail_url),
            ("delete", detail_url),
            ("post", restore_url),
            ("delete", perm_url),
        ):
            self.assertEqual(getattr(self.client, method)(url).status_code, status.HTTP_401_UNAUTHORIZED)

        # GET list & detail (incl no-slash): designs.view succeeds; upload/update/delete/restore/unrelated/empty -> 403
        for url in (list_url, detail_url, detail_no_slash):
            self.assertEqual(self.client.get(url, **self._auth(self.admin_view)).status_code, status.HTTP_200_OK)
            for denied in (self.admin_empty, self.admin_upload, self.admin_update, self.admin_delete, self.admin_restore, self.admin_unrelated):
                self.assertEqual(self.client.get(url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # POST upload: designs.upload only; upload_file mock NOT called when denied
        post_payload = {
            "project_id": self.project.pk,
            "name": "Uploaded Plan",
            "design_type": DesignType.FLOOR_PLAN,
            "status": DesignStatus.DRAFT,
            "version_label": "v1.0",
        }
        for denied in (self.admin_empty, self.admin_view, self.admin_update, self.admin_delete, self.client_user):
            resp = self.client.post(
                list_url,
                {**post_payload, "file": sample_file()},
                format="multipart",
                **self._auth(denied),
            )
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        mock_upload.assert_not_called()

        res_upload = self.client.post(
            list_url,
            {**post_payload, "file": sample_file()},
            format="multipart",
            **self._auth(self.admin_upload),
        )
        self.assertEqual(res_upload.status_code, status.HTTP_201_CREATED)
        mock_upload.assert_called_once()
        uploaded_id = res_upload.data["data"]["id"]
        uploaded_detail = reverse("design-detail", kwargs={"design_id": uploaded_id})
        uploaded_restore = reverse("design-restore", kwargs={"design_id": uploaded_id})
        uploaded_perm = reverse("design-permanent-delete", kwargs={"design_id": uploaded_id})

        # PATCH: designs.update only (works without designs.view)
        for denied in (self.admin_empty, self.admin_view, self.admin_upload, self.admin_delete, self.client_user):
            self.assertEqual(
                self.client.patch(uploaded_detail, {"name": "Denied Update"}, format="json", **self._auth(denied)).status_code,
                status.HTTP_403_FORBIDDEN,
            )
        self.assertEqual(
            self.client.patch(uploaded_detail, {"name": "Updated Plan"}, format="json", **self._auth(self.admin_update)).status_code,
            status.HTTP_200_OK,
        )

        # DELETE (soft): designs.delete only (works without designs.view)
        for denied in (self.admin_empty, self.admin_view, self.admin_upload, self.admin_update, self.admin_restore, self.client_user):
            self.assertEqual(self.client.delete(uploaded_detail, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(uploaded_detail, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)

        # GET /api/designs/deleted/: separate OR-rule checks (restore vs delete vs view 403)
        self.assertEqual(self.client.get(deleted_url, **self._auth(self.admin_restore)).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(deleted_url, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)
        for denied in (self.admin_empty, self.admin_view, self.admin_upload, self.admin_update, self.client_user):
            self.assertEqual(self.client.get(deleted_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # POST /restore/: designs.restore only
        for denied in (self.admin_empty, self.admin_view, self.admin_delete, self.admin_update, self.client_user):
            self.assertEqual(self.client.post(uploaded_restore, {}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(uploaded_restore, {}, format="json", **self._auth(self.admin_restore)).status_code, status.HTTP_200_OK)

        # Permanent delete: Founder-only
        self.assertEqual(self.client.delete(uploaded_detail, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)
        for denied in (self.admin_empty, self.admin_delete, self.admin_restore, self.client_user):
            self.assertEqual(self.client.delete(uploaded_perm, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(uploaded_perm, **self._auth(self.founder)).status_code, status.HTTP_200_OK)


class DesignAtomicityAndCompensationL7M2Tests(APITestCase):
    """L7-M2 focused regression tests for upload compensation, post-commit cleanup, and active project guards."""

    def setUp(self):
        super().setUp()
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: unmocked Cloudinary call!"),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.founder = User.objects.create_superuser(
            email="founder.l7m2@designs.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        token = Token.objects.create(user=self.founder)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {token.key}"}

        self.client_record = create_client(
            user=self.founder,
            validated_data={"name": "L7M2 Client"},
            request=None,
        )
        self.project = create_project(
            user=self.founder,
            validated_data={
                "client": self.client_record,
                "name": "L7M2 Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )

    def _upload_meta(self, public_id, resource_type="raw"):
        return {
            "cloudinary_public_id": public_id,
            "secure_url": f"https://res.cloudinary.com/test/{resource_type}/upload/v1/{public_id}.pdf",
            "delivery_type": "upload",
            "resource_type": resource_type,
            "original_filename": f"{public_id.rsplit('/', 1)[-1]}.pdf",
            "file_type": "application/pdf",
            "file_size": 2048,
        }

    def _create_design_record(self, *, name="L7M2 Design", public_id="designs/project_1/old_plan"):
        meta = self._upload_meta(public_id)
        with patch("apps.designs.services.upload_file", return_value=meta):
            return create_design(
                user=self.founder,
                project=self.project,
                validated_data={
                    "name": name,
                    "design_type": DesignType.FLOOR_PLAN,
                    "status": DesignStatus.DRAFT,
                    "version_label": "v1.0",
                },
                uploaded_file=sample_file(),
                request=None,
            )

    def test_create_design_compensates_on_db_failure_and_preserves_original_exception(self):
        meta = self._upload_meta("designs/project_1/orphan_db_fail")
        before_audits = AuditLog.objects.count()

        with patch("apps.designs.services.upload_file", return_value=meta), \
             patch("apps.designs.services.Design.objects.create", side_effect=RuntimeError("DB create failure")), \
             patch("apps.designs.services.delete_file", return_value=True) as mock_del:
            with self.assertRaises(RuntimeError) as ctx:
                create_design(
                    user=self.founder,
                    project=self.project,
                    validated_data={
                        "name": "Orphan Check",
                        "design_type": DesignType.FLOOR_PLAN,
                    },
                    uploaded_file=sample_file(),
                )
            self.assertIn("DB create failure", str(ctx.exception))
            mock_del.assert_called_once_with(
                public_id="designs/project_1/orphan_db_fail",
                resource_type="raw",
                delivery_type="upload",
                invalidate=True,
            )

        self.assertEqual(Design.all_objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), before_audits)

        from integrations.cloudinary.service import CloudinaryDeleteError

        with patch("apps.designs.services.upload_file", return_value=meta), \
             patch("apps.designs.services.Design.objects.create", side_effect=RuntimeError("Original DB error")), \
             patch("apps.designs.services.delete_file", side_effect=CloudinaryDeleteError("Cleanup unreachable")) as mock_del, \
             self.assertLogs("apps.designs.services", level="ERROR") as cm:
            with self.assertRaises(RuntimeError) as ctx:
                create_design(
                    user=self.founder,
                    project=self.project,
                    validated_data={
                        "name": "Masking Check",
                        "design_type": DesignType.FLOOR_PLAN,
                    },
                    uploaded_file=sample_file(),
                )
            self.assertIn("Original DB error", str(ctx.exception))
            mock_del.assert_called_once()
        self.assertTrue(any("compensation failed" in msg.lower() for msg in cm.output))

    def test_create_design_compensates_on_audit_failure_and_rolls_back(self):
        meta = self._upload_meta("designs/project_1/orphan_audit_fail")
        before_audits = AuditLog.objects.count()

        with patch("apps.designs.services.upload_file", return_value=meta), \
             patch("apps.designs.services.log_create", side_effect=RuntimeError("Audit write failed")), \
             patch("apps.designs.services.delete_file", return_value=True) as mock_del:
            with self.assertRaises(RuntimeError) as ctx:
                create_design(
                    user=self.founder,
                    project=self.project,
                    validated_data={
                        "name": "Audit Rollback Check",
                        "design_type": DesignType.FLOOR_PLAN,
                    },
                    uploaded_file=sample_file(),
                )
            self.assertIn("Audit write failed", str(ctx.exception))
            mock_del.assert_called_once_with(
                public_id="designs/project_1/orphan_audit_fail",
                resource_type="raw",
                delivery_type="upload",
                invalidate=True,
            )

        self.assertEqual(Design.all_objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), before_audits)

    def test_update_design_compensates_on_db_failure_and_preserves_old_asset(self):
        from apps.designs.services import update_design

        design = self._create_design_record(name="Original Design", public_id="designs/project_1/old_keep_db")
        new_meta = self._upload_meta("designs/project_1/new_fail_db")

        with patch("apps.designs.services.upload_file", return_value=new_meta), \
             patch.object(Design, "save", side_effect=RuntimeError("DB update failure")), \
             patch("apps.designs.services.delete_file", return_value=True) as mock_del:
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                with self.assertRaises(RuntimeError) as ctx:
                    update_design(
                        user=self.founder,
                        design=design,
                        validated_data={"name": "Failed Rename"},
                        uploaded_file=sample_file(name="v2.pdf"),
                    )
            self.assertEqual(callbacks, [])
            self.assertIn("DB update failure", str(ctx.exception))
            mock_del.assert_called_once_with(
                public_id="designs/project_1/new_fail_db",
                resource_type="raw",
                delivery_type="upload",
                invalidate=True,
            )

        refreshed = Design.objects.get(pk=design.pk)
        self.assertEqual(refreshed.name, "Original Design")
        self.assertEqual(refreshed.cloudinary_public_id, "designs/project_1/old_keep_db")

    def test_update_design_compensates_on_audit_failure_and_preserves_old_asset(self):
        from apps.designs.services import update_design

        design = self._create_design_record(name="Original Design", public_id="designs/project_1/old_keep_audit")
        new_meta = self._upload_meta("designs/project_1/new_fail_audit")

        with patch("apps.designs.services.upload_file", return_value=new_meta), \
             patch("apps.designs.services.log_update", side_effect=RuntimeError("Update audit failed")), \
             patch("apps.designs.services.delete_file", return_value=True) as mock_del:
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                with self.assertRaises(RuntimeError) as ctx:
                    update_design(
                        user=self.founder,
                        design=design,
                        validated_data={"name": "Failed Audit Rename"},
                        uploaded_file=sample_file(name="v2.pdf"),
                    )
            self.assertEqual(callbacks, [])
            self.assertIn("Update audit failed", str(ctx.exception))
            mock_del.assert_called_once_with(
                public_id="designs/project_1/new_fail_audit",
                resource_type="raw",
                delivery_type="upload",
                invalidate=True,
            )

        refreshed = Design.objects.get(pk=design.pk)
        self.assertEqual(refreshed.name, "Original Design")
        self.assertEqual(refreshed.cloudinary_public_id, "designs/project_1/old_keep_audit")

    def test_update_design_old_asset_cleanup_runs_only_after_commit(self):
        from django.db import connection, transaction
        from apps.designs.services import update_design

        design = self._create_design_record(name="Commit Order Design", public_id="designs/project_1/old_order")
        new_meta = self._upload_meta("designs/project_1/new_order")
        initial_savepoint_depth = len(connection.savepoint_ids)
        events = []

        original_save = Design.save

        def tracked_save(instance, *args, **kwargs):
            events.append(("save", len(connection.savepoint_ids)))
            return original_save(instance, *args, **kwargs)

        def tracked_log_update(*args, **kwargs):
            events.append(("log_update", len(connection.savepoint_ids)))

        def tracked_delete(**kwargs):
            events.append(("delete_file", len(connection.savepoint_ids), kwargs["public_id"]))
            persisted = Design.objects.get(pk=design.pk)
            self.assertEqual(persisted.cloudinary_public_id, "designs/project_1/new_order")
            return True

        with patch("apps.designs.services.upload_file", return_value=new_meta), \
             patch.object(Design, "save", autospec=True, side_effect=tracked_save), \
             patch("apps.designs.services.log_update", side_effect=tracked_log_update), \
             patch("apps.designs.services.delete_file", side_effect=tracked_delete):
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                with transaction.atomic():
                    update_design(
                        user=self.founder,
                        design=design,
                        validated_data={"name": "Replaced Commit Order"},
                        uploaded_file=sample_file(name="v2.pdf"),
                    )
                    self.assertEqual([e[0] for e in events], ["save", "log_update"])
                self.assertEqual([e[0] for e in events], ["save", "log_update"])

        self.assertEqual(len(callbacks), 1)
        self.assertEqual([e[0] for e in events], ["save", "log_update", "delete_file"])
        self.assertGreater(events[0][1], initial_savepoint_depth)
        self.assertGreater(events[1][1], initial_savepoint_depth)
        self.assertEqual(events[2][1], initial_savepoint_depth)
        self.assertEqual(events[2][2], "designs/project_1/old_order")

    def test_update_design_outer_transaction_rollback_skips_old_asset_cleanup(self):
        from django.db import transaction
        from apps.designs.services import update_design

        design = self._create_design_record(name="Outer Rollback Design", public_id="designs/project_1/keep_outer_rb")
        new_meta = self._upload_meta("designs/project_1/discarded_new_asset")

        with patch("apps.designs.services.upload_file", return_value=new_meta), \
             patch("apps.designs.services.delete_file", return_value=True) as mock_del:
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                with self.assertRaises(RuntimeError):
                    with transaction.atomic():
                        update_design(
                            user=self.founder,
                            design=design,
                            validated_data={"name": "Rolled Back Outer Tx"},
                            uploaded_file=sample_file(name="v2.pdf"),
                        )
                        raise RuntimeError("Simulated outer transaction rollback")

            self.assertEqual(callbacks, [])
            mock_del.assert_not_called()

        refreshed = Design.objects.get(pk=design.pk)
        self.assertEqual(refreshed.name, "Outer Rollback Design")
        self.assertEqual(refreshed.cloudinary_public_id, "designs/project_1/keep_outer_rb")

    def test_update_design_old_cleanup_failure_logs_warning_and_keeps_update(self):
        from integrations.cloudinary.service import CloudinaryDeleteError

        design = self._create_design_record(name="Cleanup Warn Design", public_id="designs/project_1/old_warn")
        new_meta = self._upload_meta("designs/project_1/new_warn")

        with patch("apps.designs.services.upload_file", return_value=new_meta), \
             patch("apps.designs.services.delete_file", side_effect=CloudinaryDeleteError("Remote timeout")), \
             self.assertLogs("apps.designs.services", level="WARNING") as cm:
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                resp = self.client.patch(
                    reverse("design-detail", kwargs={"design_id": design.pk}),
                    {"name": "Committed Despite Cleanup Error", "file": sample_file(name="v2.pdf")},
                    format="multipart",
                    **self.auth_header,
                )

        self.assertEqual(len(callbacks), 1)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        refreshed = Design.objects.get(pk=design.pk)
        self.assertEqual(refreshed.name, "Committed Despite Cleanup Error")
        self.assertEqual(refreshed.cloudinary_public_id, "designs/project_1/new_warn")
        self.assertTrue(any("old cloudinary asset cleanup failed" in msg.lower() for msg in cm.output))

    def test_update_design_identical_public_id_does_not_delete_asset(self):
        from apps.designs.services import update_design

        design = self._create_design_record(name="Same Public ID Design", public_id="designs/project_1/same_id")
        same_meta = self._upload_meta("designs/project_1/same_id")

        with patch("apps.designs.services.upload_file", return_value=same_meta), \
             patch("apps.designs.services.delete_file") as mock_del:
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                updated = update_design(
                    user=self.founder,
                    design=design,
                    validated_data={"name": "Overwritten Same Asset"},
                    uploaded_file=sample_file(name="same.pdf"),
                )
            self.assertEqual(callbacks, [])
            mock_del.assert_not_called()

        self.assertEqual(updated.cloudinary_public_id, "designs/project_1/same_id")

    def test_update_design_preserves_existing_asset_without_replacement_file(self):
        from apps.designs.services import update_design

        design = self._create_design_record(name="Metadata Only", public_id="designs/project_1/keep_asset")
        original_url = design.secure_url

        with patch("apps.designs.services.upload_file") as mock_upload, \
             patch("apps.designs.services.delete_file") as mock_del:
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                updated = update_design(
                    user=self.founder,
                    design=design,
                    validated_data={"name": "Metadata Only Updated", "status": DesignStatus.REVIEWED},
                    uploaded_file=None,
                )
            self.assertEqual(callbacks, [])
            mock_upload.assert_not_called()
            mock_del.assert_not_called()

        self.assertEqual(updated.cloudinary_public_id, "designs/project_1/keep_asset")
        self.assertEqual(updated.secure_url, original_url)
        self.assertEqual(updated.name, "Metadata Only Updated")
        self.assertEqual(updated.status, DesignStatus.REVIEWED)

    def test_update_design_rejects_deleted_or_missing_project_via_stale_instance_and_http(self):
        from apps.designs.services import InvalidProjectError, update_design

        design = self._create_design_record(name="Project Guard Design", public_id="designs/project_1/project_guard")
        stale_design = Design.objects.select_related("project").get(pk=design.pk)
        self.assertFalse(stale_design.project.is_deleted)

        soft_delete_project(user=self.founder, project=self.project, request=None)

        # Direct service call with stale in-memory Project(is_deleted=False) must reject via DB state
        with patch("apps.designs.services.upload_file") as mock_upload, \
             patch("apps.designs.services.delete_file") as mock_del:
            with self.assertRaises(InvalidProjectError):
                update_design(
                    user=self.founder,
                    design=stale_design,
                    validated_data={"name": "Blocked Deleted Project"},
                    uploaded_file=sample_file(name="v2.pdf"),
                )
            mock_upload.assert_not_called()
            mock_del.assert_not_called()

        refreshed = Design.objects.get(pk=design.pk)
        self.assertEqual(refreshed.name, "Project Guard Design")

        # HTTP PATCH must also return 400 (not 500) when design's project is soft-deleted
        resp = self.client.patch(
            reverse("design-detail", kwargs={"design_id": design.pk}),
            {"name": "HTTP Blocked Deleted Project"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("project_id", resp.data["errors"])

        # Missing project row in DB (simulated deleted project FK target)
        with patch("apps.projects.models.Project.all_objects.filter") as mock_filter:
            mock_filter.return_value.first.return_value = None
            with patch("apps.designs.services.upload_file") as mock_upload:
                with self.assertRaises(InvalidProjectError):
                    update_design(
                        user=self.founder,
                        design=stale_design,
                        validated_data={"name": "Missing Project"},
                    )
                mock_upload.assert_not_called()


class DesignL7M4SoftDeleteTests(APITestCase):
    def setUp(self):
        super().setUp()
        self.founder = User.objects.create_superuser(
            email="founder.l7m4@designs.test",
            password="test-password-l7m4",
            role=UserRole.FOUNDER,
        )
        self.auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.founder).key}"}
        self.crm_client = create_client(user=self.founder, validated_data={"name": "Design L7M4 Client"})
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Design L7M4 Project", "status": ProjectStatus.IN_PROGRESS},
        )
        with patch("apps.designs.services.upload_file", return_value=dict(MOCK_UPLOAD_RESULT)):
            self.design = create_design(
                user=self.founder,
                project=self.project,
                validated_data={
                    "name": "L7M4 Design",
                    "design_type": DesignType.FLOOR_PLAN,
                    "status": DesignStatus.DRAFT,
                },
                uploaded_file=sample_file(),
            )

    def test_soft_delete_design_stale_missing_and_audit_rollback(self):
        from apps.designs.services import DesignNotFoundError, soft_delete_design

        # Audit failure rolls back soft_delete_design
        audit_before = AuditLog.objects.count()
        with patch("apps.designs.services.log_delete", side_effect=RuntimeError("design delete audit failed")):
            with self.assertRaises(RuntimeError):
                soft_delete_design(user=self.founder, design=self.design)
        self.design.refresh_from_db()
        self.assertFalse(self.design.is_deleted)
        self.assertEqual(AuditLog.objects.count(), audit_before)

        # Repeated soft delete via stale in-memory Design fails with DesignNotFoundError
        stale_design = Design.objects.get(pk=self.design.pk)
        soft_delete_design(user=self.founder, design=self.design)
        after_first_delete = AuditLog.objects.count()

        for bad_arg in (stale_design, None, Design(project=self.project, name="Unsaved", design_type=DesignType.FLOOR_PLAN)):
            with self.assertRaises(DesignNotFoundError):
                soft_delete_design(user=self.founder, design=bad_arg)

        self.assertTrue(Design.all_objects.get(pk=self.design.pk).is_deleted)
        self.assertEqual(AuditLog.objects.count(), after_first_delete)

        resp = self.client.delete(reverse("design-detail", kwargs={"design_id": self.design.pk}), **self.auth)
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_update_design_stale_deleted_missing_lifecycle_fields_and_audit_rollback(self):
        from apps.designs.services import DesignNotFoundError, soft_delete_design, update_design

        # 1. None and unsaved Design raise DesignNotFoundError without uploading
        with patch("apps.designs.services.upload_file") as mock_upload:
            for bad_arg in (None, Design(project=self.project, name="Unsaved", design_type=DesignType.FLOOR_PLAN)):
                with self.assertRaises(DesignNotFoundError):
                    update_design(user=self.founder, design=bad_arg, validated_data={"name": "Nope"})
            mock_upload.assert_not_called()

        # 2. Audit failure rolls back update_design and compensates uploaded replacement file
        new_upload = {
            **MOCK_UPLOAD_RESULT,
            "cloudinary_public_id": "designs/project_1/plan_rollback",
            "secure_url": "https://res.cloudinary.com/test/raw/upload/v2/designs/project_1/plan_rollback.pdf",
        }
        audit_before = AuditLog.objects.count()
        with patch("apps.designs.services.upload_file", return_value=new_upload), \
             patch("apps.designs.services.log_update", side_effect=RuntimeError("design update audit failed")), \
             patch("apps.designs.services.delete_file", return_value=True) as mock_del:
            with self.assertRaises(RuntimeError):
                update_design(
                    user=self.founder,
                    design=self.design,
                    validated_data={"name": "Rollback Design"},
                    uploaded_file=sample_file(name="v2.pdf"),
                )
            mock_del.assert_called_once()
        self.design.refresh_from_db()
        self.assertEqual(self.design.name, "L7M4 Design")
        self.assertEqual(self.design.cloudinary_public_id, MOCK_UPLOAD_RESULT["cloudinary_public_id"])
        self.assertEqual(AuditLog.objects.count(), audit_before)

        # 3. Soft-deleted Design via stale in-memory instance cannot be updated or resurrected
        stale_design = Design.objects.get(pk=self.design.pk)
        soft_delete_design(user=self.founder, design=self.design)
        audit_after_delete = AuditLog.objects.count()

        with patch("apps.designs.services.upload_file") as mock_upload:
            with self.assertRaises(DesignNotFoundError):
                update_design(
                    user=self.founder,
                    design=stale_design,
                    validated_data={"name": "Resurrected?"},
                    uploaded_file=sample_file(name="v3.pdf"),
                )
            mock_upload.assert_not_called()

        refreshed = Design.all_objects.get(pk=self.design.pk)
        self.assertTrue(refreshed.is_deleted)
        self.assertEqual(refreshed.name, "L7M4 Design")
        self.assertEqual(AuditLog.objects.count(), audit_after_delete)

        # HTTP PATCH when concurrent delete occurs returns 404
        with patch("apps.designs.services.upload_file", return_value=dict(MOCK_UPLOAD_RESULT)):
            d2_design = create_design(
                user=self.founder,
                project=self.project,
                validated_data={
                    "name": "Race Design",
                    "design_type": DesignType.FLOOR_PLAN,
                    "status": DesignStatus.DRAFT,
                },
                uploaded_file=sample_file(),
            )
        with patch("apps.designs.views.update_design", side_effect=DesignNotFoundError()):
            race_resp = self.client.patch(
                reverse("design-detail", kwargs={"design_id": d2_design.pk}),
                {"name": "Raced"},
                format="json",
                **self.auth,
            )
            self.assertEqual(race_resp.status_code, status.HTTP_404_NOT_FOUND)




