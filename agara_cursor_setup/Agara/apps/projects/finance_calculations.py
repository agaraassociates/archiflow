from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import UserRole
from apps.core.permissions import (
    enforce_permission,
    has_active_client_profile,
    is_active_authenticated_user,
    log_cross_project_client_denial,
)
from apps.projects.constants import InvoiceStatus
from apps.projects.models import Expense, Invoice, Payment, Project


def get_invoice_display_status(invoice):
    """Return API-facing invoice status including computed overdue."""
    if invoice.status == InvoiceStatus.PAID:
        return "paid"
    if invoice.status == InvoiceStatus.CANCELLED:
        return "cancelled"
    if is_invoice_overdue(invoice):
        return "overdue"
    return InvoiceStatus.PENDING


def is_invoice_overdue(invoice):
    """Return True when a pending invoice is past its due date."""
    if invoice.status != InvoiceStatus.PENDING:
        return False
    return invoice.due_date < timezone.localdate()


def _calculate_project_finance_summary(project_id):
    """Private pure aggregate helper used only after caller authorization."""
    invoices = Invoice.objects.filter(project_id=project_id, project__is_deleted=False)
    expenses = Expense.objects.filter(project_id=project_id, project__is_deleted=False)
    payments = Payment.objects.filter(
        Q(project_id=project_id, project__is_deleted=False),
        Q(invoice__isnull=True) | (Q(invoice__is_deleted=False) & Q(invoice__project__is_deleted=False)),
    )

    invoice_total = invoices.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    expense_total = expenses.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    payment_total = payments.aggregate(total=Sum("amount"))["total"] or Decimal("0")

    paid_amount = (
        invoices.filter(status=InvoiceStatus.PAID).aggregate(total=Sum("amount"))["total"]
        or Decimal("0")
    )
    pending_invoices = invoices.filter(status=InvoiceStatus.PENDING)
    pending_invoice_total = (
        pending_invoices.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    )

    today = timezone.localdate()
    overdue_invoices = pending_invoices.filter(due_date__lt=today)
    overdue_invoice_count = overdue_invoices.count()
    overdue_invoice_amount = (
        overdue_invoices.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    )

    return {
        "invoice_total": invoice_total,
        "expense_total": expense_total,
        "payment_total": payment_total,
        "paid_amount": paid_amount,
        "outstanding_amount": pending_invoice_total,
        "pending_invoice_total": pending_invoice_total,
        "overdue_invoice_count": overdue_invoice_count,
        "overdue_invoice_amount": overdue_invoice_amount,
    }


def get_project_finance_summary(project_id, user=None):
    """
    Aggregate finance totals for a project with fail-closed caller authorization.
    - Missing / unauthenticated / inactive / deprecated Co-Founder / invalid role: PermissionDenied.
    - Admin: requires `finance.view`.
    - Founder: full summary.
    - Client (Client Portal exception): own active project only, with `expense_total` removed;
      cross-client or deleted project returns `None`.
    """
    if not is_active_authenticated_user(user):
        raise PermissionDenied("Authentication is required to view project financial summary.")

    if getattr(user, "role", None) == UserRole.CLIENT:
        if not has_active_client_profile(user):
            return None
        if not Project.objects.filter(pk=project_id, client_id=user.client_id).exists():
            if Project.objects.filter(pk=project_id).exists():
                log_cross_project_client_denial(user, entity_type="Project", entity_id=project_id)
            return None
        summary = _calculate_project_finance_summary(project_id)
        summary.pop("expense_total", None)
        return summary

    enforce_permission(user, "finance.view", entity_type="FinanceSummary", entity_id=project_id)
    if not Project.objects.filter(pk=project_id).exists():
        return None
    return _calculate_project_finance_summary(project_id)
