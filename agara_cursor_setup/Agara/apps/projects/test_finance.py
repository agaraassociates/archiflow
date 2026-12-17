from datetime import date, timedelta
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.clients.services import create_client
from apps.projects.constants import InvoiceStatus, ProjectStatus
from apps.projects.finance_calculations import get_project_finance_summary, is_invoice_overdue
from apps.projects.models import Expense, Invoice, Payment
from apps.projects.selectors import get_finance_summary_for_project
from apps.projects.services import (
    create_expense,
    create_invoice,
    create_payment,
    create_project,
    soft_delete_expense,
    soft_delete_invoice,
    soft_delete_payment,
    soft_delete_project,
)


class FinanceAPITestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@finance.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )
        self.token = Token.objects.create(user=self.admin)
        self.auth_header = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Finance Client"},
            request=None,
        )
        self.project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Finance Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )
        self.other_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Other Project",
                "status": ProjectStatus.PLANNING,
            },
            request=None,
        )

    def _invoice_payload(self, **overrides):
        payload = {
            "invoice_number": "INV-001",
            "amount": "2500000.00",
            "issued_date": "2026-05-01",
            "due_date": "2026-05-30",
            "status": InvoiceStatus.PENDING,
            "notes": "First invoice",
        }
        payload.update(overrides)
        return payload

    def _expense_payload(self, **overrides):
        payload = {
            "category": "labour",
            "description": "Site labour week 1",
            "amount": "50000.00",
            "expense_date": "2026-05-10",
            "notes": "",
        }
        payload.update(overrides)
        return payload

    def _payment_payload(self, **overrides):
        payload = {
            "amount": "100000.00",
            "payment_date": "2026-05-20",
            "reference": "PAY-001",
            "notes": "",
        }
        payload.update(overrides)
        return payload

    def test_invoice_creation(self):
        response = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["data"]["amount"], "2500000.00")

    def test_invoice_retrieval(self):
        create_response = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        invoice_id = create_response.data["data"]["id"]

        response = self.client.get(
            reverse("invoice-detail", kwargs={"invoice_id": invoice_id}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["invoiceNumber"], "INV-001")

    def test_invoice_update(self):
        create_response = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        invoice_id = create_response.data["data"]["id"]

        response = self.client.patch(
            reverse("invoice-detail", kwargs={"invoice_id": invoice_id}),
            {"status": InvoiceStatus.PAID},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["status"], "paid")

    def test_invoice_soft_delete(self):
        create_response = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        invoice_id = create_response.data["data"]["id"]

        response = self.client.delete(
            reverse("invoice-detail", kwargs={"invoice_id": invoice_id}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(Invoice.objects.filter(pk=invoice_id).exists())
        self.assertTrue(Invoice.all_objects.filter(pk=invoice_id, is_deleted=True).exists())

    def test_invoice_soft_delete_blocked_when_active_payments_exist(self):
        create_response = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        invoice_id = create_response.data["data"]["id"]

        pay_resp = self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.project.pk}),
            self._payment_payload(invoice_id=invoice_id),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(pay_resp.status_code, status.HTTP_201_CREATED)
        payment_id = pay_resp.data["data"]["id"]

        # Deleting invoice with active payment is blocked
        del_inv_resp = self.client.delete(
            reverse("invoice-detail", kwargs={"invoice_id": invoice_id}),
            **self.auth_header,
        )
        self.assertEqual(del_inv_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(del_inv_resp.data["success"])
        self.assertIn("non_field_errors", del_inv_resp.data["errors"])
        self.assertIn("active payments", del_inv_resp.data["errors"]["non_field_errors"][0].lower())
        self.assertTrue(Invoice.objects.filter(pk=invoice_id).exists())

        # Soft delete the payment first
        del_pay_resp = self.client.delete(
            reverse("payment-detail", kwargs={"payment_id": payment_id}),
            **self.auth_header,
        )
        self.assertEqual(del_pay_resp.status_code, status.HTTP_200_OK)

        # Deleting invoice now succeeds
        del_inv_after = self.client.delete(
            reverse("invoice-detail", kwargs={"invoice_id": invoice_id}),
            **self.auth_header,
        )
        self.assertEqual(del_inv_after.status_code, status.HTTP_200_OK)
        self.assertFalse(Invoice.objects.filter(pk=invoice_id).exists())
        self.assertTrue(Invoice.all_objects.filter(pk=invoice_id, is_deleted=True).exists())

    def test_expense_creation(self):
        response = self.client.post(
            reverse("project-expense-list-create", kwargs={"project_id": self.project.pk}),
            self._expense_payload(),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["data"]["category"], "labour")

    def test_expense_retrieval(self):
        create_response = self.client.post(
            reverse("project-expense-list-create", kwargs={"project_id": self.project.pk}),
            self._expense_payload(),
            format="json",
            **self.auth_header,
        )
        expense_id = create_response.data["data"]["id"]

        response = self.client.get(
            reverse("expense-detail", kwargs={"expense_id": expense_id}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_expense_update(self):
        create_response = self.client.post(
            reverse("project-expense-list-create", kwargs={"project_id": self.project.pk}),
            self._expense_payload(),
            format="json",
            **self.auth_header,
        )
        expense_id = create_response.data["data"]["id"]

        response = self.client.patch(
            reverse("expense-detail", kwargs={"expense_id": expense_id}),
            {"amount": "75000.00"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["amount"], "75000.00")

    def test_expense_soft_delete(self):
        create_response = self.client.post(
            reverse("project-expense-list-create", kwargs={"project_id": self.project.pk}),
            self._expense_payload(),
            format="json",
            **self.auth_header,
        )
        expense_id = create_response.data["data"]["id"]

        response = self.client.delete(
            reverse("expense-detail", kwargs={"expense_id": expense_id}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(Expense.all_objects.filter(pk=expense_id, is_deleted=True).exists())

    def test_payment_creation(self):
        response = self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.project.pk}),
            self._payment_payload(),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(response.data["data"]["invoiceId"])

    def test_payment_retrieval(self):
        create_response = self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.project.pk}),
            self._payment_payload(),
            format="json",
            **self.auth_header,
        )
        payment_id = create_response.data["data"]["id"]

        response = self.client.get(
            reverse("payment-detail", kwargs={"payment_id": payment_id}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_payment_update(self):
        create_response = self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.project.pk}),
            self._payment_payload(),
            format="json",
            **self.auth_header,
        )
        payment_id = create_response.data["data"]["id"]

        response = self.client.patch(
            reverse("payment-detail", kwargs={"payment_id": payment_id}),
            {"reference": "PAY-002"},
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["reference"], "PAY-002")

    def test_payment_soft_delete(self):
        create_response = self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.project.pk}),
            self._payment_payload(),
            format="json",
            **self.auth_header,
        )
        payment_id = create_response.data["data"]["id"]

        response = self.client.delete(
            reverse("payment-detail", kwargs={"payment_id": payment_id}),
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(Payment.all_objects.filter(pk=payment_id, is_deleted=True).exists())

    def test_project_relationship_validation(self):
        response = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": 99999}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_reject_finance_records_for_deleted_project(self):
        soft_delete_project(user=self.admin, project=self.project, request=None)

        response = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_payment_without_invoice(self):
        response = self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.project.pk}),
            self._payment_payload(),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(response.data["data"]["invoiceId"])

    def test_optional_invoice_payment_same_project_validation(self):
        invoice_response = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        invoice_id = invoice_response.data["data"]["id"]

        response = self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.project.pk}),
            self._payment_payload(invoice_id=invoice_id),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["data"]["invoiceId"], invoice_id)

    def test_reject_cross_project_invoice_payment_relationship(self):
        invoice_response = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        invoice_id = invoice_response.data["data"]["id"]

        response = self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.other_project.pk}),
            self._payment_payload(invoice_id=invoice_id),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("invoice_id", response.data["errors"])

    def test_expense_free_text_category(self):
        response = self.client.post(
            reverse("project-expense-list-create", kwargs={"project_id": self.project.pk}),
            self._expense_payload(category="custom-category"),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["data"]["category"], "custom-category")

    def test_amount_validation(self):
        response = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(amount="-100.00"),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("amount", response.data["errors"])

    def test_overdue_invoice_read_time_calculation(self):
        past_due = (timezone.localdate() - timedelta(days=5)).isoformat()
        response = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(due_date=past_due, issued_date=past_due),
            format="json",
            **self.auth_header,
        )
        invoice_data = response.data["data"]
        self.assertEqual(invoice_data["status"], "overdue")
        self.assertTrue(invoice_data["isOverdue"])

        invoice = Invoice.objects.get(pk=invoice_data["id"])
        self.assertEqual(invoice.status, InvoiceStatus.PENDING)
        self.assertTrue(is_invoice_overdue(invoice))

    def test_financial_aggregation_selectors(self):
        self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(amount="1000.00"),
            format="json",
            **self.auth_header,
        )
        self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(amount="500.00", status=InvoiceStatus.PAID, invoice_number="INV-002"),
            format="json",
            **self.auth_header,
        )
        self.client.post(
            reverse("project-expense-list-create", kwargs={"project_id": self.project.pk}),
            self._expense_payload(amount="200.00"),
            format="json",
            **self.auth_header,
        )
        self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.project.pk}),
            self._payment_payload(amount="300.00"),
            format="json",
            **self.auth_header,
        )

        summary = get_finance_summary_for_project(self.project.pk, user=self.admin)
        self.assertEqual(summary["invoice_total"], Decimal("1500.00"))
        self.assertEqual(summary["expense_total"], Decimal("200.00"))
        self.assertEqual(summary["payment_total"], Decimal("300.00"))
        self.assertEqual(summary["paid_amount"], Decimal("500.00"))
        self.assertEqual(summary["outstanding_amount"], Decimal("1000.00"))

        api_response = self.client.get(
            reverse("project-finance-summary", kwargs={"project_id": self.project.pk}),
            **self.auth_header,
        )
        self.assertEqual(api_response.status_code, status.HTTP_200_OK)
        self.assertEqual(api_response.data["data"]["invoiceTotal"], "1500.00")

    def test_audit_logging(self):
        response = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        invoice_id = response.data["data"]["id"]

        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="Invoice",
                entity_id=invoice_id,
                action=AuditAction.CREATE,
            ).exists()
        )

    def test_authentication_required(self):
        response = self.client.get(reverse("invoice-list"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_is_admin_user_permission(self):
        non_admin = User.objects.create_user(
            email="user@finance.test",
            password="test-user-password-not-in-source",
        )
        token = Token.objects.create(user=non_admin)
        response = self.client.get(
            reverse("invoice-list"),
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_project_finance_summary_helper(self):
        summary = get_project_finance_summary(self.project.pk, user=self.admin)
        self.assertEqual(summary["invoice_total"], Decimal("0"))
        self.assertEqual(summary["expense_total"], Decimal("0"))

    def test_deleted_invoices_listing_admin_only(self):
        create_resp = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        inv_id = create_resp.data["data"]["id"]
        self.client.delete(reverse("invoice-detail", kwargs={"invoice_id": inv_id}), **self.auth_header)

        # Active list excludes deleted
        list_resp = self.client.get(reverse("invoice-list"), **self.auth_header)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        active_ids = [item["id"] for item in list_resp.data["data"]]
        self.assertNotIn(inv_id, active_ids)

        # Deleted list includes deleted
        deleted_resp = self.client.get(reverse("invoice-deleted-list"), **self.auth_header)
        self.assertEqual(deleted_resp.status_code, status.HTTP_200_OK)
        deleted_ids = [item["id"] for item in deleted_resp.data["data"]]
        self.assertIn(inv_id, deleted_ids)
        item = next(x for x in deleted_resp.data["data"] if x["id"] == inv_id)
        self.assertTrue(item["isDeleted"])
        self.assertIsNotNone(item["deletedAt"])
        self.assertEqual(item["deletedBy"], self.admin.email)

    def test_deleted_expenses_listing_admin_only(self):
        create_resp = self.client.post(
            reverse("project-expense-list-create", kwargs={"project_id": self.project.pk}),
            self._expense_payload(),
            format="json",
            **self.auth_header,
        )
        exp_id = create_resp.data["data"]["id"]
        self.client.delete(reverse("expense-detail", kwargs={"expense_id": exp_id}), **self.auth_header)

        deleted_resp = self.client.get(reverse("expense-deleted-list"), **self.auth_header)
        self.assertEqual(deleted_resp.status_code, status.HTTP_200_OK)
        deleted_ids = [item["id"] for item in deleted_resp.data["data"]]
        self.assertIn(exp_id, deleted_ids)
        item = next(x for x in deleted_resp.data["data"] if x["id"] == exp_id)
        self.assertTrue(item["isDeleted"])
        self.assertIsNotNone(item["deletedAt"])
        self.assertEqual(item["deletedBy"], self.admin.email)

    def test_deleted_payments_listing_admin_only(self):
        create_resp = self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.project.pk}),
            self._payment_payload(),
            format="json",
            **self.auth_header,
        )
        pmt_id = create_resp.data["data"]["id"]
        self.client.delete(reverse("payment-detail", kwargs={"payment_id": pmt_id}), **self.auth_header)

        deleted_resp = self.client.get(reverse("payment-deleted-list"), **self.auth_header)
        self.assertEqual(deleted_resp.status_code, status.HTTP_200_OK)
        deleted_ids = [item["id"] for item in deleted_resp.data["data"]]
        self.assertIn(pmt_id, deleted_ids)
        item = next(x for x in deleted_resp.data["data"] if x["id"] == pmt_id)
        self.assertTrue(item["isDeleted"])
        self.assertIsNotNone(item["deletedAt"])
        self.assertEqual(item["deletedBy"], self.admin.email)

    def test_restore_invoice_success_and_audit_logging(self):
        create_resp = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        inv_id = create_resp.data["data"]["id"]
        self.client.delete(reverse("invoice-detail", kwargs={"invoice_id": inv_id}), **self.auth_header)

        # Restore
        restore_resp = self.client.post(
            reverse("invoice-restore", kwargs={"invoice_id": inv_id}),
            **self.auth_header,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(restore_resp.data["success"])
        self.assertFalse(restore_resp.data["data"]["isDeleted"])
        self.assertIsNone(restore_resp.data["data"]["deletedAt"])

        # Check DB
        invoice = Invoice.objects.get(pk=inv_id)
        self.assertFalse(invoice.is_deleted)
        self.assertIsNone(invoice.deleted_at)
        self.assertIsNone(invoice.deleted_by)

        # Audit log verification: should have an UPDATE entry
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="Invoice",
                entity_id=inv_id,
                action=AuditAction.UPDATE,
            ).exists()
        )

    def test_restore_invoice_rejected_when_already_active(self):
        create_resp = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        inv_id = create_resp.data["data"]["id"]

        restore_resp = self.client.post(
            reverse("invoice-restore", kwargs={"invoice_id": inv_id}),
            **self.auth_header,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(restore_resp.data["success"])
        self.assertIn("already active", restore_resp.data["errors"]["non_field_errors"][0].lower())

    def test_restore_invoice_rejected_when_project_is_deleted(self):
        create_resp = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        inv_id = create_resp.data["data"]["id"]
        self.client.delete(reverse("invoice-detail", kwargs={"invoice_id": inv_id}), **self.auth_header)

        # Soft-delete the project
        soft_delete_project(user=self.admin, project=self.project, request=None)

        restore_resp = self.client.post(
            reverse("invoice-restore", kwargs={"invoice_id": inv_id}),
            **self.auth_header,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("project is deleted", restore_resp.data["errors"]["non_field_errors"][0].lower())

    def test_restore_expense_success_and_audit_logging(self):
        create_resp = self.client.post(
            reverse("project-expense-list-create", kwargs={"project_id": self.project.pk}),
            self._expense_payload(),
            format="json",
            **self.auth_header,
        )
        exp_id = create_resp.data["data"]["id"]
        self.client.delete(reverse("expense-detail", kwargs={"expense_id": exp_id}), **self.auth_header)

        restore_resp = self.client.post(
            reverse("expense-restore", kwargs={"expense_id": exp_id}),
            **self.auth_header,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(restore_resp.data["data"]["isDeleted"])

        expense = Expense.objects.get(pk=exp_id)
        self.assertFalse(expense.is_deleted)
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="Expense",
                entity_id=exp_id,
                action=AuditAction.UPDATE,
            ).exists()
        )

    def test_restore_expense_guards(self):
        create_resp = self.client.post(
            reverse("project-expense-list-create", kwargs={"project_id": self.project.pk}),
            self._expense_payload(),
            format="json",
            **self.auth_header,
        )
        exp_id = create_resp.data["data"]["id"]

        # Already active
        resp = self.client.post(reverse("expense-restore", kwargs={"expense_id": exp_id}), **self.auth_header)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Soft-delete expense
        self.client.delete(reverse("expense-detail", kwargs={"expense_id": exp_id}), **self.auth_header)

        # Project deleted
        soft_delete_project(user=self.admin, project=self.project, request=None)
        resp2 = self.client.post(reverse("expense-restore", kwargs={"expense_id": exp_id}), **self.auth_header)
        self.assertEqual(resp2.status_code, status.HTTP_400_BAD_REQUEST)

    def test_restore_payment_success_and_guards(self):
        # Create invoice and payment linked to it
        inv_resp = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        inv_id = inv_resp.data["data"]["id"]

        pmt_resp = self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.project.pk}),
            self._payment_payload(invoice_id=inv_id),
            format="json",
            **self.auth_header,
        )
        pmt_id = pmt_resp.data["data"]["id"]

        # 1. Already active guard
        resp_act = self.client.post(reverse("payment-restore", kwargs={"payment_id": pmt_id}), **self.auth_header)
        self.assertEqual(resp_act.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. Soft delete payment and invoice
        self.client.delete(reverse("payment-detail", kwargs={"payment_id": pmt_id}), **self.auth_header)
        self.client.delete(reverse("invoice-detail", kwargs={"invoice_id": inv_id}), **self.auth_header)

        # 3. Restoring payment when invoice is deleted should be blocked
        resp_blocked = self.client.post(reverse("payment-restore", kwargs={"payment_id": pmt_id}), **self.auth_header)
        self.assertEqual(resp_blocked.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("invoice is deleted", resp_blocked.data["errors"]["non_field_errors"][0].lower())

        # 4. Restore invoice first, then payment restore succeeds
        self.client.post(reverse("invoice-restore", kwargs={"invoice_id": inv_id}), **self.auth_header)
        resp_ok = self.client.post(reverse("payment-restore", kwargs={"payment_id": pmt_id}), **self.auth_header)
        self.assertEqual(resp_ok.status_code, status.HTTP_200_OK)
        self.assertFalse(resp_ok.data["data"]["isDeleted"])
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="Payment",
                entity_id=pmt_id,
                action=AuditAction.UPDATE,
            ).exists()
        )

    def test_permanent_delete_invoice_guards_and_execution(self):
        inv_resp = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        inv_id = inv_resp.data["data"]["id"]

        pmt_resp = self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.project.pk}),
            self._payment_payload(invoice_id=inv_id),
            format="json",
            **self.auth_header,
        )
        pmt_id = pmt_resp.data["data"]["id"]

        # 1. Permanent delete rejected when invoice is active
        resp_active = self.client.delete(reverse("invoice-permanent-delete", kwargs={"invoice_id": inv_id}), **self.auth_header)
        self.assertEqual(resp_active.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("not deleted", resp_active.data["errors"]["non_field_errors"][0].lower())

        # 2. Soft-delete payment and invoice
        self.client.delete(reverse("payment-detail", kwargs={"payment_id": pmt_id}), **self.auth_header)
        self.client.delete(reverse("invoice-detail", kwargs={"invoice_id": inv_id}), **self.auth_header)

        # 3. Permanent delete invoice blocked while linked payment still exists (even soft-deleted!)
        resp_blocked = self.client.delete(reverse("invoice-permanent-delete", kwargs={"invoice_id": inv_id}), **self.auth_header)
        self.assertEqual(resp_blocked.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("linked payments", resp_blocked.data["errors"]["non_field_errors"][0].lower())

        # 4. Permanently delete payment first
        del_pmt = self.client.delete(reverse("payment-permanent-delete", kwargs={"payment_id": pmt_id}), **self.auth_header)
        self.assertEqual(del_pmt.status_code, status.HTTP_200_OK)
        self.assertFalse(Payment.all_objects.filter(pk=pmt_id).exists())

        # 5. Now permanently delete invoice succeeds
        del_inv = self.client.delete(reverse("invoice-permanent-delete", kwargs={"invoice_id": inv_id}), **self.auth_header)
        self.assertEqual(del_inv.status_code, status.HTTP_200_OK)
        self.assertFalse(Invoice.all_objects.filter(pk=inv_id).exists())

        # Check audit log contains permanent_deleted marker
        audit_entry = AuditLog.objects.filter(
            entity_type="Invoice",
            entity_id=inv_id,
            action=AuditAction.DELETE,
        ).order_by("-created_at").first()
        self.assertIsNotNone(audit_entry)
        self.assertTrue(audit_entry.old_value.get("permanent_deleted"))

    def test_permanent_delete_expense_and_payment_guards(self):
        exp_resp = self.client.post(
            reverse("project-expense-list-create", kwargs={"project_id": self.project.pk}),
            self._expense_payload(),
            format="json",
            **self.auth_header,
        )
        exp_id = exp_resp.data["data"]["id"]

        # Active expense permanent delete rejected
        resp_exp_act = self.client.delete(reverse("expense-permanent-delete", kwargs={"expense_id": exp_id}), **self.auth_header)
        self.assertEqual(resp_exp_act.status_code, status.HTTP_400_BAD_REQUEST)

        # Soft delete then permanent delete
        self.client.delete(reverse("expense-detail", kwargs={"expense_id": exp_id}), **self.auth_header)
        resp_exp_perm = self.client.delete(reverse("expense-permanent-delete", kwargs={"expense_id": exp_id}), **self.auth_header)
        self.assertEqual(resp_exp_perm.status_code, status.HTTP_200_OK)
        self.assertFalse(Expense.all_objects.filter(pk=exp_id).exists())

    def test_restored_records_reincluded_in_aggregations(self):
        inv_resp = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(amount="1000.00"),
            format="json",
            **self.auth_header,
        )
        inv_id = inv_resp.data["data"]["id"]

        summary1 = get_finance_summary_for_project(self.project.pk, user=self.admin)
        self.assertEqual(summary1["invoice_total"], Decimal("1000.00"))

        # Soft delete invoice
        self.client.delete(reverse("invoice-detail", kwargs={"invoice_id": inv_id}), **self.auth_header)
        summary2 = get_finance_summary_for_project(self.project.pk, user=self.admin)
        self.assertEqual(summary2["invoice_total"], Decimal("0.00"))

        # Restore invoice
        self.client.post(reverse("invoice-restore", kwargs={"invoice_id": inv_id}), **self.auth_header)
        summary3 = get_finance_summary_for_project(self.project.pk, user=self.admin)
        self.assertEqual(summary3["invoice_total"], Decimal("1000.00"))

    def test_non_admin_forbidden_for_deleted_and_restore_endpoints(self):
        non_admin = User.objects.create_user(
            email="staff@finance.test",
            password="test-staff-password-not-in-source",
        )
        token = Token.objects.create(user=non_admin)
        auth = {"HTTP_AUTHORIZATION": f"Token {token.key}"}

        # Deleted lists
        self.assertEqual(self.client.get(reverse("invoice-deleted-list"), **auth).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(reverse("expense-deleted-list"), **auth).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(reverse("payment-deleted-list"), **auth).status_code, status.HTTP_403_FORBIDDEN)

        # Restore
        self.assertEqual(self.client.post(reverse("invoice-restore", kwargs={"invoice_id": 1}), **auth).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(reverse("expense-restore", kwargs={"expense_id": 1}), **auth).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(reverse("payment-restore", kwargs={"payment_id": 1}), **auth).status_code, status.HTTP_403_FORBIDDEN)

        # Permanent delete
        self.assertEqual(self.client.delete(reverse("invoice-permanent-delete", kwargs={"invoice_id": 1}), **auth).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(reverse("expense-permanent-delete", kwargs={"expense_id": 1}), **auth).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(reverse("payment-permanent-delete", kwargs={"payment_id": 1}), **auth).status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthenticated_rejected_for_deleted_and_restore_endpoints(self):
        # Deleted lists
        self.assertEqual(self.client.get(reverse("invoice-deleted-list")).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(reverse("expense-deleted-list")).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(reverse("payment-deleted-list")).status_code, status.HTTP_401_UNAUTHORIZED)

        # Restore
        self.assertEqual(self.client.post(reverse("invoice-restore", kwargs={"invoice_id": 1})).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.post(reverse("expense-restore", kwargs={"expense_id": 1})).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.post(reverse("payment-restore", kwargs={"payment_id": 1})).status_code, status.HTTP_401_UNAUTHORIZED)

        # Permanent delete
        self.assertEqual(self.client.delete(reverse("invoice-permanent-delete", kwargs={"invoice_id": 1})).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.delete(reverse("expense-permanent-delete", kwargs={"expense_id": 1})).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.delete(reverse("payment-permanent-delete", kwargs={"payment_id": 1})).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_restore_payment_rejected_when_project_is_deleted(self):
        inv_resp = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(),
            format="json",
            **self.auth_header,
        )
        inv_id = inv_resp.data["data"]["id"]

        pmt_resp = self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.project.pk}),
            self._payment_payload(invoice_id=inv_id),
            format="json",
            **self.auth_header,
        )
        pmt_id = pmt_resp.data["data"]["id"]

        # Soft delete payment
        self.client.delete(reverse("payment-detail", kwargs={"payment_id": pmt_id}), **self.auth_header)

        # Soft delete parent project
        soft_delete_project(user=self.admin, project=self.project, request=None)

        # Restoring payment when parent project is deleted must be rejected with 400
        restore_resp = self.client.post(
            reverse("payment-restore", kwargs={"payment_id": pmt_id}),
            **self.auth_header,
        )
        self.assertEqual(restore_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(restore_resp.data["success"])
        self.assertIn("project is deleted", restore_resp.data["errors"]["non_field_errors"][0].lower())

        # Payment remains soft-deleted in DB
        payment = Payment.all_objects.get(pk=pmt_id)
        self.assertTrue(payment.is_deleted)

    def test_finance_lifecycle_full_integration(self):
        # 1. Create invoice, payment, and expense via real HTTP endpoints
        inv_resp = self.client.post(
            reverse("project-invoice-list-create", kwargs={"project_id": self.project.pk}),
            self._invoice_payload(amount="10000.00"),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(inv_resp.status_code, status.HTTP_201_CREATED)
        inv_id = inv_resp.data["data"]["id"]

        pmt_resp = self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.project.pk}),
            self._payment_payload(amount="10000.00", invoice_id=inv_id),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(pmt_resp.status_code, status.HTTP_201_CREATED)
        pmt_id = pmt_resp.data["data"]["id"]

        exp_resp = self.client.post(
            reverse("project-expense-list-create", kwargs={"project_id": self.project.pk}),
            self._expense_payload(amount="5000.00"),
            format="json",
            **self.auth_header,
        )
        self.assertEqual(exp_resp.status_code, status.HTTP_201_CREATED)
        exp_id = exp_resp.data["data"]["id"]

        # 2. Soft-delete payment, invoice, and expense
        del_pmt = self.client.delete(reverse("payment-detail", kwargs={"payment_id": pmt_id}), **self.auth_header)
        self.assertEqual(del_pmt.status_code, status.HTTP_200_OK)

        del_inv = self.client.delete(reverse("invoice-detail", kwargs={"invoice_id": inv_id}), **self.auth_header)
        self.assertEqual(del_inv.status_code, status.HTTP_200_OK)

        del_exp = self.client.delete(reverse("expense-detail", kwargs={"expense_id": exp_id}), **self.auth_header)
        self.assertEqual(del_exp.status_code, status.HTTP_200_OK)

        # 3. Verify deleted list endpoints return the deleted records with metadata
        inv_del_list = self.client.get(reverse("invoice-deleted-list"), **self.auth_header)
        self.assertEqual(inv_del_list.status_code, status.HTTP_200_OK)
        inv_item = next(x for x in inv_del_list.data["data"] if x["id"] == inv_id)
        self.assertTrue(inv_item["isDeleted"])
        self.assertEqual(inv_item["deletedBy"], self.admin.email)

        pmt_del_list = self.client.get(reverse("payment-deleted-list"), **self.auth_header)
        self.assertEqual(pmt_del_list.status_code, status.HTTP_200_OK)
        pmt_item = next(x for x in pmt_del_list.data["data"] if x["id"] == pmt_id)
        self.assertTrue(pmt_item["isDeleted"])
        self.assertEqual(pmt_item["deletedBy"], self.admin.email)

        exp_del_list = self.client.get(reverse("expense-deleted-list"), **self.auth_header)
        self.assertEqual(exp_del_list.status_code, status.HTTP_200_OK)
        exp_item = next(x for x in exp_del_list.data["data"] if x["id"] == exp_id)
        self.assertTrue(exp_item["isDeleted"])
        self.assertEqual(exp_item["deletedBy"], self.admin.email)

        # 4. Guard test: attempt permanent deletion of invoice while soft-deleted payment references it
        inv_perm_blocked = self.client.delete(reverse("invoice-permanent-delete", kwargs={"invoice_id": inv_id}), **self.auth_header)
        self.assertEqual(inv_perm_blocked.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("linked payments", inv_perm_blocked.data["errors"]["non_field_errors"][0].lower())

        # 5. Guard test: attempt restore of payment while linked invoice is still soft-deleted
        pmt_res_blocked = self.client.post(reverse("payment-restore", kwargs={"payment_id": pmt_id}), **self.auth_header)
        self.assertEqual(pmt_res_blocked.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("invoice is deleted", pmt_res_blocked.data["errors"]["non_field_errors"][0].lower())

        # 6. Restore invoice first, then restore payment and expense
        inv_res_ok = self.client.post(reverse("invoice-restore", kwargs={"invoice_id": inv_id}), **self.auth_header)
        self.assertEqual(inv_res_ok.status_code, status.HTTP_200_OK)
        self.assertFalse(inv_res_ok.data["data"]["isDeleted"])

        pmt_res_ok = self.client.post(reverse("payment-restore", kwargs={"payment_id": pmt_id}), **self.auth_header)
        self.assertEqual(pmt_res_ok.status_code, status.HTTP_200_OK)
        self.assertFalse(pmt_res_ok.data["data"]["isDeleted"])

        exp_res_ok = self.client.post(reverse("expense-restore", kwargs={"expense_id": exp_id}), **self.auth_header)
        self.assertEqual(exp_res_ok.status_code, status.HTTP_200_OK)
        self.assertFalse(exp_res_ok.data["data"]["isDeleted"])

        # 7. Soft-delete payment, invoice, and expense again
        self.client.delete(reverse("payment-detail", kwargs={"payment_id": pmt_id}), **self.auth_header)
        self.client.delete(reverse("invoice-detail", kwargs={"invoice_id": inv_id}), **self.auth_header)
        self.client.delete(reverse("expense-detail", kwargs={"expense_id": exp_id}), **self.auth_header)

        # 8. Permanently delete payment first, then invoice, then expense
        perm_pmt = self.client.delete(reverse("payment-permanent-delete", kwargs={"payment_id": pmt_id}), **self.auth_header)
        self.assertEqual(perm_pmt.status_code, status.HTTP_200_OK)
        self.assertFalse(Payment.all_objects.filter(pk=pmt_id).exists())

        perm_inv = self.client.delete(reverse("invoice-permanent-delete", kwargs={"invoice_id": inv_id}), **self.auth_header)
        self.assertEqual(perm_inv.status_code, status.HTTP_200_OK)
        self.assertFalse(Invoice.all_objects.filter(pk=inv_id).exists())

        perm_exp = self.client.delete(reverse("expense-permanent-delete", kwargs={"expense_id": exp_id}), **self.auth_header)
        self.assertEqual(perm_exp.status_code, status.HTTP_200_OK)
        self.assertFalse(Expense.all_objects.filter(pk=exp_id).exists())

        # 9. Verify persistent AuditLog entries with permanent_deleted: True
        for entity_type, entity_id in [("Payment", pmt_id), ("Invoice", inv_id), ("Expense", exp_id)]:
            log_entry = AuditLog.objects.filter(
                entity_type=entity_type,
                entity_id=entity_id,
                action=AuditAction.DELETE,
            ).order_by("-created_at", "-id").first()
            self.assertIsNotNone(log_entry)
            self.assertTrue(log_entry.old_value.get("permanent_deleted"))


class FinanceSafeMethodPermissionTests(APITestCase):
    """Focused verification of HEAD/OPTIONS safe-method handling across all 8 Finance views."""

    def setUp(self):
        from apps.accounts.models import UserRole
        from apps.projects.services import create_expense, create_invoice, create_payment

        self.founder = User.objects.create_superuser(
            email="founder@finance-safemethods.test",
            password="test-password",
            role=UserRole.FOUNDER,
        )
        self.admin_view_only = User.objects.create_user(
            email="viewonly@finance-safemethods.test",
            password="test-password",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={"finance.view": True},
        )
        self.admin_create_only = User.objects.create_user(
            email="createonly@finance-safemethods.test",
            password="test-password",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={"finance.create": True, "finance.view": False},
        )
        self.admin_update_only = User.objects.create_user(
            email="updateonly@finance-safemethods.test",
            password="test-password",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={"finance.update": True},
        )
        self.admin_delete_only = User.objects.create_user(
            email="deleteonly@finance-safemethods.test",
            password="test-password",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={"finance.delete": True},
        )
        self.admin_empty = User.objects.create_user(
            email="empty@finance-safemethods.test",
            password="test-password",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={},
        )

        self.client_a = create_client(user=self.founder, validated_data={"name": "SafeMethod Client A"}, request=None)
        self.client_b = create_client(user=self.founder, validated_data={"name": "SafeMethod Client B"}, request=None)
        self.client_user_a = User.objects.create_user(
            email="clienta@finance-safemethods.test",
            password="test-password",
            role=UserRole.CLIENT,
            client=self.client_a,
            is_staff=False,
            is_active=True,
        )

        self.project_a = create_project(
            user=self.founder,
            validated_data={"client": self.client_a, "name": "Project A", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        self.project_b = create_project(
            user=self.founder,
            validated_data={"client": self.client_b, "name": "Project B", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )

        self.invoice_a = create_invoice(
            user=self.founder,
            project_id=self.project_a.pk,
            validated_data={
                "invoice_number": "INV-SM-A",
                "amount": Decimal("10000.00"),
                "issued_date": date(2026, 6, 1),
                "due_date": date(2026, 6, 30),
                "status": InvoiceStatus.PENDING,
                "notes": "Own invoice",
            },
        )
        self.invoice_b = create_invoice(
            user=self.founder,
            project_id=self.project_b.pk,
            validated_data={
                "invoice_number": "INV-SM-B",
                "amount": Decimal("20000.00"),
                "issued_date": date(2026, 6, 1),
                "due_date": date(2026, 6, 30),
                "status": InvoiceStatus.PENDING,
                "notes": "Other invoice",
            },
        )
        self.expense_a = create_expense(
            user=self.founder,
            project_id=self.project_a.pk,
            validated_data={
                "category": "materials",
                "description": "Steel",
                "amount": Decimal("5000.00"),
                "expense_date": date(2026, 6, 2),
                "notes": "",
            },
        )
        self.payment_a = create_payment(
            user=self.founder,
            project_id=self.project_a.pk,
            validated_data={
                "invoice": self.invoice_a,
                "amount": Decimal("2500.00"),
                "payment_date": date(2026, 6, 3),
                "reference": "PAY-SM-A",
                "notes": "",
            },
        )
        self.payment_b = create_payment(
            user=self.founder,
            project_id=self.project_b.pk,
            validated_data={
                "invoice": self.invoice_b,
                "amount": Decimal("3500.00"),
                "payment_date": date(2026, 6, 3),
                "reference": "PAY-SM-B",
                "notes": "",
            },
        )

        self.auth_founder = self._auth(self.founder)
        self.auth_view_only = self._auth(self.admin_view_only)
        self.auth_create_only = self._auth(self.admin_create_only)
        self.auth_update_only = self._auth(self.admin_update_only)
        self.auth_delete_only = self._auth(self.admin_delete_only)
        self.auth_empty = self._auth(self.admin_empty)
        self.auth_client_a = self._auth(self.client_user_a)

    @staticmethod
    def _auth(user):
        return {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=user).key}"}

    def test_safe_methods_get_head_options_across_all_eight_finance_views(self):
        client_enabled_urls = [
            reverse("project-invoice-list-create", kwargs={"project_id": self.project_a.pk}),
            reverse("invoice-list"),
            reverse("invoice-detail", kwargs={"invoice_id": self.invoice_a.pk}),
            reverse("project-payment-list-create", kwargs={"project_id": self.project_a.pk}),
            reverse("payment-list"),
            reverse("payment-detail", kwargs={"payment_id": self.payment_a.pk}),
        ]
        studio_only_urls = [
            reverse("project-expense-list-create", kwargs={"project_id": self.project_a.pk}),
            reverse("expense-list"),
        ]
        all_eight_urls = client_enabled_urls + studio_only_urls

        for url in all_eight_urls:
            for method_name in ("get", "head", "options"):
                # Unauthenticated -> 401
                self.assertEqual(getattr(self.client, method_name)(url).status_code, status.HTTP_401_UNAUTHORIZED)
                # Founder -> 200
                self.assertEqual(getattr(self.client, method_name)(url, **self.auth_founder).status_code, status.HTTP_200_OK)
                # Admin with finance.view=True -> 200 (even without finance.create)
                self.assertEqual(
                    getattr(self.client, method_name)(url, **self.auth_view_only).status_code,
                    status.HTTP_200_OK,
                    f"{method_name.upper()} {url} failed for finance.view-only Admin",
                )
                # Admin with finance.create=True and finance.view=False -> 403
                self.assertEqual(
                    getattr(self.client, method_name)(url, **self.auth_create_only).status_code,
                    status.HTTP_403_FORBIDDEN,
                    f"{method_name.upper()} {url} leaked to finance.create-only Admin",
                )
                # Admin with empty restrictions -> 403
                self.assertEqual(getattr(self.client, method_name)(url, **self.auth_empty).status_code, status.HTTP_403_FORBIDDEN)

        # Client safe methods work on Client-enabled routes and are 403 on expense routes
        for url in client_enabled_urls:
            for method_name in ("get", "head", "options"):
                self.assertEqual(
                    getattr(self.client, method_name)(url, **self.auth_client_a).status_code,
                    status.HTTP_200_OK,
                    f"Client {method_name.upper()} {url} failed",
                )
        for url in studio_only_urls:
            for method_name in ("get", "head", "options"):
                self.assertEqual(getattr(self.client, method_name)(url, **self.auth_client_a).status_code, status.HTTP_403_FORBIDDEN)

        # Cross-client isolation on GET and HEAD detail/project routes remains 404
        for cross_url in (
            reverse("invoice-detail", kwargs={"invoice_id": self.invoice_b.pk}),
            reverse("payment-detail", kwargs={"payment_id": self.payment_b.pk}),
            reverse("project-invoice-list-create", kwargs={"project_id": self.project_b.pk}),
            reverse("project-payment-list-create", kwargs={"project_id": self.project_b.pk}),
        ):
            self.assertEqual(self.client.get(cross_url, **self.auth_client_a).status_code, status.HTTP_404_NOT_FOUND)
            self.assertEqual(self.client.head(cross_url, **self.auth_client_a).status_code, status.HTTP_404_NOT_FOUND)

    def test_write_permissions_post_patch_put_delete_unchanged(self):
        inv_list_url = reverse("project-invoice-list-create", kwargs={"project_id": self.project_a.pk})
        exp_list_url = reverse("project-expense-list-create", kwargs={"project_id": self.project_a.pk})
        pmt_list_url = reverse("project-payment-list-create", kwargs={"project_id": self.project_a.pk})

        inv_payload = {
            "invoice_number": "INV-W-01",
            "amount": "1500.00",
            "issued_date": "2026-06-05",
            "due_date": "2026-06-25",
            "status": InvoiceStatus.PENDING,
            "notes": "",
        }
        exp_payload = {
            "category": "labour",
            "description": "Masonry",
            "amount": "700.00",
            "expense_date": "2026-06-05",
            "notes": "",
        }
        pmt_payload = {
            "amount": "500.00",
            "payment_date": "2026-06-06",
            "reference": "PAY-W-01",
            "notes": "",
        }

        # finance.view-only & Client denied POST -> 403
        for list_url, payload in ((inv_list_url, inv_payload), (exp_list_url, exp_payload), (pmt_list_url, pmt_payload)):
            self.assertEqual(self.client.post(list_url, payload, format="json", **self.auth_view_only).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.post(list_url, payload, format="json", **self.auth_client_a).status_code, status.HTTP_403_FORBIDDEN)

        # finance.create-only Admin succeeds on POST -> 201
        inv_res = self.client.post(inv_list_url, inv_payload, format="json", **self.auth_create_only)
        exp_res = self.client.post(exp_list_url, exp_payload, format="json", **self.auth_create_only)
        pmt_res = self.client.post(pmt_list_url, pmt_payload, format="json", **self.auth_create_only)
        self.assertEqual(inv_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(exp_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(pmt_res.status_code, status.HTTP_201_CREATED)

        inv_id = inv_res.data["data"]["id"]
        exp_id = exp_res.data["data"]["id"]
        pmt_id = pmt_res.data["data"]["id"]

        inv_detail = reverse("invoice-detail", kwargs={"invoice_id": inv_id})
        exp_detail = reverse("expense-detail", kwargs={"expense_id": exp_id})
        pmt_detail = reverse("payment-detail", kwargs={"payment_id": pmt_id})

        # PATCH requires finance.update (denied for finance.view-only, finance.create-only, Client)
        for detail_url in (inv_detail, exp_detail, pmt_detail):
            self.assertEqual(self.client.patch(detail_url, {"notes": "Denied"}, format="json", **self.auth_view_only).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.patch(detail_url, {"notes": "Denied"}, format="json", **self.auth_create_only).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.patch(detail_url, {"notes": "Denied"}, format="json", **self.auth_client_a).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.patch(detail_url, {"notes": "Updated"}, format="json", **self.auth_update_only).status_code, status.HTTP_200_OK)
            # PUT without handler still returns 405 for finance.update, 403 for finance.view-only
            self.assertEqual(self.client.put(detail_url, {"notes": "PutDenied"}, format="json", **self.auth_view_only).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.put(detail_url, {"notes": "PutMethod"}, format="json", **self.auth_update_only).status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

        # DELETE requires finance.delete (denied for finance.view-only, finance.update-only, Client)
        for detail_url in (inv_detail, exp_detail, pmt_detail):
            self.assertEqual(self.client.delete(detail_url, **self.auth_view_only).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.delete(detail_url, **self.auth_update_only).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.delete(detail_url, **self.auth_client_a).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.delete(detail_url, **self.auth_delete_only).status_code, status.HTTP_200_OK)


class FinanceDeletedRestoreAndSummaryAdminMatrixTests(APITestCase):
    """M5 Category B HTTP Admin permission matrix tests for Finance /deleted/, /restore/, /permanent/, and /finance-summary/."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.fin.m5@finance.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_empty = User.objects.create_superuser(
            email="empty.fin.m5@finance.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.admin_view = User.objects.create_superuser(
            email="view.fin.m5@finance.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"finance.view": True},
        )
        self.admin_create = User.objects.create_superuser(
            email="create.fin.m5@finance.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"finance.create": True},
        )
        self.admin_delete = User.objects.create_superuser(
            email="delete.fin.m5@finance.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"finance.delete": True},
        )
        self.admin_restore = User.objects.create_superuser(
            email="restore.fin.m5@finance.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"finance.restore": True},
        )
        self.admin_projects = User.objects.create_superuser(
            email="proj.fin.m5@finance.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"projects.view": True},
        )
        self.admin_reports = User.objects.create_superuser(
            email="rep.fin.m5@finance.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"reports.view": True},
        )
        self.client_a = create_client(user=self.founder, validated_data={"name": "Fin M5 Client A"}, request=None)
        self.client_b = create_client(user=self.founder, validated_data={"name": "Fin M5 Client B"}, request=None)
        self.client_user_a = User.objects.create_user(
            email="client.a.fin.m5@finance.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_a,
            is_staff=False,
        )
        self.project_a = create_project(
            user=self.founder,
            validated_data={"client": self.client_a, "name": "Fin M5 Project A", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        self.project_b = create_project(
            user=self.founder,
            validated_data={"client": self.client_b, "name": "Fin M5 Project B", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        self.inv = create_invoice(
            user=self.founder,
            project_id=self.project_a.pk,
            validated_data={
                "invoice_number": "INV-M5-001",
                "amount": Decimal("10000.00"),
                "issued_date": date.today(),
                "due_date": date.today(),
                "status": InvoiceStatus.PENDING,
                "notes": "",
            },
        )
        self.exp = create_expense(
            user=self.founder,
            project_id=self.project_a.pk,
            validated_data={
                "category": "materials",
                "description": "Cement",
                "amount": Decimal("2500.00"),
                "expense_date": date.today(),
                "notes": "",
            },
        )
        self.pmt = create_payment(
            user=self.founder,
            project_id=self.project_a.pk,
            validated_data={
                "amount": Decimal("4000.00"),
                "payment_date": date.today(),
                "reference": "PMT-M5-001",
                "notes": "",
            },
        )
        soft_delete_payment(user=self.founder, payment=self.pmt)
        soft_delete_expense(user=self.founder, expense=self.exp)
        soft_delete_invoice(user=self.founder, invoice=self.inv)

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_finance_deleted_restore_permanent_and_summary_routes_matrix(self):
        # 1. Deleted lists (/deleted/): finance.restore OR finance.delete; view/create/empty/client -> 403
        for del_list in (
            reverse("invoice-deleted-list"),
            reverse("expense-deleted-list"),
            reverse("payment-deleted-list"),
        ):
            self.assertEqual(self.client.get(del_list).status_code, status.HTTP_401_UNAUTHORIZED)
            self.assertEqual(self.client.get(del_list, **self._auth(self.admin_restore)).status_code, status.HTTP_200_OK)
            self.assertEqual(self.client.get(del_list, **self._auth(self.admin_delete)).status_code, status.HTTP_200_OK)
            for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_projects, self.client_user_a):
                self.assertEqual(self.client.get(del_list, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # 2. Restore routes (/restore/): finance.restore only; restore Invoice -> Expense -> Payment (payment requires active invoice!)
        for restore_url in (
            reverse("invoice-restore", kwargs={"invoice_id": self.inv.pk}),
            reverse("expense-restore", kwargs={"expense_id": self.exp.pk}),
            reverse("payment-restore", kwargs={"payment_id": self.pmt.pk}),
        ):
            self.assertEqual(self.client.post(restore_url, {}, format="json").status_code, status.HTTP_401_UNAUTHORIZED)
            for denied in (self.admin_empty, self.admin_view, self.admin_create, self.admin_delete, self.client_user_a):
                self.assertEqual(self.client.post(restore_url, {}, format="json", **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.post(restore_url, {}, format="json", **self._auth(self.admin_restore)).status_code, status.HTTP_200_OK)

        # 3. Permanent delete routes: Client receives 403 (Admin 403 & Founder 200 already verified)
        soft_delete_payment(user=self.founder, payment=self.pmt)
        soft_delete_expense(user=self.founder, expense=self.exp)
        soft_delete_invoice(user=self.founder, invoice=self.inv)
        for perm_url in (
            reverse("payment-permanent-delete", kwargs={"payment_id": self.pmt.pk}),
            reverse("expense-permanent-delete", kwargs={"expense_id": self.exp.pk}),
            reverse("invoice-permanent-delete", kwargs={"invoice_id": self.inv.pk}),
        ):
            self.assertEqual(self.client.delete(perm_url, **self._auth(self.client_user_a)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.delete(perm_url, **self._auth(self.founder)).status_code, status.HTTP_200_OK)

        # 4. Project finance summary (/api/projects/<id>/finance-summary/):
        # finance.view-only Admin (without projects.view) -> 200 (with expenseTotal)
        # projects.view-only / reports.view-only / finance.create-only / empty -> 403
        # Client own -> 200 (without expenseTotal), Client other -> 404
        summary_a = reverse("project-finance-summary", kwargs={"project_id": self.project_a.pk})
        summary_b = reverse("project-finance-summary", kwargs={"project_id": self.project_b.pk})
        self.assertEqual(self.client.get(summary_a).status_code, status.HTTP_401_UNAUTHORIZED)

        res_fin_view = self.client.get(summary_a, **self._auth(self.admin_view))
        self.assertEqual(res_fin_view.status_code, status.HTTP_200_OK)
        self.assertIn("expenseTotal", res_fin_view.data["data"])

        for denied in (self.admin_empty, self.admin_create, self.admin_projects, self.admin_reports):
            self.assertEqual(self.client.get(summary_a, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        res_client_a = self.client.get(summary_a, **self._auth(self.client_user_a))
        self.assertEqual(res_client_a.status_code, status.HTTP_200_OK)
        self.assertNotIn("expenseTotal", res_client_a.data["data"])
        self.assertEqual(self.client.get(summary_b, **self._auth(self.client_user_a)).status_code, status.HTTP_404_NOT_FOUND)


class FinanceLifecycleL3RegressionTests(APITestCase):
    """L3 regression coverage for Finance deleted-project lifecycle isolation across views, selectors, services, and summaries."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="l3-founder@finance.test",
            password="test-l3-password",
            role=UserRole.FOUNDER,
        )
        self.admin_fin_view = User.objects.create_superuser(
            email="l3-fin-view@finance.test",
            password="test-l3-password",
            role=UserRole.ADMIN,
            restrictions={"finance.view": True},
        )
        self.admin_fin_create = User.objects.create_superuser(
            email="l3-fin-create@finance.test",
            password="test-l3-password",
            role=UserRole.ADMIN,
            restrictions={"finance.create": True},
        )
        self.admin_no_perm = User.objects.create_superuser(
            email="l3-no-perm@finance.test",
            password="test-l3-password",
            role=UserRole.ADMIN,
            restrictions={},
        )

        self.client_a = create_client(user=self.founder, validated_data={"name": "L3 Client A"})
        self.client_b = create_client(user=self.founder, validated_data={"name": "L3 Client B"})
        self.client_user_a = User.objects.create_user(
            email="l3-client-a@finance.test",
            password="test-l3-password",
            role=UserRole.CLIENT,
            client=self.client_a,
        )
        self.client_user_b = User.objects.create_user(
            email="l3-client-b@finance.test",
            password="test-l3-password",
            role=UserRole.CLIENT,
            client=self.client_b,
        )

        self.active_project = create_project(
            user=self.founder,
            validated_data={
                "client": self.client_a,
                "name": "L3 Active Project",
                "status": ProjectStatus.IN_PROGRESS,
            },
        )
        self.target_project = create_project(
            user=self.founder,
            validated_data={
                "client": self.client_a,
                "name": "L3 Target Project",
                "status": ProjectStatus.IN_PROGRESS,
            },
        )
        self.other_project = create_project(
            user=self.founder,
            validated_data={
                "client": self.client_b,
                "name": "L3 Client B Project",
                "status": ProjectStatus.IN_PROGRESS,
            },
        )

        # Active project baseline records
        self.active_inv = create_invoice(
            user=self.founder,
            project_id=self.active_project.pk,
            validated_data={
                "invoice_number": "INV-L3-ACT",
                "amount": Decimal("1000.00"),
                "issued_date": date(2026, 6, 1),
                "due_date": date(2026, 6, 30),
                "status": InvoiceStatus.PAID,
                "notes": "Active invoice",
            },
        )
        self.active_exp = create_expense(
            user=self.founder,
            project_id=self.active_project.pk,
            validated_data={
                "category": "materials",
                "description": "Active steel",
                "amount": Decimal("400.00"),
                "expense_date": date(2026, 6, 2),
                "notes": "",
            },
        )
        self.active_pmt = create_payment(
            user=self.founder,
            project_id=self.active_project.pk,
            validated_data={
                "invoice": self.active_inv,
                "amount": Decimal("1000.00"),
                "payment_date": date(2026, 6, 3),
                "reference": "PAY-L3-ACT",
                "notes": "",
            },
        )

        # Target project records (later soft-deleted)
        self.target_inv = create_invoice(
            user=self.founder,
            project_id=self.target_project.pk,
            validated_data={
                "invoice_number": "INV-L3-DEL",
                "amount": Decimal("5000.00"),
                "issued_date": date(2026, 6, 1),
                "due_date": date(2026, 6, 30),
                "status": InvoiceStatus.PAID,
                "notes": "Target invoice",
            },
        )
        self.target_exp = create_expense(
            user=self.founder,
            project_id=self.target_project.pk,
            validated_data={
                "category": "labor",
                "description": "Target masonry",
                "amount": Decimal("1500.00"),
                "expense_date": date(2026, 6, 2),
                "notes": "",
            },
        )
        self.target_pmt_linked = create_payment(
            user=self.founder,
            project_id=self.target_project.pk,
            validated_data={
                "invoice": self.target_inv,
                "amount": Decimal("5000.00"),
                "payment_date": date(2026, 6, 3),
                "reference": "PAY-L3-LINKED",
                "notes": "",
            },
        )
        self.target_pmt_unlinked = create_payment(
            user=self.founder,
            project_id=self.target_project.pk,
            validated_data={
                "invoice": None,
                "amount": Decimal("250.00"),
                "payment_date": date(2026, 6, 4),
                "reference": "PAY-L3-UNLINKED",
                "notes": "",
            },
        )
        # Edge case: payment on active project linked via invoice to target_project
        self.cross_linked_pmt = Payment.objects.create(
            project=self.active_project,
            invoice=self.target_inv,
            amount=Decimal("300.00"),
            payment_date=date(2026, 6, 5),
            reference="PAY-L3-CROSS-INV",
        )

    @staticmethod
    def _auth(user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_active_project_finance_records_remain_accessible_and_scoped(self):
        # Founder & finance.view Admin see active records; Client A sees own invoice/payment (not expense)
        self.assertEqual(
            self.client.get(reverse("invoice-detail", kwargs={"invoice_id": self.active_inv.pk}), **self._auth(self.admin_fin_view)).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(reverse("expense-detail", kwargs={"expense_id": self.active_exp.pk}), **self._auth(self.admin_fin_view)).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(reverse("payment-detail", kwargs={"payment_id": self.active_pmt.pk}), **self._auth(self.admin_fin_view)).status_code,
            status.HTTP_200_OK,
        )

        # Client A sees own active invoice/payment/summary without expenseTotal; denied on expense and Client B summary
        self.assertEqual(
            self.client.get(reverse("invoice-detail", kwargs={"invoice_id": self.active_inv.pk}), **self._auth(self.client_user_a)).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(reverse("payment-detail", kwargs={"payment_id": self.active_pmt.pk}), **self._auth(self.client_user_a)).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(reverse("expense-detail", kwargs={"expense_id": self.active_exp.pk}), **self._auth(self.client_user_a)).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        sum_resp = self.client.get(
            reverse("project-finance-summary", kwargs={"project_id": self.active_project.pk}),
            **self._auth(self.client_user_a),
        )
        self.assertEqual(sum_resp.status_code, status.HTTP_200_OK)
        self.assertNotIn("expenseTotal", sum_resp.data["data"])
        self.assertEqual(sum_resp.data["data"]["invoiceTotal"], "1000.00")

        # Client B cannot access Client A's active summary
        self.assertEqual(
            self.client.get(
                reverse("project-finance-summary", kwargs={"project_id": self.active_project.pk}),
                **self._auth(self.client_user_b),
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_deleted_project_isolates_invoices_expenses_payments_and_preserves_restore(self):
        from apps.dashboard.selectors import (
            get_dashboard_data,
            get_financial_summary_report,
            get_portfolio_revenue,
        )
        from apps.projects.finance_calculations import _calculate_project_finance_summary
        from apps.projects.selectors import (
            get_active_expense,
            get_active_invoice,
            get_active_payment,
            list_expenses,
            list_invoices,
            list_payments,
        )
        from apps.projects.services import (
            InvalidInvoiceError,
            ProjectNotFoundError,
            restore_project,
            update_expense,
            update_invoice,
            update_payment,
        )

        # Capture stale Python references BEFORE soft-deleting target_project
        stale_inv = Invoice.objects.select_related("project").get(pk=self.target_inv.pk)
        stale_exp = Expense.objects.select_related("project").get(pk=self.target_exp.pk)
        stale_pmt = Payment.objects.select_related("project", "invoice", "invoice__project").get(pk=self.target_pmt_linked.pk)
        stale_cross_pmt = Payment.objects.select_related("project", "invoice", "invoice__project").get(pk=self.cross_linked_pmt.pk)

        soft_delete_project(user=self.founder, project=self.target_project)

        # 1. Active list endpoints exclude deleted project's records (and payment linked to deleted project's invoice)
        for actor_auth in (self._auth(self.founder), self._auth(self.admin_fin_view), self._auth(self.client_user_a)):
            inv_list = self.client.get(reverse("invoice-list"), **actor_auth)
            self.assertEqual(inv_list.status_code, status.HTTP_200_OK)
            inv_ids = [item["id"] for item in inv_list.data["data"]]
            self.assertIn(self.active_inv.pk, inv_ids)
            self.assertNotIn(self.target_inv.pk, inv_ids)

            filtered_inv = self.client.get(f"{reverse('invoice-list')}?project_id={self.target_project.pk}", **actor_auth)
            self.assertEqual(filtered_inv.status_code, status.HTTP_200_OK)
            self.assertEqual(filtered_inv.data["data"], [])

            pmt_list = self.client.get(reverse("payment-list"), **actor_auth)
            self.assertEqual(pmt_list.status_code, status.HTTP_200_OK)
            pmt_ids = [item["id"] for item in pmt_list.data["data"]]
            self.assertIn(self.active_pmt.pk, pmt_ids)
            self.assertNotIn(self.target_pmt_linked.pk, pmt_ids)
            self.assertNotIn(self.target_pmt_unlinked.pk, pmt_ids)
            self.assertNotIn(self.cross_linked_pmt.pk, pmt_ids)

        for actor_auth in (self._auth(self.founder), self._auth(self.admin_fin_view)):
            exp_list = self.client.get(reverse("expense-list"), **actor_auth)
            self.assertEqual(exp_list.status_code, status.HTTP_200_OK)
            exp_ids = [item["id"] for item in exp_list.data["data"]]
            self.assertIn(self.active_exp.pk, exp_ids)
            self.assertNotIn(self.target_exp.pk, exp_ids)

            filtered_exp = self.client.get(f"{reverse('expense-list')}?project_id={self.target_project.pk}", **actor_auth)
            self.assertEqual(filtered_exp.status_code, status.HTTP_200_OK)
            self.assertEqual(filtered_exp.data["data"], [])

        # Project-nested list & summary routes -> 404
        for url in (
            reverse("project-invoice-list-create", kwargs={"project_id": self.target_project.pk}),
            reverse("project-expense-list-create", kwargs={"project_id": self.target_project.pk}),
            reverse("project-payment-list-create", kwargs={"project_id": self.target_project.pk}),
            reverse("project-finance-summary", kwargs={"project_id": self.target_project.pk}),
        ):
            self.assertEqual(self.client.get(url, **self._auth(self.founder)).status_code, status.HTTP_404_NOT_FOUND)

        # 2. Detail endpoints (GET, PATCH, DELETE) -> 404 for Founder & permitted Admins; cross-client logs no false denial
        client_b_denials_before = AuditLog.objects.filter(
            user=self.client_user_b, action=AuditAction.ACCESS_DENIED
        ).count()
        self.assertEqual(
            self.client.get(
                reverse("invoice-detail", kwargs={"invoice_id": self.target_inv.pk}),
                **self._auth(self.client_user_b),
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(
                reverse("payment-detail", kwargs={"payment_id": self.target_pmt_linked.pk}),
                **self._auth(self.client_user_b),
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            AuditLog.objects.filter(user=self.client_user_b, action=AuditAction.ACCESS_DENIED).count(),
            client_b_denials_before,
        )

        for detail_url in (
            reverse("invoice-detail", kwargs={"invoice_id": self.target_inv.pk}),
            reverse("expense-detail", kwargs={"expense_id": self.target_exp.pk}),
            reverse("payment-detail", kwargs={"payment_id": self.target_pmt_linked.pk}),
            reverse("payment-detail", kwargs={"payment_id": self.target_pmt_unlinked.pk}),
            reverse("payment-detail", kwargs={"payment_id": self.cross_linked_pmt.pk}),
        ):
            self.assertEqual(self.client.get(detail_url, **self._auth(self.founder)).status_code, status.HTTP_404_NOT_FOUND)
            self.assertEqual(self.client.patch(detail_url, {"notes": "Blocked"}, format="json", **self._auth(self.founder)).status_code, status.HTTP_404_NOT_FOUND)
            self.assertEqual(self.client.delete(detail_url, **self._auth(self.founder)).status_code, status.HTTP_404_NOT_FOUND)

        # Permissions remain enforced prior to 404 on detail/list endpoints
        self.assertEqual(
            self.client.get(
                reverse("invoice-detail", kwargs={"invoice_id": self.target_inv.pk}),
                **self._auth(self.admin_no_perm),
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                reverse("project-invoice-list-create", kwargs={"project_id": self.target_project.pk}),
                {"amount": "100.00", "issued_date": "2026-06-01", "due_date": "2026-06-30", "status": "pending"},
                format="json",
                **self._auth(self.admin_fin_view),
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # 3. Create & update attempts with soft-deleted project rejected via HTTP
        self.assertEqual(
            self.client.post(
                reverse("project-invoice-list-create", kwargs={"project_id": self.target_project.pk}),
                {"amount": "100.00", "issued_date": "2026-06-01", "due_date": "2026-06-30", "status": "pending"},
                format="json",
                **self._auth(self.admin_fin_create),
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post(
                reverse("project-expense-list-create", kwargs={"project_id": self.target_project.pk}),
                {"category": "misc", "description": "Blocked", "amount": "50.00", "expense_date": "2026-06-01"},
                format="json",
                **self._auth(self.admin_fin_create),
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post(
                reverse("project-payment-list-create", kwargs={"project_id": self.target_project.pk}),
                {"amount": "50.00", "payment_date": "2026-06-01"},
                format="json",
                **self._auth(self.admin_fin_create),
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        # Linking payment on active project to invoice from deleted project -> 400
        self.assertEqual(
            self.client.post(
                reverse("project-payment-list-create", kwargs={"project_id": self.active_project.pk}),
                {"invoice_id": self.target_inv.pk, "amount": "50.00", "payment_date": "2026-06-01"},
                format="json",
                **self._auth(self.admin_fin_create),
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # 4. Direct selectors & services fail closed
        self.assertNotIn(self.target_inv.pk, list(list_invoices(user=self.founder).values_list("id", flat=True)))
        self.assertNotIn(self.target_exp.pk, list(list_expenses(user=self.founder).values_list("id", flat=True)))
        active_pmt_ids = list(list_payments(user=self.founder).values_list("id", flat=True))
        self.assertNotIn(self.target_pmt_linked.pk, active_pmt_ids)
        self.assertNotIn(self.cross_linked_pmt.pk, active_pmt_ids)

        self.assertIsNone(get_active_invoice(self.target_inv.pk, user=self.founder))
        self.assertIsNone(get_active_expense(self.target_exp.pk, user=self.founder))
        self.assertIsNone(get_active_payment(self.target_pmt_linked.pk, user=self.founder))
        self.assertIsNone(get_active_payment(self.cross_linked_pmt.pk, user=self.founder))

        audit_before_service_blocks = AuditLog.objects.count()
        for failing_call in (
            lambda: update_invoice(user=self.founder, invoice=stale_inv, validated_data={"notes": "Nope"}),
            lambda: soft_delete_invoice(user=self.founder, invoice=stale_inv),
            lambda: update_expense(user=self.founder, expense=stale_exp, validated_data={"notes": "Nope"}),
            lambda: soft_delete_expense(user=self.founder, expense=stale_exp),
            lambda: update_payment(user=self.founder, payment=stale_pmt, validated_data={"notes": "Nope"}),
            lambda: update_payment(user=self.founder, payment=stale_cross_pmt, validated_data={"notes": "Nope"}),
            lambda: soft_delete_payment(user=self.founder, payment=stale_pmt),
            lambda: soft_delete_payment(user=self.founder, payment=stale_cross_pmt),
            lambda: update_invoice(user=self.founder, invoice=self.active_inv, validated_data={"project": self.target_project}),
            lambda: update_expense(user=self.founder, expense=self.active_exp, validated_data={"project": self.target_project}),
            lambda: update_payment(user=self.founder, payment=self.active_pmt, validated_data={"project": self.target_project}),
        ):
            with self.assertRaises(ProjectNotFoundError):
                failing_call()

        with self.assertRaises(InvalidInvoiceError):
            create_payment(
                user=self.founder,
                project_id=self.active_project.pk,
                validated_data={"invoice": stale_inv, "amount": Decimal("50.00"), "payment_date": date(2026, 6, 1)},
            )
        with self.assertRaises(InvalidInvoiceError):
            update_payment(
                user=self.founder,
                payment=self.active_pmt,
                validated_data={"invoice": stale_inv},
            )
        self.assertEqual(AuditLog.objects.count(), audit_before_service_blocks)

        # 5. Summary, portfolio revenue, financial report, and dashboard KPIs exclude deleted project's records
        self.assertIsNone(get_finance_summary_for_project(self.target_project.pk, user=self.founder))
        self.assertIsNone(get_project_finance_summary(self.target_project.pk, user=self.founder))
        self.assertIsNone(get_project_finance_summary(self.target_project.pk, user=self.client_user_a))

        zero_summary = _calculate_project_finance_summary(self.target_project.pk)
        self.assertEqual(zero_summary["invoice_total"], Decimal("0"))
        self.assertEqual(zero_summary["expense_total"], Decimal("0"))
        self.assertEqual(zero_summary["payment_total"], Decimal("0"))

        # Even active_project's payment_total excludes cross_linked_pmt linked to target_inv
        active_summary = get_finance_summary_for_project(self.active_project.pk, user=self.founder)
        self.assertEqual(active_summary["invoice_total"], Decimal("1000.00"))
        self.assertEqual(active_summary["expense_total"], Decimal("400.00"))
        self.assertEqual(active_summary["payment_total"], Decimal("1000.00"))

        self.assertEqual(
            get_portfolio_revenue(
                project_ids=[self.active_project.pk, self.target_project.pk],
                user=self.founder,
            ),
            Decimal("1000.00"),
        )
        fin_report = get_financial_summary_report(user=self.founder)
        self.assertEqual(fin_report["summary"]["invoice_total"], Decimal("1000.00"))
        self.assertEqual(fin_report["summary"]["expense_total"], Decimal("400.00"))
        self.assertEqual(fin_report["summary"]["payment_total"], Decimal("1000.00"))
        dashboard_data = get_dashboard_data(user=self.founder)
        self.assertEqual(dashboard_data["kpis"]["revenue"], Decimal("1000.00"))

        # 6. Historical Finance records remain preserved, and restoring the Project restores legitimate access
        self.assertTrue(Invoice.objects.filter(pk=self.target_inv.pk).exists())
        self.assertTrue(Expense.objects.filter(pk=self.target_exp.pk).exists())
        self.assertTrue(Payment.objects.filter(pk=self.target_pmt_linked.pk).exists())

        restore_project(user=self.founder, project_id=self.target_project.pk)

        self.assertIsNotNone(get_active_invoice(self.target_inv.pk, user=self.founder))
        self.assertIsNotNone(get_active_expense(self.target_exp.pk, user=self.founder))
        self.assertIsNotNone(get_active_payment(self.target_pmt_linked.pk, user=self.founder))
        self.assertEqual(
            self.client.get(
                reverse("invoice-detail", kwargs={"invoice_id": self.target_inv.pk}),
                **self._auth(self.client_user_a),
            ).status_code,
            status.HTTP_200_OK,
        )
        restored_summary = get_finance_summary_for_project(self.target_project.pk, user=self.founder)
        self.assertEqual(restored_summary["invoice_total"], Decimal("5000.00"))
        self.assertEqual(restored_summary["expense_total"], Decimal("1500.00"))
        self.assertEqual(restored_summary["payment_total"], Decimal("5250.00"))


class FinanceCrossProjectAndStaleGuardsL7M4Tests(APITestCase):
    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.l7m4@finance.test",
            password="test-password-l7m4",
            role=UserRole.FOUNDER,
        )
        token = Token.objects.create(user=self.founder)
        self.auth = {"HTTP_AUTHORIZATION": f"Token {token.key}"}

        self.crm_client = create_client(user=self.founder, validated_data={"name": "L7M4 Finance Client"})
        self.project_a = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "L7M4 Project A", "status": ProjectStatus.IN_PROGRESS},
        )
        self.project_b = create_project(
            user=self.founder,
            validated_data={"client": self.crm_client, "name": "L7M4 Project B", "status": ProjectStatus.IN_PROGRESS},
        )
        self.invoice_a = create_invoice(
            user=self.founder,
            project_id=self.project_a.pk,
            validated_data={
                "invoice_number": "INV-L7M4-A",
                "amount": Decimal("1000.00"),
                "issued_date": date(2026, 6, 1),
                "due_date": date(2026, 6, 30),
                "status": InvoiceStatus.PENDING,
            },
        )
        self.invoice_b = create_invoice(
            user=self.founder,
            project_id=self.project_b.pk,
            validated_data={
                "invoice_number": "INV-L7M4-B",
                "amount": Decimal("2000.00"),
                "issued_date": date(2026, 6, 1),
                "due_date": date(2026, 6, 30),
                "status": InvoiceStatus.PENDING,
            },
        )
        self.expense_a = create_expense(
            user=self.founder,
            project_id=self.project_a.pk,
            validated_data={
                "category": "misc",
                "description": "Initial Expense",
                "amount": Decimal("250.00"),
                "expense_date": date(2026, 6, 2),
            },
        )
        self.payment_a = create_payment(
            user=self.founder,
            project_id=self.project_a.pk,
            validated_data={
                "invoice": self.invoice_a,
                "amount": Decimal("400.00"),
                "payment_date": date(2026, 6, 3),
            },
        )

    def test_payment_invoice_cross_project_integrity_enforced(self):
        from apps.projects.services import (
            CrossProjectInvoiceError,
            InvalidInvoiceError,
            update_invoice,
            update_payment,
        )

        audit_before = AuditLog.objects.count()
        payments_before = Payment.all_objects.count()

        # 1. Create payment in project_a linked to project_b's invoice -> CrossProjectInvoiceError
        with self.assertRaises(CrossProjectInvoiceError):
            create_payment(
                user=self.founder,
                project_id=self.project_a.pk,
                validated_data={
                    "invoice": self.invoice_b,
                    "amount": Decimal("100.00"),
                    "payment_date": date(2026, 6, 4),
                },
            )

        # 2. Update payment_a to project_b's invoice -> CrossProjectInvoiceError
        with self.assertRaises(CrossProjectInvoiceError):
            update_payment(
                user=self.founder,
                payment=self.payment_a,
                validated_data={"invoice": self.invoice_b},
            )

        # 3. Update payment_a's project away from invoice_a's project without clearing invoice -> CrossProjectInvoiceError
        with self.assertRaises(CrossProjectInvoiceError):
            update_payment(
                user=self.founder,
                payment=self.payment_a,
                validated_data={"project": self.project_b},
            )

        # 4. Update invoice_a's project while active payment_a belongs to project_a -> CrossProjectInvoiceError
        with self.assertRaises(CrossProjectInvoiceError):
            update_invoice(
                user=self.founder,
                invoice=self.invoice_a,
                validated_data={"project": self.project_b},
            )

        # 5. Stale in-memory invoice belonging to project_a in memory after DB reassignment/deletion cannot bypass
        stale_invoice_b = Invoice.objects.get(pk=self.invoice_b.pk)
        stale_invoice_b.project_id = self.project_a.pk
        with self.assertRaises(CrossProjectInvoiceError):
            create_payment(
                user=self.founder,
                project_id=self.project_a.pk,
                validated_data={
                    "invoice": stale_invoice_b,
                    "amount": Decimal("100.00"),
                    "payment_date": date(2026, 6, 4),
                },
            )

        # Stale active invoice soft-deleted in DB raises InvalidInvoiceError
        inv_b2 = create_invoice(
            user=self.founder,
            project_id=self.project_b.pk,
            validated_data={
                "invoice_number": "INV-L7M4-B2",
                "amount": Decimal("300.00"),
                "issued_date": date(2026, 6, 1),
                "due_date": date(2026, 6, 30),
                "status": InvoiceStatus.PENDING,
            },
        )
        stale_deleted_inv = Invoice.objects.get(pk=inv_b2.pk)
        soft_delete_invoice(user=self.founder, invoice=inv_b2)
        with self.assertRaises(InvalidInvoiceError):
            create_payment(
                user=self.founder,
                project_id=self.project_b.pk,
                validated_data={
                    "invoice": stale_deleted_inv,
                    "amount": Decimal("50.00"),
                    "payment_date": date(2026, 6, 4),
                },
            )

        self.assertEqual(Payment.all_objects.count(), payments_before)
        # Note: inv_b2 create + soft_delete added audits, verify cross-project failures did not add extra after that
        audit_after_b2 = AuditLog.objects.count()
        resp = self.client.post(
            reverse("project-payment-list-create", kwargs={"project_id": self.project_a.pk}),
            {"invoice_id": self.invoice_b.pk, "amount": "50.00", "payment_date": "2026-06-05"},
            format="json",
            **self.auth,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertGreater(audit_after_b2, audit_before)
        self.assertEqual(AuditLog.objects.count(), audit_after_b2)

    def test_finance_stale_update_and_repeated_soft_delete_fail_closed(self):
        from apps.projects.services import (
            FinanceRecordNotFoundError,
            ProjectNotFoundError,
            update_expense,
            update_invoice,
            update_payment,
        )

        # Keep stale in-memory copies with is_deleted=False
        stale_inv = Invoice.objects.get(pk=self.invoice_a.pk)
        stale_exp = Expense.objects.get(pk=self.expense_a.pk)
        stale_pmt = Payment.objects.get(pk=self.payment_a.pk)

        soft_delete_payment(user=self.founder, payment=self.payment_a)
        soft_delete_expense(user=self.founder, expense=self.expense_a)
        soft_delete_invoice(user=self.founder, invoice=self.invoice_a)

        audit_before = AuditLog.objects.count()

        # Repeated soft delete via stale instances & stale updates raise FinanceRecordNotFoundError without resurrection
        for call in (
            lambda: update_invoice(user=self.founder, invoice=stale_inv, validated_data={"notes": "Resurrect?"}),
            lambda: soft_delete_invoice(user=self.founder, invoice=stale_inv),
            lambda: update_expense(user=self.founder, expense=stale_exp, validated_data={"notes": "Resurrect?"}),
            lambda: soft_delete_expense(user=self.founder, expense=stale_exp),
            lambda: update_payment(user=self.founder, payment=stale_pmt, validated_data={"notes": "Resurrect?"}),
            lambda: soft_delete_payment(user=self.founder, payment=stale_pmt),
            lambda: update_invoice(user=self.founder, invoice=None, validated_data={"notes": "None"}),
            lambda: soft_delete_expense(user=self.founder, expense=None),
            lambda: soft_delete_payment(user=self.founder, payment=Payment(project=self.project_a, amount=Decimal("1.00"), payment_date=date(2026, 6, 1))),
        ):
            with self.assertRaises(FinanceRecordNotFoundError):
                call()

        self.assertTrue(Invoice.all_objects.get(pk=stale_inv.pk).is_deleted)
        self.assertTrue(Expense.all_objects.get(pk=stale_exp.pk).is_deleted)
        self.assertTrue(Payment.all_objects.get(pk=stale_pmt.pk).is_deleted)
        self.assertEqual(AuditLog.objects.count(), audit_before)

        # Soft-deleted project rejects finance creates directly (L7-10)
        soft_delete_project(user=self.founder, project=self.project_b)
        with self.assertRaises(ProjectNotFoundError):
            create_invoice(
                user=self.founder,
                project_id=self.project_b.pk,
                validated_data={
                    "invoice_number": "INV-DEL-PROJ",
                    "amount": Decimal("100.00"),
                    "issued_date": date(2026, 6, 1),
                    "due_date": date(2026, 6, 30),
                    "status": InvoiceStatus.PENDING,
                },
            )
        with self.assertRaises(ProjectNotFoundError):
            create_expense(
                user=self.founder,
                project_id=self.project_b.pk,
                validated_data={
                    "category": "misc",
                    "description": "Deleted Project Expense",
                    "amount": Decimal("50.00"),
                    "expense_date": date(2026, 6, 1),
                },
            )
        with self.assertRaises(ProjectNotFoundError):
            create_payment(
                user=self.founder,
                project_id=self.project_b.pk,
                validated_data={"amount": Decimal("50.00"), "payment_date": date(2026, 6, 1)},
            )


class GlobalFinanceListM1ATests(APITestCase):
    """Finance M1-A regression tests for global list query params and GET-only permission behavior."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.m1a@finance.test",
            password="test-password-m1a",
            role=UserRole.FOUNDER,
        )
        self.admin_view_only = User.objects.create_user(
            email="viewonly.m1a@finance.test",
            password="test-password-m1a",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={"finance.view": True},
        )
        self.admin_create_only = User.objects.create_user(
            email="createonly.m1a@finance.test",
            password="test-password-m1a",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={"finance.create": True},
        )
        self.client_a = create_client(user=self.founder, validated_data={"name": "M1A Client A"})
        self.client_b = create_client(user=self.founder, validated_data={"name": "M1A Client B"})
        self.client_user_a = User.objects.create_user(
            email="clienta.m1a@finance.test",
            password="test-password-m1a",
            role=UserRole.CLIENT,
            client=self.client_a,
            is_staff=False,
            is_active=True,
        )

        self.project_a1 = create_project(
            user=self.founder,
            validated_data={"client": self.client_a, "name": "M1A Project A1", "status": ProjectStatus.IN_PROGRESS},
        )
        self.project_a2 = create_project(
            user=self.founder,
            validated_data={"client": self.client_a, "name": "M1A Project A2", "status": ProjectStatus.IN_PROGRESS},
        )
        self.project_deleted = create_project(
            user=self.founder,
            validated_data={"client": self.client_a, "name": "M1A Deleted Project", "status": ProjectStatus.IN_PROGRESS},
        )
        self.project_b = create_project(
            user=self.founder,
            validated_data={"client": self.client_b, "name": "M1A Project B", "status": ProjectStatus.IN_PROGRESS},
        )

        self.inv_a1 = create_invoice(
            user=self.founder,
            project_id=self.project_a1.pk,
            validated_data={
                "invoice_number": "INV-M1A-A1",
                "amount": Decimal("1000.00"),
                "issued_date": date(2026, 6, 1),
                "due_date": date(2026, 6, 30),
                "status": InvoiceStatus.PENDING,
            },
        )
        self.inv_a2 = create_invoice(
            user=self.founder,
            project_id=self.project_a2.pk,
            validated_data={
                "invoice_number": "INV-M1A-A2",
                "amount": Decimal("2000.00"),
                "issued_date": date(2026, 6, 1),
                "due_date": date(2026, 6, 30),
                "status": InvoiceStatus.PENDING,
            },
        )
        self.inv_deleted = create_invoice(
            user=self.founder,
            project_id=self.project_deleted.pk,
            validated_data={
                "invoice_number": "INV-M1A-DEL",
                "amount": Decimal("3000.00"),
                "issued_date": date(2026, 6, 1),
                "due_date": date(2026, 6, 30),
                "status": InvoiceStatus.PENDING,
            },
        )
        self.inv_b = create_invoice(
            user=self.founder,
            project_id=self.project_b.pk,
            validated_data={
                "invoice_number": "INV-M1A-B",
                "amount": Decimal("4000.00"),
                "issued_date": date(2026, 6, 1),
                "due_date": date(2026, 6, 30),
                "status": InvoiceStatus.PENDING,
            },
        )

        self.exp_a1 = create_expense(
            user=self.founder,
            project_id=self.project_a1.pk,
            validated_data={
                "category": "materials",
                "description": "Expense A1",
                "amount": Decimal("500.00"),
                "expense_date": date(2026, 6, 2),
            },
        )
        self.exp_a2 = create_expense(
            user=self.founder,
            project_id=self.project_a2.pk,
            validated_data={
                "category": "labour",
                "description": "Expense A2",
                "amount": Decimal("600.00"),
                "expense_date": date(2026, 6, 2),
            },
        )
        self.exp_deleted = create_expense(
            user=self.founder,
            project_id=self.project_deleted.pk,
            validated_data={
                "category": "misc",
                "description": "Expense Deleted Project",
                "amount": Decimal("700.00"),
                "expense_date": date(2026, 6, 2),
            },
        )

        self.pmt_a1 = create_payment(
            user=self.founder,
            project_id=self.project_a1.pk,
            validated_data={
                "invoice": self.inv_a1,
                "amount": Decimal("400.00"),
                "payment_date": date(2026, 6, 3),
                "reference": "PAY-M1A-A1",
            },
        )
        self.pmt_a2 = create_payment(
            user=self.founder,
            project_id=self.project_a2.pk,
            validated_data={
                "invoice": self.inv_a2,
                "amount": Decimal("500.00"),
                "payment_date": date(2026, 6, 3),
                "reference": "PAY-M1A-A2",
            },
        )
        self.pmt_deleted = create_payment(
            user=self.founder,
            project_id=self.project_deleted.pk,
            validated_data={
                "invoice": self.inv_deleted,
                "amount": Decimal("600.00"),
                "payment_date": date(2026, 6, 3),
                "reference": "PAY-M1A-DEL",
            },
        )
        self.pmt_b = create_payment(
            user=self.founder,
            project_id=self.project_b.pk,
            validated_data={
                "invoice": self.inv_b,
                "amount": Decimal("700.00"),
                "payment_date": date(2026, 6, 3),
                "reference": "PAY-M1A-B",
            },
        )

        soft_delete_project(user=self.founder, project=self.project_deleted)

        self.auth_founder = self._auth(self.founder)
        self.auth_view_only = self._auth(self.admin_view_only)
        self.auth_create_only = self._auth(self.admin_create_only)
        self.auth_client_a = self._auth(self.client_user_a)

    @staticmethod
    def _auth(user):
        return {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=user).key}"}

    def test_global_list_endpoints_accept_project_id_and_camel_case_projectId(self):
        studio_endpoints = (
            (reverse("invoice-list"), self.inv_a1.pk, {self.inv_a2.pk, self.inv_deleted.pk, self.inv_b.pk}),
            (reverse("expense-list"), self.exp_a1.pk, {self.exp_a2.pk, self.exp_deleted.pk}),
            (reverse("payment-list"), self.pmt_a1.pk, {self.pmt_a2.pk, self.pmt_deleted.pk, self.pmt_b.pk}),
        )

        for url, expected_id, excluded_ids in studio_endpoints:
            for actor_auth in (self.auth_founder, self.auth_view_only):
                for param_name in ("project_id", "projectId"):
                    resp = self.client.get(f"{url}?{param_name}={self.project_a1.pk}", **actor_auth)
                    self.assertEqual(resp.status_code, status.HTTP_200_OK, f"{url}?{param_name} failed")
                    ids = [item["id"] for item in resp.data["data"]]
                    self.assertEqual(ids, [expected_id])
                    for excluded_id in excluded_ids:
                        self.assertNotIn(excluded_id, ids)

                    deleted_resp = self.client.get(f"{url}?{param_name}={self.project_deleted.pk}", **actor_auth)
                    self.assertEqual(deleted_resp.status_code, status.HTTP_200_OK)
                    self.assertEqual(deleted_resp.data["data"], [])

                    for bad_val in ("abc", "-1"):
                        invalid_resp = self.client.get(f"{url}?{param_name}={bad_val}", **actor_auth)
                        self.assertEqual(invalid_resp.status_code, status.HTTP_400_BAD_REQUEST)
                        self.assertFalse(invalid_resp.data["success"])
                        self.assertIn("project_id", invalid_resp.data["errors"])

        # Client scoping respected with both project_id and projectId
        for url, expected_id in (
            (reverse("invoice-list"), self.inv_a1.pk),
            (reverse("payment-list"), self.pmt_a1.pk),
        ):
            for param_name in ("project_id", "projectId"):
                own_resp = self.client.get(f"{url}?{param_name}={self.project_a1.pk}", **self.auth_client_a)
                self.assertEqual(own_resp.status_code, status.HTTP_200_OK)
                self.assertEqual([item["id"] for item in own_resp.data["data"]], [expected_id])

                other_resp = self.client.get(f"{url}?{param_name}={self.project_b.pk}", **self.auth_client_a)
                self.assertEqual(other_resp.status_code, status.HTTP_200_OK)
                self.assertEqual(other_resp.data["data"], [])

                del_resp = self.client.get(f"{url}?{param_name}={self.project_deleted.pk}", **self.auth_client_a)
                self.assertEqual(del_resp.status_code, status.HTTP_200_OK)
                self.assertEqual(del_resp.data["data"], [])

    def test_global_list_get_only_permissions_and_method_not_allowed(self):
        client_enabled = (
            reverse("invoice-list"),
            reverse("payment-list"),
        )
        studio_only = (reverse("expense-list"),)
        all_urls = client_enabled + studio_only

        for url in all_urls:
            # Safe methods continue using finance.view
            for safe_method in ("get", "head", "options"):
                self.assertEqual(getattr(self.client, safe_method)(url).status_code, status.HTTP_401_UNAUTHORIZED)
                self.assertEqual(getattr(self.client, safe_method)(url, **self.auth_view_only).status_code, status.HTTP_200_OK)
                self.assertEqual(getattr(self.client, safe_method)(url, **self.auth_create_only).status_code, status.HTTP_403_FORBIDDEN)

            # Authenticated studio users with finance.view (without finance.create) get 405 on unsupported writes
            for write_method in ("post", "put", "patch", "delete"):
                self.assertEqual(
                    getattr(self.client, write_method)(url, {}, format="json", **self.auth_view_only).status_code,
                    status.HTTP_405_METHOD_NOT_ALLOWED,
                    f"{write_method.upper()} {url} should return 405 for finance.view Admin",
                )
                self.assertEqual(
                    getattr(self.client, write_method)(url, {}, format="json", **self.auth_founder).status_code,
                    status.HTTP_405_METHOD_NOT_ALLOWED,
                )
                self.assertEqual(
                    getattr(self.client, write_method)(url, {}, format="json", **self.auth_create_only).status_code,
                    status.HTTP_403_FORBIDDEN,
                )

            # Client POST remains 403 Forbidden
            self.assertEqual(
                self.client.post(url, {}, format="json", **self.auth_client_a).status_code,
                status.HTTP_403_FORBIDDEN,
            )

        for url in client_enabled:
            for safe_method in ("get", "head", "options"):
                self.assertEqual(getattr(self.client, safe_method)(url, **self.auth_client_a).status_code, status.HTTP_200_OK)
        for url in studio_only:
            for safe_method in ("get", "head", "options"):
                self.assertEqual(getattr(self.client, safe_method)(url, **self.auth_client_a).status_code, status.HTTP_403_FORBIDDEN)


class GlobalFinanceSummaryM1BTests(APITestCase):
    """Finance M1-B regression tests for GET /api/finance/summary/ and get_global_finance_summary()."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.m1b@finance.test",
            password="test-password-m1b",
            role=UserRole.FOUNDER,
        )
        self.admin_finance_view = User.objects.create_user(
            email="finview.m1b@finance.test",
            password="test-password-m1b",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={"finance.view": True},
        )
        self.admin_projects_only = User.objects.create_user(
            email="projonly.m1b@finance.test",
            password="test-password-m1b",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={"projects.view": True},
        )
        self.admin_reports_only = User.objects.create_user(
            email="reponly.m1b@finance.test",
            password="test-password-m1b",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={"reports.view": True},
        )
        self.admin_create_only = User.objects.create_user(
            email="createonly.m1b@finance.test",
            password="test-password-m1b",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={"finance.create": True},
        )
        self.admin_empty = User.objects.create_user(
            email="empty.m1b@finance.test",
            password="test-password-m1b",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=True,
            restrictions={},
        )
        self.admin_inactive = User.objects.create_user(
            email="inactive.m1b@finance.test",
            password="test-password-m1b",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=False,
            restrictions={"finance.view": True},
        )
        self.cofounder = User(
            email="cofounder.m1b@finance.test",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            is_active=True,
            restrictions={"finance.view": True},
        )
        self.cofounder.set_password("test-password-m1b")
        self.cofounder.save()

        self.client_a = create_client(user=self.founder, validated_data={"name": "M1B Client A"})
        self.client_b = create_client(user=self.founder, validated_data={"name": "M1B Client B"})
        self.client_empty = create_client(user=self.founder, validated_data={"name": "M1B Empty Client"})

        self.client_user_a = User.objects.create_user(
            email="clienta.m1b@finance.test",
            password="test-password-m1b",
            role=UserRole.CLIENT,
            client=self.client_a,
            is_staff=False,
            is_active=True,
        )
        self.client_user_empty = User.objects.create_user(
            email="clientempty.m1b@finance.test",
            password="test-password-m1b",
            role=UserRole.CLIENT,
            client=self.client_empty,
            is_staff=False,
            is_active=True,
        )

        self.project_a1 = create_project(
            user=self.founder,
            validated_data={"client": self.client_a, "name": "M1B Alpha", "status": ProjectStatus.IN_PROGRESS},
        )
        self.project_a_deleted = create_project(
            user=self.founder,
            validated_data={"client": self.client_a, "name": "M1B Alpha Deleted", "status": ProjectStatus.IN_PROGRESS},
        )
        self.project_b1 = create_project(
            user=self.founder,
            validated_data={"client": self.client_b, "name": "M1B Beta", "status": ProjectStatus.IN_PROGRESS},
        )
        self.project_empty_del = create_project(
            user=self.founder,
            validated_data={"client": self.client_empty, "name": "M1B Empty Deleted", "status": ProjectStatus.IN_PROGRESS},
        )

        today = timezone.localdate()
        past_due = today - timedelta(days=5)
        future_due = today + timedelta(days=10)

        # Project A1: paid + overdue pending + cancelled + soft-deleted invoice
        create_invoice(
            user=self.founder,
            project_id=self.project_a1.pk,
            validated_data={
                "invoice_number": "INV-M1B-A1-PAID",
                "amount": Decimal("1000.33"),
                "issued_date": today - timedelta(days=15),
                "due_date": today - timedelta(days=1),
                "status": InvoiceStatus.PAID,
            },
        )
        create_invoice(
            user=self.founder,
            project_id=self.project_a1.pk,
            validated_data={
                "invoice_number": "INV-M1B-A1-OVERDUE",
                "amount": Decimal("250.17"),
                "issued_date": past_due - timedelta(days=10),
                "due_date": past_due,
                "status": InvoiceStatus.PENDING,
            },
        )
        create_invoice(
            user=self.founder,
            project_id=self.project_a1.pk,
            validated_data={
                "invoice_number": "INV-M1B-A1-CANCEL",
                "amount": Decimal("500.00"),
                "issued_date": today,
                "due_date": past_due,
                "status": InvoiceStatus.CANCELLED,
            },
        )
        inv_a1_del = create_invoice(
            user=self.founder,
            project_id=self.project_a1.pk,
            validated_data={
                "invoice_number": "INV-M1B-A1-DEL",
                "amount": Decimal("999.99"),
                "issued_date": today,
                "due_date": future_due,
                "status": InvoiceStatus.PENDING,
            },
        )
        pmt_on_deleted_inv = create_payment(
            user=self.founder,
            project_id=self.project_a1.pk,
            validated_data={
                "invoice": inv_a1_del,
                "amount": Decimal("111.11"),
                "payment_date": today,
                "reference": "PAY-M1B-DELINV",
            },
        )
        soft_delete_payment(user=self.founder, payment=pmt_on_deleted_inv)
        soft_delete_invoice(user=self.founder, invoice=inv_a1_del)

        create_expense(
            user=self.founder,
            project_id=self.project_a1.pk,
            validated_data={
                "category": "materials",
                "description": "Active Expense A1",
                "amount": Decimal("300.50"),
                "expense_date": today,
            },
        )
        exp_a1_del = create_expense(
            user=self.founder,
            project_id=self.project_a1.pk,
            validated_data={
                "category": "misc",
                "description": "Deleted Expense A1",
                "amount": Decimal("888.88"),
                "expense_date": today,
            },
        )
        soft_delete_expense(user=self.founder, expense=exp_a1_del)

        create_payment(
            user=self.founder,
            project_id=self.project_a1.pk,
            validated_data={
                "amount": Decimal("1000.33"),
                "payment_date": today,
                "reference": "PAY-M1B-A1",
            },
        )

        # Project B1: non-overdue pending invoice + expense + payment
        create_invoice(
            user=self.founder,
            project_id=self.project_b1.pk,
            validated_data={
                "invoice_number": "INV-M1B-B1-PEND",
                "amount": Decimal("400.25"),
                "issued_date": today,
                "due_date": future_due,
                "status": InvoiceStatus.PENDING,
            },
        )
        create_expense(
            user=self.founder,
            project_id=self.project_b1.pk,
            validated_data={
                "category": "labour",
                "description": "Active Expense B1",
                "amount": Decimal("100.25"),
                "expense_date": today,
            },
        )
        create_payment(
            user=self.founder,
            project_id=self.project_b1.pk,
            validated_data={
                "amount": Decimal("200.00"),
                "payment_date": today,
                "reference": "PAY-M1B-B1",
            },
        )

        # Soft-deleted projects with active-before-deletion finance records (must be excluded)
        create_invoice(
            user=self.founder,
            project_id=self.project_a_deleted.pk,
            validated_data={
                "invoice_number": "INV-M1B-PADEL",
                "amount": Decimal("7777.00"),
                "issued_date": today,
                "due_date": future_due,
                "status": InvoiceStatus.PENDING,
            },
        )
        create_invoice(
            user=self.founder,
            project_id=self.project_empty_del.pk,
            validated_data={
                "invoice_number": "INV-M1B-EMPTYDEL",
                "amount": Decimal("666.00"),
                "issued_date": today,
                "due_date": future_due,
                "status": InvoiceStatus.PENDING,
            },
        )
        soft_delete_project(user=self.founder, project=self.project_a_deleted)
        soft_delete_project(user=self.founder, project=self.project_empty_del)

        self.url = reverse("finance-summary")
        self.auth_founder = self._auth(self.founder)
        self.auth_fin_view = self._auth(self.admin_finance_view)
        self.auth_projects_only = self._auth(self.admin_projects_only)
        self.auth_reports_only = self._auth(self.admin_reports_only)
        self.auth_create_only = self._auth(self.admin_create_only)
        self.auth_empty = self._auth(self.admin_empty)
        self.auth_inactive = self._auth(self.admin_inactive)
        self.auth_cofounder = self._auth(self.cofounder)
        self.auth_client_a = self._auth(self.client_user_a)
        self.auth_client_empty = self._auth(self.client_user_empty)

    @staticmethod
    def _auth(user):
        return {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=user).key}"}

    def test_authentication_permissions_and_method_handling(self):
        # Unauthenticated -> 401
        for method_name in ("get", "head", "options", "post"):
            self.assertEqual(getattr(self.client, method_name)(self.url).status_code, status.HTTP_401_UNAUTHORIZED)

        # Studio permitted actors -> 200 on GET/HEAD/OPTIONS, 405 on unsupported write methods
        for actor_auth in (self.auth_founder, self.auth_fin_view):
            for safe_method in ("get", "head", "options"):
                self.assertEqual(getattr(self.client, safe_method)(self.url, **actor_auth).status_code, status.HTTP_200_OK)
            for write_method in ("post", "put", "patch", "delete"):
                self.assertEqual(
                    getattr(self.client, write_method)(self.url, {}, format="json", **actor_auth).status_code,
                    status.HTTP_405_METHOD_NOT_ALLOWED,
                )

        # Studio denied actors -> 403 (inactive returns 401 on TokenAuthentication or 403)
        for denied_auth in (
            self.auth_projects_only,
            self.auth_reports_only,
            self.auth_create_only,
            self.auth_empty,
            self.auth_cofounder,
        ):
            self.assertEqual(self.client.get(self.url, **denied_auth).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.post(self.url, {}, format="json", **denied_auth).status_code, status.HTTP_403_FORBIDDEN)

        self.assertIn(
            self.client.get(self.url, **self.auth_inactive).status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

        # Direct selector enforcement
        from django.contrib.auth.models import AnonymousUser
        from rest_framework.exceptions import PermissionDenied
        from apps.projects.selectors import get_global_finance_summary

        for denied_user in (
            None,
            AnonymousUser(),
            self.admin_inactive,
            self.admin_projects_only,
            self.admin_reports_only,
            self.admin_create_only,
            self.admin_empty,
            self.cofounder,
        ):
            with self.assertRaises(PermissionDenied):
                get_global_finance_summary(user=denied_user)

    def test_global_summary_calculation_correctness_and_report_parity(self):
        from apps.dashboard.selectors import _build_financial_summary_report

        resp = self.client.get(self.url, **self.auth_fin_view)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])

        data = resp.data["data"]
        # Exact totals across active projects A1 + B1 (excluding deleted project A_deleted/EmptyDel and deleted records; preserving cancelled INV in invoiceTotal)
        # A1 invoiceTotal: 1000.33 + 250.17 + 500.00 = 1750.50; B1: 400.25 -> 2150.75
        self.assertEqual(data["invoiceTotal"], "2150.75")
        self.assertEqual(data["expenseTotal"], "400.75")
        self.assertEqual(data["paymentTotal"], "1200.33")
        self.assertEqual(data["paidAmount"], "1000.33")
        self.assertEqual(data["outstandingAmount"], "650.42")
        self.assertEqual(data["pendingInvoiceTotal"], "650.42")
        self.assertEqual(data["overdueInvoiceCount"], 1)
        self.assertEqual(data["overdueInvoiceAmount"], "250.17")

        expected_keys = {
            "invoiceTotal",
            "expenseTotal",
            "paymentTotal",
            "paidAmount",
            "outstandingAmount",
            "pendingInvoiceTotal",
            "overdueInvoiceCount",
            "overdueInvoiceAmount",
            "projects",
        }
        self.assertEqual(set(data.keys()), expected_keys)
        self.assertIsInstance(data["overdueInvoiceCount"], int)
        self.assertIsInstance(data["projects"], list)

        # Matches _build_financial_summary_report() identically
        report = _build_financial_summary_report()
        self.assertEqual(Decimal(data["invoiceTotal"]), report["summary"]["invoice_total"])
        self.assertEqual(Decimal(data["expenseTotal"]), report["summary"]["expense_total"])
        self.assertEqual(Decimal(data["paymentTotal"]), report["summary"]["payment_total"])
        self.assertEqual(Decimal(data["paidAmount"]), report["summary"]["paid_amount"])
        self.assertEqual(Decimal(data["outstandingAmount"]), report["summary"]["outstanding_amount"])
        self.assertEqual(data["overdueInvoiceCount"], report["summary"]["overdue_invoice_count"])
        self.assertEqual(Decimal(data["overdueInvoiceAmount"]), report["summary"]["overdue_invoice_amount"])

        project_ids = {row["projectId"] for row in data["projects"]}
        self.assertEqual(project_ids, {self.project_a1.pk, self.project_b1.pk})
        self.assertNotIn(self.project_a_deleted.pk, project_ids)
        self.assertNotIn(self.project_empty_del.pk, project_ids)

        row_a1 = next(row for row in data["projects"] if row["projectId"] == self.project_a1.pk)
        proj_a1_summary = get_finance_summary_for_project(self.project_a1.pk, user=self.founder)
        self.assertEqual(Decimal(row_a1["invoiceTotal"]), proj_a1_summary["invoice_total"])
        self.assertEqual(Decimal(row_a1["expenseTotal"]), proj_a1_summary["expense_total"])
        self.assertEqual(Decimal(row_a1["paidAmount"]), proj_a1_summary["paid_amount"])
        self.assertEqual(Decimal(row_a1["outstandingAmount"]), proj_a1_summary["outstanding_amount"])

    def test_client_isolation_safe_allowlist_and_empty_portfolio(self):
        # Client safe methods -> 200; write methods -> 403
        for safe_method in ("get", "head", "options"):
            self.assertEqual(getattr(self.client, safe_method)(self.url, **self.auth_client_a).status_code, status.HTTP_200_OK)
        for write_method in ("post", "put", "patch", "delete"):
            self.assertEqual(
                getattr(self.client, write_method)(self.url, {}, format="json", **self.auth_client_a).status_code,
                status.HTTP_403_FORBIDDEN,
            )

        resp_a = self.client.get(self.url, **self.auth_client_a)
        self.assertEqual(resp_a.status_code, status.HTTP_200_OK)
        self.assertTrue(resp_a.data["success"])
        data_a = resp_a.data["data"]

        # Only Client A's totals (project A1 only; B1 and deleted projects excluded)
        self.assertEqual(data_a["invoiceTotal"], "1750.50")
        self.assertEqual(data_a["paidAmount"], "1000.33")
        self.assertEqual(data_a["outstandingAmount"], "250.17")
        self.assertEqual(data_a["pendingInvoiceTotal"], "250.17")

        # Strict allowlist: no studio-only or internal fields exposed
        self.assertEqual(
            set(data_a.keys()),
            {"invoiceTotal", "paidAmount", "outstandingAmount", "pendingInvoiceTotal", "projects"},
        )
        for forbidden_key in (
            "expenseTotal",
            "paymentTotal",
            "overdueInvoiceCount",
            "overdueInvoiceAmount",
        ):
            self.assertNotIn(forbidden_key, data_a)

        self.assertEqual(len(data_a["projects"]), 1)
        proj_row = data_a["projects"][0]
        self.assertEqual(proj_row["projectId"], self.project_a1.pk)
        self.assertEqual(proj_row["projectName"], "M1B Alpha")
        self.assertEqual(
            set(proj_row.keys()),
            {"projectId", "projectName", "invoiceTotal", "paidAmount", "outstandingAmount", "pendingInvoiceTotal"},
        )

        # Client with no active projects receives safe zero summary
        resp_empty = self.client.get(self.url, **self.auth_client_empty)
        self.assertEqual(resp_empty.status_code, status.HTTP_200_OK)
        self.assertEqual(
            resp_empty.data["data"],
            {
                "invoiceTotal": "0.00",
                "paidAmount": "0.00",
                "outstandingAmount": "0.00",
                "pendingInvoiceTotal": "0.00",
                "projects": [],
            },
        )







