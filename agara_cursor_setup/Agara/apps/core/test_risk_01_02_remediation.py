from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.clients.models import Client
from apps.clients.services import create_client, soft_delete_client
from apps.dashboard.constants import ReportType
from apps.dashboard.services import generate_report_pdf_document
from apps.documents.constants import DeliveryType, DocumentStatus, DocumentType
from apps.documents.models import Document
from apps.documents.selectors import (
    get_active_document,
    get_deleted_document,
    list_deleted_documents,
    list_documents,
)
from apps.documents.serializers import ClientDocumentSerializer, DocumentSerializer
from apps.documents.services import create_document, restore_document, soft_delete_document, update_document
from apps.projects.constants import ProjectStatus
from apps.projects.models import Project
from apps.projects.services import create_project, soft_delete_project


class Risk01AndRisk02RemediationTests(APITestCase):
    def setUp(self):
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: real Cloudinary call blocked."),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.founder = User.objects.create_user(
            email="founder.risk@test.local",
            password="SecurePassword123!",
            role=UserRole.FOUNDER,
            is_staff=True,
            is_superuser=True,
            is_active=True,
        )
        self.founder_auth = self._auth_for(self.founder)

        self.client_record = create_client(
            user=self.founder,
            validated_data={"name": "Risk Test Client", "email": "risk.client@test.local"},
        )
        self.deleted_client = create_client(
            user=self.founder,
            validated_data={"name": "Deleted Risk Client", "email": "deleted.client@test.local"},
        )
        soft_delete_client(user=self.founder, client=self.deleted_client)

        self.client_user = User.objects.create_user(
            email="client.user@test.local",
            password="SecurePassword123!",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
            is_active=True,
        )
        self.client_auth = self._auth_for(self.client_user)

        self.active_project = create_project(
            user=self.founder,
            validated_data={
                "client": self.client_record,
                "name": "Active Risk Project",
                "status": ProjectStatus.IN_PROGRESS,
            },
        )
        self.deleted_project = create_project(
            user=self.founder,
            validated_data={
                "client": self.client_record,
                "name": "Deleted Risk Project",
                "status": ProjectStatus.PLANNING,
            },
        )
        soft_delete_project(user=self.founder, project=self.deleted_project)

        self.active_contract_doc = Document.objects.create(
            client=self.client_record,
            project=self.active_project,
            name="Active Client Contract",
            document_type=DocumentType.CONTRACT,
            status=DocumentStatus.ACTIVE,
            is_internal=False,
            delivery_type=DeliveryType.UPLOAD,
            cloudinary_public_id="documents/client_1/active_contract",
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/active_contract.pdf",
            resource_type="raw",
            original_filename="active_contract.pdf",
            file_type="application/pdf",
            file_size=1024,
            uploaded_by=self.founder,
            uploaded_at=timezone.now(),
        )
        self.deleted_contract_doc = Document.objects.create(
            client=self.client_record,
            project=self.active_project,
            name="Deleted Client Contract",
            document_type=DocumentType.CONTRACT,
            status=DocumentStatus.ACTIVE,
            is_internal=True,
            delivery_type=DeliveryType.UPLOAD,
            cloudinary_public_id="documents/client_1/deleted_contract",
            secure_url="https://res.cloudinary.com/test/raw/upload/v1/deleted_contract.pdf",
            resource_type="raw",
            original_filename="deleted_contract.pdf",
            file_type="application/pdf",
            file_size=1024,
            uploaded_by=self.founder,
            uploaded_at=timezone.now(),
        )
        soft_delete_document(user=self.founder, document=self.deleted_contract_doc)

    def _auth_for(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def _create_admin(self, email, restrictions, *, is_active=True):
        return User.objects.create_user(
            email=email,
            password="SecurePassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=is_active,
            restrictions=restrictions,
        )

    def _generate_financial_report_doc(self, *, soft_deleted=False):
        upload_payload = {
            "cloudinary_public_id": "reports/client_1/fin_summary",
            "secure_url": "https://res.cloudinary.com/test/raw/authenticated/v1/fin_summary.pdf",
            "resource_type": "raw",
            "original_filename": "report-financial-summary.pdf",
            "file_type": "application/pdf",
            "file_size": 4096,
            "delivery_type": DeliveryType.AUTHENTICATED,
        }
        with (
            patch("apps.dashboard.services.generate_report_pdf", return_value=BytesIO(b"%PDF-1.4 fin")),
            patch("apps.dashboard.services.upload_pdf_buffer", return_value=upload_payload),
        ):
            res = generate_report_pdf_document(
                user=self.founder,
                report_type=ReportType.FINANCIAL_SUMMARY,
                client_id=self.client_record.pk,
                project_id=self.active_project.pk,
            )
        doc = Document.all_objects.get(pk=res["document_id"])
        if soft_deleted:
            soft_delete_document(user=self.founder, document=doc)
        return doc

    # ------------------------------------------------------------------
    # RISK-01: Soft-Deleted List Permission Bypass (?deleted=true / ?is_deleted=true)
    # ------------------------------------------------------------------

    def test_risk01_view_only_admins_denied_deleted_lists_across_clients_projects_documents(self):
        admin = self._create_admin(
            "viewonly@test.local",
            {"clients.view": True, "projects.view": True, "documents.view": True},
        )
        headers = self._auth_for(admin)

        cases = [
            ("client-list-create", self.client_record.pk, self.deleted_client.pk),
            ("project-list-create", self.active_project.pk, self.deleted_project.pk),
            ("document-list-create", self.active_contract_doc.pk, self.deleted_contract_doc.pk),
        ]
        for url_name, active_id, _deleted_id in cases:
            base_url = reverse(url_name)

            # Normal active lists continue working
            active_resp = self.client.get(base_url, **headers)
            self.assertEqual(active_resp.status_code, status.HTTP_200_OK)
            self.assertIn(active_id, [item["id"] for item in active_resp.data["data"]])

            false_resp = self.client.get(f"{base_url}?deleted=false", **headers)
            self.assertEqual(false_resp.status_code, status.HTTP_200_OK)
            self.assertIn(active_id, [item["id"] for item in false_resp.data["data"]])

            # All soft-deleted parameter variants must be denied 403 and logged
            for query in ("?deleted=true", "?is_deleted=true", "?deleted=1", "?is_deleted=yes", "?deleted=false&is_deleted=true"):
                before_count = AuditLog.objects.filter(user=admin, action=AuditAction.ACCESS_DENIED).count()
                resp = self.client.get(f"{base_url}{query}", **headers)
                self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN, f"Expected 403 for {url_name}{query}")
                after_count = AuditLog.objects.filter(user=admin, action=AuditAction.ACCESS_DENIED).count()
                self.assertGreater(after_count, before_count)

    def test_risk01_restore_or_delete_permission_allows_deleted_list_on_both_param_aliases(self):
        cases = [
            ("client-list-create", "clients.restore", "clients.delete", self.deleted_client.pk),
            ("project-list-create", "projects.restore", "projects.delete", self.deleted_project.pk),
            ("document-list-create", "documents.restore", "documents.delete", self.deleted_contract_doc.pk),
        ]
        for url_name, restore_perm, delete_perm, deleted_id in cases:
            base_url = reverse(url_name)
            for idx, perm in enumerate((restore_perm, delete_perm)):
                admin = self._create_admin(f"{url_name}.{idx}@test.local", {perm: True})
                headers = self._auth_for(admin)
                for query in ("?deleted=true", "?is_deleted=true"):
                    resp = self.client.get(f"{base_url}{query}", **headers)
                    self.assertEqual(resp.status_code, status.HTTP_200_OK)
                    self.assertIn(deleted_id, [item["id"] for item in resp.data["data"]])

    def test_risk01_client_denied_deleted_queries_and_founder_retains_access(self):
        for url_name in ("client-list-create", "project-list-create", "document-list-create"):
            base_url = reverse(url_name)
            for query in ("?deleted=true", "?is_deleted=true"):
                client_resp = self.client.get(f"{base_url}{query}", **self.client_auth)
                self.assertEqual(client_resp.status_code, status.HTTP_403_FORBIDDEN)

                founder_resp = self.client.get(f"{base_url}{query}", **self.founder_auth)
                self.assertEqual(founder_resp.status_code, status.HTTP_200_OK)
                self.assertGreaterEqual(len(founder_resp.data["data"]), 1)

        # Client still reads its own active project and non-internal contract document
        self.assertEqual(self.client.get(reverse("project-list-create"), **self.client_auth).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(reverse("document-list-create"), **self.client_auth).status_code, status.HTTP_200_OK)

    # ------------------------------------------------------------------
    # RISK-02: Financial Report PDF Exposure via Document APIs & Selectors
    # ------------------------------------------------------------------

    def test_risk02_admin_without_finance_view_cannot_list_retrieve_or_download_financial_report_doc(self):
        report_doc = self._generate_financial_report_doc(soft_deleted=False)
        deleted_report_doc = self._generate_financial_report_doc(soft_deleted=True)

        admin = self._create_admin(
            "docs.no.finance@test.local",
            {
                "documents.view": True,
                "documents.update": True,
                "documents.delete": True,
                "documents.restore": True,
                "finance.view": False,
            },
        )
        headers = self._auth_for(admin)

        # List excludes active & deleted report docs (while keeping regular non-report docs accessible)
        list_resp = self.client.get(reverse("document-list-create"), **headers)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        returned_ids = [d["id"] for d in list_resp.data["data"]]
        self.assertIn(self.active_contract_doc.pk, returned_ids)
        self.assertNotIn(report_doc.pk, returned_ids)

        type_resp = self.client.get(f"{reverse('document-list-create')}?document_type=report", **headers)
        self.assertEqual(type_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(type_resp.data["data"], [])

        for deleted_url in (
            reverse("document-deleted-list"),
            f"{reverse('document-list-create')}?deleted=true",
            f"{reverse('document-list-create')}?is_deleted=true",
        ):
            del_list = self.client.get(deleted_url, **headers)
            self.assertEqual(del_list.status_code, status.HTTP_200_OK)
            del_ids = [d["id"] for d in del_list.data["data"]]
            self.assertIn(self.deleted_contract_doc.pk, del_ids)
            self.assertNotIn(deleted_report_doc.pk, del_ids)

        # Direct detail GET / PATCH / DELETE on report doc returns 404 and logs ACCESS_DENIED
        detail_url = reverse("document-detail", kwargs={"document_id": report_doc.pk})
        before_denied = AuditLog.objects.filter(user=admin, action=AuditAction.ACCESS_DENIED).count()
        detail_resp = self.client.get(detail_url, **headers)
        self.assertEqual(detail_resp.status_code, status.HTTP_404_NOT_FOUND)
        self.assertGreater(
            AuditLog.objects.filter(user=admin, action=AuditAction.ACCESS_DENIED).count(),
            before_denied,
        )
        self.assertEqual(self.client.patch(detail_url, {"name": "Renamed"}, **headers).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.delete(detail_url, **headers).status_code, status.HTTP_404_NOT_FOUND)

        # Restore endpoint on deleted report doc denies 403
        restore_resp = self.client.post(
            reverse("document-restore", kwargs={"document_id": deleted_report_doc.pk}),
            **headers,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Direct serializer cannot expose fileUrl/download URL to non-finance admin
        serialized = DocumentSerializer(report_doc, context={"user": admin}).data
        self.assertIsNone(serialized["fileUrl"])
        self.assertFalse(serialized["fileAvailable"])

    def test_risk02_admin_with_finance_view_and_founder_retain_access_and_signed_download_url(self):
        report_doc = self._generate_financial_report_doc(soft_deleted=False)
        admin_with_finance = self._create_admin(
            "docs.with.finance@test.local",
            {"documents.view": True, "finance.view": True},
        )
        admin_headers = self._auth_for(admin_with_finance)

        signed = "https://res.cloudinary.com/test/raw/authenticated/download?signature=ok"
        with patch("apps.documents.serializers.generate_expiring_document_url", return_value=signed):
            for headers in (admin_headers, self.founder_auth):
                list_resp = self.client.get(reverse("document-list-create"), **headers)
                self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
                self.assertIn(report_doc.pk, [d["id"] for d in list_resp.data["data"]])

                detail_resp = self.client.get(
                    reverse("document-detail", kwargs={"document_id": report_doc.pk}),
                    **headers,
                )
                self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
                self.assertEqual(detail_resp.data["document"]["fileUrl"], signed)

    def test_risk02_client_and_missing_anonymous_inactive_malformed_users_fail_closed(self):
        report_doc = self._generate_financial_report_doc(soft_deleted=False)
        deleted_report_doc = self._generate_financial_report_doc(soft_deleted=True)

        # Client cannot see internal or even mistakenly non-internal report download URLs
        client_list = self.client.get(reverse("document-list-create"), **self.client_auth)
        self.assertEqual(client_list.status_code, status.HTTP_200_OK)
        self.assertNotIn(report_doc.pk, [d["id"] for d in client_list.data["data"]])
        self.assertEqual(
            self.client.get(reverse("document-detail", kwargs={"document_id": report_doc.pk}), **self.client_auth).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # ClientDocumentSerializer hides fileUrl even if is_internal were False
        report_doc.is_internal = False
        report_doc.save(update_fields=["is_internal"])
        self.assertIsNone(ClientDocumentSerializer(report_doc).data["fileUrl"])
        self.assertFalse(ClientDocumentSerializer(report_doc).data["fileAvailable"])

        inactive_admin = self._create_admin(
            "inactive.finance@test.local",
            {"documents.view": True, "finance.view": True},
            is_active=False,
        )
        malformed_list_user = SimpleNamespace(
            is_authenticated=True,
            is_active=True,
            role=UserRole.ADMIN,
            restrictions=["finance.view"],
        )
        malformed_str_user = SimpleNamespace(
            is_authenticated=True,
            is_active=True,
            role=UserRole.ADMIN,
            restrictions={"finance.view": "true"},
        )
        malformed_none_user = SimpleNamespace(
            is_authenticated=True,
            is_active=True,
            role=UserRole.ADMIN,
            restrictions=None,
        )

        bad_users = (
            None,
            AnonymousUser(),
            inactive_admin,
            self.client_user,
            malformed_list_user,
            malformed_str_user,
            malformed_none_user,
        )
        for bad_user in bad_users:
            self.assertNotIn(report_doc.pk, list(list_documents(user=bad_user).values_list("pk", flat=True)))
            self.assertIsNone(get_active_document(report_doc.pk, user=bad_user))
            self.assertNotIn(
                deleted_report_doc.pk,
                list(list_deleted_documents(user=bad_user).values_list("pk", flat=True)),
            )
            self.assertIsNone(get_deleted_document(deleted_report_doc.pk, user=bad_user))
            serialized = DocumentSerializer(report_doc, context={"user": bad_user}).data
            self.assertIsNone(serialized["fileUrl"])
            self.assertFalse(serialized["fileAvailable"])

        # Direct restore_document call fails closed for non-finance user
        no_fin_admin = self._create_admin("restore.no.fin@test.local", {"documents.restore": True})
        from rest_framework.exceptions import PermissionDenied

        with self.assertRaises(PermissionDenied):
            restore_document(user=no_fin_admin, document_id=deleted_report_doc.pk)

    def test_risk02_write_paths_deny_report_create_and_retype_without_finance_view(self):
        from rest_framework.exceptions import PermissionDenied

        admin_no_fin = self._create_admin(
            "docs.write.no.fin@test.local",
            {
                "documents.view": True,
                "documents.upload": True,
                "documents.update": True,
                "finance.view": False,
            },
        )
        headers = self._auth_for(admin_no_fin)
        list_url = reverse("document-list-create")
        detail_url = reverse("document-detail", kwargs={"document_id": self.active_contract_doc.pk})

        with patch("apps.documents.services.upload_document_file") as mock_upload:
            for field_name in ("document_type", "type"):
                before_denied = AuditLog.objects.filter(user=admin_no_fin, action=AuditAction.ACCESS_DENIED).count()
                post_resp = self.client.post(
                    list_url,
                    {
                        "client_id": self.client_record.pk,
                        "project_id": self.active_project.pk,
                        "name": "Unauthorized Report",
                        field_name: DocumentType.REPORT,
                        "file": SimpleUploadedFile("report.pdf", b"%PDF-1.4", content_type="application/pdf"),
                    },
                    format="multipart",
                    **headers,
                )
                self.assertEqual(post_resp.status_code, status.HTTP_403_FORBIDDEN)
                self.assertGreater(
                    AuditLog.objects.filter(user=admin_no_fin, action=AuditAction.ACCESS_DENIED).count(),
                    before_denied,
                )

                for method in (self.client.patch, self.client.put):
                    patch_resp = method(
                        detail_url,
                        {field_name: DocumentType.REPORT},
                        **headers,
                    )
                    self.assertEqual(patch_resp.status_code, status.HTTP_403_FORBIDDEN)

            mock_upload.assert_not_called()

        self.active_contract_doc.refresh_from_db()
        self.assertEqual(self.active_contract_doc.document_type, DocumentType.CONTRACT)
        self.assertEqual(Document.all_objects.filter(document_type=DocumentType.REPORT).count(), 0)

        # Normal non-report upload & update continue working for the same Admin
        upload_meta = {
            "cloudinary_public_id": "documents/client_1/normal_spec",
            "secure_url": "https://res.cloudinary.com/test/raw/authenticated/v1/normal_spec.pdf",
            "resource_type": "raw",
            "original_filename": "normal_spec.pdf",
            "file_type": "application/pdf",
            "file_size": 512,
            "delivery_type": DeliveryType.AUTHENTICATED,
        }
        with patch("apps.documents.services.upload_document_file", return_value=upload_meta):
            ok_post = self.client.post(
                list_url,
                {
                    "client_id": self.client_record.pk,
                    "project_id": self.active_project.pk,
                    "name": "Allowed Spec",
                    "document_type": DocumentType.SPECIFICATION,
                    "file": SimpleUploadedFile("spec.pdf", b"%PDF-1.4", content_type="application/pdf"),
                },
                format="multipart",
                **headers,
            )
        self.assertEqual(ok_post.status_code, status.HTTP_201_CREATED)

        ok_patch = self.client.patch(
            detail_url,
            {"name": "Updated Contract Title", "document_type": DocumentType.AGREEMENT},
            **headers,
        )
        self.assertEqual(ok_patch.status_code, status.HTTP_200_OK)
        self.active_contract_doc.refresh_from_db()
        self.assertEqual(self.active_contract_doc.document_type, DocumentType.AGREEMENT)

        # Client cannot create or retype to DocumentType.REPORT
        client_post = self.client.post(
            list_url,
            {
                "client_id": self.client_record.pk,
                "name": "Client Report",
                "document_type": DocumentType.REPORT,
                "file": SimpleUploadedFile("r.pdf", b"%PDF", content_type="application/pdf"),
            },
            format="multipart",
            **self.client_auth,
        )
        self.assertEqual(client_post.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.patch(detail_url, {"document_type": DocumentType.REPORT}, **self.client_auth).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Direct service calls fail closed for None, AnonymousUser, inactive, client, malformed, or non-finance Admin
        inactive_fin_admin = self._create_admin(
            "inactive.fin.write@test.local",
            {"documents.upload": True, "documents.update": True, "finance.view": True},
            is_active=False,
        )
        malformed_admin = SimpleNamespace(
            is_authenticated=True,
            is_active=True,
            role=UserRole.ADMIN,
            restrictions={"finance.view": "true"},
        )
        for bad_actor in (None, AnonymousUser(), inactive_fin_admin, self.client_user, admin_no_fin, malformed_admin):
            with self.assertRaises(PermissionDenied):
                create_document(
                    user=bad_actor,
                    validated_data={
                        "client": self.client_record,
                        "project": self.active_project,
                        "name": "Bypass Report",
                        "document_type": DocumentType.REPORT,
                    },
                    uploaded_file=SimpleUploadedFile("r.pdf", b"%PDF", content_type="application/pdf"),
                )
            with self.assertRaises(PermissionDenied):
                update_document(
                    user=bad_actor,
                    document=self.active_contract_doc,
                    validated_data={"document_type": DocumentType.REPORT},
                )

    def test_risk02_write_paths_allow_authorized_admin_with_finance_view_and_founder(self):
        admin_with_fin = self._create_admin(
            "docs.write.with.fin@test.local",
            {
                "documents.view": True,
                "documents.upload": True,
                "documents.update": True,
                "finance.view": True,
            },
        )
        list_url = reverse("document-list-create")
        detail_url = reverse("document-detail", kwargs={"document_id": self.active_contract_doc.pk})
        upload_meta = {
            "cloudinary_public_id": "documents/client_1/fin_report_upload",
            "secure_url": "https://res.cloudinary.com/test/raw/authenticated/v1/fin_report.pdf",
            "resource_type": "raw",
            "original_filename": "fin_report.pdf",
            "file_type": "application/pdf",
            "file_size": 1024,
            "delivery_type": DeliveryType.AUTHENTICATED,
        }
        with patch("apps.documents.services.upload_document_file", return_value=upload_meta):
            for headers in (self._auth_for(admin_with_fin), self.founder_auth):
                post_resp = self.client.post(
                    list_url,
                    {
                        "client_id": self.client_record.pk,
                        "project_id": self.active_project.pk,
                        "name": "Authorized Financial Report",
                        "document_type": DocumentType.REPORT,
                        "file": SimpleUploadedFile("fin_report.pdf", b"%PDF-1.4", content_type="application/pdf"),
                    },
                    format="multipart",
                    **headers,
                )
                self.assertEqual(post_resp.status_code, status.HTTP_201_CREATED)
                self.assertTrue(post_resp.data["document"]["isInternal"])

        patch_resp = self.client.patch(
            detail_url,
            {"document_type": DocumentType.REPORT},
            **self._auth_for(admin_with_fin),
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.active_contract_doc.refresh_from_db()
        self.assertEqual(self.active_contract_doc.document_type, DocumentType.REPORT)

    def test_risk02_soft_delete_document_enforces_finance_view_for_report_while_preserving_http_404(self):
        from rest_framework.exceptions import PermissionDenied

        report_doc = self._generate_financial_report_doc(soft_deleted=False)
        admin_delete_no_fin = self._create_admin(
            "docs.delete.no.fin@test.local",
            {"documents.delete": True, "finance.view": False},
        )
        admin_delete_with_fin = self._create_admin(
            "docs.delete.with.fin@test.local",
            {"documents.delete": True, "finance.view": True},
        )
        inactive_delete_with_fin = self._create_admin(
            "inactive.delete.fin@test.local",
            {"documents.delete": True, "finance.view": True},
            is_active=False,
        )

        # Direct service calls without finance.view (and invalid actors) fail closed before mutation/business DELETE audit
        delete_audit_qs = AuditLog.objects.filter(
            entity_type="Document",
            entity_id=str(report_doc.pk),
            action=AuditAction.DELETE,
        )
        self.assertEqual(delete_audit_qs.count(), 0)

        for bad_actor in (None, AnonymousUser(), inactive_delete_with_fin, self.client_user, admin_delete_no_fin):
            with self.assertRaises(PermissionDenied):
                soft_delete_document(user=bad_actor, document=report_doc)

        report_doc.refresh_from_db()
        self.assertFalse(report_doc.is_deleted)
        self.assertIsNone(report_doc.deleted_at)
        self.assertIsNone(report_doc.deleted_by)
        self.assertEqual(delete_audit_qs.count(), 0)

        # HTTP DELETE for inaccessible REPORT document still masks with 404 and leaves document active
        http_resp = self.client.delete(
            reverse("document-detail", kwargs={"document_id": report_doc.pk}),
            **self._auth_for(admin_delete_no_fin),
        )
        self.assertEqual(http_resp.status_code, status.HTTP_404_NOT_FOUND)
        report_doc.refresh_from_db()
        self.assertFalse(report_doc.is_deleted)
        self.assertEqual(delete_audit_qs.count(), 0)

        # Non-REPORT document deletion continues working for documents.delete=True without finance.view
        soft_delete_document(user=admin_delete_no_fin, document=self.active_contract_doc)
        self.active_contract_doc.refresh_from_db()
        self.assertTrue(self.active_contract_doc.is_deleted)
        self.assertEqual(
            AuditLog.objects.filter(
                entity_type="Document",
                entity_id=str(self.active_contract_doc.pk),
                action=AuditAction.DELETE,
            ).count(),
            1,
        )

        # Admin with both documents.delete=True and finance.view=True can soft-delete REPORT document
        soft_delete_document(user=admin_delete_with_fin, document=report_doc)
        report_doc.refresh_from_db()
        self.assertTrue(report_doc.is_deleted)
        self.assertEqual(report_doc.deleted_by_id, admin_delete_with_fin.pk)
        self.assertEqual(delete_audit_qs.count(), 1)
