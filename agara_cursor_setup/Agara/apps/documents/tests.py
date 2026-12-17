from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from django.utils import timezone
from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.clients.services import create_client, soft_delete_client
from apps.documents.constants import DeliveryType, DocumentStatus, DocumentType
from apps.documents.models import Document
from apps.documents.selectors import get_active_document
from apps.documents.serializers import (
    DocumentCreateSerializer,
    DocumentSerializer,
    DocumentUpdateSerializer,
)
from apps.documents.services import (
    create_document,
    permanent_delete_document,
    restore_document,
    soft_delete_document,
    update_document,
)
from apps.projects.constants import ProjectStatus
from apps.projects.services import create_project, soft_delete_project
from integrations.cloudinary.service import (
    CloudinaryDeleteError,
    CloudinaryNotConfiguredError,
    CloudinaryUploadError,
    MAX_DOCUMENT_FILE_SIZE_BYTES,
    delete_file,
)

MOCK_UPLOAD_RESULT = {
    "cloudinary_public_id": "documents/client_1/contract",
    "secure_url": "https://res.cloudinary.com/test/raw/upload/v1/documents/client_1/contract.pdf",
    "resource_type": "raw",
    "original_filename": "contract.pdf",
    "file_type": "application/pdf",
    "file_size": 2048,
}


def sample_file(name="contract.pdf", content=b"pdf-content", content_type="application/pdf"):
    return SimpleUploadedFile(name, content, content_type=content_type)


class DocumentAPITestCase(APITestCase):
    def setUp(self):
        # Safeguard: prevent any unmocked call from reaching real Cloudinary
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: unmocked call attempted to connect to real Cloudinary!"),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.admin = User.objects.create_superuser(
            email="admin@documents.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Document Client"},
            request=None,
        )
        self.other_client = create_client(
            user=self.admin,
            validated_data={"name": "Other Client"},
            request=None,
        )
        self.project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Document Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )
        self.other_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.other_client,
                "name": "Other Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )
        self.client_without_projects = create_client(
            user=self.admin,
            validated_data={"name": "Client Without Projects"},
            request=None,
        )

    def _create_payload(self, **overrides):
        data = {
            "client_id": self.client_record.pk,
            "name": "Interior Contract",
            "document_type": DocumentType.CONTRACT,
            "status": DocumentStatus.ACTIVE,
        }
        data.update(overrides)
        return data

    def _create_document(self, **overrides):
        payload = self._create_payload(**overrides)
        file = overrides.pop("file", sample_file())
        with patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT):
            response = self.client.post(
                reverse("document-list-create"),
                {**payload, "file": file},
                format="multipart",
                **self.auth_header,
            )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response.data["document"]

    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_document_creation_requires_client(self, _mock_upload):
        response = self.client.post(
            reverse("document-list-create"),
            {
                "name": "Missing Client",
                "document_type": DocumentType.GENERAL,
                "file": sample_file(),
            },
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("client_id", response.data["errors"])

    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_optional_project_and_valid_combination(self, _mock_upload):
        client_only = self._create_document()
        self.assertIsNone(client_only["projectId"])
        self.assertNotIn("project", client_only)

        with_project = self._create_document(
            name="Project Contract",
            project_id=self.project.pk,
        )
        self.assertEqual(with_project["projectId"], self.project.pk)
        self.assertEqual(with_project["clientId"], self.client_record.pk)
        self.assertNotIn("project", with_project)
        self.assertNotIn("client", with_project)

    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_invalid_cross_client_project_rejected(self, _mock_upload):
        response = self.client.post(
            reverse("document-list-create"),
            {
                **self._create_payload(project_id=self.other_project.pk),
                "file": sample_file(),
            },
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("project_id", response.data["errors"])

    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_document_types_and_statuses(self, _mock_upload):
        for document_type, _label in DocumentType.CHOICES:
            with self.subTest(document_type=document_type):
                document = self._create_document(
                    name=f"Doc {document_type}",
                    document_type=document_type,
                )
                self.assertEqual(document["type"], document_type)

        for document_status, _label in DocumentStatus.CHOICES:
            with self.subTest(status=document_status):
                document = self._create_document(
                    name=f"Doc {document_status}",
                    status=document_status,
                )
                self.assertEqual(document["status"], document_status)

    def test_invalid_type_and_status_rejected(self):
        with patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT):
            bad_type = self.client.post(
                reverse("document-list-create"),
                {
                    **self._create_payload(document_type="invalid_doc_type"),
                    "file": sample_file(),
                },
                format="multipart",
                **self.auth_header,
            )
            self.assertEqual(bad_type.status_code, status.HTTP_400_BAD_REQUEST)

            bad_status = self.client.post(
                reverse("document-list-create"),
                {
                    **self._create_payload(status="deleted"),
                    "file": sample_file(),
                },
                format="multipart",
                **self.auth_header,
            )
            self.assertEqual(bad_status.status_code, status.HTTP_400_BAD_REQUEST)

    def test_deleted_client_rejected(self):
        soft_delete_client(user=self.admin, client=self.client_without_projects, request=None)
        response = self.client.post(
            reverse("document-list-create"),
            {
                **self._create_payload(client_id=self.client_without_projects.pk),
                "file": sample_file(),
            },
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_deleted_project_rejected(self, _mock_upload):
        soft_delete_project(user=self.admin, project=self.project, request=None)
        response = self.client.post(
            reverse("document-list-create"),
            {
                **self._create_payload(project_id=self.project.pk),
                "file": sample_file(),
            },
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("apps.documents.services.upload_document_file", side_effect=CloudinaryUploadError())
    def test_cloudinary_failure_handling(self, _mock_upload):
        response = self.client.post(
            reverse("document-list-create"),
            {**self._create_payload(), "file": sample_file()},
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("file", response.data["errors"])
        self.assertFalse(Document.objects.exists())

    def test_update_and_file_replacement(self):
        with patch("apps.documents.services.upload_document_file") as mock_upload:
            mock_upload.side_effect = [
                MOCK_UPLOAD_RESULT,
                {
                    **MOCK_UPLOAD_RESULT,
                    "cloudinary_public_id": "documents/client_1/contract-v2",
                    "secure_url": "https://res.cloudinary.com/test/raw/upload/v1/documents/client_1/contract-v2.pdf",
                },
            ]
            create_response = self.client.post(
                reverse("document-list-create"),
                {**self._create_payload(), "file": sample_file()},
                format="multipart",
                **self.auth_header,
            )
            self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
            document = create_response.data["document"]

            with patch("apps.documents.services.delete_file", return_value=True) as mock_delete:
                archive_response = self.client.patch(
                    reverse("document-detail", kwargs={"document_id": document["id"]}),
                    {"status": DocumentStatus.ARCHIVED},
                    format="json",
                    **self.auth_header,
                )
                self.assertEqual(archive_response.status_code, status.HTTP_200_OK)
                self.assertEqual(archive_response.data["document"]["status"], DocumentStatus.ARCHIVED)

                with self.captureOnCommitCallbacks(execute=True):
                    replace_response = self.client.patch(
                        reverse("document-detail", kwargs={"document_id": document["id"]}),
                        {"file": sample_file(name="contract-v2.pdf")},
                        format="multipart",
                        **self.auth_header,
                    )
                self.assertEqual(replace_response.status_code, status.HTTP_200_OK)
                self.assertEqual(mock_upload.call_count, 2)
                mock_delete.assert_called_once()

    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_patch_rejects_cross_client_project(self, _mock_upload):
        document = self._create_document()
        response = self.client.patch(
            reverse("document-detail", kwargs={"document_id": document["id"]}),
            {"project_id": self.other_project.pk},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("project_id", response.data["errors"])

    @patch("apps.documents.services.delete_file", return_value=True)
    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_soft_delete_and_audit(self, _mock_upload, mock_delete):
        document = self._create_document()
        document_id = document["id"]

        delete_response = self.client.delete(
            reverse("document-detail", kwargs={"document_id": document_id}),
            **self.auth_header,
        )
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertTrue(delete_response.data["success"])
        mock_delete.assert_not_called()
        self.assertIsNone(get_active_document(document_id, user=self.admin))

        # Verify soft-deleted state in DB and preservation of Cloudinary metadata
        doc_in_db = Document.all_objects.get(pk=document_id)
        self.assertTrue(doc_in_db.is_deleted)
        self.assertIsNotNone(doc_in_db.deleted_at)
        self.assertEqual(doc_in_db.deleted_by, self.admin)
        self.assertEqual(doc_in_db.cloudinary_public_id, MOCK_UPLOAD_RESULT["cloudinary_public_id"])
        self.assertEqual(doc_in_db.resource_type, MOCK_UPLOAD_RESULT["resource_type"])
        self.assertEqual(doc_in_db.secure_url, MOCK_UPLOAD_RESULT["secure_url"])
        self.assertEqual(doc_in_db.original_filename, MOCK_UPLOAD_RESULT["original_filename"])

        actions = list(
            AuditLog.objects.filter(entity_type="Document", entity_id=str(document_id))
            .order_by("id")
            .values_list("action", flat=True)
        )
        self.assertEqual(actions, [AuditAction.CREATE, AuditAction.DELETE])

        # Repeated delete on already soft-deleted document returns 404
        repeat_delete = self.client.delete(
            reverse("document-detail", kwargs={"document_id": document_id}),
            **self.auth_header,
        )
        self.assertEqual(repeat_delete.status_code, status.HTTP_404_NOT_FOUND)

        # Deleting non-existent document returns 404
        non_existent_delete = self.client.delete(
            reverse("document-detail", kwargs={"document_id": 99999}),
            **self.auth_header,
        )
        self.assertEqual(non_existent_delete.status_code, status.HTTP_404_NOT_FOUND)

    def test_unauthenticated_and_non_admin_rejected(self):
        response = self.client.get(reverse("document-list-create"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        # Unauthenticated DELETE returns 401
        delete_unauth = self.client.delete(reverse("document-detail", kwargs={"document_id": 99999}))
        self.assertEqual(delete_unauth.status_code, status.HTTP_401_UNAUTHORIZED)

        regular_user = User.objects.create_user(
            email="user@documents.test",
            password="test-user-password-not-in-source",
        )
        token = Token.objects.create(user=regular_user)
        response = self.client.get(
            reverse("document-list-create"),
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Non-admin DELETE returns 403
        delete_forbidden = self.client.delete(
            reverse("document-detail", kwargs={"document_id": 99999}),
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(delete_forbidden.status_code, status.HTTP_403_FORBIDDEN)

    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_list_filters(self, _mock_upload):
        self._create_document(name="Client Doc")
        self._create_document(name="Project Doc", project_id=self.project.pk)

        client_response = self.client.get(
            reverse("document-list-create"),
            {"client_id": self.client_record.pk},
            **self.auth_header,
        )
        self.assertEqual(client_response.data["count"], 2)

        project_response = self.client.get(
            reverse("document-list-create"),
            {"project_id": self.project.pk},
            **self.auth_header,
        )
        self.assertEqual(project_response.data["count"], 1)

    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_cloudinary_upload_called_on_create(self, mock_upload):
        payload = self._create_payload(project_id=self.project.pk)
        response = self.client.post(
            reverse("document-list-create"),
            {**payload, "file": sample_file()},
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        mock_upload.assert_called_once()
        _, kwargs = mock_upload.call_args
        self.assertIn(f"documents/client_{self.client_record.pk}/project_{self.project.pk}", kwargs["folder"])

    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_response_envelope_contains_data(self, _mock_upload):
        created_doc = self._create_document(name="Envelope Doc", project_id=self.project.pk)
        doc_id = created_doc["id"]

        # 1. List
        list_resp = self.client.get(reverse("document-list-create"), **self.auth_header)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(list_resp.data["success"])
        self.assertIn("data", list_resp.data)
        self.assertNotIn("results", list_resp.data)
        self.assertEqual(list_resp.data["count"], 1)
        self.assertIsNone(list_resp.data["next"])
        self.assertIsNone(list_resp.data["previous"])
        self.assertIsInstance(list_resp.data["data"], list)

        # 2. Detail
        detail_resp = self.client.get(
            reverse("document-detail", kwargs={"document_id": doc_id}),
            **self.auth_header,
        )
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(detail_resp.data["success"])
        self.assertIn("data", detail_resp.data)
        self.assertIn("document", detail_resp.data)
        self.assertEqual(detail_resp.data["data"]["id"], doc_id)

        # 3. Create
        create_resp = self.client.post(
            reverse("document-list-create"),
            {**self._create_payload(name="New Create Doc"), "file": sample_file()},
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        self.assertIn("data", create_resp.data)
        self.assertIn("document", create_resp.data)
        self.assertEqual(create_resp.data["data"], create_resp.data["document"])

        # 4. Patch
        patch_resp = self.client.patch(
            reverse("document-detail", kwargs={"document_id": doc_id}),
            {"name": "Patched Envelope Doc"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertIn("data", patch_resp.data)
        self.assertIn("document", patch_resp.data)
        self.assertEqual(patch_resp.data["data"]["name"], "Patched Envelope Doc")

    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_query_parameter_aliases(self, _mock_upload):
        self._create_document(name="Project Doc", project_id=self.project.pk, document_type=DocumentType.REPORT)
        self._create_document(name="Client Doc", document_type=DocumentType.CONTRACT)

        # project_id vs projectId
        p1 = self.client.get(reverse("document-list-create"), {"project_id": self.project.pk}, **self.auth_header)
        p2 = self.client.get(reverse("document-list-create"), {"projectId": self.project.pk}, **self.auth_header)
        self.assertEqual(p1.data["count"], 1)
        self.assertEqual(p2.data["count"], 1)
        self.assertEqual(p1.data["data"][0]["id"], p2.data["data"][0]["id"])

        # client_id vs clientId
        c1 = self.client.get(reverse("document-list-create"), {"client_id": self.client_record.pk}, **self.auth_header)
        c2 = self.client.get(reverse("document-list-create"), {"clientId": self.client_record.pk}, **self.auth_header)
        self.assertEqual(c1.data["count"], 2)
        self.assertEqual(c2.data["count"], 2)

        # document_type vs type
        t1 = self.client.get(reverse("document-list-create"), {"document_type": "report"}, **self.auth_header)
        t2 = self.client.get(reverse("document-list-create"), {"type": "report"}, **self.auth_header)
        self.assertEqual(t1.data["count"], 1)
        self.assertEqual(t2.data["count"], 1)

    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_create_with_project_id_infers_client(self, _mock_upload):
        # Create without client_id, supplying only projectId
        resp = self.client.post(
            reverse("document-list-create"),
            {
                "projectId": self.project.pk,
                "name": "Auto Client Document",
                "type": "specification",
                "file": sample_file(),
            },
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        doc = resp.data["data"]
        self.assertEqual(doc["projectId"], self.project.pk)
        self.assertEqual(doc["clientId"], self.client_record.pk)
        self.assertEqual(doc["projectName"], self.project.name)
        self.assertEqual(doc["type"], "specification")

    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_frontend_document_types_accepted(self, _mock_upload):
        for doc_type in ["specification", "drawing", "invoice"]:
            with self.subTest(doc_type=doc_type):
                resp = self.client.post(
                    reverse("document-list-create"),
                    {
                        "projectId": self.project.pk,
                        "name": f"Test {doc_type}",
                        "type": doc_type,
                        "file": sample_file(),
                    },
                    format="multipart",
                    **self.auth_header,
                )
                self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
                self.assertEqual(resp.data["data"]["type"], doc_type)

    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_serializer_fields_contract(self, _mock_upload):
        doc = self._create_document(name="Full Contract Doc", project_id=self.project.pk)
        expected_keys = {
            "id",
            "projectId",
            "projectName",
            "clientId",
            "name",
            "type",
            "status",
            "isInternal",
            "size",
            "uploadedBy",
            "createdAt",
            "updatedAt",
            "fileUrl",
            "isDeleted",
            "deletedAt",
            "deletedBy",
            "fileAvailable",
        }
        self.assertEqual(set(doc.keys()), expected_keys)
        self.assertEqual(doc["projectName"], self.project.name)
        self.assertEqual(doc["projectId"], self.project.pk)
        self.assertEqual(doc["clientId"], self.client_record.pk)
        self.assertEqual(doc["type"], DocumentType.CONTRACT)
        self.assertIsNotNone(doc["updatedAt"])
        self.assertIsNotNone(doc["createdAt"])
        # Mock upload returned file_size: 2048 -> 2 KB
        self.assertEqual(doc["size"], "2 KB")
        self.assertEqual(doc["uploadedBy"], self.admin.email)
        self.assertEqual(doc["fileUrl"], MOCK_UPLOAD_RESULT["secure_url"])
        self.assertFalse(doc["isDeleted"])
        self.assertIsNone(doc["deletedAt"])
        self.assertEqual(doc["deletedBy"], "")
        self.assertTrue(doc["fileAvailable"])

        for removed in [
            "client", "project", "document_type", "file_size", "uploaded_by_email",
            "created_at", "updated_at", "cloudinary_public_id", "secure_url",
            "resource_type", "original_filename", "file_type", "uploaded_at"
        ]:
            self.assertNotIn(removed, doc)

    def test_document_serializer_file_url_contract(self):
        # 1. fileUrl is present when a URL exists
        doc_with_url = Document(
            client=self.client_record,
            name="Contract with URL",
            document_type=DocumentType.CONTRACT,
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/contract.pdf",
            file_size=2048,
            uploaded_at=self.project.created_at,
        )
        serializer_url = DocumentSerializer(doc_with_url)
        self.assertEqual(
            serializer_url.data["fileUrl"],
            "https://res.cloudinary.com/test/raw/upload/v1/contract.pdf",
        )

        # 2. fileUrl is empty string when secure_url is empty
        doc_empty_url = Document(
            client=self.client_record,
            name="Contract with Empty URL",
            document_type=DocumentType.CONTRACT,
            secure_url="",
            file_size=2048,
            uploaded_at=self.project.created_at,
        )
        serializer_empty = DocumentSerializer(doc_empty_url)
        self.assertEqual(serializer_empty.data["fileUrl"], "")

        # 3. fileUrl is null when secure_url is None
        doc_none_url = Document(
            client=self.client_record,
            name="Contract with Null URL",
            document_type=DocumentType.CONTRACT,
            secure_url=None,
            file_size=2048,
            uploaded_at=self.project.created_at,
        )
        serializer_none = DocumentSerializer(doc_none_url)
        self.assertIsNone(serializer_none.data["fileUrl"])

        # 4. Field is read-only
        self.assertTrue(DocumentSerializer().fields["fileUrl"].read_only)
        self.assertIn("fileUrl", DocumentSerializer.Meta.read_only_fields)

    @patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
    def test_patch_using_aliases(self, _mock_upload):
        doc = self._create_document(name="Initial Doc", project_id=self.project.pk)
        resp = self.client.patch(
            reverse("document-detail", kwargs={"document_id": doc["id"]}),
            {
                "type": "drawing",
                "name": "Updated via alias",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.data["data"]
        self.assertEqual(data["type"], "drawing")
        self.assertEqual(data["name"], "Updated via alias")

    def test_document_upload_below_500mb_accepted(self):
        file_below = SimpleUploadedFile("below.pdf", b"pdf data", content_type="application/pdf")
        file_below.size = MAX_DOCUMENT_FILE_SIZE_BYTES - 1024
        serializer = DocumentCreateSerializer(
            data={
                "client_id": self.client_record.pk,
                "name": "Below 500MB",
                "document_type": DocumentType.CONTRACT,
                "file": file_below,
            }
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

        with patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT):
            response = self.client.post(
                reverse("document-list-create"),
                {
                    "client_id": self.client_record.pk,
                    "name": "Below 500MB Doc",
                    "document_type": DocumentType.CONTRACT,
                    "file": sample_file(),
                },
                format="multipart",
                **self.auth_header,
            )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_document_upload_exactly_at_500mb_accepted(self):
        file_exact = SimpleUploadedFile("exact_500mb.pdf", b"pdf data", content_type="application/pdf")
        file_exact.size = MAX_DOCUMENT_FILE_SIZE_BYTES
        serializer = DocumentCreateSerializer(
            data={
                "client_id": self.client_record.pk,
                "name": "Exact 500MB",
                "document_type": DocumentType.CONTRACT,
                "file": file_exact,
            }
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_document_upload_above_500mb_rejected(self):
        file_above = SimpleUploadedFile("above_500mb.pdf", b"pdf data", content_type="application/pdf")
        file_above.size = MAX_DOCUMENT_FILE_SIZE_BYTES + 1
        serializer = DocumentCreateSerializer(
            data={
                "client_id": self.client_record.pk,
                "name": "Above 500MB",
                "document_type": DocumentType.CONTRACT,
                "file": file_above,
            }
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("file", serializer.errors)
        self.assertEqual(
            serializer.errors["file"],
            ["Uploaded file exceeds the maximum allowed size of 500 MB."],
        )

    def test_empty_document_rejected(self):
        empty_file = SimpleUploadedFile("empty.pdf", b"", content_type="application/pdf")
        serializer = DocumentCreateSerializer(
            data={
                "client_id": self.client_record.pk,
                "name": "Empty Doc",
                "document_type": DocumentType.CONTRACT,
                "file": empty_file,
            }
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("file", serializer.errors)
        self.assertEqual(serializer.errors["file"], ["Uploaded file is empty."])

        api_response = self.client.post(
            reverse("document-list-create"),
            {
                "client_id": self.client_record.pk,
                "name": "Empty Doc API",
                "document_type": DocumentType.CONTRACT,
                "file": empty_file,
            },
            format="multipart",
            **self.auth_header,
        )
        self.assertEqual(api_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("file", api_response.data["errors"])
        self.assertIn("Uploaded file is empty.", api_response.data["errors"]["file"])

    def test_patch_without_file_unchanged(self):
        document = self._create_document(name="Initial Doc Name", project_id=self.project.pk)
        doc_id = document["id"]
        patch_resp = self.client.patch(
            reverse("document-detail", kwargs={"document_id": doc_id}),
            {"name": "Renamed Without New File"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        doc_obj = get_active_document(doc_id, user=self.admin)
        self.assertEqual(doc_obj.name, "Renamed Without New File")
        self.assertEqual(doc_obj.cloudinary_public_id, "documents/client_1/contract")
        self.assertEqual(doc_obj.file_size, 2048)

    def test_patch_with_oversized_file_rejected(self):
        document = self._create_document(name="Doc To Patch", project_id=self.project.pk)
        doc_obj = get_active_document(document["id"], user=self.admin)
        oversized_file = SimpleUploadedFile("large.pdf", b"pdf data", content_type="application/pdf")
        oversized_file.size = MAX_DOCUMENT_FILE_SIZE_BYTES + 1
        serializer = DocumentUpdateSerializer(
            data={"file": oversized_file},
            partial=True,
            context={"document": doc_obj},
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("file", serializer.errors)
        self.assertEqual(
            serializer.errors["file"],
            ["Uploaded file exceeds the maximum allowed size of 500 MB."],
        )

    def test_admin_can_restore_document_via_api(self):
        doc = self._create_document(name="Doc To Restore", project_id=self.project.pk)
        doc_id = doc["id"]

        with patch("apps.documents.services.delete_file") as mock_del_setup:
            del_resp = self.client.delete(
                reverse("document-detail", kwargs={"document_id": doc_id}),
                **self.auth_header,
            )
            self.assertEqual(del_resp.status_code, status.HTTP_200_OK)
            mock_del_setup.assert_not_called()
        self.assertIsNone(get_active_document(doc_id, user=self.admin))

        with patch("apps.documents.services.check_file_exists", return_value={"available": True, "status": "exists", "detail": "Asset verified", "confirmed_missing": False}):
            resp = self.client.post(
                reverse("document-restore", kwargs={"document_id": doc_id}),
                **self.auth_header,
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertTrue(resp.data["fileAvailable"])
        self.assertFalse(resp.data["data"]["isDeleted"])
        self.assertIsNone(resp.data["data"]["deletedAt"])
        self.assertEqual(resp.data["data"]["deletedBy"], "")
        self.assertTrue(resp.data["data"]["fileAvailable"])

        restored_doc = get_active_document(doc_id, user=self.admin)
        self.assertIsNotNone(restored_doc)
        self.assertFalse(restored_doc.is_deleted)
        self.assertIsNone(restored_doc.deleted_at)
        self.assertIsNone(restored_doc.deleted_by)

        log = AuditLog.objects.filter(entity_type="Document", entity_id=doc_id, action=AuditAction.UPDATE).order_by("-id").first()
        self.assertIsNotNone(log)
        self.assertFalse(log.new_value["is_deleted"])
        self.assertTrue(log.old_value["is_deleted"])

    def test_restore_sets_file_available_false_when_missing_from_cloudinary(self):
        doc = self._create_document(name="Doc Missing Cloudinary", project_id=self.project.pk)
        doc_id = doc["id"]

        with patch("apps.documents.services.delete_file") as mock_del_setup:
            del_resp = self.client.delete(
                reverse("document-detail", kwargs={"document_id": doc_id}),
                **self.auth_header,
            )
            self.assertEqual(del_resp.status_code, status.HTTP_200_OK)
            mock_del_setup.assert_not_called()

        with patch("apps.documents.services.check_file_exists", return_value={"available": False, "status": "missing", "detail": "Asset not found", "confirmed_missing": True}):
            resp = self.client.post(
                reverse("document-restore", kwargs={"document_id": doc_id}),
                **self.auth_header,
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertFalse(resp.data["fileAvailable"])
        self.assertEqual(resp.data["fileStatus"], "missing")
        self.assertFalse(resp.data["data"]["fileAvailable"])
        self.assertIsNone(resp.data["data"]["fileUrl"])

        restored_doc = get_active_document(doc_id, user=self.admin)
        self.assertIsNotNone(restored_doc)
        self.assertFalse(restored_doc.is_deleted)

    def test_restore_sets_file_available_true_when_unverified(self):
        doc = self._create_document(name="Doc Unverified", project_id=self.project.pk)
        doc_id = doc["id"]

        self.client.delete(
            reverse("document-detail", kwargs={"document_id": doc_id}),
            **self.auth_header,
        )

        with patch("apps.documents.services.check_file_exists", return_value={"available": True, "status": "unverified", "detail": "Cloudinary disabled", "confirmed_missing": False}):
            resp = self.client.post(
                reverse("document-restore", kwargs={"document_id": doc_id}),
                **self.auth_header,
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["fileAvailable"])
        self.assertEqual(resp.data["fileStatus"], "unverified")
        self.assertTrue(resp.data["data"]["fileAvailable"])
        self.assertIsNotNone(resp.data["data"]["fileUrl"])

    def test_restore_nonexistent_returns_404(self):
        resp = self.client.post(
            reverse("document-restore", kwargs={"document_id": 999999}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(resp.data["success"])

    def test_restore_already_active_returns_400(self):
        doc = self._create_document(name="Already Active Doc", project_id=self.project.pk)
        resp = self.client.post(
            reverse("document-restore", kwargs={"document_id": doc["id"]}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("Document is already active.", resp.data["errors"]["non_field_errors"])

    def test_restore_blocked_when_client_deleted(self):
        doc = self._create_document(name="Doc Client Deleted", client_id=self.client_without_projects.pk)
        doc_id = doc["id"]
        self.client.delete(
            reverse("document-detail", kwargs={"document_id": doc_id}),
            **self.auth_header,
        )
        soft_delete_client(user=self.admin, client=self.client_without_projects, request=None)

        resp = self.client.post(
            reverse("document-restore", kwargs={"document_id": doc_id}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("client_id", resp.data["errors"])

    def test_restore_blocked_when_project_deleted(self):
        doc = self._create_document(name="Doc Project Deleted", project_id=self.project.pk)
        doc_id = doc["id"]
        self.client.delete(
            reverse("document-detail", kwargs={"document_id": doc_id}),
            **self.auth_header,
        )
        soft_delete_project(user=self.admin, project=self.project, request=None)

        resp = self.client.post(
            reverse("document-restore", kwargs={"document_id": doc_id}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("project_id", resp.data["errors"])

    def test_unauthenticated_and_non_admin_cannot_restore_or_list_deleted(self):
        doc = self._create_document(name="Doc Auth Test", project_id=self.project.pk)
        doc_id = doc["id"]
        self.client.delete(
            reverse("document-detail", kwargs={"document_id": doc_id}),
            **self.auth_header,
        )

        # Anonymous
        resp_anon_restore = self.client.post(reverse("document-restore", kwargs={"document_id": doc_id}))
        self.assertEqual(resp_anon_restore.status_code, status.HTTP_401_UNAUTHORIZED)

        resp_anon_list = self.client.get(reverse("document-deleted-list"))
        self.assertEqual(resp_anon_list.status_code, status.HTTP_401_UNAUTHORIZED)

        # Non-admin user
        regular_user = User.objects.create_user(
            email="staff@documents.test",
            password="test-staff-password",
            is_staff=False,
            is_superuser=False,
        )
        user_token = Token.objects.create(user=regular_user)
        user_header = {"HTTP_AUTHORIZATION": f"Token {user_token.key}"}

        resp_user_restore = self.client.post(
            reverse("document-restore", kwargs={"document_id": doc_id}),
            **user_header,
        )
        self.assertEqual(resp_user_restore.status_code, status.HTTP_403_FORBIDDEN)

        resp_user_list = self.client.get(reverse("document-deleted-list"), **user_header)
        self.assertEqual(resp_user_list.status_code, status.HTTP_403_FORBIDDEN)

    def test_deleted_listing_endpoint_returns_only_deleted_documents(self):
        doc_active = self._create_document(name="Active Doc Item", project_id=self.project.pk)
        doc_del = self._create_document(name="Deleted Doc Item", project_id=self.project.pk)
        self.client.delete(
            reverse("document-detail", kwargs={"document_id": doc_del["id"]}),
            **self.auth_header,
        )

        resp_active = self.client.get(reverse("document-list-create"), **self.auth_header)
        self.assertEqual(resp_active.status_code, status.HTTP_200_OK)
        active_ids = [d["id"] for d in resp_active.data["data"]]
        self.assertIn(doc_active["id"], active_ids)
        self.assertNotIn(doc_del["id"], active_ids)

        resp_del = self.client.get(reverse("document-deleted-list"), **self.auth_header)
        self.assertEqual(resp_del.status_code, status.HTTP_200_OK)
        del_ids = [d["id"] for d in resp_del.data["data"]]
        self.assertNotIn(doc_active["id"], del_ids)
        self.assertIn(doc_del["id"], del_ids)

        resp_param = self.client.get(reverse("document-list-create") + "?deleted=true", **self.auth_header)
        self.assertEqual(resp_param.status_code, status.HTTP_200_OK)
        param_ids = [d["id"] for d in resp_param.data["data"]]
        self.assertNotIn(doc_active["id"], param_ids)
        self.assertIn(doc_del["id"], param_ids)

    def test_soft_delete_never_calls_delete_file_and_preserves_asset_metadata(self):
        doc = self._create_document(name="Preserve Asset Doc")
        doc_id = doc["id"]

        with patch("apps.documents.services.delete_file") as mock_delete:
            del_resp = self.client.delete(
                reverse("document-detail", kwargs={"document_id": doc_id}),
                **self.auth_header,
            )
            self.assertEqual(del_resp.status_code, status.HTTP_200_OK)
            mock_delete.assert_not_called()

        doc_record = Document.all_objects.get(pk=doc_id)
        self.assertTrue(doc_record.is_deleted)
        self.assertEqual(doc_record.cloudinary_public_id, MOCK_UPLOAD_RESULT["cloudinary_public_id"])
        self.assertEqual(doc_record.resource_type, MOCK_UPLOAD_RESULT["resource_type"])
        self.assertEqual(doc_record.secure_url, MOCK_UPLOAD_RESULT["secure_url"])
        self.assertEqual(doc_record.original_filename, MOCK_UPLOAD_RESULT["original_filename"])

    def test_restore_does_not_delete_or_upload_cloudinary_asset(self):
        doc = self._create_document(name="Restore No Net Doc")
        doc_id = doc["id"]

        del_resp = self.client.delete(
            reverse("document-detail", kwargs={"document_id": doc_id}),
            **self.auth_header,
        )
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)

        with patch("apps.documents.services.check_file_exists", return_value={"available": True, "status": "exists", "detail": "Asset verified", "confirmed_missing": False}) as mock_check, \
             patch("apps.documents.services.delete_file") as mock_delete, \
             patch("apps.documents.services.upload_document_file") as mock_upload:
            resp = self.client.post(
                reverse("document-restore", kwargs={"document_id": doc_id}),
                **self.auth_header,
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            mock_check.assert_called_once()
            mock_delete.assert_not_called()
            mock_upload.assert_not_called()

        restored_doc = get_active_document(doc_id, user=self.admin)
        self.assertIsNotNone(restored_doc)
        self.assertFalse(restored_doc.is_deleted)
        self.assertEqual(restored_doc.cloudinary_public_id, MOCK_UPLOAD_RESULT["cloudinary_public_id"])

    def test_restore_reports_missing_asset_without_network_request(self):
        doc = self._create_document(name="Restore Missing Asset Doc")
        doc_id = doc["id"]

        del_resp = self.client.delete(
            reverse("document-detail", kwargs={"document_id": doc_id}),
            **self.auth_header,
        )
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)

        with patch("apps.documents.services.check_file_exists", return_value={"available": False, "status": "missing", "detail": "Asset confirmed absent", "confirmed_missing": True}) as mock_check, \
             patch("apps.documents.services.delete_file") as mock_delete, \
             patch("apps.documents.services.upload_document_file") as mock_upload:
            resp = self.client.post(
                reverse("document-restore", kwargs={"document_id": doc_id}),
                **self.auth_header,
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            mock_check.assert_called_once()
            mock_delete.assert_not_called()
            mock_upload.assert_not_called()

        self.assertFalse(resp.data["fileAvailable"])
        self.assertEqual(resp.data["fileStatus"], "missing")
        restored_doc = get_active_document(doc_id, user=self.admin)
        self.assertIsNotNone(restored_doc)
        self.assertFalse(restored_doc.is_deleted)

    def test_soft_delete_atomic_rollback_on_audit_failure(self):
        doc_dict = self._create_document(name="Atomic Rollback Doc")
        doc_id = doc_dict["id"]
        doc = Document.objects.get(pk=doc_id)

        with patch("apps.documents.services.log_delete", side_effect=RuntimeError("Simulated audit write failure")):
            with self.assertRaises(RuntimeError):
                soft_delete_document(user=self.admin, document=doc, request=None)

        # Confirm rollback: document is still active, not soft deleted
        refreshed = Document.objects.get(pk=doc_id)
        self.assertFalse(refreshed.is_deleted)
        self.assertIsNone(refreshed.deleted_at)
        self.assertIsNone(refreshed.deleted_by)


class DocumentPermanentDeleteAPITests(APITestCase):
    def setUp(self):
        # Safeguard: prevent any unmocked call from reaching real Cloudinary
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: unmocked call attempted to connect to real Cloudinary!"),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.admin = User.objects.create_superuser(
            email="admin.docperm@documents.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

        self.staff_user = User.objects.create_user(
            email="staff.docperm@documents.test",
            password="test-staff-password-not-in-source",
            is_staff=False,
            is_superuser=False,
        )
        self.staff_token = Token.objects.create(user=self.staff_user)
        self.staff_auth = {"HTTP_AUTHORIZATION": f"Token {self.staff_token.key}"}

        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Doc Perm Client"},
            request=None,
        )

    def _create_and_soft_delete_doc(self, name="Test Doc"):
        with patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT):
            resp = self.client.post(
                reverse("document-list-create"),
                {
                    "client_id": self.client_record.pk,
                    "name": name,
                    "document_type": DocumentType.CONTRACT,
                    "status": DocumentStatus.ACTIVE,
                    "file": sample_file(),
                },
                format="multipart",
                **self.auth_header,
            )
            doc_id = resp.data["document"]["id"]

        with patch("apps.documents.services.delete_file") as mock_delete:
            self.client.delete(
                reverse("document-detail", kwargs={"document_id": doc_id}),
                **self.auth_header,
            )
            mock_delete.assert_not_called()
        return doc_id

    def test_permanent_delete_soft_deleted_document_success(self):
        doc_id = self._create_and_soft_delete_doc(name="Doc To Perm Delete")

        with patch("apps.documents.services.delete_file", return_value=True) as mock_delete:
            resp = self.client.delete(
                reverse("document-permanent-delete", kwargs={"document_id": doc_id}),
                **self.auth_header,
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertTrue(resp.data["success"])
            mock_delete.assert_called_once_with(
                public_id=MOCK_UPLOAD_RESULT["cloudinary_public_id"],
                resource_type="raw",
                delivery_type="authenticated",
                invalidate=True,
            )

        self.assertFalse(Document.all_objects.filter(pk=doc_id).exists())

        audit = AuditLog.objects.filter(
            entity_type="Document",
            entity_id=str(doc_id),
            action=AuditAction.DELETE,
        ).order_by("-created_at", "-id").first()
        self.assertIsNotNone(audit)
        self.assertTrue(audit.old_value.get("permanent_deleted"))

    def test_permanent_delete_rejects_active_document(self):
        with patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT):
            resp = self.client.post(
                reverse("document-list-create"),
                {
                    "client_id": self.client_record.pk,
                    "name": "Active Doc Perm Delete",
                    "document_type": DocumentType.CONTRACT,
                    "status": DocumentStatus.ACTIVE,
                    "file": sample_file(),
                },
                format="multipart",
                **self.auth_header,
            )
            doc_id = resp.data["document"]["id"]

        resp = self.client.delete(
            reverse("document-permanent-delete", kwargs={"document_id": doc_id}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("Move it to the Recycle Bin first", resp.data["errors"]["non_field_errors"][0])
        self.assertTrue(Document.objects.filter(pk=doc_id).exists())

    def test_permanent_delete_requires_admin_permissions(self):
        doc_id = self._create_and_soft_delete_doc(name="Perm Doc Auth Test")

        # Unauthenticated
        resp_unauth = self.client.delete(
            reverse("document-permanent-delete", kwargs={"document_id": doc_id}),
        )
        self.assertEqual(resp_unauth.status_code, status.HTTP_401_UNAUTHORIZED)

        # Non-admin
        resp_staff = self.client.delete(
            reverse("document-permanent-delete", kwargs={"document_id": doc_id}),
            **self.staff_auth,
        )
        self.assertEqual(resp_staff.status_code, status.HTTP_403_FORBIDDEN)

    def test_permanent_delete_non_existent_document_returns_404(self):
        resp = self.client.delete(
            reverse("document-permanent-delete", kwargs={"document_id": 999999}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_permanent_delete_aborted_when_cloudinary_fails(self):
        from integrations.cloudinary.service import CloudinaryDeleteError

        doc_id = self._create_and_soft_delete_doc(name="Doc Cloudinary Failure")

        with patch("apps.documents.services.delete_file", side_effect=CloudinaryDeleteError("Remote deletion timeout")):
            resp = self.client.delete(
                reverse("document-permanent-delete", kwargs={"document_id": doc_id}),
                **self.auth_header,
            )
            self.assertEqual(resp.status_code, status.HTTP_502_BAD_GATEWAY)
            self.assertFalse(resp.data["success"])
            self.assertIn("Failed to delete remote file from cloud storage", resp.data["errors"]["non_field_errors"][0])

        # Verify SQLite row was NOT deleted
        self.assertTrue(Document.all_objects.filter(pk=doc_id).exists())


class SitePhotoAPITestCase(APITestCase):
    """
    Automated test suite for Phase C.1 Site Photos support via Document infrastructure.
    Verifies:
      - Site photo multipart upload and Cloudinary metadata persistence.
      - Site photo listing and filtering by project and document_type=site_photo.
      - Cross-client data isolation (IDOR resistance).
      - Rejection of invalid document types and invalid client/project relationships.
      - Preservation of existing client upload restriction policy (read-only for clients).
      - Regression verification for existing document types (e.g. contracts, agreements).
    """

    def setUp(self):
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: unmocked call attempted to connect to real Cloudinary!"),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.admin = User.objects.create_superuser(
            email="admin@sitephotos.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.admin_token = Token.objects.create(user=self.admin)
        self.admin_auth = {"HTTP_AUTHORIZATION": f"Token {self.admin_token.key}"}

        # Client A setup
        self.client_a = create_client(
            user=self.admin,
            validated_data={"name": "Client Alpha Residences"},
            request=None,
        )
        self.client_user_a = User.objects.create_user(
            email="client_a@sitephotos.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_a,
            is_staff=False,
            is_superuser=False,
            is_active=True,
        )
        self.client_a_token = Token.objects.create(user=self.client_user_a)
        self.client_a_auth = {"HTTP_AUTHORIZATION": f"Token {self.client_a_token.key}"}

        # Client B setup
        self.client_b = create_client(
            user=self.admin,
            validated_data={"name": "Client Beta Commercial"},
            request=None,
        )
        self.client_user_b = User.objects.create_user(
            email="client_b@sitephotos.test",
            password="test-client-b-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_b,
            is_staff=False,
            is_superuser=False,
            is_active=True,
        )
        self.client_b_token = Token.objects.create(user=self.client_user_b)
        self.client_b_auth = {"HTTP_AUTHORIZATION": f"Token {self.client_b_token.key}"}

        # Projects for Client A and Client B
        self.project_a = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_a,
                "name": "Skyline Villa Phase 1",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )
        self.project_b = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_b,
                "name": "Beta Tower Foundation",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )

        self.mock_photo_meta = {
            "cloudinary_public_id": f"documents/client_{self.client_a.pk}/project_{self.project_a.pk}/photo_1",
            "secure_url": f"https://res.cloudinary.com/test/image/upload/v1/documents/client_{self.client_a.pk}/project_{self.project_a.pk}/photo_1.jpg",
            "resource_type": "image",
            "original_filename": "foundation_progress.jpg",
            "file_type": "image/jpeg",
            "file_size": 1048576,
        }

    def _sample_photo(self, name="foundation_progress.jpg", content=b"fake-jpeg-bytes", content_type="image/jpeg"):
        return SimpleUploadedFile(name, content, content_type=content_type)

    def test_admin_can_upload_site_photo_success(self):
        url = reverse("document-list-create")
        payload = {
            "project_id": self.project_a.pk,
            "name": "Foundation Excavation Progress",
            "document_type": DocumentType.SITE_PHOTO,
            "status": DocumentStatus.ACTIVE,
            "file": self._sample_photo(),
        }

        with patch("apps.documents.services.upload_document_file", return_value=self.mock_photo_meta) as mock_upload:
            resp = self.client.post(url, payload, format="multipart", **self.admin_auth)

        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data["success"])
        doc_data = resp.data["document"]
        self.assertEqual(doc_data["type"], "site_photo")
        self.assertEqual(doc_data["name"], "Foundation Excavation Progress")
        self.assertEqual(doc_data["projectId"], self.project_a.pk)
        self.assertEqual(doc_data["clientId"], self.client_a.pk)
        self.assertEqual(doc_data["fileUrl"], self.mock_photo_meta["secure_url"])

        # Verify SQLite persistence
        db_doc = Document.objects.get(pk=doc_data["id"])
        self.assertEqual(db_doc.document_type, DocumentType.SITE_PHOTO)
        self.assertEqual(db_doc.project_id, self.project_a.pk)
        self.assertEqual(db_doc.client_id, self.client_a.pk)
        self.assertFalse(db_doc.is_deleted)

        # Verify audit log recorded
        audit = AuditLog.objects.filter(entity_type="Document", entity_id=str(db_doc.pk)).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.action, AuditAction.CREATE)

    def test_site_photo_listing_filtered_by_project_and_type(self):
        # Create 2 site photos on project_a, 1 contract on project_a, and 1 site photo on project_b
        with patch("apps.documents.services.upload_document_file", return_value=self.mock_photo_meta):
            self.client.post(
                reverse("document-list-create"),
                {
                    "project_id": self.project_a.pk,
                    "name": "Site Photo A1",
                    "document_type": DocumentType.SITE_PHOTO,
                    "file": self._sample_photo("photo_a1.jpg"),
                },
                format="multipart",
                **self.admin_auth,
            )
            self.client.post(
                reverse("document-list-create"),
                {
                    "project_id": self.project_a.pk,
                    "name": "Site Photo A2",
                    "document_type": DocumentType.SITE_PHOTO,
                    "file": self._sample_photo("photo_a2.jpg"),
                },
                format="multipart",
                **self.admin_auth,
            )
            self.client.post(
                reverse("document-list-create"),
                {
                    "project_id": self.project_a.pk,
                    "name": "Construction Contract A",
                    "document_type": DocumentType.CONTRACT,
                    "file": sample_file("contract.pdf"),
                },
                format="multipart",
                **self.admin_auth,
            )

        mock_photo_b = dict(self.mock_photo_meta, cloudinary_public_id="photo_b", original_filename="photo_b.jpg")
        with patch("apps.documents.services.upload_document_file", return_value=mock_photo_b):
            self.client.post(
                reverse("document-list-create"),
                {
                    "project_id": self.project_b.pk,
                    "name": "Site Photo B1",
                    "document_type": DocumentType.SITE_PHOTO,
                    "file": self._sample_photo("photo_b1.jpg"),
                },
                format="multipart",
                **self.admin_auth,
            )

        # Query GET /api/documents/?project_id=<id>&document_type=site_photo
        url = reverse("document-list-create")
        resp = self.client.get(
            f"{url}?project_id={self.project_a.pk}&document_type=site_photo",
            **self.admin_auth,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["count"], 2)
        names = [item["name"] for item in resp.data["data"]]
        self.assertIn("Site Photo A1", names)
        self.assertIn("Site Photo A2", names)
        for item in resp.data["data"]:
            self.assertEqual(item["type"], "site_photo")
            self.assertEqual(item["projectId"], self.project_a.pk)

        # Also verify camelCase parameter aliases (projectId and type)
        resp_camel = self.client.get(
            f"{url}?projectId={self.project_a.pk}&type=site_photo",
            **self.admin_auth,
        )
        self.assertEqual(resp_camel.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_camel.data["count"], 2)

    def test_filtering_by_document_type(self):
        with patch("apps.documents.services.upload_document_file", return_value=self.mock_photo_meta):
            self.client.post(
                reverse("document-list-create"),
                {
                    "project_id": self.project_a.pk,
                    "name": "Filter Photo 1",
                    "document_type": DocumentType.SITE_PHOTO,
                    "file": self._sample_photo(),
                },
                format="multipart",
                **self.admin_auth,
            )
            self.client.post(
                reverse("document-list-create"),
                {
                    "project_id": self.project_a.pk,
                    "name": "Filter Agreement 1",
                    "document_type": DocumentType.AGREEMENT,
                    "file": sample_file("agreement.pdf"),
                },
                format="multipart",
                **self.admin_auth,
            )

        url = reverse("document-list-create")

        # Filter by site_photo
        resp_photos = self.client.get(f"{url}?document_type=site_photo", **self.admin_auth)
        self.assertEqual(resp_photos.status_code, status.HTTP_200_OK)
        for doc in resp_photos.data["data"]:
            self.assertEqual(doc["type"], "site_photo")

        # Filter by agreement
        resp_agreements = self.client.get(f"{url}?document_type=agreement", **self.admin_auth)
        self.assertEqual(resp_agreements.status_code, status.HTTP_200_OK)
        for doc in resp_agreements.data["data"]:
            self.assertEqual(doc["type"], "agreement")

    def test_unauthorized_access_and_client_upload_rejection(self):
        url = reverse("document-list-create")

        # 1. Unauthenticated requests are rejected
        resp_unauth_get = self.client.get(f"{url}?document_type=site_photo")
        self.assertEqual(resp_unauth_get.status_code, status.HTTP_401_UNAUTHORIZED)

        resp_unauth_post = self.client.post(
            url,
            {
                "project_id": self.project_a.pk,
                "name": "Unauth Photo",
                "document_type": DocumentType.SITE_PHOTO,
                "file": self._sample_photo(),
            },
            format="multipart",
        )
        self.assertEqual(resp_unauth_post.status_code, status.HTTP_401_UNAUTHORIZED)

        # 2. Client users are read-only; client upload policy rejects POST with 403 Forbidden
        with patch("apps.documents.services.upload_document_file", return_value=self.mock_photo_meta):
            resp_client_post = self.client.post(
                url,
                {
                    "project_id": self.project_a.pk,
                    "name": "Client Attempted Photo Upload",
                    "document_type": DocumentType.SITE_PHOTO,
                    "file": self._sample_photo(),
                },
                format="multipart",
                **self.client_a_auth,
            )
        self.assertEqual(resp_client_post.status_code, status.HTTP_403_FORBIDDEN)

    def test_cross_client_isolation_for_site_photos(self):
        with patch("apps.documents.services.upload_document_file", return_value=self.mock_photo_meta):
            resp_a = self.client.post(
                reverse("document-list-create"),
                {
                    "project_id": self.project_a.pk,
                    "name": "Client A Progress Photo",
                    "document_type": DocumentType.SITE_PHOTO,
                    "is_internal": False,
                    "file": self._sample_photo("photo_a.jpg"),
                },
                format="multipart",
                **self.admin_auth,
            )
            photo_a_id = resp_a.data["document"]["id"]

        mock_photo_b = dict(self.mock_photo_meta, cloudinary_public_id="photo_b")
        with patch("apps.documents.services.upload_document_file", return_value=mock_photo_b):
            resp_b = self.client.post(
                reverse("document-list-create"),
                {
                    "project_id": self.project_b.pk,
                    "name": "Client B Progress Photo",
                    "document_type": DocumentType.SITE_PHOTO,
                    "file": self._sample_photo("photo_b.jpg"),
                },
                format="multipart",
                **self.admin_auth,
            )
            photo_b_id = resp_b.data["document"]["id"]

        url = reverse("document-list-create")

        # Client A requests all site photos: receives only Client A's photo
        resp = self.client.get(f"{url}?document_type=site_photo", **self.client_a_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        returned_ids = [d["id"] for d in resp.data["data"]]
        self.assertIn(photo_a_id, returned_ids)
        self.assertNotIn(photo_b_id, returned_ids)

        # Client A attempts to query Client B's project_id: returns 0 items
        resp_target_b = self.client.get(
            f"{url}?project_id={self.project_b.pk}&document_type=site_photo",
            **self.client_a_auth,
        )
        self.assertEqual(resp_target_b.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_target_b.data["count"], 0)

        # Client A attempts direct access to Client B's photo by ID: returns 404 Not Found
        detail_url = reverse("document-detail", kwargs={"document_id": photo_b_id})
        resp_detail = self.client.get(detail_url, **self.client_a_auth)
        self.assertEqual(resp_detail.status_code, status.HTTP_404_NOT_FOUND)

        # Client A parameter tampering (?client_id=client_b.id): ignored/overridden to Client A
        resp_tamper = self.client.get(
            f"{url}?client_id={self.client_b.pk}&document_type=site_photo",
            **self.client_a_auth,
        )
        self.assertEqual(resp_tamper.status_code, status.HTTP_200_OK)
        returned_ids = [d["id"] for d in resp_tamper.data["data"]]
        self.assertIn(photo_a_id, returned_ids)
        self.assertNotIn(photo_b_id, returned_ids)

    def test_invalid_document_type_rejected(self):
        url = reverse("document-list-create")
        payload = {
            "project_id": self.project_a.pk,
            "name": "Invalid Type Photo",
            "document_type": "invalid_random_type",
            "file": self._sample_photo(),
        }
        resp = self.client.post(url, payload, format="multipart", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("document_type", resp.data["errors"])

    def test_invalid_project_client_relationship_rejected(self):
        url = reverse("document-list-create")
        payload = {
            "client_id": self.client_a.pk,
            "project_id": self.project_b.pk,  # project_b belongs to client_b!
            "name": "Mismatched Client Project Photo",
            "document_type": DocumentType.SITE_PHOTO,
            "file": self._sample_photo(),
        }
        resp = self.client.post(url, payload, format="multipart", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data["success"])
        self.assertIn("project_id", resp.data["errors"])
        self.assertIn("Project must belong to the selected client", resp.data["errors"]["project_id"][0])

    def test_existing_document_upload_regression(self):
        # Verify uploading standard PDF contracts and agreements continues to work seamlessly
        url = reverse("document-list-create")
        payload = {
            "project_id": self.project_a.pk,
            "name": "Standard Interior Agreement",
            "document_type": DocumentType.AGREEMENT,
            "file": sample_file("agreement.pdf"),
        }
        mock_pdf_meta = {
            "cloudinary_public_id": "agreement_pdf_1",
            "secure_url": "https://res.cloudinary.com/test/raw/upload/v1/agreement.pdf",
            "resource_type": "raw",
            "original_filename": "agreement.pdf",
            "file_type": "application/pdf",
            "file_size": 4096,
        }
        with patch("apps.documents.services.upload_document_file", return_value=mock_pdf_meta):
            resp = self.client.post(url, payload, format="multipart", **self.admin_auth)

        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["document"]["type"], "agreement")
        self.assertEqual(resp.data["document"]["projectId"], self.project_a.pk)


class DocumentVisibilityAndClientIsolationAPITests(APITestCase):
    """
    Comprehensive tests for document visibility control and client isolation:
    1. New documents default to internal.
    2. Founder can create a client-visible document.
    3. Founder can create a private document.
    4. Founder can change visibility.
    5. Client sees client-visible documents.
    6. Client cannot see internal documents in listings.
    7. Client direct access to an internal document returns 404.
    8. Client cannot modify is_internal or mutate documents.
    9. Cross-client document access remains blocked.
    10. Project ownership isolation remains enforced.
    11. Staff can access internal documents.
    12. Visibility changes generate audit records.
    13. Existing delete/restore/permanent-delete lifecycle remains functional.
    """

    def setUp(self):
        self.patcher = patch("apps.documents.services.upload_document_file", return_value=MOCK_UPLOAD_RESULT)
        self.mock_upload = self.patcher.start()
        self.addCleanup(self.patcher.stop)

        # Founder User
        self.founder_user = User.objects.create_user(
            email="founder@docvisibility.test",
            password="SecurePassword123!",
            role=UserRole.FOUNDER,
            is_staff=True,
            is_superuser=True,
        )
        self.founder_token = Token.objects.create(user=self.founder_user)
        self.founder_auth = {"HTTP_AUTHORIZATION": f"Token {self.founder_token.key}"}

        # Admin User
        self.admin_user = User.objects.create_user(
            email="admin@docvisibility.test",
            password="SecurePassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={
                "clients.view": True,
                "clients.create": True,
                "projects.view": True,
                "projects.create": True,
                "documents.view": True,
                "documents.upload": True,
                "documents.update": True,
                "documents.delete": True,
                "documents.restore": True,
            },
        )
        self.admin_token = Token.objects.create(user=self.admin_user)
        self.admin_auth = {"HTTP_AUTHORIZATION": f"Token {self.admin_token.key}"}

        # CRM Clients
        self.client_a = create_client(
            user=self.admin_user,
            validated_data={
                "name": "Alpha Corp",
                "email": "alpha@test.com",
                "phone": "9998887771",
            },
        )
        self.client_b = create_client(
            user=self.admin_user,
            validated_data={
                "name": "Beta Corp",
                "email": "beta@test.com",
                "phone": "9998887772",
            },
        )

        # Client Users
        self.client_a_user = User.objects.create_user(
            email="client_a@docvisibility.test",
            password="SecurePassword123!",
            role=UserRole.CLIENT,
            client=self.client_a,
            is_staff=False,
        )
        self.client_a_token = Token.objects.create(user=self.client_a_user)
        self.client_a_auth = {"HTTP_AUTHORIZATION": f"Token {self.client_a_token.key}"}

        self.client_b_user = User.objects.create_user(
            email="client_b@docvisibility.test",
            password="SecurePassword123!",
            role=UserRole.CLIENT,
            client=self.client_b,
            is_staff=False,
        )
        self.client_b_token = Token.objects.create(user=self.client_b_user)
        self.client_b_auth = {"HTTP_AUTHORIZATION": f"Token {self.client_b_token.key}"}

        # Projects
        self.project_a = create_project(
            user=self.admin_user,
            validated_data={
                "name": "Project Alpha",
                "client": self.client_a,
                "status": ProjectStatus.IN_PROGRESS,
                "type": "residential",
            },
        )
        self.project_b = create_project(
            user=self.admin_user,
            validated_data={
                "name": "Project Beta",
                "client": self.client_b,
                "status": ProjectStatus.IN_PROGRESS,
                "type": "commercial",
            },
        )

    def test_01_new_documents_default_to_internal(self):
        """1. New documents uploaded without specifying is_internal default to internal (True)."""
        url = reverse("document-list-create")
        payload = {
            "client_id": self.client_a.pk,
            "project_id": self.project_a.pk,
            "name": "Default Internal Contract",
            "document_type": DocumentType.CONTRACT,
            "file": sample_file("default_contract.pdf"),
        }
        resp = self.client.post(url, payload, format="multipart", **self.founder_auth)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data["document"]["isInternal"])
        doc = Document.objects.get(pk=resp.data["document"]["id"])
        self.assertTrue(doc.is_internal)

    def test_02_founder_can_create_client_visible_document(self):
        """2. Founder can create a client-visible document (is_internal=False)."""
        url = reverse("document-list-create")
        payload = {
            "client_id": self.client_a.pk,
            "project_id": self.project_a.pk,
            "name": "Client Visible Agreement",
            "document_type": DocumentType.AGREEMENT,
            "is_internal": False,
            "file": sample_file("client_agreement.pdf"),
        }
        resp = self.client.post(url, payload, format="multipart", **self.founder_auth)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertFalse(resp.data["document"]["isInternal"])
        doc = Document.objects.get(pk=resp.data["document"]["id"])
        self.assertFalse(doc.is_internal)

    def test_03_founder_can_create_private_document(self):
        """3. Founder can create an explicitly private document (is_internal=True)."""
        url = reverse("document-list-create")
        payload = {
            "client_id": self.client_a.pk,
            "project_id": self.project_a.pk,
            "name": "Private Internal Cost Estimate",
            "document_type": DocumentType.REPORT,
            "is_internal": True,
            "file": sample_file("internal_estimate.pdf"),
        }
        resp = self.client.post(url, payload, format="multipart", **self.founder_auth)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data["document"]["isInternal"])
        doc = Document.objects.get(pk=resp.data["document"]["id"])
        self.assertTrue(doc.is_internal)

    def test_04_founder_can_change_visibility(self):
        """4. Founder can toggle visibility later (both snake_case and camelCase supported)."""
        doc = Document.objects.create(
            client=self.client_a,
            project=self.project_a,
            name="Visibility Toggle Test Doc",
            document_type=DocumentType.DRAWING,
            is_internal=True,
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/test.pdf",
            file_size=1024,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
            uploaded_by=self.founder_user,
        )
        url = reverse("document-detail", kwargs={"document_id": doc.pk})

        # Change from internal to client-visible
        resp1 = self.client.patch(url, {"is_internal": False}, **self.founder_auth)
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        self.assertFalse(resp1.data["document"]["isInternal"])
        doc.refresh_from_db()
        self.assertFalse(doc.is_internal)

        # Change back to internal using camelCase "isInternal"
        resp2 = self.client.patch(url, {"isInternal": True}, **self.founder_auth)
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertTrue(resp2.data["document"]["isInternal"])
        doc.refresh_from_db()
        self.assertTrue(doc.is_internal)

    def test_05_client_sees_client_visible_documents(self):
        """5. Client sees documents where is_internal=False."""
        doc = Document.objects.create(
            client=self.client_a,
            project=self.project_a,
            name="Client Blueprint",
            document_type=DocumentType.DRAWING,
            is_internal=False,
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/blueprint.pdf",
            file_size=2048,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
            uploaded_by=self.founder_user,
        )
        resp = self.client.get(reverse("document-list-create"), **self.client_a_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ids = [d["id"] for d in resp.data["data"]]
        self.assertIn(doc.pk, ids)
        doc_entry = next(d for d in resp.data["data"] if d["id"] == doc.pk)
        self.assertFalse(doc_entry["isInternal"])

    def test_06_client_cannot_see_internal_documents_in_list(self):
        """6. Client cannot see internal documents in listings, even if tampering with query params."""
        doc_internal = Document.objects.create(
            client=self.client_a,
            project=self.project_a,
            name="Confidential Internal Audit",
            document_type=DocumentType.REPORT,
            is_internal=True,
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/internal_audit.pdf",
            file_size=1024,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
            uploaded_by=self.founder_user,
        )
        doc_visible = Document.objects.create(
            client=self.client_a,
            project=self.project_a,
            name="Approved Floor Layout",
            document_type=DocumentType.DRAWING,
            is_internal=False,
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/layout.pdf",
            file_size=1024,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
            uploaded_by=self.founder_user,
        )

        url = reverse("document-list-create")
        # Standard client list
        resp = self.client.get(url, **self.client_a_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        returned_ids = [d["id"] for d in resp.data["data"]]
        self.assertIn(doc_visible.pk, returned_ids)
        self.assertNotIn(doc_internal.pk, returned_ids)

        # Parameter tampering (?is_internal=true or ?isInternal=true)
        resp_tamper = self.client.get(f"{url}?is_internal=true", **self.client_a_auth)
        self.assertEqual(resp_tamper.status_code, status.HTTP_200_OK)
        tamper_ids = [d["id"] for d in resp_tamper.data["data"]]
        self.assertNotIn(doc_internal.pk, tamper_ids)

    def test_07_client_direct_access_to_internal_document_returns_404(self):
        """7. Client direct access to an internal document returns 404 Not Found."""
        doc_internal = Document.objects.create(
            client=self.client_a,
            project=self.project_a,
            name="Private Cost Analysis",
            document_type=DocumentType.REPORT,
            is_internal=True,
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/private_cost.pdf",
            file_size=1024,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
            uploaded_by=self.founder_user,
        )
        url = reverse("document-detail", kwargs={"document_id": doc_internal.pk})
        resp = self.client.get(url, **self.client_a_auth)
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(resp.data["success"])
        self.assertIn("Document not found", resp.data["errors"]["non_field_errors"][0])

    def test_08_client_cannot_modify_is_internal_or_mutate_documents(self):
        """8. Client cannot modify is_internal, upload, edit, delete, restore, or purge documents (403 Forbidden)."""
        doc = Document.objects.create(
            client=self.client_a,
            project=self.project_a,
            name="Client Document Mutation Test",
            document_type=DocumentType.SPECIFICATION,
            is_internal=False,
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/mutation.pdf",
            file_size=1024,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
            uploaded_by=self.founder_user,
        )
        detail_url = reverse("document-detail", kwargs={"document_id": doc.pk})
        restore_url = reverse("document-restore", kwargs={"document_id": doc.pk})
        permanent_url = reverse("document-permanent-delete", kwargs={"document_id": doc.pk})
        list_url = reverse("document-list-create")

        # 1. PATCH rejected
        resp_patch = self.client.patch(detail_url, {"is_internal": True}, **self.client_a_auth)
        self.assertEqual(resp_patch.status_code, status.HTTP_403_FORBIDDEN)

        # 2. POST (upload) rejected
        resp_post = self.client.post(
            list_url,
            {
                "client_id": self.client_a.pk,
                "project_id": self.project_a.pk,
                "name": "Unauthorized Upload",
                "document_type": DocumentType.GENERAL,
                "file": sample_file("hacked.pdf"),
            },
            format="multipart",
            **self.client_a_auth,
        )
        self.assertEqual(resp_post.status_code, status.HTTP_403_FORBIDDEN)

        # 3. DELETE (soft delete) rejected
        resp_delete = self.client.delete(detail_url, **self.client_a_auth)
        self.assertEqual(resp_delete.status_code, status.HTTP_403_FORBIDDEN)

        # 4. POST restore rejected
        resp_restore = self.client.post(restore_url, **self.client_a_auth)
        self.assertEqual(resp_restore.status_code, status.HTTP_403_FORBIDDEN)

        # 5. DELETE permanent rejected
        resp_perm = self.client.delete(permanent_url, **self.client_a_auth)
        self.assertEqual(resp_perm.status_code, status.HTTP_403_FORBIDDEN)

    def test_09_cross_client_document_access_remains_blocked(self):
        """9. Client A cannot access Client B's documents (neither visible nor internal)."""
        b_visible = Document.objects.create(
            client=self.client_b,
            project=self.project_b,
            name="Client B Public Spec",
            document_type=DocumentType.SPECIFICATION,
            is_internal=False,
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/b_spec.pdf",
            file_size=1024,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
            uploaded_by=self.founder_user,
        )
        b_internal = Document.objects.create(
            client=self.client_b,
            project=self.project_b,
            name="Client B Private Contract",
            document_type=DocumentType.CONTRACT,
            is_internal=True,
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/b_contract.pdf",
            file_size=1024,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
            uploaded_by=self.founder_user,
        )

        url = reverse("document-list-create")
        # List as Client A
        resp = self.client.get(url, **self.client_a_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        returned_ids = [d["id"] for d in resp.data["data"]]
        self.assertNotIn(b_visible.pk, returned_ids)
        self.assertNotIn(b_internal.pk, returned_ids)

        # Direct access to Client B's client-visible doc returns 404
        resp_b_vis = self.client.get(
            reverse("document-detail", kwargs={"document_id": b_visible.pk}),
            **self.client_a_auth,
        )
        self.assertEqual(resp_b_vis.status_code, status.HTTP_404_NOT_FOUND)

        # Direct access to Client B's internal doc returns 404
        resp_b_int = self.client.get(
            reverse("document-detail", kwargs={"document_id": b_internal.pk}),
            **self.client_a_auth,
        )
        self.assertEqual(resp_b_int.status_code, status.HTTP_404_NOT_FOUND)

        # Client A parameter tampering (?client_id=client_b.id)
        resp_tamper = self.client.get(f"{url}?client_id={self.client_b.pk}", **self.client_a_auth)
        self.assertEqual(resp_tamper.status_code, status.HTTP_200_OK)
        tamper_ids = [d["id"] for d in resp_tamper.data["data"]]
        self.assertNotIn(b_visible.pk, tamper_ids)
        self.assertNotIn(b_internal.pk, tamper_ids)

    def test_10_project_ownership_isolation_remains_enforced(self):
        """10. Client A querying Client B's project_id returns 0 items."""
        b_visible = Document.objects.create(
            client=self.client_b,
            project=self.project_b,
            name="Client B Labeled Drawing",
            document_type=DocumentType.DRAWING,
            is_internal=False,
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/b_dwg.pdf",
            file_size=1024,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
            uploaded_by=self.founder_user,
        )
        url = reverse("document-list-create")
        resp = self.client.get(f"{url}?project_id={self.project_b.pk}", **self.client_a_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["count"], 0)
        self.assertEqual(resp.data["data"], [])

    def test_11_staff_can_access_internal_documents(self):
        """11. Staff can list all, filter by is_internal, and retrieve detail of internal documents."""
        doc_internal = Document.objects.create(
            client=self.client_a,
            project=self.project_a,
            name="Internal Design Brief",
            document_type=DocumentType.SPECIFICATION,
            is_internal=True,
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/brief.pdf",
            file_size=1024,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
            uploaded_by=self.founder_user,
        )
        doc_visible = Document.objects.create(
            client=self.client_a,
            project=self.project_a,
            name="Public Elevation",
            document_type=DocumentType.DRAWING,
            is_internal=False,
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/elevation.pdf",
            file_size=1024,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
            uploaded_by=self.founder_user,
        )

        url = reverse("document-list-create")

        # Staff general list: receives both
        resp_all = self.client.get(url, **self.founder_auth)
        self.assertEqual(resp_all.status_code, status.HTTP_200_OK)
        all_ids = [d["id"] for d in resp_all.data["data"]]
        self.assertIn(doc_internal.pk, all_ids)
        self.assertIn(doc_visible.pk, all_ids)

        # Staff filter is_internal=true
        resp_int = self.client.get(f"{url}?is_internal=true", **self.founder_auth)
        self.assertEqual(resp_int.status_code, status.HTTP_200_OK)
        int_ids = [d["id"] for d in resp_int.data["data"]]
        self.assertIn(doc_internal.pk, int_ids)
        self.assertNotIn(doc_visible.pk, int_ids)

        # Staff filter is_internal=false
        resp_vis = self.client.get(f"{url}?is_internal=false", **self.founder_auth)
        self.assertEqual(resp_vis.status_code, status.HTTP_200_OK)
        vis_ids = [d["id"] for d in resp_vis.data["data"]]
        self.assertNotIn(doc_internal.pk, vis_ids)
        self.assertIn(doc_visible.pk, vis_ids)

        # Staff detail retrieval of internal doc: 200 OK
        detail_url = reverse("document-detail", kwargs={"document_id": doc_internal.pk})
        resp_detail = self.client.get(detail_url, **self.founder_auth)
        self.assertEqual(resp_detail.status_code, status.HTTP_200_OK)
        self.assertTrue(resp_detail.data["document"]["isInternal"])

    def test_12_visibility_changes_generate_audit_records(self):
        """12. Visibility changes generate audit log records recording is_internal changes."""
        doc = Document.objects.create(
            client=self.client_a,
            project=self.project_a,
            name="Audit Traceable Document",
            document_type=DocumentType.AGREEMENT,
            is_internal=True,
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/audit_doc.pdf",
            file_size=1024,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
            uploaded_by=self.founder_user,
        )
        url = reverse("document-detail", kwargs={"document_id": doc.pk})
        resp = self.client.patch(url, {"is_internal": False}, **self.founder_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        logs = AuditLog.objects.filter(
            entity_type="Document",
            entity_id=str(doc.pk),
            action=AuditAction.UPDATE,
        )
        self.assertTrue(logs.exists())
        latest_log = logs.latest("created_at")
        self.assertTrue(latest_log.old_value["is_internal"])
        self.assertFalse(latest_log.new_value["is_internal"])

    def test_13_existing_delete_restore_permanent_delete_lifecycle_remains_functional(self):
        """13. Existing delete/restore/permanent-delete lifecycle remains functional while preserving visibility."""
        doc = Document.objects.create(
            client=self.client_a,
            project=self.project_a,
            name="Lifecycle Test Document",
            document_type=DocumentType.CONTRACT,
            is_internal=False,
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/lifecycle.pdf",
            cloudinary_public_id="lifecycle_123",
            file_size=1024,
            file_type="application/pdf",
            uploaded_at=timezone.now(),
            uploaded_by=self.founder_user,
        )
        detail_url = reverse("document-detail", kwargs={"document_id": doc.pk})
        restore_url = reverse("document-restore", kwargs={"document_id": doc.pk})
        permanent_url = reverse("document-permanent-delete", kwargs={"document_id": doc.pk})

        # 1. Staff soft-delete
        resp_del = self.client.delete(detail_url, **self.founder_auth)
        self.assertEqual(resp_del.status_code, status.HTTP_200_OK)
        doc.refresh_from_db()
        self.assertTrue(doc.is_deleted)

        # Client list cannot see deleted document
        resp_client = self.client.get(reverse("document-list-create"), **self.client_a_auth)
        client_ids = [d["id"] for d in resp_client.data["data"]]
        self.assertNotIn(doc.pk, client_ids)

        # Staff recycle bin sees deleted document
        resp_staff_bin = self.client.get(reverse("document-deleted-list"), **self.founder_auth)
        bin_ids = [d["id"] for d in resp_staff_bin.data["data"]]
        self.assertIn(doc.pk, bin_ids)

        # 2. Staff restore
        mock_file_check = {"available": True, "status": "available", "detail": "Remote asset verified."}
        with patch("apps.documents.services.check_file_exists", return_value=mock_file_check):
            resp_restore = self.client.post(restore_url, **self.founder_auth)
        self.assertEqual(resp_restore.status_code, status.HTTP_200_OK)
        doc.refresh_from_db()
        self.assertFalse(doc.is_deleted)
        self.assertFalse(doc.is_internal)  # is_internal remains False

        # Client list can see restored client-visible document
        resp_client_after = self.client.get(reverse("document-list-create"), **self.client_a_auth)
        after_ids = [d["id"] for d in resp_client_after.data["data"]]
        self.assertIn(doc.pk, after_ids)

        # 3. Permanent delete
        soft_delete_document(user=self.founder_user, document=doc)
        with patch("apps.documents.services.delete_file", return_value=True):
            resp_perm = self.client.delete(permanent_url, **self.founder_auth)
        self.assertEqual(resp_perm.status_code, status.HTTP_200_OK)
        self.assertFalse(Document.all_objects.filter(pk=doc.pk).exists())


class DocumentCloudinaryConsistencyTests(APITestCase):
    """
    L6 regression tests for Cloudinary/Database consistency across document upload,
    replacement, restoration, permanent deletion, and shared delete_file().
    """

    def setUp(self):
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: unmocked call attempted to connect to real Cloudinary!"),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.founder = User.objects.create_superuser(
            email="founder.l6@documents.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.founder_token = Token.objects.create(user=self.founder)
        self.founder_auth = {"HTTP_AUTHORIZATION": f"Token {self.founder_token.key}"}

        self.client_record = create_client(
            user=self.founder,
            validated_data={"name": "L6 Consistency Client"},
            request=None,
        )
        self.project = create_project(
            user=self.founder,
            validated_data={
                "client": self.client_record,
                "name": "L6 Consistency Project",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )

    def _upload_meta(self, public_id="documents/client_1/l6_doc_v1"):
        return {
            "cloudinary_public_id": public_id,
            "secure_url": f"https://res.cloudinary.com/test/raw/authenticated/v1/{public_id}.pdf",
            "delivery_type": DeliveryType.AUTHENTICATED,
            "resource_type": "raw",
            "original_filename": "doc.pdf",
            "file_type": "application/pdf",
            "file_size": 2048,
        }

    def _create_doc(self, *, name="L6 Doc", public_id="documents/client_1/l6_doc_v1"):
        with patch("apps.documents.services.upload_document_file", return_value=self._upload_meta(public_id)):
            return create_document(
                user=self.founder,
                validated_data={
                    "client": self.client_record,
                    "project": self.project,
                    "name": name,
                    "document_type": DocumentType.CONTRACT,
                    "is_internal": True,
                },
                uploaded_file=sample_file(),
            )

    def test_create_document_upload_compensation_on_db_or_audit_failure(self):
        meta = self._upload_meta("documents/client_1/l6_orphan_create")
        before_docs = Document.all_objects.count()
        before_audits = AuditLog.objects.count()

        with patch("apps.documents.services.upload_document_file", return_value=meta), \
             patch("apps.documents.services.log_create", side_effect=RuntimeError("Audit insert failure")), \
             patch("apps.documents.services.delete_file", return_value=True) as mock_del:
            with self.assertRaises(RuntimeError) as ctx:
                create_document(
                    user=self.founder,
                    validated_data={
                        "client": self.client_record,
                        "project": self.project,
                        "name": "Fail On Audit",
                        "document_type": DocumentType.CONTRACT,
                    },
                    uploaded_file=sample_file(),
                )
            self.assertIn("Audit insert failure", str(ctx.exception))
            mock_del.assert_called_once_with(
                public_id="documents/client_1/l6_orphan_create",
                resource_type="raw",
                delivery_type=DeliveryType.AUTHENTICATED,
                invalidate=True,
            )

        self.assertEqual(Document.all_objects.count(), before_docs)
        self.assertEqual(AuditLog.objects.count(), before_audits)

    def test_create_document_compensation_failure_does_not_mask_original_exception(self):
        meta = self._upload_meta("documents/client_1/l6_comp_fail")
        with patch("apps.documents.services.upload_document_file", return_value=meta), \
             patch("apps.documents.services.Document.objects.create", side_effect=RuntimeError("DB create failure")), \
             patch("apps.documents.services.delete_file", side_effect=CloudinaryDeleteError("Cleanup unreachable")) as mock_del, \
             self.assertLogs("apps.documents.services", level="ERROR") as cm:
            with self.assertRaises(RuntimeError) as ctx:
                create_document(
                    user=self.founder,
                    validated_data={
                        "client": self.client_record,
                        "project": self.project,
                        "name": "Masking Check",
                        "document_type": DocumentType.CONTRACT,
                    },
                    uploaded_file=sample_file(),
                )
            self.assertIn("DB create failure", str(ctx.exception))
            mock_del.assert_called_once()
        self.assertTrue(any("compensation failed" in msg.lower() for msg in cm.output))

    def test_update_document_replacement_failure_compensates_new_asset_and_preserves_old(self):
        doc = self._create_doc(name="Original Doc", public_id="documents/client_1/old_asset")
        new_meta = self._upload_meta("documents/client_1/new_asset_failed")

        with patch("apps.documents.services.upload_document_file", return_value=new_meta), \
             patch("apps.documents.services.log_update", side_effect=RuntimeError("Update audit failed")), \
             patch("apps.documents.services.delete_file", return_value=True) as mock_del:
            with self.assertRaises(RuntimeError) as ctx:
                update_document(
                    user=self.founder,
                    document=doc,
                    validated_data={"name": "Should Roll Back"},
                    uploaded_file=sample_file(name="v2.pdf"),
                )
            self.assertIn("Update audit failed", str(ctx.exception))
            mock_del.assert_called_once_with(
                public_id="documents/client_1/new_asset_failed",
                resource_type="raw",
                delivery_type=DeliveryType.AUTHENTICATED,
                invalidate=True,
            )

        refreshed = Document.objects.get(pk=doc.pk)
        self.assertEqual(refreshed.name, "Original Doc")
        self.assertEqual(refreshed.cloudinary_public_id, "documents/client_1/old_asset")

    def test_update_document_old_asset_cleanup_runs_only_after_commit(self):
        from django.db import connection, transaction

        doc = self._create_doc(name="Replace Order Doc", public_id="documents/client_1/old_order")
        new_meta = self._upload_meta("documents/client_1/new_order")
        initial_savepoint_depth = len(connection.savepoint_ids)
        events = []

        original_save = Document.save

        def tracked_save(instance, *args, **kwargs):
            events.append(("save", len(connection.savepoint_ids)))
            return original_save(instance, *args, **kwargs)

        def tracked_log_update(*args, **kwargs):
            events.append(("log_update", len(connection.savepoint_ids)))

        def tracked_delete(**kwargs):
            events.append(("delete_file", len(connection.savepoint_ids), kwargs["public_id"]))
            # DB already holds the new reference when old asset cleanup executes
            persisted = Document.objects.get(pk=doc.pk)
            self.assertEqual(persisted.cloudinary_public_id, "documents/client_1/new_order")
            return True

        with patch("apps.documents.services.upload_document_file", return_value=new_meta), \
             patch.object(Document, "save", autospec=True, side_effect=tracked_save), \
             patch("apps.documents.services.log_update", side_effect=tracked_log_update), \
             patch("apps.documents.services.delete_file", side_effect=tracked_delete):
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                with transaction.atomic():
                    update_document(
                        user=self.founder,
                        document=doc,
                        validated_data={"name": "Replaced Commit Order"},
                        uploaded_file=sample_file(name="new.pdf"),
                    )
                    # Inside an outer transaction.atomic(), delete_file must NOT have run yet
                    self.assertEqual([e[0] for e in events], ["save", "log_update"])
                # Even after inner atomic/outer savepoint block finishes before outermost commit, callback has not executed yet
                self.assertEqual([e[0] for e in events], ["save", "log_update"])

        self.assertEqual(len(callbacks), 1)
        self.assertEqual([e[0] for e in events], ["save", "log_update", "delete_file"])
        # save and log_update executed inside an inner transaction.atomic savepoint; delete_file ran only on commit
        self.assertGreater(events[0][1], initial_savepoint_depth)
        self.assertGreater(events[1][1], initial_savepoint_depth)
        self.assertEqual(events[2][1], initial_savepoint_depth)
        self.assertEqual(events[2][2], "documents/client_1/old_order")

    def test_update_document_outer_transaction_rollback_skips_old_asset_cleanup(self):
        from django.db import transaction

        doc = self._create_doc(name="Outer Rollback Doc", public_id="documents/client_1/keep_on_outer_rb")
        new_meta = self._upload_meta("documents/client_1/discarded_new_asset")

        with patch("apps.documents.services.upload_document_file", return_value=new_meta), \
             patch("apps.documents.services.delete_file", return_value=True) as mock_del:
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                with self.assertRaises(RuntimeError):
                    with transaction.atomic():
                        update_document(
                            user=self.founder,
                            document=doc,
                            validated_data={"name": "Rolled Back Outer Tx"},
                            uploaded_file=sample_file(name="v2.pdf"),
                        )
                        raise RuntimeError("Simulated outer transaction rollback")

            self.assertEqual(callbacks, [])
            mock_del.assert_not_called()

        refreshed = Document.objects.get(pk=doc.pk)
        self.assertEqual(refreshed.name, "Outer Rollback Doc")
        self.assertEqual(refreshed.cloudinary_public_id, "documents/client_1/keep_on_outer_rb")

    def test_update_document_old_cleanup_failure_logs_warning_and_keeps_update(self):
        doc = self._create_doc(name="Cleanup Warn Doc", public_id="documents/client_1/old_warn")
        new_meta = self._upload_meta("documents/client_1/new_warn")

        with patch("apps.documents.services.upload_document_file", return_value=new_meta), \
             patch("apps.documents.services.delete_file", side_effect=CloudinaryDeleteError("Remote timeout")), \
             self.assertLogs("apps.documents.services", level="WARNING") as cm:
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                resp = self.client.patch(
                    reverse("document-detail", kwargs={"document_id": doc.pk}),
                    {"name": "Committed Despite Old Cleanup Error", "file": sample_file(name="v2.pdf")},
                    format="multipart",
                    **self.founder_auth,
                )

        self.assertEqual(len(callbacks), 1)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        refreshed = Document.objects.get(pk=doc.pk)
        self.assertEqual(refreshed.name, "Committed Despite Old Cleanup Error")
        self.assertEqual(refreshed.cloudinary_public_id, "documents/client_1/new_warn")
        self.assertTrue(any("old cloudinary asset cleanup failed" in msg.lower() for msg in cm.output))

    def test_update_document_identical_public_id_does_not_delete_asset(self):
        doc = self._create_doc(name="Same Public ID Doc", public_id="documents/client_1/same_id")
        same_meta = self._upload_meta("documents/client_1/same_id")

        with patch("apps.documents.services.upload_document_file", return_value=same_meta), \
             patch("apps.documents.services.delete_file") as mock_del:
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                updated = update_document(
                    user=self.founder,
                    document=doc,
                    validated_data={"name": "Overwritten Same Asset"},
                    uploaded_file=sample_file(name="same.pdf"),
                )
            self.assertEqual(callbacks, [])
            mock_del.assert_not_called()

        self.assertEqual(updated.cloudinary_public_id, "documents/client_1/same_id")

    def test_shared_delete_file_handles_ok_not_found_and_error_payloads(self):
        with patch("integrations.cloudinary.service._configure_cloudinary") as mock_cfg, \
             patch("cloudinary.uploader.destroy") as mock_destroy:
            mock_cfg.return_value = None

            # ok -> True
            mock_destroy.return_value = {"result": "ok"}
            self.assertTrue(delete_file(public_id="documents/ok", resource_type="raw", delivery_type="authenticated"))

            # not found -> idempotent True
            mock_destroy.return_value = {"result": "not found"}
            self.assertTrue(delete_file(public_id="documents/missing", resource_type="raw", delivery_type="authenticated"))

            # error & unexpected payloads -> CloudinaryDeleteError
            for bad_payload in ({"result": "error"}, {"result": "denied"}, {}, None, "ok"):
                mock_destroy.return_value = bad_payload
                with self.assertRaises(CloudinaryDeleteError):
                    delete_file(public_id="documents/bad", resource_type="raw", delivery_type="authenticated")

    def test_permanent_delete_unconfigured_cloudinary_fails_closed_with_502(self):
        doc = self._create_doc(name="Fail Closed Unconfigured", public_id="documents/client_1/real_asset")
        soft_delete_document(user=self.founder, document=doc)
        before_audits = AuditLog.objects.filter(entity_type="Document", entity_id=str(doc.pk), action=AuditAction.DELETE).count()

        with patch(
            "apps.documents.services.delete_file",
            side_effect=CloudinaryNotConfiguredError("Cloudinary upload is not enabled."),
        ):
            resp = self.client.delete(
                reverse("document-permanent-delete", kwargs={"document_id": doc.pk}),
                **self.founder_auth,
            )

        self.assertEqual(resp.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertFalse(resp.data["success"])
        self.assertTrue(Document.all_objects.filter(pk=doc.pk, is_deleted=True).exists())
        after_audits = AuditLog.objects.filter(entity_type="Document", entity_id=str(doc.pk), action=AuditAction.DELETE).count()
        self.assertEqual(after_audits, before_audits)

    def test_permanent_delete_split_brain_logged_and_retry_when_missing_succeeds(self):
        doc = self._create_doc(name="Split Brain Retry Doc", public_id="documents/client_1/split_brain_doc")
        soft_delete_document(user=self.founder, document=doc)
        doc_id = doc.pk

        # Step 1: Remote delete succeeds, DB/audit fails -> error logged, DB row preserved, retry safe
        with patch("integrations.cloudinary.service._configure_cloudinary"), \
             patch("cloudinary.uploader.destroy", return_value={"result": "ok"}), \
             patch("apps.audit.services.log_delete", side_effect=RuntimeError("Audit DB unavailable")), \
             self.assertLogs("apps.documents.services", level="ERROR") as cm:
            with self.assertRaises(RuntimeError) as ctx:
                permanent_delete_document(user=self.founder, document_id=doc_id)
            self.assertIn("Audit DB unavailable", str(ctx.exception))

        self.assertTrue(any("cannot be rolled back" in msg.lower() for msg in cm.output))
        self.assertTrue(Document.all_objects.filter(pk=doc_id, is_deleted=True).exists())
        self.assertFalse(
            any(
                isinstance(entry.old_value, dict) and entry.old_value.get("permanent_deleted") is True
                for entry in AuditLog.objects.filter(entity_type="Document", entity_id=str(doc_id), action=AuditAction.DELETE)
            )
        )

        # Step 2: Retry when Cloudinary now reports "not found" succeeds cleanly
        with patch("integrations.cloudinary.service._configure_cloudinary"), \
             patch("cloudinary.uploader.destroy", return_value={"result": "not found"}):
            resp = self.client.delete(
                reverse("document-permanent-delete", kwargs={"document_id": doc_id}),
                **self.founder_auth,
            )

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertFalse(Document.all_objects.filter(pk=doc_id).exists())
        perm_audit = AuditLog.objects.filter(
            entity_type="Document", entity_id=str(doc_id), action=AuditAction.DELETE
        ).order_by("-id").first()
        self.assertIsNotNone(perm_audit)
        self.assertTrue(perm_audit.old_value.get("permanent_deleted"))

    def test_restore_document_rolls_back_on_audit_failure(self):
        doc = self._create_doc(name="Restore Rollback Doc", public_id="documents/client_1/restore_rb")
        soft_delete_document(user=self.founder, document=doc)
        doc.refresh_from_db()
        original_deleted_at = doc.deleted_at
        before_updates = AuditLog.objects.filter(
            entity_type="Document", entity_id=str(doc.pk), action=AuditAction.UPDATE
        ).count()

        with patch(
            "apps.documents.services.check_file_exists",
            return_value={"available": True, "status": "available", "detail": "Asset verified", "confirmed_missing": False},
        ), patch("apps.audit.services.log_update", side_effect=RuntimeError("Restore audit failed")):
            with self.assertRaises(RuntimeError) as ctx:
                restore_document(user=self.founder, document_id=doc.pk)
            self.assertIn("Restore audit failed", str(ctx.exception))

        refreshed = Document.all_objects.get(pk=doc.pk)
        self.assertTrue(refreshed.is_deleted)
        self.assertEqual(refreshed.deleted_at, original_deleted_at)
        self.assertEqual(refreshed.deleted_by_id, self.founder.pk)
        after_updates = AuditLog.objects.filter(
            entity_type="Document", entity_id=str(doc.pk), action=AuditAction.UPDATE
        ).count()
        self.assertEqual(after_updates, before_updates)


class DocumentL7M4LifecycleTests(APITestCase):
    def setUp(self):
        super().setUp()
        self.founder = User.objects.create_superuser(
            email="founder.l7m4@documents.test",
            password="test-password-l7m4",
            role=UserRole.FOUNDER,
        )
        self.auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.founder).key}"}
        self.crm_client = create_client(user=self.founder, validated_data={"name": "Doc L7M4 Client"})
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Doc L7M4 Project", "status": ProjectStatus.IN_PROGRESS},
        )
        with patch("apps.documents.services.upload_document_file", return_value=dict(MOCK_UPLOAD_RESULT)):
            self.document = create_document(
                user=self.founder,
                validated_data={
                    "client": self.crm_client,
                    "project": self.project,
                    "name": "L7M4 Doc",
                    "document_type": DocumentType.CONTRACT,
                    "status": DocumentStatus.ACTIVE,
                    "is_internal": True,
                },
                uploaded_file=sample_file(),
            )

    def test_document_stale_update_and_repeated_soft_delete_fail_closed(self):
        from apps.documents.services import DocumentNotFoundError

        stale_doc = Document.objects.get(pk=self.document.pk)
        soft_delete_document(user=self.founder, document=self.document)
        audit_before = AuditLog.objects.count()

        with patch("apps.documents.services.upload_document_file") as mock_upload:
            for call in (
                lambda: update_document(user=self.founder, document=stale_doc, validated_data={"name": "Resurrect?"}),
                lambda: soft_delete_document(user=self.founder, document=stale_doc),
                lambda: update_document(user=self.founder, document=None, validated_data={"name": "None"}),
                lambda: soft_delete_document(user=self.founder, document=None),
            ):
                with self.assertRaises(DocumentNotFoundError):
                    call()
            mock_upload.assert_not_called()

        self.assertTrue(Document.all_objects.get(pk=stale_doc.pk).is_deleted)
        self.assertEqual(AuditLog.objects.count(), audit_before)

    def test_document_create_and_update_reject_stale_deleted_client_and_project(self):
        from apps.clients.models import Client
        from apps.documents.services import InvalidClientError, InvalidProjectError
        from apps.projects.models import Project

        client_b = create_client(user=self.founder, validated_data={"name": "Doc Deleted Client"})
        stale_client_b = Client.objects.get(pk=client_b.pk)
        soft_delete_client(user=self.founder, client=client_b)

        with patch("apps.documents.services.upload_document_file") as mock_upload:
            with self.assertRaises(InvalidClientError):
                create_document(
                    user=self.founder,
                    validated_data={
                        "client": stale_client_b,
                        "project": None,
                        "name": "Blocked Client Doc",
                        "document_type": DocumentType.CONTRACT,
                    },
                    uploaded_file=sample_file(),
                )
            with self.assertRaises(InvalidClientError):
                update_document(
                    user=self.founder,
                    document=self.document,
                    validated_data={"client": stale_client_b, "project": None},
                )
            mock_upload.assert_not_called()

        # Deleted project rejected on create & update
        stale_project = Project.objects.get(pk=self.project.pk)
        soft_delete_project(user=self.founder, project=self.project)

        with patch("apps.documents.services.upload_document_file") as mock_upload:
            with self.assertRaises(InvalidProjectError):
                create_document(
                    user=self.founder,
                    validated_data={
                        "client": self.crm_client,
                        "project": stale_project,
                        "name": "Blocked Project Doc",
                        "document_type": DocumentType.CONTRACT,
                    },
                    uploaded_file=sample_file(),
                )
            with self.assertRaises(InvalidProjectError):
                update_document(
                    user=self.founder,
                    document=self.document,
                    validated_data={"name": "Blocked Update Under Deleted Project"},
                )
            mock_upload.assert_not_called()



