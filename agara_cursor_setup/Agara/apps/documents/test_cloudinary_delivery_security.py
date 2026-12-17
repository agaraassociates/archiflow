import time
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import UserRole
from apps.audit.models import AuditLog
from apps.clients.services import create_client
from apps.documents.constants import DeliveryType, DocumentStatus, DocumentType
from apps.documents.models import Document
from apps.documents.serializers import ClientDocumentSerializer, DocumentSerializer
from apps.documents.services import (
    create_document,
    permanent_delete_document,
    soft_delete_document,
)
from apps.projects.constants import ProjectStatus
from apps.projects.services import create_project
from integrations.cloudinary.service import (
    delete_file,
    generate_expiring_document_url,
    upload_document_file,
    upload_file,
    upload_pdf_buffer,
)

User = get_user_model()

MOCK_AUTH_UPLOAD = {
    "cloudinary_public_id": "documents/client_1/project_1/secure_contract",
    "secure_url": "https://res.cloudinary.com/archiflow-test/raw/authenticated/v1/documents/client_1/project_1/secure_contract.pdf",
    "delivery_type": DeliveryType.AUTHENTICATED,
    "resource_type": "raw",
    "original_filename": "contract.pdf",
    "file_type": "application/pdf",
    "file_size": 2048,
}

MOCK_PHOTO_UPLOAD = {
    "cloudinary_public_id": "documents/client_1/project_1/site_photo_1",
    "secure_url": "https://res.cloudinary.com/archiflow-test/image/authenticated/v1/documents/client_1/project_1/site_photo_1.jpg",
    "delivery_type": DeliveryType.AUTHENTICATED,
    "resource_type": "image",
    "original_filename": "site_photo.jpg",
    "file_type": "image/jpeg",
    "file_size": 4096,
}


@override_settings(
    CLOUDINARY_ENABLED=True,
    CLOUDINARY_CLOUD_NAME="archiflow-test",
    CLOUDINARY_API_KEY="test-api-key",
    CLOUDINARY_API_SECRET="abcdef1234567890abcdef1234567890",
)
class CloudinaryDocumentDeliverySecurityTests(APITestCase):
    """
    Security and regression test suite for Phase 1 Secure Cloudinary Document Delivery.
    All external Cloudinary operations are strictly mocked.
    """

    def setUp(self):
        # Admin user and token
        self.admin = User.objects.create_superuser(
            email="admin_sec@example.com",
            password="test-password-sec",
            role="founder",
        )
        self.admin_token = Token.objects.create(user=self.admin)
        self.admin_auth = {"HTTP_AUTHORIZATION": f"Token {self.admin_token.key}"}

        # Client A
        self.client_a_record = create_client(
            user=self.admin,
            validated_data={"name": "Client Alpha"},
            request=None,
        )
        self.user_client_a = User.objects.create_user(
            email="client_a@example.com",
            password="test-password-a",
            role=UserRole.CLIENT,
            client=self.client_a_record,
            is_staff=False,
            is_superuser=False,
            is_active=True,
        )
        self.client_a_token = Token.objects.create(user=self.user_client_a)
        self.client_a_auth = {"HTTP_AUTHORIZATION": f"Token {self.client_a_token.key}"}

        # Client B
        self.client_b_record = create_client(
            user=self.admin,
            validated_data={"name": "Client Beta"},
            request=None,
        )
        self.user_client_b = User.objects.create_user(
            email="client_b@example.com",
            password="test-password-b",
            role=UserRole.CLIENT,
            client=self.client_b_record,
            is_staff=False,
            is_superuser=False,
            is_active=True,
        )
        self.client_b_token = Token.objects.create(user=self.user_client_b)
        self.client_b_auth = {"HTTP_AUTHORIZATION": f"Token {self.client_b_token.key}"}

        # Project for Client A
        self.project_a = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_a_record,
                "name": "Project Alpha",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )

    # 1. New Documents use authenticated delivery
    @patch("integrations.cloudinary.service.get_cloudinary_config")
    @patch("cloudinary.uploader.upload")
    def test_1_new_documents_use_authenticated_delivery(self, mock_upload, mock_config):
        mock_config.return_value = {
            "enabled": True,
            "cloud_name": "archiflow-test",
            "api_key": "test-key",
            "api_secret": "abcdef1234567890",
            "auth_token_key": "",
        }
        mock_upload.return_value = {
            "public_id": "documents/client_1/project_1/doc_auth",
            "secure_url": "https://res.cloudinary.com/archiflow-test/raw/authenticated/v1/doc_auth.pdf",
            "type": "authenticated",
            "resource_type": "raw",
            "bytes": 2048,
        }

        file_obj = SimpleUploadedFile("contract.pdf", b"pdf bytes", content_type="application/pdf")
        doc = create_document(
            user=self.admin,
            validated_data={
                "client": self.client_a_record,
                "project": self.project_a,
                "name": "Authenticated Document",
                "document_type": DocumentType.CONTRACT,
                "is_internal": False,
            },
            uploaded_file=file_obj,
        )

        # Verify upload called with type="authenticated"
        mock_upload.assert_called_once()
        _, kwargs = mock_upload.call_args
        self.assertEqual(kwargs.get("type"), "authenticated")

        # Verify document stored in DB with delivery_type="authenticated"
        doc.refresh_from_db()
        self.assertEqual(doc.delivery_type, DeliveryType.AUTHENTICATED)

        # Verify audit log recorded delivery_type
        audit = AuditLog.objects.filter(entity_type="Document", entity_id=str(doc.pk)).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.new_value.get("delivery_type"), "authenticated")

    # 2. New Site Photos use authenticated delivery
    @patch("integrations.cloudinary.service.get_cloudinary_config")
    @patch("cloudinary.uploader.upload")
    def test_2_new_site_photos_use_authenticated_delivery(self, mock_upload, mock_config):
        mock_config.return_value = {
            "enabled": True,
            "cloud_name": "archiflow-test",
            "api_key": "test-key",
            "api_secret": "abcdef1234567890",
            "auth_token_key": "",
        }
        mock_upload.return_value = {
            "public_id": "documents/client_1/project_1/photo_1",
            "secure_url": "https://res.cloudinary.com/archiflow-test/image/authenticated/v1/photo_1.jpg",
            "type": "authenticated",
            "resource_type": "image",
            "bytes": 4096,
        }

        file_obj = SimpleUploadedFile("site_view.jpg", b"image bytes", content_type="image/jpeg")
        doc = create_document(
            user=self.admin,
            validated_data={
                "client": self.client_a_record,
                "project": self.project_a,
                "name": "Foundation Photo",
                "document_type": DocumentType.SITE_PHOTO,
                "is_internal": False,
            },
            uploaded_file=file_obj,
        )

        mock_upload.assert_called_once()
        _, kwargs = mock_upload.call_args
        self.assertEqual(kwargs.get("type"), "authenticated")

        doc.refresh_from_db()
        self.assertEqual(doc.document_type, DocumentType.SITE_PHOTO)
        self.assertEqual(doc.delivery_type, DeliveryType.AUTHENTICATED)

    # 3. Expiring private download URLs are generated for authenticated assets
    def test_3_signed_urls_are_generated_for_authenticated_assets(self):
        doc = Document.objects.create(
            client=self.client_a_record,
            project=self.project_a,
            name="Signed Doc",
            document_type=DocumentType.SPECIFICATION,
            status=DocumentStatus.ACTIVE,
            is_internal=False,
            delivery_type=DeliveryType.AUTHENTICATED,
            cloudinary_public_id="documents/client_1/project_1/spec_doc",
            secure_url="https://res.cloudinary.com/archiflow-test/raw/authenticated/v1/documents/client_1/project_1/spec_doc.pdf",
            resource_type="raw",
            original_filename="spec.pdf",
            file_type="application/pdf",
            file_size=2048,
            uploaded_by=self.admin,
            uploaded_at=self.project_a.created_at,
        )

        # DocumentSerializer for Admin
        admin_data = DocumentSerializer(doc).data
        file_url = admin_data["fileUrl"]
        self.assertIsNotNone(file_url)
        self.assertIn("/download?", file_url)
        self.assertIn("type=authenticated", file_url)
        self.assertIn("signature=", file_url)
        self.assertIn("api_key=", file_url)
        self.assertIn("expires_at=", file_url)
        self.assertIn("attachment=0", file_url)

        # ClientDocumentSerializer for Client A
        client_data = ClientDocumentSerializer(doc).data
        client_file_url = client_data["fileUrl"]
        self.assertIsNotNone(client_file_url)
        self.assertIn("/download?", client_file_url)
        self.assertIn("type=authenticated", client_file_url)
        self.assertIn("signature=", client_file_url)
        self.assertIn("api_key=", client_file_url)
        self.assertIn("expires_at=", client_file_url)
        self.assertIn("attachment=0", client_file_url)

    # 4. URL expiration is configured for 1800 seconds and validates parameter structure
    def test_4_url_expiration_configured_for_1800_seconds(self):
        start_time = int(time.time())
        signed_url = generate_expiring_document_url(
            public_id="documents/client_1/project_1/spec_doc",
            resource_type="raw",
            delivery_type="authenticated",
            original_filename="spec.pdf",
            ttl_seconds=1800,
        )
        self.assertIsNotNone(signed_url)
        parsed = urlparse(signed_url)
        qs = parse_qs(parsed.query)
        self.assertIn("expires_at", qs)
        exp_time = int(qs["expires_at"][0])
        # Expected exp_time should be start_time + 1800 within +/- 5 seconds
        self.assertAlmostEqual(exp_time, start_time + 1800, delta=5)
        self.assertEqual(qs.get("attachment"), ["0"])
        self.assertEqual(qs.get("type"), ["authenticated"])
        self.assertEqual(qs.get("format"), ["pdf"])
        self.assertIn("signature", qs)
        self.assertIn("api_key", qs)
        # API Secret must never be in the URL or query parameters
        self.assertNotIn("abcdef1234567890abcdef1234567890", signed_url)

        # Verify custom TTL behaves correctly (e.g. 3600 seconds)
        signed_url_custom = generate_expiring_document_url(
            public_id="documents/client_1/project_1/spec_doc",
            resource_type="raw",
            delivery_type="authenticated",
            original_filename="spec.pdf",
            ttl_seconds=3600,
        )
        qs_custom = parse_qs(urlparse(signed_url_custom).query)
        self.assertAlmostEqual(int(qs_custom["expires_at"][0]), start_time + 3600, delta=5)

    # 4B. Image and raw URL generation with correct resource types and format options
    def test_4b_image_and_raw_url_generation_resource_types(self):
        # Image URL generation (e.g. site photo)
        photo_url = generate_expiring_document_url(
            public_id="documents/client_1/project_1/photo_1",
            resource_type="image",
            delivery_type="authenticated",
            original_filename="foundation.jpg",
            ttl_seconds=1800,
        )
        self.assertIn("/image/download?", photo_url)
        qs_photo = parse_qs(urlparse(photo_url).query)
        self.assertEqual(qs_photo.get("format"), ["jpg"])
        self.assertEqual(qs_photo.get("type"), ["authenticated"])
        self.assertEqual(qs_photo.get("attachment"), ["0"])

        # Raw URL generation (e.g. text or archive file)
        raw_url = generate_expiring_document_url(
            public_id="documents/client_1/project_1/notes.txt",
            resource_type="raw",
            delivery_type="authenticated",
            original_filename="notes.txt",
            ttl_seconds=1800,
        )
        self.assertIn("/raw/download?", raw_url)
        qs_raw = parse_qs(urlparse(raw_url).query)
        self.assertEqual(qs_raw.get("type"), ["authenticated"])
        self.assertEqual(qs_raw.get("attachment"), ["0"])

    # 5. Existing public assets continue to work during migration
    def test_5_existing_public_assets_continue_to_work_during_migration(self):
        legacy_url = "https://res.cloudinary.com/demo/raw/upload/v1/legacy_doc.pdf"
        doc_legacy = Document.objects.create(
            client=self.client_a_record,
            project=self.project_a,
            name="Legacy Public Document",
            document_type=DocumentType.CONTRACT,
            status=DocumentStatus.ACTIVE,
            is_internal=False,
            delivery_type=DeliveryType.UPLOAD,  # Public delivery type
            cloudinary_public_id="documents/client_1/legacy_doc",
            secure_url=legacy_url,
            resource_type="raw",
            original_filename="legacy_doc.pdf",
            file_type="application/pdf",
            file_size=1024,
            uploaded_by=self.admin,
            uploaded_at=self.project_a.created_at,
        )

        admin_data = DocumentSerializer(doc_legacy).data
        self.assertEqual(admin_data["fileUrl"], legacy_url)
        self.assertNotIn("signature=", admin_data["fileUrl"])
        self.assertNotIn("expires_at=", admin_data["fileUrl"])

        client_data = ClientDocumentSerializer(doc_legacy).data
        self.assertEqual(client_data["fileUrl"], legacy_url)
        self.assertNotIn("signature=", client_data["fileUrl"])
        self.assertNotIn("expires_at=", client_data["fileUrl"])

    # 6. Internal documents are not exposed to clients
    def test_6_internal_documents_not_exposed_to_clients(self):
        internal_doc = Document.objects.create(
            client=self.client_a_record,
            project=self.project_a,
            name="Internal Confidential Report",
            document_type=DocumentType.REPORT,
            status=DocumentStatus.ACTIVE,
            is_internal=True,  # Internal only!
            delivery_type=DeliveryType.AUTHENTICATED,
            cloudinary_public_id="documents/client_1/confidential",
            secure_url="https://res.cloudinary.com/archiflow-test/raw/authenticated/v1/confidential.pdf",
            resource_type="raw",
            original_filename="confidential.pdf",
            file_type="application/pdf",
            file_size=2048,
            uploaded_by=self.admin,
            uploaded_at=self.project_a.created_at,
        )

        # Client serializer hides fileUrl
        client_data = ClientDocumentSerializer(internal_doc).data
        self.assertIsNone(client_data["fileUrl"])

        # Client API request list endpoint does NOT return internal documents
        resp_list = self.client.get(
            f"/api/documents/?project_id={self.project_a.pk}",
            **self.client_a_auth,
        )
        self.assertEqual(resp_list.status_code, status.HTTP_200_OK)
        returned_ids = [d["id"] for d in resp_list.data["data"]]
        self.assertNotIn(internal_doc.pk, returned_ids)

        # Client API request detail endpoint returns 404
        resp_detail = self.client.get(
            f"/api/documents/{internal_doc.pk}/",
            **self.client_a_auth,
        )
        self.assertEqual(resp_detail.status_code, status.HTTP_404_NOT_FOUND)

    # 7. Soft-deleted documents do not receive client signed URLs
    def test_7_soft_deleted_documents_do_not_receive_client_signed_urls(self):
        doc = Document.objects.create(
            client=self.client_a_record,
            project=self.project_a,
            name="To Be Deleted",
            document_type=DocumentType.DRAWING,
            status=DocumentStatus.ACTIVE,
            is_internal=False,
            delivery_type=DeliveryType.AUTHENTICATED,
            cloudinary_public_id="documents/client_1/drawing_del",
            secure_url="https://res.cloudinary.com/archiflow-test/raw/authenticated/v1/drawing_del.dwg",
            resource_type="raw",
            original_filename="drawing.dwg",
            file_type="application/octet-stream",
            file_size=2048,
            uploaded_by=self.admin,
            uploaded_at=self.project_a.created_at,
        )

        soft_delete_document(user=self.admin, document=doc)
        doc.refresh_from_db()
        self.assertTrue(doc.is_deleted)

        # Client serializer returns None
        client_data = ClientDocumentSerializer(doc).data
        self.assertIsNone(client_data["fileUrl"])

        # Client API cannot access soft-deleted documents
        resp_detail = self.client.get(
            f"/api/documents/{doc.pk}/",
            **self.client_a_auth,
        )
        self.assertEqual(resp_detail.status_code, status.HTTP_404_NOT_FOUND)

    # 8. Cross-client document isolation remains enforced
    def test_8_cross_client_document_isolation_remains_enforced(self):
        # Document belongs to Client A
        doc_a = Document.objects.create(
            client=self.client_a_record,
            project=self.project_a,
            name="Client A Document",
            document_type=DocumentType.CONTRACT,
            status=DocumentStatus.ACTIVE,
            is_internal=False,
            delivery_type=DeliveryType.AUTHENTICATED,
            cloudinary_public_id="documents/client_1/client_a_contract",
            secure_url="https://res.cloudinary.com/archiflow-test/raw/authenticated/v1/client_a_contract.pdf",
            resource_type="raw",
            original_filename="contract.pdf",
            file_type="application/pdf",
            file_size=2048,
            uploaded_by=self.admin,
            uploaded_at=self.project_a.created_at,
        )

        # Client B attempts to view Client A's document
        resp = self.client.get(
            f"/api/documents/{doc_a.pk}/",
            **self.client_b_auth,
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

        # Client B list query does not contain Client A's document
        resp_list = self.client.get(
            "/api/documents/",
            **self.client_b_auth,
        )
        self.assertEqual(resp_list.status_code, status.HTTP_200_OK)
        returned_ids = [d["id"] for d in resp_list.data["data"]]
        self.assertNotIn(doc_a.pk, returned_ids)

    # 9. Permanent deletion uses the correct delivery type and invalidation
    @patch("apps.documents.services.delete_file", return_value=True)
    def test_9_permanent_deletion_uses_correct_delivery_type_and_invalidation(self, mock_delete):
        # Test 9A: Authenticated document
        doc_auth = Document.objects.create(
            client=self.client_a_record,
            project=self.project_a,
            name="Auth Doc to Perm Delete",
            document_type=DocumentType.CONTRACT,
            status=DocumentStatus.ACTIVE,
            is_internal=False,
            delivery_type=DeliveryType.AUTHENTICATED,
            cloudinary_public_id="documents/client_1/doc_auth_del",
            secure_url="https://res.cloudinary.com/archiflow-test/raw/authenticated/v1/doc_auth_del.pdf",
            resource_type="raw",
            original_filename="doc.pdf",
            file_type="application/pdf",
            file_size=2048,
            uploaded_by=self.admin,
            uploaded_at=self.project_a.created_at,
        )
        soft_delete_document(user=self.admin, document=doc_auth)
        permanent_delete_document(user=self.admin, document_id=doc_auth.pk)

        mock_delete.assert_called_with(
            public_id="documents/client_1/doc_auth_del",
            resource_type="raw",
            delivery_type="authenticated",
            invalidate=True,
        )

        # Test 9B: Legacy upload document
        doc_upload = Document.objects.create(
            client=self.client_a_record,
            project=self.project_a,
            name="Upload Doc to Perm Delete",
            document_type=DocumentType.CONTRACT,
            status=DocumentStatus.ACTIVE,
            is_internal=False,
            delivery_type=DeliveryType.UPLOAD,
            cloudinary_public_id="documents/client_1/doc_upload_del",
            secure_url="https://res.cloudinary.com/archiflow-test/raw/upload/v1/doc_upload_del.pdf",
            resource_type="raw",
            original_filename="doc.pdf",
            file_type="application/pdf",
            file_size=2048,
            uploaded_by=self.admin,
            uploaded_at=self.project_a.created_at,
        )
        soft_delete_document(user=self.admin, document=doc_upload)
        permanent_delete_document(user=self.admin, document_id=doc_upload.pk)

        mock_delete.assert_called_with(
            public_id="documents/client_1/doc_upload_del",
            resource_type="raw",
            delivery_type="upload",
            invalidate=True,
        )

    # 10. Existing Design, Quotation PDF, and Dashboard PDF upload behavior remains unchanged
    @patch("integrations.cloudinary.service.get_cloudinary_config")
    @patch("cloudinary.uploader.upload")
    @patch("cloudinary.uploader.destroy")
    def test_10_existing_design_quotation_and_dashboard_pdf_behavior_unchanged(
        self, mock_destroy, mock_upload, mock_config
    ):
        mock_config.return_value = {
            "enabled": True,
            "cloud_name": "archiflow-test",
            "api_key": "test-key",
            "api_secret": "abcdef1234567890",
            "auth_token_key": "",
        }
        mock_upload.return_value = {
            "public_id": "designs/sample_design",
            "secure_url": "https://res.cloudinary.com/archiflow-test/image/upload/v1/sample_design.png",
            "type": "upload",
            "resource_type": "image",
            "bytes": 2048,
        }

        # 10A: upload_file (Designs) must retain delivery_type="upload"
        design_file = SimpleUploadedFile("design.png", b"design bytes", content_type="image/png")
        result_design = upload_file(file=design_file, folder="designs")
        _, kwargs_design = mock_upload.call_args
        self.assertEqual(kwargs_design.get("type"), "upload")
        self.assertEqual(result_design["delivery_type"], "upload")

        # 10B: upload_pdf_buffer (Quotations / Reports) must retain delivery_type="upload"
        import io
        buf = io.BytesIO(b"quotation pdf bytes")
        result_quot = upload_pdf_buffer(buffer=buf, filename="quote.pdf", folder="quotations")
        _, kwargs_quot = mock_upload.call_args
        self.assertEqual(kwargs_quot.get("type"), "upload")
        self.assertEqual(result_quot["delivery_type"], "upload")

        # 10C: delete_file default parameters retain delivery_type="upload" and invalidate=False
        mock_destroy.return_value = {"result": "ok"}
        delete_file(public_id="designs/sample_design", resource_type="image")
        mock_destroy.assert_called_with(
            "designs/sample_design",
            resource_type="image",
            type="upload",
            invalidate=False,
        )
