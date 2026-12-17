from decimal import Decimal
from unittest.mock import patch

from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.boq.models import BOQItem
from apps.boq.services import create_boq, create_boq_item, create_category, create_floor_area
from apps.clients.services import create_client
from apps.materials.services import create_category as create_material_category
from apps.materials.services import create_material, create_subcategory
from apps.projects.constants import ProjectStatus
from apps.projects.services import create_project
from apps.quotations.calculations import calculate_line_amount, calculate_version_totals
from apps.quotations.constants import QuotationStatus
from apps.quotations.models import QuotationLineItem, QuotationVersion
from apps.quotations.services import (
    add_manual_line_item,
    create_quotation,
    create_quotation_version,
    freeze_quotation_version,
    generate_quotation_version_pdf,
    soft_delete_quotation,
)
from integrations.cloudinary.service import CloudinaryUploadError
from integrations.reportlab.service import generate_quotation_pdf
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm


def extract_pdf_text(buffer):
    import base64, re, zlib

    data = buffer.getvalue()
    chunks = [data.decode("latin1", errors="ignore")]
    for s in re.findall(rb"stream\r?\n(.*?)\r?\n?endstream", data, re.DOTALL):
        raw = s.strip()
        raw = (b"<~" if not raw.startswith(b"<~") else b"") + raw
        raw = raw if raw.endswith(b"~>") else raw + b"~>"
        try:
            chunks.append(zlib.decompress(base64.a85decode(raw, adobe=True)).decode("latin1", errors="ignore"))
        except Exception:
            try:
                chunks.append(zlib.decompress(s).decode("latin1", errors="ignore"))
            except Exception:
                pass
    return "\n".join(chunks)


def extract_pdf_coordinates(buffer):
    import base64, re, zlib

    data = buffer.getvalue()
    coords = []
    for s in re.findall(rb"stream\r?\n(.*?)\r?\n?endstream", data, re.DOTALL):
        raw = s.strip()
        raw = (b"<~" if not raw.startswith(b"<~") else b"") + raw
        raw = raw if raw.endswith(b"~>") else raw + b"~>"
        try:
            dec = zlib.decompress(base64.a85decode(raw, adobe=True)).decode("latin1", errors="ignore")
        except Exception:
            try:
                dec = zlib.decompress(s).decode("latin1", errors="ignore")
            except Exception:
                dec = ""
        for m in re.finditer(r"1 0 0 1 ([\d\.]+) ([\d\.]+) Tm", dec):
            coords.append((float(m.group(1)), float(m.group(2))))
    return coords

MOCK_PDF_UPLOAD = {
    "cloudinary_public_id": "quotations/project_1/quote-v1",
    "secure_url": "https://res.cloudinary.com/test/raw/upload/v1/quotations/project_1/quote-v1.pdf",
    "resource_type": "raw",
    "original_filename": "quotation-1-v1.pdf",
    "file_type": "application/pdf",
    "file_size": 4096,
}


class QuotationAPITestCase(APITestCase):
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
            email="admin@quotations.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Quotation Client"},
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
                "name": "Quotation Project",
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

        material_category = create_material_category(
            user=self.admin,
            name="Quotation Materials",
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

        boq = create_boq(user=self.admin, project=self.project, request=None)
        floor_area = create_floor_area(user=self.admin, boq=boq, name="Ground Floor", request=None)
        category = create_category(user=self.admin, floor_area=floor_area, name="Civil", request=None)
        self.boq_item = create_boq_item(
            user=self.admin,
            category=category,
            material=self.material,
            quantity=Decimal("10.00"),
            unit="bag",
            rate=Decimal("100.00"),
            request=None,
        )

        other_boq = create_boq(user=self.admin, project=self.other_project, request=None)
        other_floor = create_floor_area(user=self.admin, boq=other_boq, name="Other Floor", request=None)
        other_category = create_category(user=self.admin, floor_area=other_floor, name="Other", request=None)
        self.other_boq_item = create_boq_item(
            user=self.admin,
            category=other_category,
            material=self.material,
            quantity=Decimal("5.00"),
            unit="bag",
            rate=Decimal("50.00"),
            request=None,
        )

    def _create_quotation(self, **overrides):
        payload = {
            "project_id": self.project.pk,
            "title": "Interior Package",
            "tax_rate": "18.00",
        }
        payload.update(overrides)
        response = self.client.post(
            reverse("quotation-list-create"),
            payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response.data["data"]

    def _create_version(self, quotation_id, **overrides):
        payload = {"revision_notes": "Initial version", **overrides}
        response = self.client.post(
            reverse("quotation-version-list-create", kwargs={"quotation_id": quotation_id}),
            payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response.data["version"]

    def test_quotation_creation_and_project_relationship(self):
        quotation = self._create_quotation()
        self.assertEqual(quotation["project"]["id"], self.project.pk)
        self.assertEqual(quotation["status"], QuotationStatus.DRAFT)

    def test_authentication_and_admin_permissions(self):
        response = self.client.get(reverse("quotation-list-create"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        regular_user = User.objects.create_user(
            email="user@quotations.test",
            password="test-user-password-not-in-source",
        )
        token = Token.objects.create(user=regular_user)
        response = self.client.get(
            reverse("quotation-list-create"),
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_boq_item_selection_and_cross_project_rejection(self):
        quotation = self._create_quotation()
        version = self._create_version(quotation["id"])

        ok_response = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {"boq_item_id": self.boq_item.pk},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(ok_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(ok_response.data["line_item"]["amount"], "1000.00")

        bad_response = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {"boq_item_id": self.other_boq_item.pk},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(bad_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_manual_line_item_and_calculations(self):
        quotation = self._create_quotation(tax_rate="10.00")
        version = self._create_version(quotation["id"], discount="100.00")

        response = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Manual Service",
                "quantity": "2",
                "unit": "nos",
                "rate": "500.00",
                "amount": "9999.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        create_response = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Manual Service",
                "quantity": "2",
                "unit": "nos",
                "rate": "500.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_response.data["line_item"]["amount"], "1000.00")

        freeze_response = self.client.post(
            reverse("quotation-version-freeze", kwargs={"version_id": version["id"]}),
            **self.auth_header,
        )
        self.assertEqual(freeze_response.status_code, status.HTTP_200_OK)
        frozen = freeze_response.data["version"]
        self.assertEqual(frozen["subtotal"], "1000.00")
        self.assertEqual(frozen["discount"], "100.00")
        self.assertEqual(frozen["taxAmount"], "90.00")
        self.assertEqual(frozen["grandTotal"], "990.00")

    def test_calculation_helpers(self):
        self.assertEqual(calculate_line_amount(quantity=Decimal("10"), rate=Decimal("100")), Decimal("1000.00"))
        totals = calculate_version_totals(
            line_amounts=[Decimal("1000.00")],
            discount=Decimal("100.00"),
            tax_rate=Decimal("18.00"),
        )
        self.assertEqual(totals["subtotal"], Decimal("1000.00"))
        self.assertEqual(totals["tax_amount"], Decimal("162.00"))
        self.assertEqual(totals["grand_total"], Decimal("1062.00"))

    def test_quotation_status_change(self):
        quotation = self._create_quotation()
        response = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": QuotationStatus.SENT},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["status"], QuotationStatus.SENT)

    def test_version_superseded_and_snapshot_preservation(self):
        quotation = create_quotation(
            user=self.admin,
            project=self.project,
            title="Versioned Quote",
            tax_rate=Decimal("0.00"),
            request=None,
        )
        version_one = create_quotation_version(
            user=self.admin,
            quotation=quotation,
            revision_notes="Version 1",
            request=None,
        )
        line_one = add_manual_line_item(
            user=self.admin,
            version=version_one,
            description="Original Line",
            quantity=Decimal("1"),
            unit="nos",
            rate=Decimal("1000.00"),
            request=None,
        )
        freeze_quotation_version(user=self.admin, version=version_one, request=None)
        original_amount = line_one.amount

        version_two = create_quotation_version(
            user=self.admin,
            quotation=quotation,
            revision_notes="Version 2",
            copy_from_current=True,
            request=None,
        )

        version_one.refresh_from_db()
        version_two.refresh_from_db()
        self.assertTrue(version_one.is_superseded)
        self.assertFalse(version_one.is_current)
        self.assertTrue(version_two.is_current)
        self.assertFalse(version_two.is_superseded)

        line_one.refresh_from_db()
        self.assertEqual(line_one.amount, original_amount)
        copied = version_two.line_items.get(description="Original Line")
        self.assertEqual(copied.amount, original_amount)

    def test_frozen_version_cannot_be_modified(self):
        quotation = self._create_quotation()
        version = self._create_version(quotation["id"])
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Frozen Line",
                "quantity": "1",
                "unit": "nos",
                "rate": "100.00",
            },
            format="json",
            **self.auth_header,
        )
        self.client.post(
            reverse("quotation-version-freeze", kwargs={"version_id": version["id"]}),
            **self.auth_header,
        )

        response = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Should Fail",
                "quantity": "1",
                "unit": "nos",
                "rate": "10.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_boq_changes_do_not_alter_frozen_quotation(self):
        response = self.client.post(
            reverse("quotation-list-create"),
            {
                "project_id": self.project.pk,
                "title": "BOQ Quote",
                "tax_rate": "0.00",
                "boq_item_ids": [self.boq_item.pk],
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        line = QuotationLineItem.objects.get(boq_item_id=self.boq_item.pk)
        self.assertEqual(line.rate, Decimal("100.00"))

        self.boq_item.rate = Decimal("999.00")
        self.boq_item.amount = Decimal("9990.00")
        self.boq_item.save()

        line.refresh_from_db()
        self.assertEqual(line.rate, Decimal("100.00"))
        self.assertEqual(line.amount, Decimal("1000.00"))

    @patch("apps.quotations.services.upload_pdf_buffer", return_value=MOCK_PDF_UPLOAD)
    @patch("apps.quotations.services.generate_quotation_pdf")
    def test_pdf_generation_and_cloudinary_upload(self, mock_pdf, mock_upload):
        mock_pdf.return_value = b"%PDF-1.4 test"
        quotation = self._create_quotation()
        version = self._create_version(quotation["id"])
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "PDF Line",
                "quantity": "1",
                "unit": "nos",
                "rate": "100.00",
            },
            format="json",
            **self.auth_header,
        )
        self.client.post(
            reverse("quotation-version-freeze", kwargs={"version_id": version["id"]}),
            **self.auth_header,
        )

        response = self.client.post(
            reverse("quotation-version-generate-pdf", kwargs={"version_id": version["id"]}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["version"]["pdfSecureUrl"], MOCK_PDF_UPLOAD["secure_url"])
        mock_pdf.assert_called_once()
        mock_upload.assert_called_once()

    def test_unmocked_cloudinary_call_aborts_with_safety_violation(self):
        """Verify that an unmocked call attempting to reach Cloudinary raises RuntimeError."""
        from integrations.cloudinary.service import delete_file

        with self.assertRaises(RuntimeError) as ctx:
            delete_file(public_id="unmocked_safety_test_id")
        self.assertIn("Test safety violation", str(ctx.exception))

    @patch("apps.quotations.services.upload_pdf_buffer", side_effect=CloudinaryUploadError())
    @patch("apps.quotations.services.generate_quotation_pdf")
    def test_cloudinary_failure_handling(self, mock_pdf, _mock_upload):
        mock_pdf.return_value = b"%PDF-1.4 test"
        quotation = self._create_quotation()
        version = self._create_version(quotation["id"])
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "PDF Line",
                "quantity": "1",
                "unit": "nos",
                "rate": "100.00",
            },
            format="json",
            **self.auth_header,
        )
        self.client.post(
            reverse("quotation-version-freeze", kwargs={"version_id": version["id"]}),
            **self.auth_header,
        )
        response = self.client.post(
            reverse("quotation-version-generate-pdf", kwargs={"version_id": version["id"]}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("pdf", response.data["errors"])

    def test_audit_logging(self):
        quotation = self._create_quotation()
        version = self._create_version(quotation["id"])
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Audit Line",
                "quantity": "1",
                "unit": "nos",
                "rate": "50.00",
            },
            format="json",
            **self.auth_header,
        )
        self.client.post(
            reverse("quotation-version-freeze", kwargs={"version_id": version["id"]}),
            **self.auth_header,
        )
        self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": QuotationStatus.SENT},
            format="json",
            **self.auth_header,
        )

        quotation_actions = list(
            AuditLog.objects.filter(entity_type="Quotation", entity_id=str(quotation["id"]))
            .order_by("id")
            .values_list("action", flat=True)
        )
        self.assertEqual(quotation_actions, [AuditAction.CREATE, AuditAction.UPDATE])

        version_record = QuotationVersion.objects.get(pk=version["id"])
        self.assertTrue(
            AuditLog.objects.filter(entity_type="QuotationVersion", entity_id=str(version_record.pk)).exists()
        )
        self.assertTrue(
            AuditLog.objects.filter(entity_type="QuotationLineItem").exists()
        )

    def test_create_with_boq_items_endpoint(self):
        response = self.client.post(
            reverse("quotation-list-create"),
            {
                "project_id": self.project.pk,
                "title": "One-shot BOQ Quote",
                "tax_rate": "0.00",
                "boq_item_ids": [self.boq_item.pk],
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["data"]["currentVersion"]["isFrozen"])

    def test_client_filtered_quotation_list(self):
        self._create_quotation(title="Client 1 Quote")
        self._create_quotation(project_id=self.other_project.pk, title="Client 2 Quote")

        # Filter by client_id (snake_case)
        resp_snake = self.client.get(
            reverse("quotation-list-create"),
            {"client_id": self.client_record.pk},
            **self.auth_header,
        )
        self.assertEqual(resp_snake.status_code, status.HTTP_200_OK)
        results = resp_snake.data["data"]
        self.assertTrue(all(q["clientId"] == self.client_record.pk for q in results))

        # Filter by clientId (camelCase)
        resp_camel = self.client.get(
            reverse("quotation-list-create"),
            {"clientId": self.other_client.pk},
            **self.auth_header,
        )
        self.assertEqual(resp_camel.status_code, status.HTTP_200_OK)
        results_other = resp_camel.data["data"]
        self.assertTrue(all(q["clientId"] == self.other_client.pk for q in results_other))

    def test_quotation_list_canonical_response_format(self):
        self._create_quotation(title="Contract Check Quote")
        resp = self.client.get(
            reverse("quotation-list-create"),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("success", resp.data)
        self.assertIn("count", resp.data)
        self.assertIn("next", resp.data)
        self.assertIn("previous", resp.data)
        self.assertIn("data", resp.data)
        self.assertNotIn("results", resp.data)
        self.assertTrue(resp.data["success"])
        self.assertIsInstance(resp.data["data"], list)
        self.assertGreaterEqual(len(resp.data["data"]), 1)

        item = resp.data["data"][0]
        # Verify camelCase fields exist
        self.assertIn("projectId", item)
        self.assertIn("projectName", item)
        self.assertIn("clientId", item)
        self.assertIn("clientName", item)
        self.assertIn("validUntil", item)
        self.assertIn("taxRate", item)
        self.assertIn("currentVersion", item)
        self.assertIn("createdAt", item)
        self.assertIn("updatedAt", item)

        # Verify duplicate snake_case fields are removed
        for snake_key in [
            "project_id",
            "project_name",
            "client_id",
            "client_name",
            "valid_until",
            "tax_rate",
            "current_version",
            "created_at",
            "updated_at",
        ]:
            self.assertNotIn(snake_key, item)

        # Verify nested version fields if present
        if item.get("currentVersion"):
            version = item["currentVersion"]
            self.assertIn("versionNumber", version)
            self.assertIn("revisionNotes", version)
            self.assertIn("taxAmount", version)
            self.assertIn("grandTotal", version)
            self.assertIn("isCurrent", version)
            self.assertIn("isSuperseded", version)
            self.assertIn("isFrozen", version)
            self.assertIn("pdfSecureUrl", version)
            self.assertIn("lineItems", version)
            self.assertIn("createdAt", version)
            self.assertIn("updatedAt", version)
            for snake_key in [
                "version_number",
                "revision_notes",
                "tax_amount",
                "grand_total",
                "is_current",
                "is_superseded",
                "is_frozen",
                "pdf_secure_url",
                "line_items",
                "created_at",
                "updated_at",
            ]:
                self.assertNotIn(snake_key, version)

            for line in version.get("lineItems", []):
                self.assertIn("boqItem", line)
                self.assertIn("createdAt", line)
                self.assertNotIn("boq_item", line)
                self.assertNotIn("created_at", line)

    def test_manual_quotation_creation_and_frontend_contract(self):
        payload = {
            "projectId": self.project.pk,
            "title": "Living Room Finishes",
            "validUntil": "2026-10-22",
            "items": [
                {"description": "Civil Work", "amount": 75000},
                {"description": "Electrical Work", "amount": 50000},
            ],
        }
        response = self.client.post(
            reverse("quotation-list-create"),
            payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data["data"]
        self.assertEqual(data["title"], "Living Room Finishes")
        self.assertEqual(data["projectId"], self.project.pk)
        self.assertEqual(data["projectName"], "Quotation Project")
        self.assertEqual(data["clientId"], self.client_record.pk)
        self.assertEqual(data["clientName"], "Quotation Client")
        self.assertEqual(data["validUntil"], "2026-10-22")
        self.assertEqual(data["amount"], 125000.0)
        self.assertEqual(len(data["versions"]), 1)
        self.assertEqual(data["versions"][0]["version"], 1)
        self.assertEqual(data["versions"][0]["amount"], 125000.0)
        self.assertEqual(len(data["items"]), 2)
        self.assertEqual(data["items"][0]["description"], "Civil Work")
        self.assertEqual(data["items"][0]["amount"], 75000.0)
        self.assertEqual(data["items"][1]["description"], "Electrical Work")
        self.assertEqual(data["items"][1]["amount"], 50000.0)

        # Verify DB records
        version = QuotationVersion.objects.get(quotation_id=data["id"])
        self.assertEqual(version.version_number, 1)
        self.assertEqual(version.grand_total, Decimal("125000.00"))
        line_items = version.line_items.all()
        self.assertEqual(line_items.count(), 2)
        for item in line_items:
            self.assertEqual(item.quantity, Decimal("1.00"))
            self.assertEqual(item.unit, "item")

    def test_quotation_detail_response_shape(self):
        payload = {
            "projectId": self.project.pk,
            "title": "Master Bedroom Package",
            "validUntil": "2026-11-30",
            "items": [
                {"description": "Wardrobe Finishes", "amount": 60000},
            ],
        }
        create_resp = self.client.post(
            reverse("quotation-list-create"),
            payload,
            format="json",
            **self.auth_header,
        )
        quote_id = create_resp.data["data"]["id"]

        detail_resp = self.client.get(
            reverse("quotation-detail", kwargs={"quotation_id": quote_id}),
            **self.auth_header,
        )
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(set(detail_resp.data.keys()), {"success", "data"})
        self.assertNotIn("quotation", detail_resp.data)
        self.assertNotIn("projectId", detail_resp.data)
        self.assertNotIn("title", detail_resp.data)
        q = detail_resp.data["data"]
        self.assertEqual(q["projectName"], "Quotation Project")
        self.assertEqual(q["clientName"], "Quotation Client")
        self.assertEqual(q["amount"], 60000.0)
        self.assertEqual(q["validUntil"], "2026-11-30")
        self.assertEqual(len(q["versions"]), 1)
        self.assertEqual(q["versions"][0]["version"], 1)
        self.assertEqual(q["versions"][0]["amount"], 60000.0)
        self.assertEqual(len(q["items"]), 1)
        self.assertEqual(q["items"][0]["description"], "Wardrobe Finishes")
        self.assertEqual(q["items"][0]["amount"], 60000.0)

    def test_status_transitions_with_approved(self):
        quotation = self._create_quotation()

        # DRAFT -> SENT
        resp1 = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "sent"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        self.assertEqual(resp1.data["data"]["status"], "sent")

        # SENT -> APPROVED
        resp2 = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "approved"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertEqual(resp2.data["data"]["status"], "approved")

        # APPROVED -> SENT (invalid transition)
        resp3 = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "sent"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(resp3.status_code, status.HTTP_400_BAD_REQUEST)

        # Also verify legacy 'accepted' is accepted and normalized
        quote2 = self._create_quotation()
        self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quote2["id"]}),
            {"status": "sent"},
            format="json",
            **self.auth_header,
        )
        resp4 = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quote2["id"]}),
            {"status": "accepted"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(resp4.status_code, status.HTTP_200_OK)
        self.assertEqual(resp4.data["data"]["status"], "approved")

    def test_quotation_create_canonical_response_format(self):
        payload = {
            "projectId": self.project.pk,
            "title": "Living Room Canonical",
            "validUntil": "2026-10-22",
            "items": [
                {"description": "Civil Work", "amount": 75000},
            ],
        }
        resp = self.client.post(
            reverse("quotation-list-create"),
            payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(set(resp.data.keys()), {"success", "data"})
        self.assertTrue(resp.data["success"])
        self.assertIsInstance(resp.data["data"], dict)
        self.assertNotIn("quotation", resp.data)
        self.assertNotIn("version", resp.data)
        self.assertNotIn("projectId", resp.data)
        self.assertNotIn("title", resp.data)

        data = resp.data["data"]
        self.assertEqual(data["title"], "Living Room Canonical")
        self.assertEqual(data["projectId"], self.project.pk)
        self.assertIn("currentVersion", data)
        self.assertNotIn("project_id", data)
        self.assertNotIn("tax_rate", data)
        self.assertNotIn("current_version", data)

    def test_quotation_patch_canonical_response_format(self):
        quotation = self._create_quotation()
        resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {
                "title": "Living Room Updated Canonical",
                "validUntil": "2026-11-20",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(set(resp.data.keys()), {"success", "data"})
        self.assertTrue(resp.data["success"])
        self.assertIsInstance(resp.data["data"], dict)
        self.assertNotIn("quotation", resp.data)
        self.assertNotIn("title", resp.data)
        self.assertNotIn("projectId", resp.data)

        data = resp.data["data"]
        self.assertEqual(data["title"], "Living Room Updated Canonical")
        self.assertEqual(data["validUntil"], "2026-11-20")
        self.assertEqual(data["projectId"], self.project.pk)
        self.assertIn("currentVersion", data)
        self.assertNotIn("project_id", data)
        self.assertNotIn("valid_until", data)

    def test_quotation_pdf_generation_includes_client_name(self):
        quotation = create_quotation(
            user=self.admin,
            project=self.project,
            title="PDF Client Name Quote",
            tax_rate=Decimal("18.00"),
            request=None,
        )
        version = create_quotation_version(
            user=self.admin,
            quotation=quotation,
            revision_notes="v1",
            request=None,
        )
        add_manual_line_item(
            user=self.admin,
            version=version,
            description="Flooring",
            quantity=Decimal("2"),
            unit="sqm",
            rate=Decimal("1500.00"),
            request=None,
        )
        freeze_quotation_version(user=self.admin, version=version, request=None)

        pdf_buffer = generate_quotation_pdf(
            quotation=quotation,
            version=version,
            line_items=list(version.line_items.all()),
        )
        self.assertIsNotNone(pdf_buffer)
        pdf_text = extract_pdf_text(pdf_buffer)
        self.assertIn("Title: PDF Client Name Quote", pdf_text)
        self.assertIn(f"Project: {self.project.name}", pdf_text)
        self.assertIn(f"Client Name: {self.client_record.name}", pdf_text)
        self.assertIn(f"Version: {version.version_number}", pdf_text)
        self.assertIn(f"Status: {quotation.get_status_display()}", pdf_text)

    def test_quotation_pdf_generation_handles_missing_client_safely(self):
        from unittest.mock import MagicMock

        mock_quotation = MagicMock()
        mock_quotation.title = "Unassigned Client Quote"
        mock_quotation.project = MagicMock()
        mock_quotation.project.name = "Solo Project"
        mock_quotation.project.client = None
        mock_quotation.get_status_display.return_value = "Draft"

        mock_version = MagicMock()
        mock_version.version_number = 1
        mock_version.subtotal = Decimal("0.00")
        mock_version.discount = Decimal("0.00")
        mock_version.tax_amount = Decimal("0.00")
        mock_version.grand_total = Decimal("0.00")

        pdf_buffer = generate_quotation_pdf(
            quotation=mock_quotation,
            version=mock_version,
            line_items=[],
        )
        self.assertIsNotNone(pdf_buffer)
        pdf_text = extract_pdf_text(pdf_buffer)
        self.assertIn("Title: Unassigned Client Quote", pdf_text)
        self.assertIn("Project: Solo Project", pdf_text)
        self.assertIn("Client Name: N/A", pdf_text)
        self.assertIn("Version: 1", pdf_text)
        self.assertIn("Status: Draft", pdf_text)

    def test_quotation_pdf_generation_handles_missing_project_safely(self):
        from unittest.mock import MagicMock

        mock_quotation = MagicMock()
        mock_quotation.title = "No Project Quote"
        mock_quotation.project = None
        mock_quotation.get_status_display.return_value = "Draft"

        mock_version = MagicMock()
        mock_version.version_number = 1
        mock_version.subtotal = Decimal("0.00")
        mock_version.discount = Decimal("0.00")
        mock_version.tax_amount = Decimal("0.00")
        mock_version.grand_total = Decimal("0.00")

        pdf_buffer = generate_quotation_pdf(
            quotation=mock_quotation,
            version=mock_version,
            line_items=[],
        )
        self.assertIsNotNone(pdf_buffer)
        pdf_text = extract_pdf_text(pdf_buffer)
        self.assertIn("Title: No Project Quote", pdf_text)
        self.assertIn("Project: N/A", pdf_text)
        self.assertIn("Client Name: N/A", pdf_text)

    def test_generate_quotation_version_pdf_service_passes_client_name(self):
        quotation = create_quotation(
            user=self.admin,
            project=self.project,
            title="Service Level PDF Quote",
            tax_rate=Decimal("18.00"),
            request=None,
        )
        version = create_quotation_version(
            user=self.admin,
            quotation=quotation,
            revision_notes="v1",
            request=None,
        )
        add_manual_line_item(
            user=self.admin,
            version=version,
            description="Woodwork",
            quantity=Decimal("1"),
            unit="nos",
            rate=Decimal("5000.00"),
            request=None,
        )
        freeze_quotation_version(user=self.admin, version=version, request=None)

        uploaded_buffers = []

        def mock_upload(buffer, filename, folder):
            uploaded_buffers.append(buffer)
            return MOCK_PDF_UPLOAD

        with patch("apps.quotations.services.upload_pdf_buffer", side_effect=mock_upload):
            updated_version = generate_quotation_version_pdf(
                user=self.admin,
                version=version,
                request=None,
            )

        self.assertEqual(updated_version.pdf_secure_url, MOCK_PDF_UPLOAD["secure_url"])
        self.assertEqual(len(uploaded_buffers), 1)
        pdf_text = extract_pdf_text(uploaded_buffers[0])
        self.assertIn(f"Client Name: {self.client_record.name}", pdf_text)
        self.assertIn(f"Project: {self.project.name}", pdf_text)

    def test_quotation_pdf_layout_uses_a4_and_respects_margins(self):
        quotation = create_quotation(
            user=self.admin,
            project=self.project,
            title="A4 Margin Test Quotation",
            tax_rate=Decimal("18.00"),
            request=None,
        )
        version = create_quotation_version(
            user=self.admin,
            quotation=quotation,
            revision_notes="v1",
            request=None,
        )
        add_manual_line_item(
            user=self.admin,
            version=version,
            description="Premium Italian Marble",
            quantity=Decimal("50.00"),
            unit="sqm",
            rate=Decimal("3500.00"),
            request=None,
        )
        freeze_quotation_version(user=self.admin, version=version, request=None)

        pdf_buffer = generate_quotation_pdf(
            quotation=quotation,
            version=version,
            line_items=list(version.line_items.all()),
        )
        data = pdf_buffer.getvalue()

        # 1. Verify A4 page size (MediaBox: 210mm x 297mm in points)
        self.assertIn(b"/MediaBox [ 0 0 595.2756 841.8898 ]", data)

        # 2. Verify all text coordinates stay strictly within 20mm margins
        coords = extract_pdf_coordinates(pdf_buffer)
        self.assertGreater(len(coords), 0)

        page_width, page_height = A4
        margin = 20 * mm
        min_allowed_x = margin - 0.5
        max_allowed_x = (page_width - margin) + 0.5
        min_allowed_y = margin - 0.5
        max_allowed_y = (page_height - margin) + 0.5

        for x, y in coords:
            self.assertGreaterEqual(x, min_allowed_x, f"Text coordinate x={x} is below left margin {margin}")
            self.assertLessEqual(x, max_allowed_x, f"Text coordinate x={x} exceeds right margin {max_allowed_x}")
            self.assertGreaterEqual(y, min_allowed_y, f"Text coordinate y={y} is below bottom margin {margin}")
            self.assertLessEqual(y, max_allowed_y, f"Text coordinate y={y} exceeds top margin {max_allowed_y}")

        # 3. Verify the previous overflowing right position (200mm = ~566.93 pt) is not present
        old_overflow_x = 200 * mm
        for x, _ in coords:
            self.assertNotAlmostEqual(x, old_overflow_x, places=1)

    def test_quotation_pdf_totals_and_columns_within_margins(self):
        quotation = create_quotation(
            user=self.admin,
            project=self.project,
            title="Totals Boundary Check Quote",
            tax_rate=Decimal("12.00"),
            request=None,
        )
        version = create_quotation_version(
            user=self.admin,
            quotation=quotation,
            revision_notes="v1",
            discount=Decimal("250.00"),
            request=None,
        )
        add_manual_line_item(
            user=self.admin,
            version=version,
            description="Electrical Conduit",
            quantity=Decimal("10.00"),
            unit="mtr",
            rate=Decimal("150.00"),
            request=None,
        )
        freeze_quotation_version(user=self.admin, version=version, request=None)

        pdf_buffer = generate_quotation_pdf(
            quotation=quotation,
            version=version,
            line_items=list(version.line_items.all()),
        )
        pdf_text = extract_pdf_text(pdf_buffer)

        # Check readable text present
        self.assertIn("Description", pdf_text)
        self.assertIn("Qty", pdf_text)
        self.assertIn("Unit", pdf_text)
        self.assertIn("Rate", pdf_text)
        self.assertIn("Amount", pdf_text)
        self.assertIn("Subtotal:", pdf_text)
        self.assertIn("Discount:", pdf_text)
        self.assertIn("Tax:", pdf_text)
        self.assertIn("Grand Total:", pdf_text)

        coords = extract_pdf_coordinates(pdf_buffer)
        page_width, page_height = A4
        margin = 20 * mm

        for x, y in coords:
            self.assertTrue(margin - 0.5 <= x <= (page_width - margin) + 0.5)
            self.assertTrue(margin - 0.5 <= y <= (page_height - margin) + 0.5)

    def test_quotation_pdf_long_text_does_not_overflow_margins(self):
        from unittest.mock import MagicMock

        mock_quotation = MagicMock()
        mock_quotation.title = "A" * 150
        mock_quotation.project = MagicMock()
        mock_quotation.project.name = "B" * 150
        mock_quotation.project.client = MagicMock()
        mock_quotation.project.client.name = "C" * 150
        mock_quotation.get_status_display.return_value = "Draft"

        mock_version = MagicMock()
        mock_version.version_number = 1
        mock_version.subtotal = Decimal("10000.00")
        mock_version.discount = Decimal("500.00")
        mock_version.tax_amount = Decimal("1800.00")
        mock_version.grand_total = Decimal("11300.00")

        mock_item = MagicMock()
        mock_item.description = "D" * 150
        mock_item.quantity = Decimal("10.00")
        mock_item.unit = "nos"
        mock_item.rate = Decimal("1000.00")
        mock_item.amount = Decimal("10000.00")

        pdf_buffer = generate_quotation_pdf(
            quotation=mock_quotation,
            version=mock_version,
            line_items=[mock_item],
        )

        coords = extract_pdf_coordinates(pdf_buffer)
        page_width, page_height = A4
        margin = 20 * mm

        for x, y in coords:
            self.assertTrue(
                margin - 0.5 <= x <= (page_width - margin) + 0.5,
                f"Long text coordinate x={x} exceeded margin boundary [{margin}, {page_width - margin}]",
            )
            self.assertTrue(
                margin - 0.5 <= y <= (page_height - margin) + 0.5,
                f"Long text coordinate y={y} exceeded margin boundary [{margin}, {page_height - margin}]",
            )

    def test_update_quotation_discount_and_tax_persistence_and_calculations(self):
        """Verify editing discount and tax on quotation updates DB, recalculates totals, and returns correct response."""
        quotation = self._create_quotation(tax_rate="0.00")
        version = self._create_version(quotation["id"], discount="0.00")
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Premium Interior Carpentry",
                "quantity": "10",
                "unit": "nos",
                "rate": "1000.00",
            },
            format="json",
            **self.auth_header,
        )

        # PATCH /api/quotations/<id>/ with tax_rate and discount
        patch_payload = {
            "tax_rate": "18.00",
            "discount": "1000.00",
        }
        response = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            patch_payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]

        # Formula: Subtotal (10000) - Discount (1000) + Tax (9000 * 18% = 1620) = 10620
        self.assertEqual(data["taxRate"], "18.00")
        self.assertEqual(data["amount"], 10620.0)
        current_version_data = data["currentVersion"]
        self.assertEqual(current_version_data["subtotal"], "10000.00")
        self.assertEqual(current_version_data["discount"], "1000.00")
        self.assertEqual(current_version_data["taxAmount"], "1620.00")
        self.assertEqual(current_version_data["grandTotal"], "10620.00")

        # Verify DB persistence
        version_obj = QuotationVersion.objects.get(pk=version["id"])
        self.assertEqual(version_obj.subtotal, Decimal("10000.00"))
        self.assertEqual(version_obj.discount, Decimal("1000.00"))
        self.assertEqual(version_obj.tax_amount, Decimal("1620.00"))
        self.assertEqual(version_obj.grand_total, Decimal("10620.00"))

        # Verify camelCase input (taxRate) works
        camel_payload = {
            "taxRate": "12.00",
            "discount": "500.00",
        }
        camel_response = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            camel_payload,
            format="json",
            **self.auth_header,
        )
        self.assertEqual(camel_response.status_code, status.HTTP_200_OK)
        # Taxable base: 10000 - 500 = 9500. Tax: 9500 * 12% = 1140. Grand total: 9500 + 1140 = 10640.
        version_obj.refresh_from_db()
        self.assertEqual(version_obj.discount, Decimal("500.00"))
        self.assertEqual(version_obj.tax_amount, Decimal("1140.00"))
        self.assertEqual(version_obj.grand_total, Decimal("10640.00"))

    def test_update_quotation_version_discount_and_tax_endpoint(self):
        """Verify PATCH /api/quotations/versions/<version_id>/ updates discount and tax_rate."""
        quotation = self._create_quotation(tax_rate="10.00")
        version = self._create_version(quotation["id"], discount="0.00")
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Electrical Wiring",
                "quantity": "5",
                "unit": "point",
                "rate": "1000.00",
            },
            format="json",
            **self.auth_header,
        )

        response = self.client.patch(
            reverse("quotation-version-detail", kwargs={"version_id": version["id"]}),
            {"discount": "500.00", "tax_rate": "5.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        v_data = response.data["version"]
        # Subtotal: 5000, Discount: 500, Taxable base: 4500, Tax (5%): 225, Grand total: 4725
        self.assertEqual(v_data["subtotal"], "5000.00")
        self.assertEqual(v_data["discount"], "500.00")
        self.assertEqual(v_data["taxAmount"], "225.00")
        self.assertEqual(v_data["grandTotal"], "4725.00")

    def test_discount_and_tax_rounding_accuracy(self):
        """Verify Decimal rounding matches established ROUND_HALF_UP precision."""
        quotation = self._create_quotation(tax_rate="0.00")
        version = self._create_version(quotation["id"], discount="0.00")
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Precision Tile Work",
                "quantity": "1",
                "unit": "item",
                "rate": "1000.00",
            },
            format="json",
            **self.auth_header,
        )

        # Subtotal: 1000.00, Discount: 33.33 -> Taxable base: 966.67
        # Tax rate: 18.50% -> 966.67 * 0.185 = 178.83395 -> 178.83
        # Grand Total: 1000.00 - 33.33 + 178.83 = 1145.50
        response = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"tax_rate": "18.50", "discount": "33.33"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        v_data = response.data["data"]["currentVersion"]
        self.assertEqual(v_data["subtotal"], "1000.00")
        self.assertEqual(v_data["discount"], "33.33")
        self.assertEqual(v_data["taxAmount"], "178.83")
        self.assertEqual(v_data["grandTotal"], "1145.50")

    def test_validation_rejects_negative_tax_rate_and_above_100(self):
        """Verify invalid tax rates (< 0 or > 100) are rejected with HTTP 400."""
        quotation = self._create_quotation()

        neg_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"tax_rate": "-5.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(neg_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("tax_rate", neg_resp.data["errors"])

        over_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"tax_rate": "105.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(over_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("tax_rate", over_resp.data["errors"])

    def test_validation_rejects_negative_discount(self):
        """Verify negative discount values are rejected with HTTP 400."""
        quotation = self._create_quotation()
        version = self._create_version(quotation["id"])

        neg_quote_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"discount": "-50.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(neg_quote_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("discount", neg_quote_resp.data["errors"])

        neg_ver_resp = self.client.patch(
            reverse("quotation-version-detail", kwargs={"version_id": version["id"]}),
            {"discount": "-25.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(neg_ver_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("discount", neg_ver_resp.data["errors"])

    def test_validation_rejects_discount_exceeding_subtotal(self):
        """Verify discounts greater than the subtotal are rejected."""
        quotation = self._create_quotation()
        version = self._create_version(quotation["id"])
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Standard Plumbing",
                "quantity": "1",
                "unit": "job",
                "rate": "1000.00",
            },
            format="json",
            **self.auth_header,
        )

        # Discount 1500 > subtotal 1000 via quotation PATCH
        excess_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"discount": "1500.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(excess_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("discount", excess_resp.data["errors"])

        # Discount 1200 > subtotal 1000 via version PATCH
        excess_ver_resp = self.client.patch(
            reverse("quotation-version-detail", kwargs={"version_id": version["id"]}),
            {"discount": "1200.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(excess_ver_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("discount", excess_ver_resp.data["errors"])

        # Discount on creation with manual items
        create_excess_resp = self.client.post(
            reverse("quotation-list-create"),
            {
                "projectId": self.project.pk,
                "title": "Over-discounted Quote",
                "discount": "2000.00",
                "items": [{"description": "Minor Repair", "amount": 500.00}],
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(create_excess_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("discount", create_excess_resp.data["errors"])

    @patch("apps.quotations.services.upload_pdf_buffer")
    def test_pdf_generation_reflects_updated_discount_and_tax_totals(self, mock_upload):
        """Verify generated PDF reflects latest updated discount, tax, subtotal, and grand total."""
        mock_upload.return_value = {
            "cloudinary_public_id": "quotations/project_1/quote-v1",
            "secure_url": "https://res.cloudinary.com/test/quotation.pdf",
            "resource_type": "raw",
        }

        quotation = self._create_quotation(tax_rate="0.00")
        version = self._create_version(quotation["id"], discount="0.00")
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "False Ceiling Work",
                "quantity": "50",
                "unit": "sqft",
                "rate": "100.00",
            },
            format="json",
            **self.auth_header,
        )
        # Update discount and tax after initial creation on unfrozen version
        self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"tax_rate": "18.00", "discount": "500.00"},
            format="json",
            **self.auth_header,
        )

        self.client.post(
            reverse("quotation-version-freeze", kwargs={"version_id": version["id"]}),
            **self.auth_header,
        )

        # Generate PDF
        gen_resp = self.client.post(
            reverse("quotation-version-generate-pdf", kwargs={"version_id": version["id"]}),
            **self.auth_header,
        )
        self.assertEqual(gen_resp.status_code, status.HTTP_200_OK)

        # Verify buffer passed to upload has the updated totals
        call_kwargs = mock_upload.call_args.kwargs
        uploaded_buffer = call_kwargs["buffer"]
        pdf_text = extract_pdf_text(uploaded_buffer)

        # Subtotal = 5000.00, Discount = 500.00, Tax = 4500 * 18% = 810.00, Grand Total = 5310.00
        self.assertIn("Subtotal: 5000.00", pdf_text)
        self.assertIn("Discount: 500.00", pdf_text)
        self.assertIn("Tax: 810.00", pdf_text)
        self.assertIn("Grand Total: 5310.00", pdf_text)

    def test_superseded_version_cannot_be_updated(self):
        """Verify superseded versions cannot have discount or tax modified."""
        quotation = self._create_quotation()
        v1 = self._create_version(quotation["id"], discount="0.00")
        # Create v2 with copy_from_current=True supersedes v1
        self._create_version(quotation["id"], copy_from_current=True)

        v1_obj = QuotationVersion.objects.get(pk=v1["id"])
        self.assertTrue(v1_obj.is_superseded)

        response = self.client.patch(
            reverse("quotation-version-detail", kwargs={"version_id": v1["id"]}),
            {"discount": "100.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_quotation_version_history_list_and_details(self):
        """Verify version history endpoint returns all versions with superseded and current states."""
        quotation = self._create_quotation()
        v1 = self._create_version(quotation["id"], discount="0.00", revision_notes="Initial estimate")
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": v1["id"]}),
            {
                "description": "Flooring Work",
                "quantity": "20",
                "unit": "sqft",
                "rate": "150.00",
            },
            format="json",
            **self.auth_header,
        )
        self.client.post(
            reverse("quotation-version-freeze", kwargs={"version_id": v1["id"]}),
            **self.auth_header,
        )

        # Create v2
        v2 = self._create_version(
            quotation["id"],
            copy_from_current=True,
            discount="50.00",
            revision_notes="Added discount",
        )

        # Retrieve version history
        resp = self.client.get(
            reverse("quotation-version-list-create", kwargs={"quotation_id": quotation["id"]}),
            **self.auth_header,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        versions = resp.data.get("versions", [])
        self.assertEqual(len(versions), 2)

        v1_data = next(v for v in versions if v["id"] == v1["id"])
        self.assertFalse(v1_data["isCurrent"])
        self.assertTrue(v1_data["isSuperseded"])
        self.assertTrue(v1_data["isFrozen"])
        self.assertEqual(v1_data["versionNumber"], 1)
        self.assertEqual(len(v1_data["lineItems"]), 1)
        self.assertEqual(v1_data["lineItems"][0]["description"], "Flooring Work")

        v2_data = next(v for v in versions if v["id"] == v2["id"])
        self.assertTrue(v2_data["isCurrent"])
        self.assertFalse(v2_data["isSuperseded"])
        self.assertEqual(v2_data["versionNumber"], 2)

        # Confirm mutation on historical version fails
        patch_resp = self.client.patch(
            reverse("quotation-version-detail", kwargs={"version_id": v1["id"]}),
            {"discount": "200.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("apps.quotations.services.upload_pdf_buffer", return_value=MOCK_PDF_UPLOAD)
    @patch("apps.quotations.services.generate_quotation_pdf")
    def test_create_revision_workflow_preserves_immutable_history_and_copies_items(self, mock_pdf, mock_upload):
        """Verify the full Create Revision lifecycle:
        1. Version 1 generated with line items and PDF generated (freezing V1).
        2. Verify Generate PDF on V1 does NOT create a new version.
        3. Create Revision V2 with copy_from_current=True and revision_notes.
        4. V1 is superseded and immutable in history.
        5. V2 is current, contains copied line items, and is editable (financial terms).
        6. V2 can be saved and have its own PDF generated independently.
        7. V1 and V2 maintain separate identities and integrity in version history.
        """
        mock_pdf.return_value = b"%PDF-1.4 test"
        quotation = self._create_quotation()

        # Step 1: Create Version 1 with line items
        v1 = self._create_version(quotation["id"], discount="0.00", revision_notes="Initial Draft")
        line_item_resp = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": v1["id"]}),
            {
                "description": "Custom Millwork",
                "quantity": "5",
                "unit": "sqm",
                "rate": "1000.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(line_item_resp.status_code, status.HTTP_201_CREATED)

        # Freeze and Generate PDF for Version 1
        self.client.post(
            reverse("quotation-version-freeze", kwargs={"version_id": v1["id"]}),
            **self.auth_header,
        )
        v1_pdf_resp = self.client.post(
            reverse("quotation-version-generate-pdf", kwargs={"version_id": v1["id"]}),
            **self.auth_header,
        )
        self.assertEqual(v1_pdf_resp.status_code, status.HTTP_200_OK)

        # Step 2: Verify Generate PDF did not create a second version
        history_resp_1 = self.client.get(
            reverse("quotation-version-list-create", kwargs={"quotation_id": quotation["id"]}),
            **self.auth_header,
        )
        self.assertEqual(len(history_resp_1.data.get("versions", [])), 1)

        # Step 3: Explicitly create revision (Version 2) with copy_from_current=True
        v2_create_resp = self.client.post(
            reverse("quotation-version-list-create", kwargs={"quotation_id": quotation["id"]}),
            {
                "revision_notes": "Revision 2 with 10% client discount",
                "copy_from_current": True,
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(v2_create_resp.status_code, status.HTTP_201_CREATED)
        v2_data = v2_create_resp.data["version"]
        self.assertEqual(v2_data["versionNumber"], 2)
        self.assertTrue(v2_data["isCurrent"])
        self.assertFalse(v2_data["isSuperseded"])
        self.assertFalse(v2_data["isFrozen"])
        self.assertEqual(len(v2_data["lineItems"]), 1)
        self.assertEqual(v2_data["lineItems"][0]["description"], "Custom Millwork")

        # Step 4: Verify Version 1 is superseded and immutable
        v1_obj = QuotationVersion.objects.get(pk=v1["id"])
        self.assertFalse(v1_obj.is_current)
        self.assertTrue(v1_obj.is_superseded)
        self.assertTrue(v1_obj.is_frozen)

        # Mutating V1 line items or financial terms must fail with 400
        v1_patch = self.client.patch(
            reverse("quotation-version-detail", kwargs={"version_id": v1["id"]}),
            {"discount": "500.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(v1_patch.status_code, status.HTTP_400_BAD_REQUEST)

        v1_add_item = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": v1["id"]}),
            {"description": "New Item", "quantity": "1", "unit": "nos", "rate": "100.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(v1_add_item.status_code, status.HTTP_400_BAD_REQUEST)

        # Step 5 & 6: Verify Version 2 can be edited (update discount)
        v2_patch = self.client.patch(
            reverse("quotation-version-detail", kwargs={"version_id": v2_data["id"]}),
            {"discount": "500.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(v2_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(v2_patch.data["version"]["discount"]), Decimal("500.00"))
        # Grand total should reflect the discount on v2 (subtotal was 5000, discount 500 -> tax/total updated)
        self.assertEqual(Decimal(v2_patch.data["version"]["subtotal"]), Decimal("5000.00"))

        # Step 7: Freeze and Generate PDF for Version 2
        self.client.post(
            reverse("quotation-version-freeze", kwargs={"version_id": v2_data["id"]}),
            **self.auth_header,
        )
        mock_upload.return_value = {
            **MOCK_PDF_UPLOAD,
            "cloudinary_public_id": "quotations/project_1/quote-v2",
            "secure_url": "https://res.cloudinary.com/test/raw/upload/v1/quotations/project_1/quote-v2.pdf",
        }
        v2_pdf_resp = self.client.post(
            reverse("quotation-version-generate-pdf", kwargs={"version_id": v2_data["id"]}),
            **self.auth_header,
        )
        self.assertEqual(v2_pdf_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(v2_pdf_resp.data["version"]["pdfSecureUrl"], mock_upload.return_value["secure_url"])

        # Step 8: Verify both versions exist in history with correct separate states
        history_resp_final = self.client.get(
            reverse("quotation-version-list-create", kwargs={"quotation_id": quotation["id"]}),
            **self.auth_header,
        )
        self.assertEqual(history_resp_final.status_code, status.HTTP_200_OK)
        all_versions = history_resp_final.data.get("versions", [])
        self.assertEqual(len(all_versions), 2)

        v1_final = next(v for v in all_versions if v["id"] == v1["id"])
        self.assertEqual(v1_final["versionNumber"], 1)
        self.assertTrue(v1_final["isSuperseded"])
        self.assertFalse(v1_final["isCurrent"])
        self.assertEqual(Decimal(v1_final["discount"]), Decimal("0.00"))

        v2_final = next(v for v in all_versions if v["id"] == v2_data["id"])
        self.assertEqual(v2_final["versionNumber"], 2)
        self.assertFalse(v2_final["isSuperseded"])
        self.assertTrue(v2_final["isCurrent"])
        self.assertEqual(Decimal(v2_final["discount"]), Decimal("500.00"))
        self.assertEqual(v2_final["revisionNotes"], "Revision 2 with 10% client discount")

    def test_line_item_add_update_delete_and_recalculation_on_new_revision(self):
        """Verify adding, editing, and deleting line items on a new revision recalculates totals
        and preserves read-only immutability for historical/frozen versions."""
        quotation = self._create_quotation(tax_rate="10.00")
        v1 = self._create_version(quotation["id"], discount="0.00")

        # Add initial item on v1
        item1_resp = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": v1["id"]}),
            {"description": "Base Masonry", "quantity": "10", "unit": "sqm", "rate": "100.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(item1_resp.status_code, status.HTTP_201_CREATED)
        item1_id = item1_resp.data["line_item"]["id"]

        # Freeze v1
        self.client.post(reverse("quotation-version-freeze", kwargs={"version_id": v1["id"]}), **self.auth_header)

        # Create Revision v2 with copy_from_current=True
        v2_resp = self.client.post(
            reverse("quotation-version-list-create", kwargs={"quotation_id": quotation["id"]}),
            {"revision_notes": "Revision 2 for updates", "copy_from_current": True},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(v2_resp.status_code, status.HTTP_201_CREATED)
        v2_id = v2_resp.data["version"]["id"]
        self.assertEqual(len(v2_resp.data["version"]["lineItems"]), 1)
        copied_item_id = v2_resp.data["version"]["lineItems"][0]["id"]
        # v2 copied item has subtotal 1000, tax 100, grand total 1100
        self.assertEqual(Decimal(v2_resp.data["version"]["subtotal"]), Decimal("1000.00"))
        self.assertEqual(Decimal(v2_resp.data["version"]["grandTotal"]), Decimal("1100.00"))

        # 1. Add a new line item to v2
        new_item_resp = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": v2_id}),
            {"description": "Teak Wood Door", "quantity": "2", "unit": "nos", "rate": "5000.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(new_item_resp.status_code, status.HTTP_201_CREATED)
        new_item_id = new_item_resp.data["line_item"]["id"]
        self.assertEqual(Decimal(new_item_resp.data["line_item"]["amount"]), Decimal("10000.00"))

        # Check v2 totals: subtotal = 1000 + 10000 = 11000, tax 10% = 1100, grand total = 12100
        v2_obj = QuotationVersion.objects.get(pk=v2_id)
        self.assertEqual(v2_obj.subtotal, Decimal("11000.00"))
        self.assertEqual(v2_obj.tax_amount, Decimal("1100.00"))
        self.assertEqual(v2_obj.grand_total, Decimal("12100.00"))

        # 2. Update rate and quantity on copied_item_id in v2
        patch_item_resp = self.client.patch(
            reverse("quotation-line-item-detail", kwargs={"version_id": v2_id, "line_item_id": copied_item_id}),
            {"quantity": "20", "rate": "150.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_item_resp.status_code, status.HTTP_200_OK)
        # New amount for copied_item: 20 * 150 = 3000. Total subtotal = 3000 + 10000 = 13000
        self.assertEqual(Decimal(patch_item_resp.data["line_item"]["amount"]), Decimal("3000.00"))
        v2_obj.refresh_from_db()
        self.assertEqual(v2_obj.subtotal, Decimal("13000.00"))
        self.assertEqual(v2_obj.tax_amount, Decimal("1300.00"))
        self.assertEqual(v2_obj.grand_total, Decimal("14300.00"))

        # 3. Delete an item from v2
        del_resp = self.client.delete(
            reverse("quotation-line-item-detail", kwargs={"version_id": v2_id, "line_item_id": new_item_id}),
            **self.auth_header,
        )
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)
        # After deleting new_item (10000), subtotal returns to 3000, tax 300, grand total 3300
        v2_obj.refresh_from_db()
        self.assertEqual(v2_obj.subtotal, Decimal("3000.00"))
        self.assertEqual(v2_obj.tax_amount, Decimal("300.00"))
        self.assertEqual(v2_obj.grand_total, Decimal("3300.00"))

        # 4. Confirm historical / frozen v1 items cannot be modified or deleted
        v1_patch = self.client.patch(
            reverse("quotation-line-item-detail", kwargs={"version_id": v1["id"], "line_item_id": item1_id}),
            {"rate": "999.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(v1_patch.status_code, status.HTTP_400_BAD_REQUEST)

        v1_del = self.client.delete(
            reverse("quotation-line-item-detail", kwargs={"version_id": v1["id"], "line_item_id": item1_id}),
            **self.auth_header,
        )
        self.assertEqual(v1_del.status_code, status.HTTP_400_BAD_REQUEST)

    def test_revision_line_items_copy_and_detail_endpoint_contract(self):
        """
        Regression test: Verify that creating a revision with copy_from_current=True
        copies all line items to the new version, updates subtotal/grandTotal,
        and ensures GET /api/quotations/<id>/ and GET /api/quotations/<id>/versions/
        return the copied line items accurately.
        """
        quotation = self._create_quotation(tax_rate="18.00")
        v1 = self._create_version(quotation["id"], discount="0.00")

        # Add 2 items to v1
        item1_resp = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": v1["id"]}),
            {"description": "Italian Marble Flooring", "quantity": "100", "unit": "sqft", "rate": "500.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(item1_resp.status_code, status.HTTP_201_CREATED)

        item2_resp = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": v1["id"]}),
            {"description": "Teak Wood Paneling", "quantity": "50", "unit": "sqft", "rate": "300.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(item2_resp.status_code, status.HTTP_201_CREATED)

        # Freeze v1
        freeze_resp = self.client.post(
            reverse("quotation-version-freeze", kwargs={"version_id": v1["id"]}),
            **self.auth_header,
        )
        self.assertEqual(freeze_resp.status_code, status.HTTP_200_OK)

        # Create Revision v2 with copy_from_current=True
        v2_resp = self.client.post(
            reverse("quotation-version-list-create", kwargs={"quotation_id": quotation["id"]}),
            {"revision_notes": "Revision 2 - Copied items", "copy_from_current": True},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(v2_resp.status_code, status.HTTP_201_CREATED)
        v2_data = v2_resp.data["version"]
        self.assertEqual(v2_data["versionNumber"], 2)
        self.assertTrue(v2_data["isCurrent"])
        self.assertFalse(v2_data["isFrozen"])
        self.assertEqual(len(v2_data["lineItems"]), 2)
        self.assertEqual(Decimal(v2_data["subtotal"]), Decimal("65000.00"))  # (100*500) + (50*300) = 50000 + 15000 = 65000
        self.assertEqual(Decimal(v2_data["grandTotal"]), Decimal("76700.00"))  # 65000 + 18% tax (11700) = 76700

        # Verify GET /api/quotations/<id>/ returns v2 as currentVersion with the 2 items
        detail_resp = self.client.get(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            **self.auth_header,
        )
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        detail_data = detail_resp.data["data"]
        self.assertEqual(detail_data["currentVersion"]["versionNumber"], 2)
        self.assertEqual(len(detail_data["items"]), 2)
        self.assertEqual(len(detail_data["currentVersion"]["lineItems"]), 2)
        self.assertEqual(detail_data["items"][0]["description"], "Italian Marble Flooring")
        self.assertEqual(detail_data["items"][1]["description"], "Teak Wood Paneling")

        # Verify GET /api/quotations/<id>/versions/ returns both versions with their respective line items
        versions_resp = self.client.get(
            reverse("quotation-version-list-create", kwargs={"quotation_id": quotation["id"]}),
            **self.auth_header,
        )
        self.assertEqual(versions_resp.status_code, status.HTTP_200_OK)
        versions_list = versions_resp.data["versions"]
        self.assertEqual(len(versions_list), 2)
        self.assertEqual(len(versions_list[0]["lineItems"]), 2)
        self.assertEqual(len(versions_list[1]["lineItems"]), 2)

    def test_frozen_version_discount_and_tax_rate_changes_rejected(self):
        """Verify modifying discount or tax rate on a frozen quotation version is rejected and totals remain unchanged."""
        quotation = self._create_quotation(tax_rate="18.00")
        version = self._create_version(quotation["id"], discount="0.00")

        # Add line item
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Custom Millwork",
                "quantity": "10",
                "unit": "sqm",
                "rate": "500.00",
            },
            format="json",
            **self.auth_header,
        )

        # Freeze the version
        freeze_resp = self.client.post(
            reverse("quotation-version-freeze", kwargs={"version_id": version["id"]}),
            **self.auth_header,
        )
        self.assertEqual(freeze_resp.status_code, status.HTTP_200_OK)

        version_obj = QuotationVersion.objects.get(pk=version["id"])
        self.assertTrue(version_obj.is_frozen)
        orig_discount = version_obj.discount
        orig_subtotal = version_obj.subtotal
        orig_tax = version_obj.tax_amount
        orig_grand_total = version_obj.grand_total
        self.assertEqual(orig_subtotal, Decimal("5000.00"))
        self.assertEqual(orig_tax, Decimal("900.00"))
        self.assertEqual(orig_grand_total, Decimal("5900.00"))

        # 1. Reject discount update on frozen quotation
        patch_discount_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"discount": "500.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_discount_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", patch_discount_resp.data["errors"])
        self.assertIn("frozen", patch_discount_resp.data["errors"]["non_field_errors"][0].lower())

        # 2. Reject tax rate update on frozen quotation
        patch_tax_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"tax_rate": "12.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_tax_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", patch_tax_resp.data["errors"])
        self.assertIn("frozen", patch_tax_resp.data["errors"]["non_field_errors"][0].lower())

        # 3. Reject direct discount update on frozen version endpoint
        patch_version_resp = self.client.patch(
            reverse("quotation-version-detail", kwargs={"version_id": version["id"]}),
            {"discount": "300.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_version_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", patch_version_resp.data["errors"])
        self.assertIn("frozen", patch_version_resp.data["errors"]["non_field_errors"][0].lower())

        # 4. Verify all totals and fields remain strictly unchanged in the database
        version_obj.refresh_from_db()
        from apps.quotations.models import Quotation
        quotation_obj = Quotation.objects.get(pk=quotation["id"])
        self.assertEqual(quotation_obj.tax_rate, Decimal("18.00"))
        self.assertEqual(version_obj.discount, orig_discount)
        self.assertEqual(version_obj.subtotal, orig_subtotal)
        self.assertEqual(version_obj.tax_amount, orig_tax)
        self.assertEqual(version_obj.grand_total, orig_grand_total)

        # 5. Verify normal financial edits on an eligible unfrozen Draft version still work
        unfrozen_q = self._create_quotation(tax_rate="18.00")
        unfrozen_v = self._create_version(unfrozen_q["id"], discount="0.00")
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": unfrozen_v["id"]}),
            {
                "description": "Painting Work",
                "quantity": "10",
                "unit": "sqm",
                "rate": "200.00",
            },
            format="json",
            **self.auth_header,
        )
        unfrozen_patch_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": unfrozen_q["id"]}),
            {"discount": "200.00", "tax_rate": "12.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(unfrozen_patch_resp.status_code, status.HTTP_200_OK)
        unfrozen_v_obj = QuotationVersion.objects.get(pk=unfrozen_v["id"])
        self.assertEqual(unfrozen_v_obj.discount, Decimal("200.00"))
        self.assertEqual(unfrozen_v_obj.subtotal, Decimal("2000.00"))
        # (2000 - 200) * 12% = 1800 * 0.12 = 216
        self.assertEqual(unfrozen_v_obj.tax_amount, Decimal("216.00"))
        self.assertEqual(unfrozen_v_obj.grand_total, Decimal("2016.00"))

    def test_sent_quotation_editing_restrictions(self):
        """
        Sent quotation: line-item add/update/delete and financial changes are rejected,
        even if the version is unfrozen.
        """
        quotation = self._create_quotation(tax_rate="18.00")
        version = self._create_version(quotation["id"], discount="0.00")
        add_item_resp = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Flooring Work",
                "quantity": "50",
                "unit": "sqft",
                "rate": "100.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(add_item_resp.status_code, status.HTTP_201_CREATED)
        line_item_id = add_item_resp.data["line_item"]["id"]

        # Transition to Sent
        send_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "sent"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(send_resp.status_code, status.HTTP_200_OK)

        version_obj = QuotationVersion.objects.get(pk=version["id"])
        self.assertFalse(version_obj.is_frozen)
        orig_subtotal = version_obj.subtotal
        orig_tax = version_obj.tax_amount
        orig_grand_total = version_obj.grand_total

        # 1. Reject add manual line item
        add_manual_resp = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Extra Painting",
                "quantity": "10",
                "unit": "sqm",
                "rate": "150.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(add_manual_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", add_manual_resp.data["errors"])
        self.assertIn("sent", add_manual_resp.data["errors"]["non_field_errors"][0].lower())

        # 2. Reject add BOQ line item
        add_boq_resp = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {"boq_item_id": self.boq_item.pk},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(add_boq_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", add_boq_resp.data["errors"])

        # 3. Reject update line item
        update_item_resp = self.client.patch(
            reverse("quotation-line-item-direct-detail", kwargs={"line_item_id": line_item_id}),
            {"quantity": "100"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(update_item_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", update_item_resp.data["errors"])

        # 4. Reject delete line item
        del_item_resp = self.client.delete(
            reverse("quotation-line-item-direct-detail", kwargs={"line_item_id": line_item_id}),
            **self.auth_header,
        )
        self.assertEqual(del_item_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", del_item_resp.data["errors"])

        # 5. Reject discount update on quotation detail
        patch_discount_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"discount": "500.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_discount_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", patch_discount_resp.data["errors"])

        # 6. Reject tax rate update on quotation detail
        patch_tax_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"tax_rate": "12.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_tax_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", patch_tax_resp.data["errors"])

        # 7. Reject version discount update on version detail
        patch_ver_resp = self.client.patch(
            reverse("quotation-version-detail", kwargs={"version_id": version["id"]}),
            {"discount": "300.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_ver_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", patch_ver_resp.data["errors"])

        # 8. Verify totals and line items remain unchanged in database
        version_obj.refresh_from_db()
        self.assertEqual(version_obj.line_items.count(), 1)
        self.assertEqual(version_obj.subtotal, orig_subtotal)
        self.assertEqual(version_obj.tax_amount, orig_tax)
        self.assertEqual(version_obj.grand_total, orig_grand_total)

    def test_approved_quotation_editing_restrictions(self):
        """
        Approved quotation: line-item add/update/delete and financial changes are rejected.
        """
        quotation = self._create_quotation(tax_rate="18.00")
        version = self._create_version(quotation["id"], discount="0.00")
        add_item_resp = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Electrical Wiring",
                "quantity": "20",
                "unit": "point",
                "rate": "250.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(add_item_resp.status_code, status.HTTP_201_CREATED)
        line_item_id = add_item_resp.data["line_item"]["id"]

        # Transition Draft -> Sent -> Approved
        self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "sent"},
            format="json",
            **self.auth_header,
        )
        approve_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "approved"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(approve_resp.status_code, status.HTTP_200_OK)

        version_obj = QuotationVersion.objects.get(pk=version["id"])
        orig_subtotal = version_obj.subtotal
        orig_tax = version_obj.tax_amount
        orig_grand_total = version_obj.grand_total

        # 1. Reject line item add
        add_resp = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Switchboard installation",
                "quantity": "5",
                "unit": "nos",
                "rate": "500.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(add_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", add_resp.data["errors"])
        self.assertIn("approved", add_resp.data["errors"]["non_field_errors"][0].lower())

        # 2. Reject line item update
        update_resp = self.client.patch(
            reverse("quotation-line-item-direct-detail", kwargs={"line_item_id": line_item_id}),
            {"quantity": "50"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(update_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", update_resp.data["errors"])

        # 3. Reject line item delete
        del_resp = self.client.delete(
            reverse("quotation-line-item-direct-detail", kwargs={"line_item_id": line_item_id}),
            **self.auth_header,
        )
        self.assertEqual(del_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", del_resp.data["errors"])

        # 4. Reject discount update
        discount_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"discount": "100.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(discount_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", discount_resp.data["errors"])

        # 5. Reject tax rate update
        tax_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"tax_rate": "5.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(tax_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", tax_resp.data["errors"])

        # 6. Verify database records remained intact
        version_obj.refresh_from_db()
        self.assertEqual(version_obj.line_items.count(), 1)
        self.assertEqual(version_obj.subtotal, orig_subtotal)
        self.assertEqual(version_obj.tax_amount, orig_tax)
        self.assertEqual(version_obj.grand_total, orig_grand_total)

    def test_rejected_quotation_behavior_remains_unchanged(self):
        """
        Rejected quotation: line items and financial changes can still be made on unfrozen version,
        and quotation can be reopened as draft.
        """
        quotation = self._create_quotation(tax_rate="18.00")
        version = self._create_version(quotation["id"], discount="0.00")
        add_item_resp = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Demolition Work",
                "quantity": "100",
                "unit": "sqft",
                "rate": "50.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(add_item_resp.status_code, status.HTTP_201_CREATED)
        line_item_id = add_item_resp.data["line_item"]["id"]

        # Transition Draft -> Rejected
        reject_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "rejected"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(reject_resp.status_code, status.HTTP_200_OK)

        # 1. Line item update on rejected quotation works as before
        update_resp = self.client.patch(
            reverse("quotation-line-item-direct-detail", kwargs={"line_item_id": line_item_id}),
            {"quantity": "120"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(update_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(update_resp.data["line_item"]["amount"], "6000.00")

        # 2. Add line item works as before
        add2_resp = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": version["id"]}),
            {
                "description": "Debris Removal",
                "quantity": "2",
                "unit": "trip",
                "rate": "1000.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(add2_resp.status_code, status.HTTP_201_CREATED)

        # 3. Financial edits work as before
        fin_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"discount": "500.00", "tax_rate": "12.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(fin_resp.status_code, status.HTTP_200_OK)

        # 4. Reopen as draft transition works
        reopen_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "draft"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(reopen_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(reopen_resp.data["data"]["status"], "draft")

    def test_revision_creation_from_approved_status(self):
        """
        Creating a revision from an Approved quotation resets quotation status to Draft,
        supersedes the approved version while preserving its data, and makes the new version
        editable and capable of following the normal Draft -> Sent -> Approved lifecycle.
        """
        from apps.quotations.models import Quotation

        quotation = self._create_quotation(tax_rate="18.00")
        v1 = self._create_version(quotation["id"], discount="0.00")
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": v1["id"]}),
            {
                "description": "Premium Hardwood",
                "quantity": "25",
                "unit": "sqm",
                "rate": "2000.00",
            },
            format="json",
            **self.auth_header,
        )
        self.client.post(
            reverse("quotation-version-freeze", kwargs={"version_id": v1["id"]}),
            **self.auth_header,
        )

        # Transition Draft -> Sent -> Approved
        self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "sent"},
            format="json",
            **self.auth_header,
        )
        self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "approved"},
            format="json",
            **self.auth_header,
        )

        quote_obj = Quotation.objects.get(pk=quotation["id"])
        self.assertEqual(quote_obj.status, "approved")

        v1_obj = QuotationVersion.objects.get(pk=v1["id"])
        v1_subtotal = v1_obj.subtotal
        v1_grand_total = v1_obj.grand_total

        # Create Revision v2
        v2_resp = self.client.post(
            reverse("quotation-version-list-create", kwargs={"quotation_id": quotation["id"]}),
            {
                "revision_notes": "Revision 2 after client requested changes",
                "copy_from_current": True,
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(v2_resp.status_code, status.HTTP_201_CREATED)
        v2_data = v2_resp.data["version"]
        self.assertEqual(v2_data["versionNumber"], 2)
        self.assertTrue(v2_data["isCurrent"])
        self.assertFalse(v2_data["isSuperseded"])
        self.assertFalse(v2_data["isFrozen"])
        self.assertEqual(len(v2_data["lineItems"]), 1)

        # Verify Quotation status is now Draft
        quote_obj.refresh_from_db()
        self.assertEqual(quote_obj.status, "draft")

        # Verify Version 1 remains superseded and immutable
        v1_obj.refresh_from_db()
        self.assertFalse(v1_obj.is_current)
        self.assertTrue(v1_obj.is_superseded)
        self.assertTrue(v1_obj.is_frozen)
        self.assertEqual(v1_obj.subtotal, v1_subtotal)
        self.assertEqual(v1_obj.grand_total, v1_grand_total)

        # Verify Version 2 is editable: add line item
        add_v2_resp = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": v2_data["id"]}),
            {
                "description": "Baseboard Trims",
                "quantity": "50",
                "unit": "mtr",
                "rate": "150.00",
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(add_v2_resp.status_code, status.HTTP_201_CREATED)

        # Verify Version 2 can update financial terms
        fin_v2_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"discount": "1000.00", "tax_rate": "12.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(fin_v2_resp.status_code, status.HTTP_200_OK)

        # Verify quotation can follow the workflow from Draft -> Sent -> Approved
        send_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "sent"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(send_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(send_resp.data["data"]["status"], "sent")

        approve_v2_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "approved"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(approve_v2_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(approve_v2_resp.data["data"]["status"], "approved")

        # Verify audit log recorded quotation status change
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="Quotation",
                entity_id=quotation["id"],
                action=AuditAction.UPDATE,
            ).exists()
        )

    def test_revision_creation_from_sent_status(self):
        """
        Creating a revision from a Sent quotation resets status to Draft,
        allowing the new revision to be edited and re-sent.
        """
        from apps.quotations.models import Quotation

        quotation = self._create_quotation(tax_rate="18.00")
        v1 = self._create_version(quotation["id"], discount="0.00")
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": v1["id"]}),
            {
                "description": "Granite Countertop",
                "quantity": "10",
                "unit": "sqm",
                "rate": "3000.00",
            },
            format="json",
            **self.auth_header,
        )
        # Transition to Sent
        self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "sent"},
            format="json",
            **self.auth_header,
        )

        quote_obj = Quotation.objects.get(pk=quotation["id"])
        self.assertEqual(quote_obj.status, "sent")

        # Create Revision v2
        v2_resp = self.client.post(
            reverse("quotation-version-list-create", kwargs={"quotation_id": quotation["id"]}),
            {"revision_notes": "Revised after client feedback", "copy_from_current": True},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(v2_resp.status_code, status.HTTP_201_CREATED)
        v2_data = v2_resp.data["version"]

        # Quotation status is now Draft
        quote_obj.refresh_from_db()
        self.assertEqual(quote_obj.status, "draft")

        # Version 2 is editable
        add_item_resp = self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": v2_data["id"]}),
            {"description": "Sink Installation", "quantity": "1", "unit": "nos", "rate": "2500.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(add_item_resp.status_code, status.HTTP_201_CREATED)

        # Able to send revised quote for approval
        send_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "sent"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(send_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(send_resp.data["data"]["status"], "sent")

    def test_revision_creation_from_rejected_status(self):
        """
        Creating a revision from a Rejected quotation resets status to Draft,
        allowing the reworked proposal to proceed through the workflow.
        """
        from apps.quotations.models import Quotation

        quotation = self._create_quotation(tax_rate="18.00")
        v1 = self._create_version(quotation["id"], discount="0.00")
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": v1["id"]}),
            {"description": "Demolition", "quantity": "50", "unit": "sqm", "rate": "200.00"},
            format="json",
            **self.auth_header,
        )
        # Transition to Rejected
        self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "rejected"},
            format="json",
            **self.auth_header,
        )

        quote_obj = Quotation.objects.get(pk=quotation["id"])
        self.assertEqual(quote_obj.status, "rejected")

        # Create Revision v2
        v2_resp = self.client.post(
            reverse("quotation-version-list-create", kwargs={"quotation_id": quotation["id"]}),
            {"revision_notes": "Alternative budget proposal", "copy_from_current": True},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(v2_resp.status_code, status.HTTP_201_CREATED)
        v2_data = v2_resp.data["version"]

        # Quotation status is now Draft
        quote_obj.refresh_from_db()
        self.assertEqual(quote_obj.status, "draft")

        # Version 2 is editable and can transition to Sent
        send_resp = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation["id"]}),
            {"status": "sent"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(send_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(send_resp.data["data"]["status"], "sent")

    def test_revision_creation_from_draft_status_preserves_draft(self):
        """
        Creating a revision from a Draft quotation preserves Draft status,
        increments version number, supersedes old version, and keeps new version editable.
        """
        from apps.quotations.models import Quotation

        quotation = self._create_quotation(tax_rate="18.00")
        v1 = self._create_version(quotation["id"], discount="0.00")
        self.client.post(
            reverse("quotation-line-item-list-create", kwargs={"version_id": v1["id"]}),
            {"description": "Civil Work", "quantity": "10", "unit": "sqm", "rate": "500.00"},
            format="json",
            **self.auth_header,
        )

        quote_obj = Quotation.objects.get(pk=quotation["id"])
        self.assertEqual(quote_obj.status, "draft")

        # Create Revision v2
        v2_resp = self.client.post(
            reverse("quotation-version-list-create", kwargs={"quotation_id": quotation["id"]}),
            {"revision_notes": "Draft v2", "copy_from_current": True},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(v2_resp.status_code, status.HTTP_201_CREATED)
        v2_data = v2_resp.data["version"]
        self.assertEqual(v2_data["versionNumber"], 2)

        # Quotation status remains Draft
        quote_obj.refresh_from_db()
        self.assertEqual(quote_obj.status, "draft")

        # Old version is superseded, new version is current and unfrozen
        v1_obj = QuotationVersion.objects.get(pk=v1["id"])
        self.assertTrue(v1_obj.is_superseded)
        self.assertFalse(v1_obj.is_current)

        v2_obj = QuotationVersion.objects.get(pk=v2_data["id"])
        self.assertFalse(v2_obj.is_superseded)
        self.assertTrue(v2_obj.is_current)
        self.assertFalse(v2_obj.is_frozen)

    def test_quotation_soft_delete(self):
        """
        Quotation soft-delete sets is_deleted/deleted_at/deleted_by, records AuditAction.DELETE,
        excludes record from Quotation.objects and list_quotations,
        and repeated delete returns 404.
        """
        from apps.quotations.models import Quotation

        quotation = self._create_quotation()
        quote_id = quotation["id"]

        # Ensure quotation is active and visible in list
        list_resp = self.client.get(reverse("quotation-list-create"), **self.auth_header)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(any(q["id"] == quote_id for q in list_resp.data["data"]))

        # Soft delete the quotation
        del_resp = self.client.delete(
            reverse("quotation-detail", kwargs={"quotation_id": quote_id}),
            **self.auth_header,
        )
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(del_resp.data, {"success": True})

        # Excluded from active queries
        self.assertFalse(Quotation.objects.filter(pk=quote_id).exists())

        # Excluded from list endpoint
        list_after = self.client.get(reverse("quotation-list-create"), **self.auth_header)
        self.assertFalse(any(q["id"] == quote_id for q in list_after.data["data"]))

        # Exists in all_objects with soft delete flags
        quote_deleted = Quotation.all_objects.get(pk=quote_id)
        self.assertTrue(quote_deleted.is_deleted)
        self.assertIsNotNone(quote_deleted.deleted_at)
        self.assertEqual(quote_deleted.deleted_by, self.admin)

        # Audit log has AuditAction.DELETE
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="Quotation",
                entity_id=str(quote_id),
                action=AuditAction.DELETE,
            ).exists()
        )

        # Repeated delete returns 404
        repeat_del = self.client.delete(
            reverse("quotation-detail", kwargs={"quotation_id": quote_id}),
            **self.auth_header,
        )
        self.assertEqual(repeat_del.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(repeat_del.data["success"])

    def test_quotation_lifecycle_unauthenticated_requests_return_401(self):
        """Unauthenticated requests to deleted-list, restore, and permanent-delete endpoints return 401."""
        list_resp = self.client.get(reverse("quotation-deleted-list"))
        self.assertEqual(list_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        restore_resp = self.client.post(reverse("quotation-restore", kwargs={"quotation_id": 9999}))
        self.assertEqual(restore_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        perm_resp = self.client.delete(reverse("quotation-permanent-delete", kwargs={"quotation_id": 9999}))
        self.assertEqual(perm_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_quotation_lifecycle_non_admin_requests_return_403(self):
        """Non-admin requests to deleted-list, restore, and permanent-delete endpoints return 403."""
        regular_user = User.objects.create_user(
            email="regular_lifecycle_user@quotations.test",
            password="test-user-password-not-in-source",
        )
        reg_token = Token.objects.create(user=regular_user)
        reg_header = {"HTTP_AUTHORIZATION": f"Token {reg_token.key}"}

        list_resp = self.client.get(reverse("quotation-deleted-list"), **reg_header)
        self.assertEqual(list_resp.status_code, status.HTTP_403_FORBIDDEN)

        restore_resp = self.client.post(
            reverse("quotation-restore", kwargs={"quotation_id": 9999}),
            **reg_header,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_403_FORBIDDEN)

        perm_resp = self.client.delete(
            reverse("quotation-permanent-delete", kwargs={"quotation_id": 9999}),
            **reg_header,
        )
        self.assertEqual(perm_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_quotation_deleted_list_and_serializer_fields(self):
        """Deleted quotations endpoint lists soft-deleted records with isDeleted, deletedAt, deletedBy."""
        from apps.quotations.models import Quotation

        active_quote = self._create_quotation(title="Active Quotation")
        deleted_quote = self._create_quotation(title="Deleted Quotation")

        # Soft delete deleted_quote
        del_resp = self.client.delete(
            reverse("quotation-detail", kwargs={"quotation_id": deleted_quote["id"]}),
            **self.auth_header,
        )
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)

        # GET /api/quotations/deleted/
        list_resp = self.client.get(reverse("quotation-deleted-list"), **self.auth_header)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        deleted_ids = [q["id"] for q in list_resp.data["data"]]
        self.assertIn(deleted_quote["id"], deleted_ids)
        self.assertNotIn(active_quote["id"], deleted_ids)

        item = next(q for q in list_resp.data["data"] if q["id"] == deleted_quote["id"])
        self.assertTrue(item["isDeleted"])
        self.assertIsNotNone(item["deletedAt"])
        self.assertEqual(item["deletedBy"], self.admin.pk)

        # Query param validations
        bad_proj = self.client.get(f"{reverse('quotation-deleted-list')}?project_id=invalid", **self.auth_header)
        self.assertEqual(bad_proj.status_code, status.HTTP_400_BAD_REQUEST)

        bad_client = self.client.get(f"{reverse('quotation-deleted-list')}?client_id=invalid", **self.auth_header)
        self.assertEqual(bad_client.status_code, status.HTTP_400_BAD_REQUEST)

        # Filter by project_id
        filtered_proj = self.client.get(
            f"{reverse('quotation-deleted-list')}?project_id={self.project.pk}",
            **self.auth_header,
        )
        self.assertEqual(filtered_proj.status_code, status.HTTP_200_OK)
        self.assertTrue(any(q["id"] == deleted_quote["id"] for q in filtered_proj.data["data"]))

        filtered_other = self.client.get(
            f"{reverse('quotation-deleted-list')}?project_id={self.other_project.pk}",
            **self.auth_header,
        )
        self.assertEqual(filtered_other.status_code, status.HTTP_200_OK)
        self.assertFalse(any(q["id"] == deleted_quote["id"] for q in filtered_other.data["data"]))

    def test_quotation_restore_guards_and_success(self):
        """Test restore endpoint guards (404, already-active, project-deleted) and successful restore."""
        from apps.quotations.models import Quotation

        # 404 on non-existent
        resp_404 = self.client.post(reverse("quotation-restore", kwargs={"quotation_id": 99999}), **self.auth_header)
        self.assertEqual(resp_404.status_code, status.HTTP_404_NOT_FOUND)

        # 400 on already-active quotation
        quote = self._create_quotation(title="Restore Target")
        quote_id = quote["id"]
        active_restore = self.client.post(
            reverse("quotation-restore", kwargs={"quotation_id": quote_id}),
            **self.auth_header,
        )
        self.assertEqual(active_restore.status_code, status.HTTP_400_BAD_REQUEST)

        # Soft delete quotation
        self.client.delete(reverse("quotation-detail", kwargs={"quotation_id": quote_id}), **self.auth_header)

        # Soft delete parent project
        self.project.is_deleted = True
        self.project.save(update_fields=["is_deleted"])

        # Attempt restore while project is deleted -> 400
        proj_del_resp = self.client.post(
            reverse("quotation-restore", kwargs={"quotation_id": quote_id}),
            **self.auth_header,
        )
        self.assertEqual(proj_del_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("project is deleted", proj_del_resp.data["errors"]["non_field_errors"][0])

        # Restore project
        self.project.is_deleted = False
        self.project.save(update_fields=["is_deleted"])

        # Successful restore
        restore_resp = self.client.post(
            reverse("quotation-restore", kwargs={"quotation_id": quote_id}),
            **self.auth_header,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(restore_resp.data["success"])
        self.assertFalse(restore_resp.data["data"]["isDeleted"])
        self.assertIsNone(restore_resp.data["data"]["deletedAt"])
        self.assertIsNone(restore_resp.data["data"]["deletedBy"])

        # Reappears in Quotation.objects
        self.assertTrue(Quotation.objects.filter(pk=quote_id).exists())

        # Disappears from deleted list
        del_list = self.client.get(reverse("quotation-deleted-list"), **self.auth_header)
        self.assertFalse(any(q["id"] == quote_id for q in del_list.data["data"]))

        # Appears in active list
        active_list = self.client.get(reverse("quotation-list-create"), **self.auth_header)
        self.assertTrue(any(q["id"] == quote_id for q in active_list.data["data"]))

        # Audit log for restore
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="Quotation",
                entity_id=str(quote_id),
                action=AuditAction.UPDATE,
            ).exists()
        )

    def test_quotation_permanent_delete_guards(self):
        """Permanent delete rejects active quotations, approved quotations, and quotations with frozen versions."""
        from apps.quotations.models import Quotation

        # 404 on non-existent
        resp_404 = self.client.delete(
            reverse("quotation-permanent-delete", kwargs={"quotation_id": 99999}),
            **self.auth_header,
        )
        self.assertEqual(resp_404.status_code, status.HTTP_404_NOT_FOUND)

        # 400 on active quotation
        active_quote = self._create_quotation(title="Active Perm Delete Guard")
        active_resp = self.client.delete(
            reverse("quotation-permanent-delete", kwargs={"quotation_id": active_quote["id"]}),
            **self.auth_header,
        )
        self.assertEqual(active_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Cannot permanently delete an active quotation", active_resp.data["errors"]["non_field_errors"][0])

        # Approved quotation guard:
        # Create quote with manual line item so totals exist, then freeze & approve
        quote_data = self._create_quotation(title="Approved Perm Delete Guard", items=[{"description": "Item 1", "amount": "500.00"}])
        quote_obj = Quotation.all_objects.get(pk=quote_data["id"])
        # Update status directly to approved for test
        quote_obj.status = QuotationStatus.APPROVED
        quote_obj.is_deleted = True
        quote_obj.save(update_fields=["status", "is_deleted"])

        appr_resp = self.client.delete(
            reverse("quotation-permanent-delete", kwargs={"quotation_id": quote_obj.pk}),
            **self.auth_header,
        )
        self.assertEqual(appr_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Approved quotations cannot be permanently deleted", appr_resp.data["errors"]["non_field_errors"][0])

        # Frozen version guard:
        frozen_quote = self._create_quotation(title="Frozen Version Guard", items=[{"description": "Item 2", "amount": "700.00"}])
        v1 = frozen_quote["currentVersion"]
        freeze_resp = self.client.post(
            reverse("quotation-version-freeze", kwargs={"version_id": v1["id"]}),
            **self.auth_header,
        )
        self.assertEqual(freeze_resp.status_code, status.HTTP_200_OK)

        # Soft delete the quotation
        self.client.delete(
            reverse("quotation-detail", kwargs={"quotation_id": frozen_quote["id"]}),
            **self.auth_header,
        )

        # Attempt permanent delete -> 400
        frozen_del_resp = self.client.delete(
            reverse("quotation-permanent-delete", kwargs={"quotation_id": frozen_quote["id"]}),
            **self.auth_header,
        )
        self.assertEqual(frozen_del_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Quotations with frozen versions cannot be permanently deleted", frozen_del_resp.data["errors"]["non_field_errors"][0])

    def test_quotation_permanent_delete_success_and_audit_persistence(self):
        """Permanent delete cleanly deletes unfrozen draft quotation, versions, line items, and persists audit logs."""
        from apps.quotations.models import Quotation, QuotationLineItem, QuotationVersion

        quote_data = self._create_quotation(
            title="Clean Perm Delete",
            items=[{"description": "Line 1", "amount": "1200.00"}, {"description": "Line 2", "amount": "800.00"}],
        )
        quote_id = quote_data["id"]

        # Confirm versions and line items exist
        self.assertTrue(QuotationVersion.objects.filter(quotation_id=quote_id).exists())
        self.assertTrue(QuotationLineItem.objects.filter(version__quotation_id=quote_id).exists())

        # Soft delete first
        del_resp = self.client.delete(
            reverse("quotation-detail", kwargs={"quotation_id": quote_id}),
            **self.auth_header,
        )
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)

        # Permanent delete
        perm_resp = self.client.delete(
            reverse("quotation-permanent-delete", kwargs={"quotation_id": quote_id}),
            **self.auth_header,
        )
        self.assertEqual(perm_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(perm_resp.data, {"success": True})

        # Verify completely removed from database
        self.assertFalse(Quotation.all_objects.filter(pk=quote_id).exists())
        self.assertFalse(QuotationVersion.objects.filter(quotation_id=quote_id).exists())
        self.assertFalse(QuotationLineItem.objects.filter(version__quotation_id=quote_id).exists())

        # Verify audit logs persist with permanent_deleted flag
        delete_logs = AuditLog.objects.filter(
            entity_type="Quotation",
            entity_id=str(quote_id),
            action=AuditAction.DELETE,
        )
        latest_delete_log = delete_logs.order_by("-id").first()
        self.assertTrue(latest_delete_log.old_value.get("permanent_deleted"))

    def test_quotation_permanent_delete_cloudinary_pdf_cleanup(self):
        """Permanent delete cleans up remote Cloudinary PDF and aborts if remote deletion fails."""
        from apps.quotations.models import Quotation, QuotationVersion
        from integrations.cloudinary.service import CloudinaryDeleteError

        quote_data = self._create_quotation(
            title="Cloudinary PDF Cleanup Quote",
            items=[{"description": "Draft Line", "amount": "100.00"}],
        )
        quote_id = quote_data["id"]
        v1_id = quote_data["currentVersion"]["id"]

        # Set mock Cloudinary public ID on the unfrozen version
        version_obj = QuotationVersion.objects.get(pk=v1_id)
        version_obj.pdf_cloudinary_public_id = "quotations/project_1/draft-test-pdf"
        version_obj.save(update_fields=["pdf_cloudinary_public_id"])

        # Soft delete quotation
        self.client.delete(
            reverse("quotation-detail", kwargs={"quotation_id": quote_id}),
            **self.auth_header,
        )

        # When Cloudinary delete fails, permanent deletion is aborted and database record preserved
        with patch("apps.quotations.services.delete_file", side_effect=CloudinaryDeleteError("Remote delete timeout")):
            fail_resp = self.client.delete(
                reverse("quotation-permanent-delete", kwargs={"quotation_id": quote_id}),
                **self.auth_header,
            )
            self.assertEqual(fail_resp.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("Failed to delete remote PDF", fail_resp.data["errors"]["non_field_errors"][0])
            self.assertTrue(Quotation.all_objects.filter(pk=quote_id).exists())

        # When Cloudinary delete succeeds, permanent deletion completes
        with patch("apps.quotations.services.delete_file", return_value=True) as mock_del:
            succ_resp = self.client.delete(
                reverse("quotation-permanent-delete", kwargs={"quotation_id": quote_id}),
                **self.auth_header,
            )
            self.assertEqual(succ_resp.status_code, status.HTTP_200_OK)
            mock_del.assert_called_once_with(
                public_id="quotations/project_1/draft-test-pdf",
                resource_type="raw",
            )
            self.assertFalse(Quotation.all_objects.filter(pk=quote_id).exists())

    def test_quotation_lifecycle_dashboard_aggregation_isolation(self):
        """Soft-deleted and permanently deleted quotations do not leak into dashboard status counts or approval queue."""
        from apps.dashboard.business_alerts import get_business_alerts
        from apps.dashboard.selectors import _quotation_status_counts
        from apps.quotations.models import Quotation

        quote_data = self._create_quotation(title="Dashboard Isolation Quote")
        quote_id = quote_data["id"]

        # Set to SENT
        quote_obj = Quotation.objects.get(pk=quote_id)
        quote_obj.status = QuotationStatus.SENT
        quote_obj.save(update_fields=["status"])

        # Verify counted in dashboard active status counts
        counts = _quotation_status_counts(project_ids=[self.project.pk])
        self.assertGreaterEqual(counts[QuotationStatus.SENT], 1)

        # Soft delete
        self.client.delete(
            reverse("quotation-detail", kwargs={"quotation_id": quote_id}),
            **self.auth_header,
        )

        # Excluded from dashboard status counts
        counts_after = _quotation_status_counts(project_ids=[self.project.pk])
        self.assertEqual(counts_after[QuotationStatus.SENT], 0)

        # Excluded from business alerts / approval queue
        alerts = get_business_alerts(user=self.admin)
        alert_ids = [a["id"] for a in alerts]
        self.assertNotIn(f"quotation:{quote_id}", alert_ids)

        # Restore
        self.client.post(
            reverse("quotation-restore", kwargs={"quotation_id": quote_id}),
            **self.auth_header,
        )
        counts_restored = _quotation_status_counts(project_ids=[self.project.pk])
        self.assertGreaterEqual(counts_restored[QuotationStatus.SENT], 1)

    def test_quotation_permanent_delete_preserves_linked_boq_item(self):
        """Permanent delete removes quotation and line items while preserving linked source BOQItem."""
        from apps.boq.models import BOQItem
        from apps.quotations.models import Quotation, QuotationLineItem, QuotationVersion
        from apps.quotations.services import (
            add_boq_line_item,
            create_quotation,
            create_quotation_version,
            permanent_delete_quotation,
            soft_delete_quotation,
        )

        quotation = create_quotation(
            user=self.admin,
            project=self.project,
            title="BOQ Preservation Test Quote",
            tax_rate=Decimal("18.00"),
        )
        version = create_quotation_version(
            user=self.admin,
            quotation=quotation,
            revision_notes="v1 for boq test",
        )
        line_item = add_boq_line_item(
            user=self.admin,
            version=version,
            boq_item_id=self.boq_item.pk,
        )
        self.assertEqual(line_item.boq_item_id, self.boq_item.pk)

        # Confirm quotation, version, line item exist in database
        self.assertTrue(Quotation.objects.filter(pk=quotation.pk).exists())
        self.assertTrue(QuotationVersion.objects.filter(pk=version.pk).exists())
        self.assertTrue(QuotationLineItem.objects.filter(pk=line_item.pk).exists())

        # Soft-delete the quotation using the existing service
        soft_delete_quotation(user=self.admin, quotation=quotation)
        quotation.refresh_from_db()
        self.assertTrue(quotation.is_deleted)
        self.assertIsNotNone(quotation.deleted_at)
        self.assertEqual(quotation.deleted_by, self.admin)

        # Permanently delete the quotation using the existing service
        result = permanent_delete_quotation(user=self.admin, quotation_id=quotation.pk)
        self.assertTrue(result)

        # Assert quotation and its child records are deleted
        self.assertFalse(Quotation.all_objects.filter(pk=quotation.pk).exists())
        self.assertFalse(QuotationVersion.objects.filter(quotation_id=quotation.pk).exists())
        self.assertFalse(QuotationLineItem.objects.filter(version_id=version.pk).exists())

        # Assert original linked BOQItem still exists
        self.assertTrue(BOQItem.objects.filter(pk=self.boq_item.pk).exists())

        # Verify existing BOQ hierarchy/source records remain intact
        self.boq_item.refresh_from_db()
        self.assertEqual(self.boq_item.category.name, "Civil")
        self.assertEqual(self.boq_item.category.floor_area.name, "Ground Floor")
        self.assertEqual(self.boq_item.category.floor_area.boq.project_id, self.project.pk)
        self.assertEqual(self.boq_item.material_id, self.material.pk)
        self.assertEqual(self.boq_item.quantity, Decimal("10.00"))
        self.assertEqual(self.boq_item.rate, Decimal("100.00"))
        self.assertEqual(self.boq_item.unit, "bag")

    def test_quotation_permanent_delete_multiple_cloudinary_assets(self):
        """Permanent delete cleans up multiple remote Cloudinary PDF assets and preserves records if any asset fails."""
        from apps.quotations.models import Quotation, QuotationLineItem, QuotationVersion
        from integrations.cloudinary.service import CloudinaryDeleteError

        # Create draft quotation with initial line item (creates v1)
        quote_data = self._create_quotation(
            title="Multi Asset Cloudinary Quote",
            items=[{"description": "Line Item 1", "amount": "300.00"}],
        )
        quote_id = quote_data["id"]
        v1_id = quote_data["currentVersion"]["id"]

        # Create a second version (v2) on the same draft quotation
        v2_data = self._create_version(quote_id, revision_notes="Draft v2 notes")
        v2_id = v2_data["id"]

        v1 = QuotationVersion.objects.get(pk=v1_id)
        v2 = QuotationVersion.objects.get(pk=v2_id)

        # Verify neither version is frozen so quotation remains eligible for permanent deletion
        self.assertFalse(v1.is_frozen)
        self.assertFalse(v2.is_frozen)

        # Assign two distinct Cloudinary public IDs
        v1_public_id = f"quotations/project_{self.project.pk}/quote-{quote_id}-v1-test"
        v2_public_id = f"quotations/project_{self.project.pk}/quote-{quote_id}-v2-test"
        v1.pdf_cloudinary_public_id = v1_public_id
        v1.pdf_resource_type = "raw"
        v1.save(update_fields=["pdf_cloudinary_public_id", "pdf_resource_type"])

        v2.pdf_cloudinary_public_id = v2_public_id
        v2.pdf_resource_type = "raw"
        v2.save(update_fields=["pdf_cloudinary_public_id", "pdf_resource_type"])

        # Soft delete the quotation
        del_resp = self.client.delete(
            reverse("quotation-detail", kwargs={"quotation_id": quote_id}),
            **self.auth_header,
        )
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)

        # 1. When cleanup fails for one asset, verify DB records remain intact and error is returned
        def fail_on_second_asset(public_id, resource_type="raw"):
            if public_id == v2_public_id:
                raise CloudinaryDeleteError("Remote delete failure on v2 asset")
            return True

        with patch("apps.quotations.services.delete_file", side_effect=fail_on_second_asset):
            fail_resp = self.client.delete(
                reverse("quotation-permanent-delete", kwargs={"quotation_id": quote_id}),
                **self.auth_header,
            )
            self.assertEqual(fail_resp.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("Failed to delete remote PDF", fail_resp.data["errors"]["non_field_errors"][0])
            # Database records remain intact
            self.assertTrue(Quotation.all_objects.filter(pk=quote_id).exists())
            self.assertTrue(QuotationVersion.objects.filter(pk=v1_id).exists())
            self.assertTrue(QuotationVersion.objects.filter(pk=v2_id).exists())

        # 2. When cleanup succeeds for all assets, verify both assets are cleaned up and DB records deleted
        with patch("apps.quotations.services.delete_file", return_value=True) as mock_delete:
            succ_resp = self.client.delete(
                reverse("quotation-permanent-delete", kwargs={"quotation_id": quote_id}),
                **self.auth_header,
            )
            self.assertEqual(succ_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(succ_resp.data, {"success": True})

            # Verify cleanup attempted to delete both distinct assets
            self.assertEqual(mock_delete.call_count, 2)
            called_public_ids = {call.kwargs.get("public_id") for call in mock_delete.call_args_list}
            self.assertEqual(called_public_ids, {v1_public_id, v2_public_id})

            # Verify all database records are permanently deleted
            self.assertFalse(Quotation.all_objects.filter(pk=quote_id).exists())
            self.assertFalse(QuotationVersion.objects.filter(quotation_id=quote_id).exists())
            self.assertFalse(QuotationLineItem.objects.filter(version__quotation_id=quote_id).exists())


class QuotationAdminPermissionMatrixTests(APITestCase):
    """M5 Category B HTTP Admin permission matrix tests across all Quotation endpoints."""

    def setUp(self):
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: unmocked Cloudinary call!"),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.founder = User.objects.create_superuser(
            email="founder.quot.m5@quotations.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_empty = User.objects.create_superuser(
            email="empty.quot.m5@quotations.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.admin_view = User.objects.create_superuser(
            email="view.quot.m5@quotations.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"quotations.view": True},
        )
        self.admin_create = User.objects.create_superuser(
            email="create.quot.m5@quotations.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"quotations.create": True},
        )
        self.admin_update = User.objects.create_superuser(
            email="update.quot.m5@quotations.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"quotations.update": True},
        )
        self.admin_delete = User.objects.create_superuser(
            email="delete.quot.m5@quotations.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"quotations.delete": True},
        )
        self.admin_restore = User.objects.create_superuser(
            email="restore.quot.m5@quotations.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"quotations.restore": True},
        )
        self.admin_freeze = User.objects.create_superuser(
            email="freeze.quot.m5@quotations.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"quotations.freeze": True},
        )
        self.admin_pdf = User.objects.create_superuser(
            email="pdf.quot.m5@quotations.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"quotations.generate_pdf": True},
        )
        self.admin_unrelated = User.objects.create_superuser(
            email="boqview.quot.m5@quotations.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"boq.view": True},
        )
        self.client_record = create_client(user=self.founder, validated_data={"name": "Quot M5 Client"}, request=None)
        self.client_user = User.objects.create_user(
            email="client.quot.m5@quotations.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
        )
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.client_record, "name": "Quot M5 Project", "status": ProjectStatus.PLANNING},
            request=None,
        )

        # BOQ fixture for boq_item_ids creation path
        mcat = create_material_category(user=self.founder, name="Quot M5 MatCat", request=None)
        msub = create_subcategory(user=self.founder, category=mcat, name="Quot M5 MatSub", request=None)
        mat = create_material(
            user=self.founder,
            validated_data={"subcategory": msub, "name": "Teak Wood", "unit": "sqft", "rate": Decimal("800.00")},
            request=None,
        )
        boq = create_boq(user=self.founder, project=self.project, request=None)
        floor = create_floor_area(user=self.founder, boq=boq, name="Main", request=None)
        bcat = create_category(user=self.founder, floor_area=floor, name="Woodwork", request=None)
        self.boq_item = create_boq_item(
            user=self.founder,
            category=bcat,
            material=mat,
            quantity=Decimal("10.00"),
            unit="sqft",
            rate=Decimal("800.00"),
            request=None,
        )

        self.quotation = create_quotation(
            user=self.founder,
            project=self.project,
            title="Primary Quote",
            request=None,
        )
        self.version = create_quotation_version(
            user=self.founder,
            quotation=self.quotation,
            revision_notes="v1",
            discount=Decimal("0.00"),
            request=None,
        )
        self.line_item = add_manual_line_item(
            user=self.founder,
            version=self.version,
            description="Custom Wardrobe",
            quantity=Decimal("2.00"),
            unit="nos",
            rate=Decimal("15000.00"),
            request=None,
        )
        self.deleted_quotation = create_quotation(
            user=self.founder,
            project=self.project,
            title="Deleted Quote",
            request=None,
        )
        soft_delete_quotation(user=self.founder, quotation=self.deleted_quotation, request=None)

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    @patch("apps.quotations.services.upload_pdf_buffer", return_value=MOCK_PDF_UPLOAD)
    @patch("apps.quotations.services.generate_quotation_pdf", return_value=b"%PDF-1.4 m5")
    def test_quotation_lifecycle_freeze_and_pdf_matrix(self, mock_pdf, _mock_upload):
        list_url = reverse("quotation-list-create")
        deleted_url = reverse("quotation-deleted-list")
        detail_url = reverse("quotation-detail", kwargs={"quotation_id": self.quotation.pk})
        restore_url = reverse("quotation-restore", kwargs={"quotation_id": self.deleted_quotation.pk})
        perm_url = reverse("quotation-permanent-delete", kwargs={"quotation_id": self.deleted_quotation.pk})
        ver_list_url = reverse("quotation-version-list-create", kwargs={"quotation_id": self.quotation.pk})
        ver_detail_url = reverse("quotation-version-detail", kwargs={"version_id": self.version.pk})
        freeze_url = reverse("quotation-version-freeze", kwargs={"version_id": self.version.pk})
        pdf_url = reverse("quotation-version-generate-pdf", kwargs={"version_id": self.version.pk})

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
            ("get", ver_list_url),
            ("post", ver_list_url),
            ("get", ver_detail_url),
            ("patch", ver_detail_url),
            ("post", freeze_url),
            ("post", pdf_url),
        ):
            self.assertEqual(getattr(self.client, method)(url).status_code, status.HTTP_401_UNAUTHORIZED)

        # GET list/detail/versions: quotations.view succeeds; other single-perms/empty/client -> 403
        for url in (list_url, detail_url, ver_list_url, ver_detail_url):
            self.assertEqual(self.client.get(url, **self._auth(self.admin_view)).status_code, status.HTTP_200_OK)
            for denied in (
                self.admin_empty,
                self.admin_create,
                self.admin_update,
                self.admin_delete,
                self.admin_freeze,
                self.admin_pdf,
                self.admin_unrelated,
                self.client_user,
            ):
                self.assertEqual(self.client.get(url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # POST create manual + boq_item_ids: quotations.create only (without freeze/boq.view); others -> 403
        manual_payload = {"project_id": self.project.pk, "title": "Manual Quote M5"}
        boq_payload = {
            "project_id": self.project.pk,
            "title": "BOQ AutoFreeze Quote M5",
            "tax_rate": "18.00",
            "discount": "0.00",
            "boq_item_ids": [self.boq_item.pk],
        }
        for denied in (self.admin_empty, self.admin_view, self.admin_update, self.admin_freeze, self.admin_unrelated, self.client_user):
            self.assertEqual(self.client.post(list_url, manual_payload, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        res_manual = self.client.post(list_url, manual_payload, format="json", **self._auth(self.admin_create))
        self.assertEqual(res_manual.status_code, status.HTTP_201_CREATED)
        res_boq = self.client.post(list_url, boq_payload, format="json", **self._auth(self.admin_create))
        self.assertEqual(res_boq.status_code, status.HTTP_201_CREATED)

        # PATCH quotation detail (metadata + status transition): quotations.update only
        for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_delete, self.admin_freeze, self.client_user):
            self.assertEqual(self.client.patch(detail_url, {"title": "Denied"}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.patch(detail_url, {"title": "Updated Quote M5"}, format="json", **self._auth(self.admin_update)).status_code, status.HTTP_200_OK)

        # GET /api/quotations/deleted/: OR-rule (restore OR delete)
        self.assertEqual(self.client.get(deleted_url, **self._auth(self.admin_restore)).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(deleted_url, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)
        for denied in (self.admin_empty, self.admin_view, self.admin_create, self.client_user):
            self.assertEqual(self.client.get(deleted_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # DELETE & RESTORE on manual quote
        m_id = res_manual.data["data"]["id"]
        m_detail_url = reverse("quotation-detail", kwargs={"quotation_id": m_id})
        m_restore_url = reverse("quotation-restore", kwargs={"quotation_id": m_id})
        for denied in (self.admin_empty, self.admin_view, self.admin_update, self.admin_restore, self.client_user):
            self.assertEqual(self.client.delete(m_detail_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(m_detail_url, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)
        for denied in (self.admin_empty, self.admin_view, self.admin_delete, self.client_user):
            self.assertEqual(self.client.post(m_restore_url, {}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(m_restore_url, {}, format="json", **self._auth(self.admin_restore)).status_code, status.HTTP_200_OK)

        # Permanent delete Founder-only
        for denied in (self.admin_empty, self.admin_delete, self.admin_restore, self.client_user):
            self.assertEqual(self.client.delete(perm_url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(perm_url, **self._auth(self.founder)).status_code, status.HTTP_200_OK)

        # Version create (quotations.create) & patch (quotations.update)
        for denied in (self.admin_empty, self.admin_view, self.admin_update, self.admin_freeze, self.client_user):
            self.assertEqual(self.client.post(ver_list_url, {"revision_notes": "Denied"}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        res_v_create = self.client.post(
            ver_list_url,
            {"revision_notes": "v2 draft", "discount": "0.00", "copy_from_current": True},
            format="json",
            **self._auth(self.admin_create),
        )
        self.assertEqual(res_v_create.status_code, status.HTTP_201_CREATED)
        v2_id = res_v_create.data["version"]["id"]
        v2_detail_url = reverse("quotation-version-detail", kwargs={"version_id": v2_id})
        for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_freeze, self.client_user):
            self.assertEqual(self.client.patch(v2_detail_url, {"discount": "200.00"}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.patch(v2_detail_url, {"discount": "200.00"}, format="json", **self._auth(self.admin_update)).status_code, status.HTTP_200_OK)

        # Freeze: quotations.freeze only
        v2_freeze_url = reverse("quotation-version-freeze", kwargs={"version_id": v2_id})
        for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_update, self.admin_pdf, self.client_user):
            self.assertEqual(self.client.post(v2_freeze_url, {}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(v2_freeze_url, {}, format="json", **self._auth(self.admin_freeze)).status_code, status.HTTP_200_OK)

        # Generate PDF: quotations.generate_pdf only (PDF builder not invoked when denied)
        v2_pdf_url = reverse("quotation-version-generate-pdf", kwargs={"version_id": v2_id})
        for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_update, self.admin_freeze, self.client_user):
            self.assertEqual(self.client.post(v2_pdf_url, {}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        mock_pdf.assert_not_called()
        self.assertEqual(self.client.post(v2_pdf_url, {}, format="json", **self._auth(self.admin_pdf)).status_code, status.HTTP_200_OK)
        mock_pdf.assert_called_once()

    def test_quotation_line_items_nested_and_direct_routes_matrix(self):
        li_list_url = reverse("quotation-line-item-list-create", kwargs={"version_id": self.version.pk})
        li_nested_url = reverse(
            "quotation-line-item-detail",
            kwargs={"version_id": self.version.pk, "line_item_id": self.line_item.pk},
        )
        li_direct_url = reverse("quotation-line-item-direct-detail", kwargs={"line_item_id": self.line_item.pk})

        # Unauthenticated
        for method, url in (
            ("get", li_list_url),
            ("post", li_list_url),
            ("get", li_nested_url),
            ("patch", li_nested_url),
            ("put", li_nested_url),
            ("delete", li_nested_url),
            ("get", li_direct_url),
            ("patch", li_direct_url),
            ("put", li_direct_url),
            ("delete", li_direct_url),
        ):
            self.assertEqual(getattr(self.client, method)(url).status_code, status.HTTP_401_UNAUTHORIZED)

        # GET list/nested/direct: quotations.view
        for url in (li_list_url, li_nested_url, li_direct_url):
            self.assertEqual(self.client.get(url, **self._auth(self.admin_view)).status_code, status.HTTP_200_OK)
            for denied in (self.admin_empty, self.admin_create, self.admin_update, self.admin_delete, self.client_user):
                self.assertEqual(self.client.get(url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # POST line item: quotations.create
        li_payload = {"description": "TV Unit", "quantity": "1.00", "unit": "nos", "rate": "12000.00"}
        for denied in (self.admin_empty, self.admin_view, self.admin_update, self.admin_delete, self.client_user):
            self.assertEqual(self.client.post(li_list_url, li_payload, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        created = self.client.post(li_list_url, li_payload, format="json", **self._auth(self.admin_create))
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        li2_id = created.data["line_item"]["id"]

        # PATCH & PUT on nested and direct detail: quotations.update
        li2_nested = reverse("quotation-line-item-detail", kwargs={"version_id": self.version.pk, "line_item_id": li2_id})
        li2_direct = reverse("quotation-line-item-direct-detail", kwargs={"line_item_id": li2_id})
        for url in (li2_nested, li2_direct):
            for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_delete, self.client_user):
                self.assertEqual(self.client.patch(url, {"rate": "12500.00"}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
                self.assertEqual(self.client.put(url, {"rate": "12500.00"}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.patch(li2_nested, {"rate": "13000.00"}, format="json", **self._auth(self.admin_update)).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.put(li2_direct, {"rate": "14000.00"}, format="json", **self._auth(self.admin_update)).status_code, status.HTTP_200_OK)

        # DELETE on nested and direct detail: quotations.delete
        for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_update, self.client_user):
            self.assertEqual(self.client.delete(li2_nested, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(li2_nested, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(li_direct_url, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)


class QuotationLifecycleL2RegressionTests(APITestCase):
    """L2 regression coverage for deleted-parent quotation isolation across versions and line items."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="l2-founder@quotations.test",
            password="test-l2-password",
            role=UserRole.FOUNDER,
        )
        self.admin_view = User.objects.create_superuser(
            email="l2-admin-view@quotations.test",
            password="test-l2-password",
            role=UserRole.ADMIN,
            restrictions={"quotations.view": True},
        )
        self.admin_update = User.objects.create_superuser(
            email="l2-admin-update@quotations.test",
            password="test-l2-password",
            role=UserRole.ADMIN,
            restrictions={"quotations.update": True},
        )

        self.client_record = create_client(
            user=self.founder,
            validated_data={"name": "L2 Client"},
            request=None,
        )
        self.client_user = User.objects.create_user(
            email="l2-client@quotations.test",
            password="test-l2-password",
            role=UserRole.CLIENT,
            client=self.client_record,
        )

        self.founder_token = Token.objects.create(user=self.founder)
        self.admin_view_token = Token.objects.create(user=self.admin_view)
        self.admin_update_token = Token.objects.create(user=self.admin_update)
        self.client_token = Token.objects.create(user=self.client_user)

        self.project = create_project(
            user=self.founder,
            validated_data={
                "client": self.client_record,
                "name": "L2 Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )

        mat_cat = create_material_category(user=self.founder, name="L2 Mat Cat")
        mat_sub = create_subcategory(user=self.founder, category=mat_cat, name="L2 Mat Sub")
        self.material = create_material(
            user=self.founder,
            validated_data={
                "subcategory": mat_sub,
                "name": "L2 Marble",
                "unit": "sqft",
                "rate": Decimal("250.00"),
            },
        )
        self.boq = create_boq(user=self.founder, project=self.project)
        self.floor = create_floor_area(user=self.founder, boq=self.boq, name="L2 Floor")
        self.category = create_category(user=self.founder, floor_area=self.floor, name="L2 Category")
        self.boq_item = create_boq_item(
            user=self.founder,
            category=self.category,
            material=self.material,
            quantity=Decimal("10.00"),
            unit="sqft",
            rate=Decimal("250.00"),
        )

        self.quotation = create_quotation(
            user=self.founder,
            project=self.project,
            title="L2 Quotation",
            tax_rate=Decimal("18.00"),
        )
        # v1 (frozen and superseded) + v2 (current editable draft)
        self.v1 = create_quotation_version(
            user=self.founder,
            quotation=self.quotation,
            revision_notes="v1 baseline",
        )
        self.v1_item = add_manual_line_item(
            user=self.founder,
            version=self.v1,
            description="V1 Flooring",
            quantity=Decimal("10.00"),
            unit="sqft",
            rate=Decimal("200.00"),
        )
        freeze_quotation_version(user=self.founder, version=self.v1)

        self.v2 = create_quotation_version(
            user=self.founder,
            quotation=self.quotation,
            revision_notes="v2 active",
            copy_from_current=True,
        )
        self.v2_item = self.v2.line_items.first()

    def _auth(self, token):
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_versions_and_line_items_accessible_when_quotation_active(self):
        # Active quotation returns its versions and line items
        ver_list_url = reverse("quotation-version-list-create", kwargs={"quotation_id": self.quotation.pk})
        ver_detail_url = reverse("quotation-version-detail", kwargs={"version_id": self.v2.pk})
        li_list_url = reverse("quotation-line-item-list-create", kwargs={"version_id": self.v2.pk})
        li_nested_url = reverse(
            "quotation-line-item-detail",
            kwargs={"version_id": self.v2.pk, "line_item_id": self.v2_item.pk},
        )
        li_direct_url = reverse("quotation-line-item-direct-detail", kwargs={"line_item_id": self.v2_item.pk})

        ver_list_resp = self.client.get(ver_list_url, **self._auth(self.admin_view_token))
        self.assertEqual(ver_list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual([v["id"] for v in ver_list_resp.data["versions"]], [self.v1.pk, self.v2.pk])

        self.assertEqual(self.client.get(ver_detail_url, **self._auth(self.admin_view_token)).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(li_list_url, **self._auth(self.admin_view_token)).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(li_nested_url, **self._auth(self.admin_view_token)).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(li_direct_url, **self._auth(self.admin_view_token)).status_code, status.HTTP_200_OK)

        # Client isolation remains 403
        for url in (ver_list_url, ver_detail_url, li_list_url, li_nested_url, li_direct_url):
            self.assertEqual(self.client.get(url, **self._auth(self.client_token)).status_code, status.HTTP_403_FORBIDDEN)

    @patch("apps.quotations.services.upload_pdf_buffer")
    @patch("apps.quotations.services.generate_quotation_pdf")
    def test_deleted_parent_quotation_hides_versions_and_line_items_and_blocks_http_mutations(
        self,
        mock_pdf,
        mock_upload,
    ):
        from apps.quotations.selectors import (
            get_current_quotation_version,
            get_line_item,
            get_quotation_version,
            list_line_items,
            list_quotation_versions,
        )

        # Freeze a copy or also test frozen version route while quotation is soft-deleted
        v1_pdf_url = reverse("quotation-version-generate-pdf", kwargs={"version_id": self.v1.pk})
        v2_freeze_url = reverse("quotation-version-freeze", kwargs={"version_id": self.v2.pk})

        soft_delete_quotation(user=self.founder, quotation=self.quotation)

        # Selectors return empty / None for soft-deleted quotation's children
        self.assertEqual(list_quotation_versions(quotation_id=self.quotation.pk, user=self.founder).count(), 0)
        self.assertIsNone(get_quotation_version(self.v1.pk, user=self.founder))
        self.assertIsNone(get_quotation_version(self.v2.pk, user=self.founder))
        self.assertIsNone(get_current_quotation_version(self.quotation.pk, user=self.founder))
        self.assertEqual(list_line_items(version_id=self.v2.pk, user=self.founder).count(), 0)
        self.assertIsNone(get_line_item(self.v2_item.pk, version_id=self.v2.pk, user=self.founder))
        self.assertIsNone(get_line_item(self.v2_item.pk, user=self.founder))

        # HTTP version list / create / detail / freeze / generate-pdf -> 404
        ver_list_url = reverse("quotation-version-list-create", kwargs={"quotation_id": self.quotation.pk})
        ver_detail_url = reverse("quotation-version-detail", kwargs={"version_id": self.v2.pk})

        self.assertEqual(self.client.get(ver_list_url, **self._auth(self.founder_token)).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.post(ver_list_url, {"revision_notes": "Blocked"}, format="json", **self._auth(self.founder_token)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(self.client.get(ver_detail_url, **self._auth(self.founder_token)).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.patch(ver_detail_url, {"discount": "10.00"}, format="json", **self._auth(self.founder_token)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(self.client.post(v2_freeze_url, {}, format="json", **self._auth(self.founder_token)).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.post(v1_pdf_url, {}, format="json", **self._auth(self.founder_token)).status_code, status.HTTP_404_NOT_FOUND)
        mock_pdf.assert_not_called()
        mock_upload.assert_not_called()

        # HTTP nested line-item list/create and nested & direct detail -> 404
        li_list_url = reverse("quotation-line-item-list-create", kwargs={"version_id": self.v2.pk})
        li_nested_url = reverse(
            "quotation-line-item-detail",
            kwargs={"version_id": self.v2.pk, "line_item_id": self.v2_item.pk},
        )
        li_direct_url = reverse("quotation-line-item-direct-detail", kwargs={"line_item_id": self.v2_item.pk})

        self.assertEqual(self.client.get(li_list_url, **self._auth(self.founder_token)).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.post(
                li_list_url,
                {"description": "Blocked item", "quantity": "1", "unit": "nos", "rate": "100.00"},
                format="json",
                **self._auth(self.founder_token),
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        for url in (li_nested_url, li_direct_url):
            self.assertEqual(self.client.get(url, **self._auth(self.founder_token)).status_code, status.HTTP_404_NOT_FOUND)
            self.assertEqual(
                self.client.patch(url, {"rate": "999.00"}, format="json", **self._auth(self.founder_token)).status_code,
                status.HTTP_404_NOT_FOUND,
            )
            self.assertEqual(
                self.client.put(url, {"rate": "999.00"}, format="json", **self._auth(self.founder_token)).status_code,
                status.HTTP_404_NOT_FOUND,
            )
            self.assertEqual(self.client.delete(url, **self._auth(self.founder_token)).status_code, status.HTTP_404_NOT_FOUND)

        # Admin permissions & Client isolation still return 403 before parent lookup on protected views
        self.assertEqual(
            self.client.patch(ver_detail_url, {"discount": "10.00"}, format="json", **self._auth(self.admin_view_token)).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(li_direct_url, **self._auth(self.admin_update_token)).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(self.client.get(li_direct_url, **self._auth(self.client_token)).status_code, status.HTTP_403_FORBIDDEN)

        # Historical DB records remain untouched while quotation is soft-deleted
        self.assertTrue(QuotationVersion.objects.filter(pk=self.v1.pk, is_frozen=True, is_superseded=True).exists())
        self.assertTrue(QuotationVersion.objects.filter(pk=self.v2.pk, is_current=True).exists())
        self.assertTrue(QuotationLineItem.objects.filter(pk=self.v2_item.pk, rate=Decimal("200.00")).exists())

    @patch("apps.quotations.services.upload_pdf_buffer")
    @patch("apps.quotations.services.generate_quotation_pdf")
    def test_direct_service_calls_fail_closed_when_parent_quotation_soft_deleted(self, mock_pdf, mock_upload):
        from rest_framework.exceptions import PermissionDenied

        from apps.quotations.services import (
            QuotationNotFoundError,
            add_boq_line_item,
            add_boq_line_items,
            delete_line_item,
            update_line_item,
            update_quotation,
            update_quotation_status,
            update_quotation_version,
            update_quotation_version_discount,
        )

        # Capture stale in-memory references BEFORE soft-deleting parent quotation
        stale_v1 = QuotationVersion.objects.select_related("quotation").get(pk=self.v1.pk)
        stale_v2 = QuotationVersion.objects.select_related("quotation").get(pk=self.v2.pk)
        stale_item = QuotationLineItem.objects.select_related("version", "version__quotation").get(pk=self.v2_item.pk)

        soft_delete_quotation(user=self.founder, quotation=self.quotation)
        audit_before = AuditLog.objects.count()
        version_count_before = QuotationVersion.objects.filter(quotation_id=self.quotation.pk).count()
        item_count_before = QuotationLineItem.objects.filter(version_id=self.v2.pk).count()

        # Client / unauthorized admin still get PermissionDenied before parent lifecycle check
        with self.assertRaises(PermissionDenied):
            update_line_item(user=self.client_user, line_item=stale_item, validated_data={"rate": Decimal("300.00")})
        with self.assertRaises(PermissionDenied):
            freeze_quotation_version(user=self.admin_view, version=stale_v2)

        audit_after_perm_denials = AuditLog.objects.count()

        # Authorized callers attempting direct service mutations against deleted quotation or its children raise QuotationNotFoundError
        for service_call in (
            lambda: update_quotation(user=self.founder, quotation=self.quotation, validated_data={"title": "Edited"}),
            lambda: update_quotation(user=self.founder, quotation=self.quotation, validated_data={}),
            lambda: update_quotation_status(user=self.founder, quotation=self.quotation, status=QuotationStatus.SENT),
            lambda: create_quotation_version(user=self.founder, quotation=self.quotation, revision_notes="v3"),
            lambda: update_quotation_version(user=self.founder, version=stale_v2, validated_data={"discount": Decimal("10.00")}),
            lambda: update_quotation_version(user=self.founder, version=stale_v2, validated_data={}),
            lambda: update_quotation_version_discount(user=self.founder, version=stale_v2, discount=Decimal("10.00")),
            lambda: add_manual_line_item(
                user=self.founder,
                version=stale_v2,
                description="Blocked",
                quantity=Decimal("1.00"),
                unit="nos",
                rate=Decimal("100.00"),
            ),
            lambda: add_boq_line_item(user=self.founder, version=stale_v2, boq_item_id=self.boq_item.pk),
            lambda: add_boq_line_items(user=self.founder, version=stale_v2, boq_item_ids=[self.boq_item.pk]),
            lambda: update_line_item(user=self.founder, line_item=stale_item, validated_data={"rate": Decimal("999.00")}),
            lambda: delete_line_item(user=self.founder, line_item=stale_item),
            lambda: freeze_quotation_version(user=self.founder, version=stale_v2),
            lambda: generate_quotation_version_pdf(user=self.founder, version=stale_v1),
        ):
            with self.assertRaises(QuotationNotFoundError):
                service_call()

        mock_pdf.assert_not_called()
        mock_upload.assert_not_called()
        self.assertEqual(QuotationVersion.objects.filter(quotation_id=self.quotation.pk).count(), version_count_before)
        self.assertEqual(QuotationLineItem.objects.filter(version_id=self.v2.pk).count(), item_count_before)
        # Only ACCESS_DENIED entries from client/admin_view checks above may exist; no business mutations logged
        self.assertEqual(
            AuditLog.objects.filter(id__gt=audit_after_perm_denials).count(),
            0,
        )
        self.assertGreaterEqual(audit_after_perm_denials, audit_before)

    def test_restore_quotation_restores_child_accessibility_and_preserves_frozen_immutability(self):
        from apps.quotations.services import restore_quotation

        soft_delete_quotation(user=self.founder, quotation=self.quotation)

        restored = restore_quotation(user=self.founder, quotation_id=self.quotation.pk)
        self.assertFalse(restored.is_deleted)

        # Version list, detail, and line items are accessible again after restore
        ver_list_resp = self.client.get(
            reverse("quotation-version-list-create", kwargs={"quotation_id": self.quotation.pk}),
            **self._auth(self.founder_token),
        )
        self.assertEqual(ver_list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(ver_list_resp.data["versions"]), 2)

        li_direct_resp = self.client.get(
            reverse("quotation-line-item-direct-detail", kwargs={"line_item_id": self.v2_item.pk}),
            **self._auth(self.founder_token),
        )
        self.assertEqual(li_direct_resp.status_code, status.HTTP_200_OK)

        # Historical frozen & superseded v1 remains immutable after restore (HTTP 400)
        v1_patch = self.client.patch(
            reverse("quotation-version-detail", kwargs={"version_id": self.v1.pk}),
            {"discount": "5.00"},
            format="json",
            **self._auth(self.founder_token),
        )
        self.assertEqual(v1_patch.status_code, status.HTTP_400_BAD_REQUEST)

        # Current draft v2 remains editable after restore (HTTP 200)
        v2_patch = self.client.patch(
            reverse("quotation-version-detail", kwargs={"version_id": self.v2.pk}),
            {"discount": "25.00"},
            format="json",
            **self._auth(self.founder_token),
        )
        self.assertEqual(v2_patch.status_code, status.HTTP_200_OK)

        # Freeze v2 and verify frozen immutability holds post-restore
        self.assertEqual(
            self.client.post(
                reverse("quotation-version-freeze", kwargs={"version_id": self.v2.pk}),
                {},
                format="json",
                **self._auth(self.founder_token),
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.patch(
                reverse("quotation-line-item-direct-detail", kwargs={"line_item_id": self.v2_item.pk}),
                {"rate": "300.00"},
                format="json",
                **self._auth(self.founder_token),
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )


class QuotationAtomicityAndFreezeL7M1Tests(APITestCase):
    """
    L7-M1 regression tests covering quotation transaction atomicity, tax_rate rollback,
    PDF failure compensation, and DB-backed frozen/superseded version immutability.
    """

    def setUp(self):
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: unmocked Cloudinary call!"),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.founder = User.objects.create_superuser(
            email="founder.quot.l7m1@quotations.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.crm_client = create_client(user=self.founder, validated_data={"name": "Quot L7 Client"}, request=None)
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Quot L7 Project", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        self.mat_cat = create_material_category(user=self.founder, name="Wood L7")
        self.mat_sub = create_subcategory(user=self.founder, category=self.mat_cat, name="Plywood L7")
        self.material = create_material(
            user=self.founder,
            validated_data={"subcategory": self.mat_sub, "name": "Marine Ply", "unit": "sheet", "rate": Decimal("500.00")},
        )
        self.boq = create_boq(user=self.founder, project=self.project)
        self.floor = create_floor_area(user=self.founder, boq=self.boq, name="Floor 1")
        self.cat = create_category(user=self.founder, floor_area=self.floor, name="Kitchen")
        self.boq_item = create_boq_item(
            user=self.founder,
            category=self.cat,
            material=self.material,
            quantity=Decimal("2.00"),
            unit="sheet",
            rate=Decimal("500.00"),
        )
        self.quotation = create_quotation(
            user=self.founder,
            project=self.project,
            title="L7 Test Quote",
            tax_rate=Decimal("10.00"),
            request=None,
        )
        self.version = create_quotation_version(
            user=self.founder,
            quotation=self.quotation,
            revision_notes="v1",
            discount=Decimal("0.00"),
            request=None,
        )
        self.line_item = add_manual_line_item(
            user=self.founder,
            version=self.version,
            description="Initial Manual Item",
            quantity=Decimal("1.00"),
            unit="nos",
            rate=Decimal("1000.00"),
            request=None,
        )

    def test_soft_delete_quotation_rolls_back_on_audit_failure(self):
        audit_before = AuditLog.objects.count()
        with patch("apps.quotations.services.log_delete", side_effect=RuntimeError("delete audit failed")):
            with self.assertRaises(RuntimeError):
                soft_delete_quotation(user=self.founder, quotation=self.quotation)

        self.quotation.refresh_from_db()
        self.assertFalse(self.quotation.is_deleted)
        self.assertIsNone(self.quotation.deleted_at)
        self.assertIsNone(self.quotation.deleted_by)
        self.assertEqual(AuditLog.objects.count(), audit_before)

    def test_line_item_creation_rolls_back_on_audit_or_recalc_failure(self):
        from apps.quotations.services import add_boq_line_item

        items_before = QuotationLineItem.objects.filter(version=self.version).count()
        audit_before = AuditLog.objects.count()
        self.version.refresh_from_db()
        subtotal_before = self.version.subtotal

        # 1. Audit failure rolls back manual line item + totals
        with patch("apps.quotations.services.log_create", side_effect=RuntimeError("line item audit failed")):
            with self.assertRaises(RuntimeError):
                add_manual_line_item(
                    user=self.founder,
                    version=self.version,
                    description="Should Rollback",
                    quantity=Decimal("2.00"),
                    unit="nos",
                    rate=Decimal("250.00"),
                )

        # 2. Recalculation failure rolls back BOQ line item + audit log
        with patch("apps.quotations.services._recalculate_unfrozen_version_totals", side_effect=RuntimeError("recalc failed")):
            with self.assertRaises(RuntimeError):
                add_boq_line_item(user=self.founder, version=self.version, boq_item_id=self.boq_item.pk)

        self.version.refresh_from_db()
        self.assertEqual(QuotationLineItem.objects.filter(version=self.version).count(), items_before)
        self.assertEqual(self.version.subtotal, subtotal_before)
        self.assertEqual(AuditLog.objects.count(), audit_before)

    def test_update_quotation_version_rolls_back_tax_rate_on_failure(self):
        from apps.quotations.services import update_quotation_version

        audit_before = AuditLog.objects.count()
        with patch("apps.quotations.services.log_update", side_effect=RuntimeError("version update audit failed")):
            with self.assertRaises(RuntimeError):
                update_quotation_version(
                    user=self.founder,
                    version=self.version,
                    validated_data={"tax_rate": Decimal("18.00"), "discount": Decimal("100.00")},
                )

        self.quotation.refresh_from_db()
        self.version.refresh_from_db()
        self.assertEqual(self.quotation.tax_rate, Decimal("10.00"))
        self.assertEqual(self.version.discount, Decimal("0.00"))
        self.assertEqual(self.version.grand_total, Decimal("1100.00"))
        self.assertEqual(AuditLog.objects.count(), audit_before)

    def test_freeze_failure_rolls_back_and_repeat_freeze_rejected(self):
        audit_before = AuditLog.objects.count()

        # Audit failure during freeze rolls back is_frozen and totals
        with patch("apps.quotations.services.log_update", side_effect=RuntimeError("freeze audit failed")):
            with self.assertRaises(RuntimeError):
                freeze_quotation_version(user=self.founder, version=self.version)

        self.version.refresh_from_db()
        self.assertFalse(self.version.is_frozen)
        self.assertEqual(AuditLog.objects.count(), audit_before)

        # Valid freeze succeeds once, then repeat freeze fails with FrozenVersionError
        from apps.quotations.services import FrozenVersionError

        freeze_quotation_version(user=self.founder, version=self.version)
        audit_after_freeze = AuditLog.objects.count()

        with self.assertRaises(FrozenVersionError):
            freeze_quotation_version(user=self.founder, version=self.version)
        self.assertEqual(AuditLog.objects.count(), audit_after_freeze)

    def test_frozen_and_superseded_versions_immutable_via_stale_references(self):
        from apps.quotations.services import (
            FrozenVersionError,
            SupersededVersionError,
            add_boq_line_item,
            add_boq_line_items,
            delete_line_item,
            update_line_item,
            update_quotation_version,
            update_quotation_version_discount,
        )

        # Capture stale unfrozen v1 before freezing it
        stale_v1 = QuotationVersion.objects.select_related("quotation").get(pk=self.version.pk)
        freeze_quotation_version(user=self.founder, version=self.version)
        self.assertFalse(stale_v1.is_frozen)

        audit_before = AuditLog.objects.count()
        for call in (
            lambda: update_quotation_version(user=self.founder, version=stale_v1, validated_data={"discount": Decimal("50.00")}),
            lambda: update_quotation_version(user=self.founder, version=stale_v1, validated_data={}),
            lambda: update_quotation_version_discount(user=self.founder, version=stale_v1, discount=Decimal("50.00")),
            lambda: add_manual_line_item(
                user=self.founder,
                version=stale_v1,
                description="Stale Frozen Bypass",
                quantity=Decimal("1.00"),
                unit="nos",
                rate=Decimal("100.00"),
            ),
            lambda: add_boq_line_item(user=self.founder, version=stale_v1, boq_item_id=self.boq_item.pk),
            lambda: add_boq_line_items(user=self.founder, version=stale_v1, boq_item_ids=[self.boq_item.pk]),
            lambda: update_line_item(user=self.founder, line_item=self.line_item, validated_data={"rate": Decimal("999.00")}),
            lambda: delete_line_item(user=self.founder, line_item=self.line_item),
            lambda: freeze_quotation_version(user=self.founder, version=stale_v1),
        ):
            with self.assertRaises(FrozenVersionError):
                call()

        # Now create v2 (superseding v1) while holding stale_v1 (is_superseded=False in memory)
        v2 = create_quotation_version(user=self.founder, quotation=self.quotation, revision_notes="v2", request=None)
        stale_v2 = QuotationVersion.objects.select_related("quotation").get(pk=v2.pk)
        # Supersede v2 by creating v3
        create_quotation_version(user=self.founder, quotation=self.quotation, revision_notes="v3", request=None)
        self.assertFalse(stale_v2.is_superseded)

        audit_after_v3 = AuditLog.objects.count()
        for call in (
            lambda: update_quotation_version(user=self.founder, version=stale_v2, validated_data={"discount": Decimal("10.00")}),
            lambda: add_manual_line_item(
                user=self.founder,
                version=stale_v2,
                description="Stale Superseded Bypass",
                quantity=Decimal("1.00"),
                unit="nos",
                rate=Decimal("100.00"),
            ),
            lambda: freeze_quotation_version(user=self.founder, version=stale_v2),
        ):
            with self.assertRaises(SupersededVersionError):
                call()

        self.assertEqual(AuditLog.objects.count(), audit_after_v3)
        self.assertGreater(audit_after_v3, audit_before)

    def test_generate_quotation_version_pdf_failure_compensates_upload_and_preserves_db(self):
        from integrations.cloudinary.service import CloudinaryDeleteError

        freeze_quotation_version(user=self.founder, version=self.version)
        self.version.refresh_from_db()
        audit_before = AuditLog.objects.count()

        upload_meta_1 = {
            "cloudinary_public_id": "quotations/project_1/orphan_pdf_1",
            "secure_url": "https://res.cloudinary.com/test/raw/upload/v1/orphan_pdf_1.pdf",
            "resource_type": "raw",
            "delivery_type": "upload",
        }
        upload_meta_2 = {
            "cloudinary_public_id": "quotations/project_1/orphan_pdf_2",
            "secure_url": "https://res.cloudinary.com/test/raw/upload/v1/orphan_pdf_2.pdf",
            "resource_type": "raw",
            "delivery_type": "upload",
        }

        # 1. Audit failure after PDF upload triggers delete_file compensation and rolls back version fields
        with patch("apps.quotations.services.generate_quotation_pdf", return_value=b"%PDF-1.4"), \
             patch("apps.quotations.services.upload_pdf_buffer", return_value=upload_meta_1), \
             patch("apps.quotations.services.log_update", side_effect=RuntimeError("PDF audit failure")), \
             patch("apps.quotations.services.delete_file", return_value=True) as mock_del:
            with self.assertRaises(RuntimeError) as ctx:
                generate_quotation_version_pdf(user=self.founder, version=self.version)
            self.assertIn("PDF audit failure", str(ctx.exception))
            mock_del.assert_called_once_with(
                public_id="quotations/project_1/orphan_pdf_1",
                resource_type="raw",
                delivery_type="upload",
                invalidate=True,
            )

        self.version.refresh_from_db()
        self.assertEqual(self.version.pdf_cloudinary_public_id, "")
        self.assertEqual(self.version.pdf_secure_url, "")
        self.assertEqual(AuditLog.objects.count(), audit_before)

        # 2. Compensation delete_file failure must not mask the original DB/audit error
        with patch("apps.quotations.services.generate_quotation_pdf", return_value=b"%PDF-1.4"), \
             patch("apps.quotations.services.upload_pdf_buffer", return_value=upload_meta_2), \
             patch.object(QuotationVersion, "save", side_effect=RuntimeError("Version save error")), \
             patch("apps.quotations.services.delete_file", side_effect=CloudinaryDeleteError("Cleanup failed")) as mock_del, \
             self.assertLogs("apps.quotations.services", level="ERROR") as cm:
            with self.assertRaises(RuntimeError) as ctx:
                generate_quotation_version_pdf(user=self.founder, version=self.version)
            self.assertIn("Version save error", str(ctx.exception))
            mock_del.assert_called_once()
        self.assertTrue(any("compensation failed" in msg.lower() for msg in cm.output))

        self.version.refresh_from_db()
        self.assertEqual(self.version.pdf_cloudinary_public_id, "")
        self.assertEqual(AuditLog.objects.count(), audit_before)

        # 3. Successful PDF generation followed by regeneration cleans up old PDF on commit
        with patch("apps.quotations.services.generate_quotation_pdf", return_value=b"%PDF-1.4"), \
             patch("apps.quotations.services.upload_pdf_buffer", side_effect=[upload_meta_1, upload_meta_2]), \
             patch("apps.quotations.services.delete_file", return_value=True) as mock_del:
            with self.captureOnCommitCallbacks(execute=True) as callbacks_1:
                generate_quotation_version_pdf(user=self.founder, version=self.version)
            self.assertEqual(callbacks_1, [])
            with self.captureOnCommitCallbacks(execute=True) as callbacks_2:
                generate_quotation_version_pdf(user=self.founder, version=self.version)
            self.assertEqual(len(callbacks_2), 1)
            mock_del.assert_called_once_with(
                public_id="quotations/project_1/orphan_pdf_1",
                resource_type="raw",
                delivery_type="upload",
                invalidate=True,
            )


class QuotationL7M4LifecycleTests(APITestCase):
    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.l7m4@quotations.test",
            password="test-password-l7m4",
            role=UserRole.FOUNDER,
        )
        self.crm_client = create_client(user=self.founder, validated_data={"name": "Quote L7M4 Client"})
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Quote L7M4 Project", "status": ProjectStatus.IN_PROGRESS},
        )
        self.quotation = create_quotation(
            user=self.founder,
            project=self.project,
            title="L7M4 Quotation",
            tax_rate=Decimal("18.00"),
            items=[{"description": "Base Item", "amount": Decimal("100.00")}],
        )
        self.version = self.quotation.versions.first()
        self.line_item = self.version.line_items.first()

    def test_quotation_stale_update_and_repeated_soft_delete_fail_closed(self):
        from apps.quotations.models import Quotation
        from apps.quotations.services import (
            QuotationNotFoundError,
            delete_line_item,
            update_line_item,
            update_quotation,
            update_quotation_status,
            update_quotation_version,
        )

        # Delete line item first and test stale update/delete on deleted line item
        item_to_del = add_manual_line_item(
            user=self.founder,
            version=self.version,
            description="Temp Item",
            quantity=Decimal("1.00"),
            unit="unit",
            rate=Decimal("50.00"),
        )
        stale_item = QuotationLineItem.objects.get(pk=item_to_del.pk)
        delete_line_item(user=self.founder, line_item=item_to_del)

        with self.assertRaises(QuotationNotFoundError):
            update_line_item(user=self.founder, line_item=stale_item, validated_data={"rate": Decimal("99.00")})
        with self.assertRaises(QuotationNotFoundError):
            delete_line_item(user=self.founder, line_item=stale_item)
        with self.assertRaises(QuotationNotFoundError):
            update_line_item(user=self.founder, line_item=None, validated_data={"rate": Decimal("99.00")})

        # Soft-delete quotation and test stale updates / repeated soft_delete
        stale_quotation = Quotation.objects.get(pk=self.quotation.pk)
        stale_version = QuotationVersion.objects.get(pk=self.version.pk)
        soft_delete_quotation(user=self.founder, quotation=self.quotation)

        audit_before = AuditLog.objects.count()
        for call in (
            lambda: update_quotation(user=self.founder, quotation=stale_quotation, validated_data={"title": "Resurrect?"}),
            lambda: update_quotation_status(user=self.founder, quotation=stale_quotation, status=QuotationStatus.SENT),
            lambda: soft_delete_quotation(user=self.founder, quotation=stale_quotation),
            lambda: soft_delete_quotation(user=self.founder, quotation=None),
            lambda: create_quotation_version(user=self.founder, quotation=stale_quotation),
            lambda: update_quotation_version(user=self.founder, version=stale_version, validated_data={"revision_notes": "Blocked"}),
            lambda: add_manual_line_item(user=self.founder, version=stale_version, description="X", quantity=Decimal("1"), unit="u", rate=Decimal("1")),
            lambda: freeze_quotation_version(user=self.founder, version=stale_version),
        ):
            with self.assertRaises(QuotationNotFoundError):
                call()

        self.assertTrue(Quotation.all_objects.get(pk=stale_quotation.pk).is_deleted)
        self.assertEqual(AuditLog.objects.count(), audit_before)

    def test_quotation_mutations_reject_soft_deleted_project_in_db(self):
        from apps.projects.models import Project
        from apps.projects.services import soft_delete_project
        from apps.quotations.services import (
            InvalidProjectError,
            update_line_item,
            update_quotation,
        )

        # Create a second project to delete for create_quotation test
        project_b = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Quote Project B", "status": ProjectStatus.PLANNING},
        )
        stale_proj_b = Project.objects.get(pk=project_b.pk)
        soft_delete_project(user=self.founder, project=project_b)

        with self.assertRaises(InvalidProjectError):
            create_quotation(user=self.founder, project=stale_proj_b, title="Blocked Quote")

        # Soft-delete self.quotation's project while keeping self.quotation.is_deleted=False
        soft_delete_project(user=self.founder, project=self.project)
        with self.assertRaises(InvalidProjectError):
            update_quotation(user=self.founder, quotation=self.quotation, validated_data={"title": "Blocked"})
        with self.assertRaises(InvalidProjectError):
            update_line_item(user=self.founder, line_item=self.line_item, validated_data={"rate": Decimal("200.00")})
        with self.assertRaises(InvalidProjectError):
            freeze_quotation_version(user=self.founder, version=self.version)

    def test_update_quotation_project_validation_and_lifecycle_field_protection(self):
        from django.utils import timezone
        from apps.projects.models import Project
        from apps.projects.services import soft_delete_project
        from apps.quotations.services import (
            FrozenVersionError,
            InvalidBoqItemError,
            InvalidProjectError,
            QuotationStatusLockedError,
            add_boq_line_item,
            update_quotation,
            update_quotation_status,
        )

        project_b = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Quote Active Project B", "status": ProjectStatus.IN_PROGRESS},
        )
        project_deleted = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Quote Deleted Project C", "status": ProjectStatus.PLANNING},
        )
        stale_deleted_proj = Project.objects.get(pk=project_deleted.pk)
        soft_delete_project(user=self.founder, project=project_deleted)

        # 1. Deleted/missing project rejected even with stale Project instance or project_id
        with self.assertRaises(InvalidProjectError):
            update_quotation(user=self.founder, quotation=self.quotation, validated_data={"project": stale_deleted_proj})
        with self.assertRaises(InvalidProjectError):
            update_quotation(user=self.founder, quotation=self.quotation, validated_data={"project_id": project_deleted.pk})

        # 2. Cannot move quotation to project_b while BOQ line item belongs to self.project
        mat_cat = create_material_category(user=self.founder, name="Quote L7M4 Cat")
        mat_sub = create_subcategory(user=self.founder, category=mat_cat, name="Quote L7M4 Sub")
        material = create_material(
            user=self.founder,
            validated_data={"subcategory": mat_sub, "name": "Quote L7M4 Mat", "unit": "unit", "rate": Decimal("20.00")},
        )
        boq = create_boq(user=self.founder, project=self.project)
        floor = create_floor_area(user=self.founder, boq=boq, name="Floor")
        cat = create_category(user=self.founder, floor_area=floor, name="Room")
        boq_item = create_boq_item(
            user=self.founder,
            category=cat,
            material=material,
            quantity=Decimal("2.00"),
            unit="unit",
            rate=Decimal("20.00"),
        )
        add_boq_line_item(user=self.founder, version=self.version, boq_item_id=boq_item.pk)
        with self.assertRaises(InvalidBoqItemError):
            update_quotation(user=self.founder, quotation=self.quotation, validated_data={"project": project_b})

        # 3. Cannot change project on a frozen quotation or sent quotation
        manual_quote = create_quotation(
            user=self.founder,
            project=self.project,
            title="Manual Quote Move",
            items=[{"description": "Manual Item", "amount": Decimal("50.00")}],
        )
        # Active draft manual-only quotation strips lifecycle fields and validates active project_b move
        updated = update_quotation(
            user=self.founder,
            quotation=manual_quote,
            validated_data={
                "project": project_b,
                "is_deleted": True,
                "deleted_at": timezone.now(),
                "deleted_by": self.founder,
            },
        )
        updated.refresh_from_db()
        self.assertEqual(updated.project_id, project_b.pk)
        self.assertFalse(updated.is_deleted)
        self.assertIsNone(updated.deleted_at)

        freeze_quotation_version(user=self.founder, version=manual_quote.versions.first())
        with self.assertRaises(FrozenVersionError):
            update_quotation(user=self.founder, quotation=manual_quote, validated_data={"project": self.project})

        update_quotation_status(user=self.founder, quotation=manual_quote, status=QuotationStatus.SENT)
        with self.assertRaises(QuotationStatusLockedError):
            update_quotation(user=self.founder, quotation=manual_quote, validated_data={"project": self.project})


class QuotationIntegrityHotfixF4B1Tests(APITestCase):
    """
    F4-B1 regression tests covering QUO-01 (BOQItem import & active-ancestor validation)
    and QUO-03 (frozen/superseded version PDF immutability).
    """

    def setUp(self):
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: unmocked Cloudinary call!"),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.founder = User.objects.create_superuser(
            email="founder.quot.f4b1@quotations.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        token, _ = Token.objects.get_or_create(user=self.founder)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {token.key}"}

        self.crm_client = create_client(user=self.founder, validated_data={"name": "Quot F4B1 Client"}, request=None)
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Quot F4B1 Project", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        mat_cat = create_material_category(user=self.founder, name="Tile F4B1")
        mat_sub = create_subcategory(user=self.founder, category=mat_cat, name="Marble F4B1")
        self.material = create_material(
            user=self.founder,
            validated_data={"subcategory": mat_sub, "name": "Carrara Slab", "unit": "sqft", "rate": Decimal("500.00")},
        )
        self.boq = create_boq(user=self.founder, project=self.project)
        self.floor = create_floor_area(user=self.founder, boq=self.boq, name="Ground")
        self.cat = create_category(user=self.founder, floor_area=self.floor, name="Living Room")
        self.boq_item = create_boq_item(
            user=self.founder,
            category=self.cat,
            material=self.material,
            quantity=Decimal("2.00"),
            unit="sqft",
            rate=Decimal("500.00"),
        )

    def test_quo_01_boq_item_ids_nonzero_discount_validation_and_totals(self):
        url = reverse("quotation-list-create")

        # 1. Valid BOQ item IDs + non-zero discount (<= subtotal) creates quotation & calculates totals
        res_ok = self.client.post(
            url,
            {
                "project_id": self.project.pk,
                "title": "BOQ Discounted Quote",
                "tax_rate": "18.00",
                "discount": "200.00",
                "boq_item_ids": [self.boq_item.pk],
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(res_ok.status_code, status.HTTP_201_CREATED)
        cur = res_ok.data["data"]["currentVersion"]
        self.assertTrue(cur["isFrozen"])
        self.assertEqual(Decimal(str(cur["subtotal"])), Decimal("1000.00"))
        self.assertEqual(Decimal(str(cur["discount"])), Decimal("200.00"))
        self.assertEqual(Decimal(str(cur["taxAmount"])), Decimal("144.00"))
        self.assertEqual(Decimal(str(cur["grandTotal"])), Decimal("944.00"))

        # 2. Discount exceeding subtotal returns clean 400 validation error (not 500 NameError)
        res_over = self.client.post(
            url,
            {
                "project_id": self.project.pk,
                "title": "BOQ Over-Discounted Quote",
                "tax_rate": "18.00",
                "discount": "1500.00",
                "boq_item_ids": [self.boq_item.pk],
            },
            format="json",
            **self.auth_header,
        )
        self.assertEqual(res_over.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("discount", res_over.data["errors"])

    def test_quo_01_soft_deleted_boq_ancestors_cause_validation_failure(self):
        from apps.boq.services import soft_delete_boq, soft_delete_category, soft_delete_floor_area
        from apps.quotations.serializers import QuotationCreateWithBoqSerializer

        url = reverse("quotation-list-create")

        # Create 3 independent BOQ items to test deleted category, floor area, and BOQ ancestors
        cat_del = create_category(user=self.founder, floor_area=self.floor, name="Deleted Cat")
        item_cat_del = create_boq_item(
            user=self.founder,
            category=cat_del,
            material=self.material,
            quantity=Decimal("1.00"),
            unit="sqft",
            rate=Decimal("500.00"),
        )
        soft_delete_category(user=self.founder, category=cat_del)

        floor_del = create_floor_area(user=self.founder, boq=self.boq, name="Deleted Floor")
        cat_in_del_floor = create_category(user=self.founder, floor_area=floor_del, name="Cat In Deleted Floor")
        item_floor_del = create_boq_item(
            user=self.founder,
            category=cat_in_del_floor,
            material=self.material,
            quantity=Decimal("1.00"),
            unit="sqft",
            rate=Decimal("500.00"),
        )
        soft_delete_floor_area(user=self.founder, floor_area=floor_del)

        boq_del = create_boq(user=self.founder, project=self.project)
        floor_in_del_boq = create_floor_area(user=self.founder, boq=boq_del, name="Floor In Deleted BOQ")
        cat_in_del_boq = create_category(user=self.founder, floor_area=floor_in_del_boq, name="Cat In Deleted BOQ")
        item_boq_del = create_boq_item(
            user=self.founder,
            category=cat_in_del_boq,
            material=self.material,
            quantity=Decimal("1.00"),
            unit="sqft",
            rate=Decimal("500.00"),
        )
        soft_delete_boq(user=self.founder, boq=boq_del)

        for deleted_item in (item_cat_del, item_floor_del, item_boq_del):
            payload = {
                "project_id": self.project.pk,
                "title": "Deleted Ancestor Quote",
                "tax_rate": "18.00",
                "discount": "100.00",
                "boq_item_ids": [deleted_item.pk],
            }
            serializer = QuotationCreateWithBoqSerializer(data=payload)
            self.assertFalse(serializer.is_valid())
            self.assertIn("boq_item_ids", serializer.errors)

            res = self.client.post(url, payload, format="json", **self.auth_header)
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("boq_item_ids", res.data["errors"])

    def test_quo_03_frozen_historical_version_pdf_immutable_after_parent_tax_rate_change(self):
        quotation = create_quotation(
            user=self.founder,
            project=self.project,
            title="Tax Lock Quote",
            tax_rate=Decimal("18.00"),
        )
        v1 = create_quotation_version(
            user=self.founder,
            quotation=quotation,
            revision_notes="v1 @ 18%",
            discount=Decimal("0.00"),
        )
        add_manual_line_item(
            user=self.founder,
            version=v1,
            description="Custom Carpentry",
            quantity=Decimal("1.00"),
            unit="lot",
            rate=Decimal("1000.00"),
        )
        freeze_quotation_version(user=self.founder, version=v1)
        v1.refresh_from_db()
        self.assertEqual(v1.subtotal, Decimal("1000.00"))
        self.assertEqual(v1.tax_amount, Decimal("180.00"))
        self.assertEqual(v1.grand_total, Decimal("1180.00"))

        # Create revision v2, then change parent quotation tax_rate to 12%
        v2 = create_quotation_version(
            user=self.founder,
            quotation=quotation,
            revision_notes="v2 @ 12%",
            copy_from_current=True,
        )
        patch_res = self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation.pk}),
            {"tax_rate": "12.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)

        v2.refresh_from_db()
        self.assertEqual(v2.tax_amount, Decimal("120.00"))
        self.assertEqual(v2.grand_total, Decimal("1120.00"))

        v1.refresh_from_db()
        self.assertTrue(v1.is_frozen)
        self.assertTrue(v1.is_superseded)
        self.assertEqual(v1.tax_amount, Decimal("180.00"))
        self.assertEqual(v1.grand_total, Decimal("1180.00"))

        rendered_snapshots = []

        def fake_pdf_render(*, quotation, version, line_items):
            rendered_snapshots.append(
                (version.subtotal, version.discount, version.tax_amount, version.grand_total)
            )
            return b"%PDF-1.4 f4b1"

        upload_1 = {
            "cloudinary_public_id": "quotations/f4b1/v1_pdf_1",
            "secure_url": "https://res.cloudinary.com/test/raw/upload/v1/v1_pdf_1.pdf",
            "resource_type": "raw",
            "delivery_type": "upload",
        }
        upload_2 = {
            "cloudinary_public_id": "quotations/f4b1/v1_pdf_2",
            "secure_url": "https://res.cloudinary.com/test/raw/upload/v1/v1_pdf_2.pdf",
            "resource_type": "raw",
            "delivery_type": "upload",
        }

        last_audit_id = AuditLog.objects.order_by("-id").values_list("id", flat=True).first() or 0
        pdf_url = reverse("quotation-version-generate-pdf", kwargs={"version_id": v1.pk})
        with patch("apps.quotations.services.generate_quotation_pdf", side_effect=fake_pdf_render), \
             patch("apps.quotations.services.upload_pdf_buffer", side_effect=[upload_1, upload_2]), \
             patch("apps.quotations.services.delete_file", return_value=True):
            with self.captureOnCommitCallbacks(execute=True):
                res_1 = self.client.post(pdf_url, {}, format="json", **self.auth_header)
            with self.captureOnCommitCallbacks(execute=True):
                res_2 = self.client.post(pdf_url, {}, format="json", **self.auth_header)

        self.assertEqual(res_1.status_code, status.HTTP_200_OK)
        self.assertEqual(res_2.status_code, status.HTTP_200_OK)

        # Renderer received unchanged v1 totals on both calls
        self.assertEqual(
            rendered_snapshots,
            [
                (Decimal("1000.00"), Decimal("0.00"), Decimal("180.00"), Decimal("1180.00")),
                (Decimal("1000.00"), Decimal("0.00"), Decimal("180.00"), Decimal("1180.00")),
            ],
        )

        # Stored v1 totals and API serialized totals remain immutable
        v1.refresh_from_db()
        self.assertEqual(v1.subtotal, Decimal("1000.00"))
        self.assertEqual(v1.tax_amount, Decimal("180.00"))
        self.assertEqual(v1.grand_total, Decimal("1180.00"))
        self.assertEqual(Decimal(str(res_2.data["version"]["taxAmount"])), Decimal("180.00"))
        self.assertEqual(Decimal(str(res_2.data["version"]["grandTotal"])), Decimal("1180.00"))

        # Audit entries during PDF generation show zero mutation to financial totals
        pdf_logs = list(
            AuditLog.objects.filter(
                id__gt=last_audit_id,
                entity_type="QuotationVersion",
                entity_id=str(v1.pk),
                action=AuditAction.UPDATE,
            ).order_by("id")
        )
        self.assertEqual(len(pdf_logs), 2)
        for entry in pdf_logs:
            self.assertEqual(entry.old_value["subtotal"], "1000.00")
            self.assertEqual(entry.new_value["subtotal"], "1000.00")
            self.assertEqual(entry.old_value["tax_amount"], "180.00")
            self.assertEqual(entry.new_value["tax_amount"], "180.00")
            self.assertEqual(entry.old_value["grand_total"], "1180.00")
            self.assertEqual(entry.new_value["grand_total"], "1180.00")

        # Defense-in-depth helper rejects frozen/superseded recalculation directly
        from apps.quotations.services import (
            SupersededVersionError,
            _recalculate_unfrozen_version_totals,
        )

        with self.assertRaises(SupersededVersionError):
            _recalculate_unfrozen_version_totals(v1)


class QuotationSupersededPdfStatusF4B2Tests(APITestCase):
    """F4-B2 tests ensuring superseded historical version PDFs render 'Status: Superseded'."""

    def setUp(self):
        self._cloudinary_guard = patch(
            "integrations.cloudinary.service._configure_cloudinary",
            side_effect=RuntimeError("Test safety violation: unmocked Cloudinary call!"),
        )
        self._cloudinary_guard.start()
        self.addCleanup(self._cloudinary_guard.stop)

        self.founder = User.objects.create_superuser(
            email="founder.quot.f4b2@quotations.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        token, _ = Token.objects.get_or_create(user=self.founder)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {token.key}"}
        self.crm_client = create_client(user=self.founder, validated_data={"name": "Quot F4B2 Client"}, request=None)
        self.project = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "Quot F4B2 Project", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )

    def test_superseded_version_pdf_shows_superseded_while_current_version_shows_parent_status(self):
        quotation = create_quotation(
            user=self.founder,
            project=self.project,
            title="F4-B2 Status Quote",
            tax_rate=Decimal("18.00"),
        )
        v1 = create_quotation_version(user=self.founder, quotation=quotation, revision_notes="v1")
        add_manual_line_item(
            user=self.founder,
            version=v1,
            description="Flooring",
            quantity=Decimal("1.00"),
            unit="lot",
            rate=Decimal("1000.00"),
        )
        freeze_quotation_version(user=self.founder, version=v1)

        # Transition Draft -> Sent -> Approved on v1
        self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation.pk}),
            {"status": QuotationStatus.SENT},
            format="json",
            **self.auth_header,
        )
        self.client.patch(
            reverse("quotation-detail", kwargs={"quotation_id": quotation.pk}),
            {"status": QuotationStatus.APPROVED},
            format="json",
            **self.auth_header,
        )

        # Create v2 -> supersedes v1 and resets parent quotation status to Draft
        v2 = create_quotation_version(
            user=self.founder,
            quotation=quotation,
            revision_notes="v2",
            copy_from_current=True,
        )
        freeze_quotation_version(user=self.founder, version=v2)

        captured_pdfs = []

        def fake_upload(*, buffer, filename, folder="quotations", resource_type="raw"):
            captured_pdfs.append((filename, extract_pdf_text(buffer)))
            return {
                "cloudinary_public_id": f"{folder}/{filename}",
                "secure_url": f"https://res.cloudinary.com/test/raw/upload/v1/{filename}",
                "resource_type": resource_type,
                "delivery_type": "upload",
            }

        with patch("integrations.reportlab.service.is_reportlab_enabled", return_value=True), \
             patch("apps.quotations.services.upload_pdf_buffer", side_effect=fake_upload), \
             patch("apps.quotations.services.delete_file", return_value=True):
            res_v1 = self.client.post(
                reverse("quotation-version-generate-pdf", kwargs={"version_id": v1.pk}),
                {},
                format="json",
                **self.auth_header,
            )
            res_v2_draft = self.client.post(
                reverse("quotation-version-generate-pdf", kwargs={"version_id": v2.pk}),
                {},
                format="json",
                **self.auth_header,
            )
            self.client.patch(
                reverse("quotation-detail", kwargs={"quotation_id": quotation.pk}),
                {"status": QuotationStatus.SENT},
                format="json",
                **self.auth_header,
            )
            res_v2_sent = self.client.post(
                reverse("quotation-version-generate-pdf", kwargs={"version_id": v2.pk}),
                {},
                format="json",
                **self.auth_header,
            )

        self.assertEqual(res_v1.status_code, status.HTTP_200_OK)
        self.assertEqual(res_v2_draft.status_code, status.HTTP_200_OK)
        self.assertEqual(res_v2_sent.status_code, status.HTTP_200_OK)

        # Superseded v1 PDF must show Status: Superseded (not parent's Draft/Sent/Approved)
        self.assertIn("Status: Superseded", captured_pdfs[0][1])
        self.assertNotIn("Status: Draft", captured_pdfs[0][1])
        self.assertNotIn("Status: Approved", captured_pdfs[0][1])

        # Non-superseded current v2 PDF tracks live parent quotation status
        self.assertIn("Status: Draft", captured_pdfs[1][1])
        self.assertIn("Status: Sent", captured_pdfs[2][1])





