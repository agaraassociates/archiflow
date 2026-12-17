from datetime import date, time, timedelta
from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.boq.models import BOQ, BOQCategory, BOQFloorArea, BOQItem
from apps.boq.selectors import (
    get_active_boq,
    get_active_category as get_active_boq_category,
    get_active_floor_area,
    get_active_item as get_active_boq_item,
    get_active_project as get_active_boq_project,
    get_boq_total,
    get_category_total,
    get_deleted_boq,
    get_floor_area_total,
    list_boqs,
    list_categories as list_boq_categories,
    list_deleted_boqs,
    list_floor_areas,
    list_items as list_boq_items,
)
from apps.calendar.constants import CalendarEventType, MilestoneStatus
from apps.calendar.models import CalendarEvent, ProjectMilestone
from apps.calendar.selectors import (
    get_active_calendar_event,
    get_active_project_milestone,
    get_upcoming_calendar_events,
    list_calendar_events,
    list_project_milestones,
)
from apps.clients.models import Client, ClientCommunication
from apps.clients.selectors import (
    get_active_client,
    get_client_communication,
    get_deleted_client,
    list_client_communications,
    list_clients,
    list_deleted_clients,
)
from apps.configuration.models import CompanySettings
from apps.configuration.selectors import get_company_settings
from apps.core.permissions import CANONICAL_PERMISSIONS
from apps.dashboard.business_alerts import _payment_alerts, get_business_alerts
from apps.dashboard.constants import ReportType
from apps.dashboard.selectors import (
    get_active_boq_value,
    get_boq_summary_report,
    get_client_dashboard_data,
    get_client_portfolio_report,
    get_dashboard_data,
    get_execution_progress_percent,
    get_financial_summary_report,
    get_pending_approvals_count,
    get_portfolio_revenue,
    get_project_summary_report,
    get_report_data,
)
from apps.dashboard.services import generate_report_pdf_document
from apps.designs.constants import DesignStatus, DesignType
from apps.designs.models import Design
from apps.designs.selectors import (
    get_active_design,
    get_active_project as get_active_design_project,
    get_any_design,
    get_deleted_design,
    list_deleted_designs,
    list_designs,
)
from apps.documents.constants import DocumentStatus, DocumentType
from apps.documents.models import Document
from apps.documents.selectors import (
    get_active_document,
    get_deleted_document,
    list_deleted_documents,
    list_documents,
)
from apps.materials.models import Material, MaterialCategory, MaterialSubcategory
from apps.materials.selectors import (
    get_active_category as get_active_mat_cat,
    get_active_material,
    get_active_subcategory,
    get_deleted_category as get_deleted_mat_cat,
    get_deleted_material,
    get_deleted_subcategory,
    list_categories as list_mat_cats,
    list_deleted_categories as list_deleted_mat_cats,
    list_deleted_materials,
    list_deleted_subcategories,
    list_materials,
    list_subcategories,
)
from apps.projects.constants import InvoiceStatus, ProjectStatus, QueryStatus, TaskColumn
from apps.projects.finance_calculations import get_project_finance_summary
from apps.projects.models import (
    ClientQuery,
    ClientQueryComment,
    DailyLog,
    Expense,
    Invoice,
    Payment,
    Project,
    ProjectTask,
    SiteIssue,
)
from apps.projects.selectors import (
    get_active_expense,
    get_active_invoice,
    get_active_payment,
    get_active_project,
    get_daily_log,
    get_deleted_expense,
    get_deleted_invoice,
    get_deleted_payment,
    get_deleted_project,
    get_finance_summary_for_project,
    get_project_site_progress,
    get_project_task,
    get_query,
    get_query_comment,
    get_site_issue,
    list_active_projects,
    list_completed_projects,
    list_deleted_expenses,
    list_deleted_invoices,
    list_deleted_payments,
    list_deleted_projects,
    list_expenses,
    list_invoices,
    list_payments,
    list_project_daily_logs,
    list_project_queries,
    list_project_site_issues,
    list_project_tasks,
    list_projects,
    list_query_comments,
)
from apps.quotations.constants import LineItemSource, QuotationStatus
from apps.quotations.models import Quotation, QuotationLineItem, QuotationVersion
from apps.quotations.selectors import (
    get_active_quotation,
    get_boq_item_for_quotation,
    get_current_quotation_version,
    get_deleted_quotation,
    get_line_item,
    get_quotation_version,
    list_deleted_quotations,
    list_line_items,
    list_quotation_versions,
    list_quotations,
)


class Risk06Milestone3SelectorAuthorizationTests(TestCase):
    """Comprehensive authorization & fail-closed tests for RISK-06 Milestone 3."""

    def setUp(self):
        self.today = timezone.localdate()
        self.settings_obj = CompanySettings.objects.create(
            name="Agara M3 Studio",
            email="m3@agara.test",
            phone="+91 9111111111",
        )

        self.founder = User.objects.create_user(
            email="m3.founder@agara.test",
            password="StrongPass123!",
            role=UserRole.FOUNDER,
            is_staff=True,
            is_superuser=True,
        )
        self.inactive_founder = User.objects.create_user(
            email="m3.inactive.founder@agara.test",
            password="StrongPass123!",
            role=UserRole.FOUNDER,
            is_staff=True,
            is_active=False,
        )

        self.admin_empty = User.objects.create_user(
            email="m3.empty.admin@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={},
        )
        self.admin_inactive = User.objects.create_user(
            email="m3.inactive.admin@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=False,
            restrictions={perm: True for perm in CANONICAL_PERMISSIONS},
        )
        self.admin_reports_only = User.objects.create_user(
            email="m3.reports.admin@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"reports.view": True},
        )
        self.admin_export_only = User.objects.create_user(
            email="m3.export.admin@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"reports.export": True},
        )
        self.admin_export_with_fin = User.objects.create_user(
            email="m3.export.fin.admin@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"reports.export": True, "finance.view": True},
        )
        self.admin_fin_view = User.objects.create_user(
            email="m3.fin.view@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"finance.view": True},
        )
        self.admin_fin_update = User.objects.create_user(
            email="m3.fin.update@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"finance.update": True},
        )
        self.admin_fin_delete = User.objects.create_user(
            email="m3.fin.delete@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"finance.delete": True},
        )
        self.admin_settings_view = User.objects.create_user(
            email="m3.settings.view@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"settings.view": True},
        )
        self.admin_settings_update = User.objects.create_user(
            email="m3.settings.update@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"settings.update": True},
        )

        # Legacy CO_FOUNDER persisted directly via ORM (never permitted anywhere)
        self.cofounder = User(
            email="m3.legacy.cofounder@agara.test",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            is_superuser=True,
            is_active=True,
            restrictions={perm: True for perm in CANONICAL_PERMISSIONS},
        )
        self.cofounder.set_password("StrongPass123!")
        self.cofounder.save()

        self.invalid_role_user = SimpleNamespace(
            pk=999901,
            is_authenticated=True,
            is_active=True,
            is_superuser=True,
            role="superadmin",
            restrictions={perm: True for perm in CANONICAL_PERMISSIONS},
        )

        # Clients & Client Portal users
        self.client_a = Client.objects.create(name="Client A", email="ca@agara.test")
        self.client_b = Client.objects.create(name="Client B", email="cb@agara.test")
        self.deleted_client = Client.all_objects.create(
            name="Deleted Client",
            email="delc@agara.test",
            is_deleted=True,
            deleted_at=timezone.now(),
            deleted_by=self.founder,
        )

        self.client_user_a = User.objects.create_user(
            email="m3.client.a@agara.test",
            password="StrongPass123!",
            role=UserRole.CLIENT,
            client=self.client_a,
        )
        self.client_user_b = User.objects.create_user(
            email="m3.client.b@agara.test",
            password="StrongPass123!",
            role=UserRole.CLIENT,
            client=self.client_b,
        )
        self.client_user_deleted_profile = User.objects.create_user(
            email="m3.client.deleted@agara.test",
            password="StrongPass123!",
            role=UserRole.CLIENT,
            client=self.deleted_client,
        )
        self.client_user_no_profile = User.objects.create_user(
            email="m3.client.orphan@agara.test",
            password="StrongPass123!",
            role=UserRole.CLIENT,
            client=None,
        )

        # Projects
        self.project_a = Project.objects.create(
            client=self.client_a,
            name="Project A",
            status=ProjectStatus.IN_PROGRESS,
            progress_percent=40,
        )
        self.project_a_hold = Project.objects.create(
            client=self.client_a,
            name="Project A On Hold",
            status=ProjectStatus.ON_HOLD,
        )
        self.project_b = Project.objects.create(
            client=self.client_b,
            name="Project B",
            status=ProjectStatus.IN_PROGRESS,
        )
        self.deleted_project = Project.all_objects.create(
            client=self.client_a,
            name="Deleted Project",
            status=ProjectStatus.PLANNING,
            is_deleted=True,
            deleted_at=timezone.now(),
            deleted_by=self.founder,
        )

        # Finance records
        self.invoice_a_overdue = Invoice.objects.create(
            project=self.project_a,
            invoice_number="INV-A-01",
            amount=Decimal("25000.00"),
            status=InvoiceStatus.PENDING,
            issued_date=self.today - timedelta(days=20),
            due_date=self.today - timedelta(days=5),
        )
        self.invoice_a_paid = Invoice.objects.create(
            project=self.project_a,
            invoice_number="INV-A-02",
            amount=Decimal("10000.00"),
            status=InvoiceStatus.PAID,
            issued_date=self.today - timedelta(days=25),
            due_date=self.today - timedelta(days=10),
        )
        self.invoice_b = Invoice.objects.create(
            project=self.project_b,
            invoice_number="INV-B-01",
            amount=Decimal("80000.00"),
            status=InvoiceStatus.PENDING,
            issued_date=self.today - timedelta(days=15),
            due_date=self.today - timedelta(days=2),
        )
        self.deleted_invoice = Invoice.all_objects.create(
            project=self.project_a,
            invoice_number="INV-DEL",
            amount=Decimal("500.00"),
            status=InvoiceStatus.PENDING,
            issued_date=self.today,
            due_date=self.today,
            is_deleted=True,
            deleted_at=timezone.now(),
            deleted_by=self.founder,
        )
        self.expense_a = Expense.objects.create(
            project=self.project_a,
            category="materials",
            description="Timber A",
            amount=Decimal("7000.00"),
            expense_date=self.today,
        )
        self.deleted_expense = Expense.all_objects.create(
            project=self.project_a,
            category="misc",
            description="Deleted exp",
            amount=Decimal("200.00"),
            expense_date=self.today,
            is_deleted=True,
            deleted_at=timezone.now(),
            deleted_by=self.founder,
        )
        self.payment_a = Payment.objects.create(
            project=self.project_a,
            invoice=self.invoice_a_paid,
            amount=Decimal("10000.00"),
            payment_date=self.today,
            reference="REF-A1",
        )
        self.payment_b = Payment.objects.create(
            project=self.project_b,
            invoice=self.invoice_b,
            amount=Decimal("5000.00"),
            payment_date=self.today,
            reference="REF-B1",
        )
        self.deleted_payment = Payment.all_objects.create(
            project=self.project_a,
            invoice=None,
            amount=Decimal("100.00"),
            payment_date=self.today,
            is_deleted=True,
            deleted_at=timezone.now(),
            deleted_by=self.founder,
        )

        # Materials & BOQ
        self.mat_cat = MaterialCategory.objects.create(name="Stone")
        self.del_mat_cat = MaterialCategory.all_objects.create(
            name="Old Stone", is_deleted=True, deleted_at=timezone.now(), deleted_by=self.founder
        )
        self.mat_sub = MaterialSubcategory.objects.create(category=self.mat_cat, name="Marble")
        self.del_mat_sub = MaterialSubcategory.all_objects.create(
            category=self.mat_cat, name="Old Marble", is_deleted=True, deleted_at=timezone.now(), deleted_by=self.founder
        )
        self.material = Material.objects.create(subcategory=self.mat_sub, name="Carrara", unit="sqft", rate=Decimal("300.00"))
        self.del_material = Material.all_objects.create(
            subcategory=self.mat_sub,
            name="Old Carrara",
            unit="sqft",
            rate=Decimal("100.00"),
            is_deleted=True,
            deleted_at=timezone.now(),
            deleted_by=self.founder,
        )
        self.boq = BOQ.objects.create(project=self.project_a)
        self.del_boq = BOQ.all_objects.create(
            project=self.project_a, is_deleted=True, deleted_at=timezone.now(), deleted_by=self.founder
        )
        self.floor_area = BOQFloorArea.objects.create(boq=self.boq, name="Hall")
        self.boq_cat = BOQCategory.objects.create(floor_area=self.floor_area, name="Flooring")
        self.boq_item = BOQItem.objects.create(
            category=self.boq_cat,
            material=self.material,
            quantity=Decimal("10.00"),
            unit="sqft",
            rate=Decimal("300.00"),
            amount=Decimal("3000.00"),
        )

        # Calendar & Milestones
        self.event_a = CalendarEvent.objects.create(
            project=self.project_a,
            event_type=CalendarEventType.SITE_VISIT,
            title="Visit A",
            event_date=self.today + timedelta(days=2),
            start_time=time(10, 0),
        )
        self.event_b = CalendarEvent.objects.create(
            project=self.project_b,
            event_type=CalendarEventType.CLIENT_MEETING,
            title="Meeting B",
            event_date=self.today + timedelta(days=2),
            start_time=time(11, 0),
        )
        self.milestone_a = ProjectMilestone.objects.create(
            project=self.project_a,
            calendar_event=self.event_a,
            title="Milestone A",
            milestone_date=self.today + timedelta(days=5),
            status=MilestoneStatus.UPCOMING,
        )
        self.milestone_b = ProjectMilestone.objects.create(
            project=self.project_b,
            calendar_event=self.event_b,
            title="Milestone B",
            milestone_date=self.today + timedelta(days=5),
            status=MilestoneStatus.UPCOMING,
        )

        # Designs & Documents
        self.design_a = Design.objects.create(
            project=self.project_a,
            name="Design A",
            design_type=DesignType.THREE_D_RENDER,
            status=DesignStatus.UNDER_REVIEW,
            cloudinary_public_id="d/a",
            secure_url="https://example.test/da.png",
            resource_type="image",
            original_filename="da.png",
            file_type="image/png",
            file_size=100,
            uploaded_by=self.founder,
            uploaded_at=timezone.now(),
        )
        self.design_b = Design.objects.create(
            project=self.project_b,
            name="Design B",
            design_type=DesignType.CAD,
            status=DesignStatus.UNDER_REVIEW,
            cloudinary_public_id="d/b",
            secure_url="https://example.test/db.png",
            resource_type="image",
            original_filename="db.png",
            file_type="image/png",
            file_size=100,
            uploaded_by=self.founder,
            uploaded_at=timezone.now(),
        )
        self.del_design = Design.all_objects.create(
            project=self.project_a,
            name="Del Design",
            design_type=DesignType.CAD,
            status=DesignStatus.DRAFT,
            cloudinary_public_id="d/del",
            secure_url="https://example.test/ddel.png",
            resource_type="image",
            original_filename="ddel.png",
            file_type="image/png",
            file_size=100,
            uploaded_by=self.founder,
            uploaded_at=timezone.now(),
            is_deleted=True,
            deleted_at=timezone.now(),
            deleted_by=self.founder,
        )
        self.doc_a_public = Document.objects.create(
            client=self.client_a,
            project=self.project_a,
            name="Public Doc A",
            document_type=DocumentType.CONTRACT,
            status=DocumentStatus.ACTIVE,
            is_internal=False,
            cloudinary_public_id="doc/a",
            secure_url="https://example.test/doca.pdf",
            resource_type="raw",
            original_filename="doca.pdf",
            file_type="application/pdf",
            file_size=100,
            uploaded_by=self.founder,
            uploaded_at=timezone.now(),
        )
        self.doc_a_internal = Document.objects.create(
            client=self.client_a,
            project=self.project_a,
            name="Internal Doc A",
            document_type=DocumentType.GENERAL,
            status=DocumentStatus.ACTIVE,
            is_internal=True,
            cloudinary_public_id="doc/aint",
            secure_url="https://example.test/docaint.pdf",
            resource_type="raw",
            original_filename="docaint.pdf",
            file_type="application/pdf",
            file_size=100,
            uploaded_by=self.founder,
            uploaded_at=timezone.now(),
        )

        # Quotations
        self.quotation_a = Quotation.objects.create(
            project=self.project_a,
            title="Quote A",
            status=QuotationStatus.SENT,
            tax_rate=Decimal("18.00"),
        )
        self.del_quotation = Quotation.all_objects.create(
            project=self.project_a,
            title="Del Quote",
            status=QuotationStatus.DRAFT,
            is_deleted=True,
            deleted_at=timezone.now(),
            deleted_by=self.founder,
        )
        self.q_version = QuotationVersion.objects.create(
            quotation=self.quotation_a,
            version_number=1,
            is_current=True,
        )
        self.q_line_item = QuotationLineItem.objects.create(
            version=self.q_version,
            source=LineItemSource.MANUAL,
            description="Line 1",
            quantity=Decimal("2.00"),
            unit="nos",
            rate=Decimal("100.00"),
            amount=Decimal("200.00"),
        )

        # Site Progress & Queries
        self.comm_a = ClientCommunication.objects.create(
            client=self.client_a,
            author=self.founder,
            type="call",
            subject="Kickoff",
            summary="Called client",
            communication_date=self.today,
        )
        self.query_a = ClientQuery.objects.create(
            project=self.project_a,
            created_by=self.client_user_a,
            subject="Tile shade",
            description="Confirm batch",
            status=QueryStatus.OPEN,
        )
        self.query_comment_public = ClientQueryComment.objects.create(
            query=self.query_a,
            author=self.founder,
            content="Visible note",
            visibility="client_visible",
        )
        self.query_comment_internal = ClientQueryComment.objects.create(
            query=self.query_a,
            author=self.founder,
            content="Internal margin note",
            visibility="internal",
        )
        self.task_a = ProjectTask.objects.create(project=self.project_a, title="Task A", column=TaskColumn.TODO)
        self.issue_a = SiteIssue.objects.create(project=self.project_a, title="Issue A")
        self.daily_log_a = DailyLog.objects.create(
            project=self.project_a,
            created_by=self.founder,
            date=self.today,
            workers=3,
            summary="Done",
        )

    # ------------------------------------------------------------------
    # 1. Finance Object Lookups & Action-Specific Permissions
    # ------------------------------------------------------------------

    def test_finance_object_selectors_enforce_action_permissions_and_reject_invalid(self):
        unauth_users = (None, AnonymousUser(), self.admin_inactive, self.inactive_founder)
        for u in unauth_users:
            self.assertIsNone(get_active_expense(self.expense_a.pk, user=u))
            self.assertIsNone(get_active_invoice(self.invoice_a_overdue.pk, user=u))
            self.assertIsNone(get_active_payment(self.payment_a.pk, user=u))

        # Invalid required_permission rejected safely even for Founder
        for bad_perm in ("finance.invalid", "projects.view", "", None):
            with self.assertRaises(PermissionDenied):
                get_active_expense(self.expense_a.pk, user=self.founder, required_permission=bad_perm)
            with self.assertRaises(PermissionDenied):
                get_active_invoice(self.invoice_a_overdue.pk, user=self.founder, required_permission=bad_perm)
            with self.assertRaises(PermissionDenied):
                get_active_payment(self.payment_a.pk, user=self.founder, required_permission=bad_perm)

        # Action-specific Admin enforcement
        self.assertEqual(
            get_active_expense(self.expense_a.pk, user=self.admin_fin_view, required_permission="finance.view"),
            self.expense_a,
        )
        for denied_perm in ("finance.update", "finance.delete"):
            with self.assertRaises(PermissionDenied):
                get_active_expense(self.expense_a.pk, user=self.admin_fin_view, required_permission=denied_perm)
            with self.assertRaises(PermissionDenied):
                get_active_invoice(self.invoice_a_overdue.pk, user=self.admin_fin_view, required_permission=denied_perm)
            with self.assertRaises(PermissionDenied):
                get_active_payment(self.payment_a.pk, user=self.admin_fin_view, required_permission=denied_perm)

        self.assertEqual(
            get_active_expense(self.expense_a.pk, user=self.admin_fin_update, required_permission="finance.update"),
            self.expense_a,
        )
        self.assertEqual(
            get_active_invoice(self.invoice_a_overdue.pk, user=self.admin_fin_update, required_permission="finance.update"),
            self.invoice_a_overdue,
        )
        self.assertEqual(
            get_active_payment(self.payment_a.pk, user=self.admin_fin_delete, required_permission="finance.delete"),
            self.payment_a,
        )

        # Client: read-only own invoice/payment under finance.view, denied update/delete, denied expenses
        self.assertEqual(
            get_active_invoice(self.invoice_a_overdue.pk, user=self.client_user_a, required_permission="finance.view"),
            self.invoice_a_overdue,
        )
        self.assertEqual(
            get_active_payment(self.payment_a.pk, user=self.client_user_a, required_permission="finance.view"),
            self.payment_a,
        )
        # Cross-client returns None without disclosing object existence
        self.assertIsNone(
            get_active_invoice(self.invoice_b.pk, user=self.client_user_a, required_permission="finance.view")
        )
        self.assertIsNone(
            get_active_payment(self.payment_b.pk, user=self.client_user_a, required_permission="finance.view")
        )
        for mut_perm in ("finance.update", "finance.delete"):
            with self.assertRaises(PermissionDenied):
                get_active_invoice(self.invoice_a_overdue.pk, user=self.client_user_a, required_permission=mut_perm)
            with self.assertRaises(PermissionDenied):
                get_active_payment(self.payment_a.pk, user=self.client_user_a, required_permission=mut_perm)
        for exp_perm in ("finance.view", "finance.update", "finance.delete"):
            with self.assertRaises(PermissionDenied):
                get_active_expense(self.expense_a.pk, user=self.client_user_a, required_permission=exp_perm)

        # CO_FOUNDER & invalid role denied
        for bad_actor in (self.cofounder, self.invalid_role_user, self.admin_empty):
            with self.assertRaises(PermissionDenied):
                get_active_expense(self.expense_a.pk, user=bad_actor)
            with self.assertRaises(PermissionDenied):
                get_active_invoice(self.invoice_a_overdue.pk, user=bad_actor)
            with self.assertRaises(PermissionDenied):
                get_active_payment(self.payment_a.pk, user=bad_actor)

    def test_finance_helpers_and_client_portal_summary_exception(self):
        # get_active_boq_value and get_portfolio_revenue require finance.view
        self.assertEqual(get_active_boq_value(user=self.founder), Decimal("3000.00"))
        self.assertEqual(get_active_boq_value(user=self.admin_fin_view), Decimal("3000.00"))
        self.assertEqual(get_portfolio_revenue(project_ids=[self.project_a.pk], user=self.founder), Decimal("10000.00"))
        self.assertEqual(get_portfolio_revenue(project_ids=[self.project_a.pk], user=self.admin_fin_view), Decimal("10000.00"))

        with self.assertRaises(PermissionDenied):
            get_active_boq_value(user=self.client_user_a)
        with self.assertRaises(PermissionDenied):
            get_portfolio_revenue(project_ids=[self.project_a.pk], user=self.client_user_a)

        for denied in (
            None,
            AnonymousUser(),
            self.admin_inactive,
            self.inactive_founder,
            self.admin_reports_only,
            self.cofounder,
            self.invalid_role_user,
        ):
            with self.assertRaises(PermissionDenied):
                get_active_boq_value(user=denied)
            with self.assertRaises(PermissionDenied):
                get_portfolio_revenue(project_ids=[self.project_a.pk], user=denied)
            with self.assertRaises(PermissionDenied):
                get_project_finance_summary(self.project_a.pk, user=denied)
            with self.assertRaises(PermissionDenied):
                get_finance_summary_for_project(self.project_a.pk, user=denied)

        # Client Portal Exception: Client gets own project summary WITHOUT expense_total
        for fn in (get_project_finance_summary, get_finance_summary_for_project):
            client_sum = fn(self.project_a.pk, user=self.client_user_a)
            self.assertIsNotNone(client_sum)
            self.assertNotIn("expense_total", client_sum)
            self.assertEqual(client_sum["invoice_total"], Decimal("35000.00"))

            # Cross-client & deleted project return None + log ACCESS_DENIED on cross-client
            before = AuditLog.objects.filter(user=self.client_user_a, action=AuditAction.ACCESS_DENIED).count()
            self.assertIsNone(fn(self.project_b.pk, user=self.client_user_a))
            self.assertGreater(
                AuditLog.objects.filter(user=self.client_user_a, action=AuditAction.ACCESS_DENIED).count(),
                before,
            )
            self.assertIsNone(fn(self.deleted_project.pk, user=self.client_user_a))
            self.assertIsNone(fn(self.project_a.pk, user=self.client_user_deleted_profile))

            # Studio users get expense_total when holding finance.view
            founder_sum = fn(self.project_a.pk, user=self.founder)
            self.assertEqual(founder_sum["expense_total"], Decimal("7000.00"))
            admin_sum = fn(self.project_a.pk, user=self.admin_fin_view)
            self.assertEqual(admin_sum["expense_total"], Decimal("7000.00"))

    # ------------------------------------------------------------------
    # 2. Dashboard, Client Dashboard Exception & Business Alerts
    # ------------------------------------------------------------------

    def test_studio_and_client_dashboard_authorization(self):
        # Studio dashboard denies missing, anon, inactive, Client, CO_FOUNDER, invalid role, Admin without reports.view
        for denied in (
            None,
            AnonymousUser(),
            self.admin_inactive,
            self.inactive_founder,
            self.client_user_a,
            self.cofounder,
            self.invalid_role_user,
            self.admin_fin_view,
            self.admin_export_only,
        ):
            with self.assertRaises(PermissionDenied):
                get_dashboard_data(user=denied)

        # Admin with reports.view (no finance.view) gets scrubbed studio dashboard
        studio_nofin = get_dashboard_data(user=self.admin_reports_only)
        self.assertNotIn("revenue", studio_nofin["kpis"])
        self.assertNotIn("active_boq_value", studio_nofin)
        self.assertTrue(all(a["type"] != "payment" for a in studio_nofin["business_alerts"]))

        # Founder gets full studio dashboard
        studio_full = get_dashboard_data(user=self.founder)
        self.assertEqual(studio_full["kpis"]["revenue"], Decimal("10000.00"))
        self.assertEqual(studio_full["active_boq_value"], Decimal("3000.00"))

        # Client dashboard allowed without reports.view/finance.view & strictly own-client scoped
        client_dash = get_client_dashboard_data(user=self.client_user_a)
        self.assertEqual(client_dash["total_projects"], 2)
        self.assertEqual(client_dash["pending_invoice_count"], 1)
        self.assertEqual(client_dash["outstanding_invoice_balance"], Decimal("25000.00"))
        self.assertNotIn("expense_total", client_dash)
        self.assertNotIn("revenue", client_dash["kpis"])
        self.assertTrue(
            all(a["project"]["client_id"] == self.client_a.pk for a in client_dash["business_alerts"])
        )
        self.assertTrue(all(d["id"] == f"design:{self.design_a.pk}" for d in client_dash["approval_queue"]))
        self.assertTrue(all(e.project.client_id == self.client_a.pk for e in client_dash["upcoming_events"]))

        # Missing or deleted Client profile yields empty-safe dashboard
        for orphan in (self.client_user_deleted_profile, self.client_user_no_profile):
            empty_dash = get_client_dashboard_data(user=orphan)
            self.assertEqual(empty_dash["total_projects"], 0)
            self.assertEqual(empty_dash["business_alerts"], [])
            self.assertEqual(empty_dash["upcoming_events"], [])

        # Non-client access to get_client_dashboard_data still requires reports.view & denies bad users
        for denied in (None, AnonymousUser(), self.admin_inactive, self.cofounder, self.invalid_role_user, self.admin_fin_view):
            with self.assertRaises(PermissionDenied):
                get_client_dashboard_data(user=denied)
        self.assertEqual(get_client_dashboard_data(user=self.admin_reports_only)["total_projects"], 0)

    def test_business_alerts_and_payment_alerts_authorization_and_scoping(self):
        # Missing / anonymous / inactive -> []
        for empty_u in (None, AnonymousUser(), self.admin_inactive, self.inactive_founder):
            self.assertEqual(get_business_alerts(user=empty_u), [])
            self.assertEqual(_payment_alerts(today=self.today, user=empty_u), [])

        # Client -> own-client alerts only
        client_alerts = get_business_alerts(user=self.client_user_a)
        self.assertTrue(len(client_alerts) >= 1)
        self.assertTrue(all(a["project"]["client_id"] == self.client_a.pk for a in client_alerts))
        client_pay = _payment_alerts(today=self.today, user=self.client_user_a)
        self.assertEqual([a["source_id"] for a in client_pay], [str(self.invoice_a_overdue.pk)])

        # Admin without reports.view, CO_FOUNDER, invalid role -> PermissionDenied
        for denied in (self.admin_fin_view, self.cofounder, self.invalid_role_user):
            with self.assertRaises(PermissionDenied):
                get_business_alerts(user=denied)
            with self.assertRaises(PermissionDenied):
                _payment_alerts(today=self.today, user=denied)

        # Admin with reports.view but no finance.view -> payment alerts omitted from get_business_alerts; direct _payment_alerts denied
        alerts_nofin = get_business_alerts(user=self.admin_reports_only)
        self.assertTrue(all(a["type"] != "payment" for a in alerts_nofin))
        with self.assertRaises(PermissionDenied):
            _payment_alerts(today=self.today, user=self.admin_reports_only)

        # Founder -> sees studio payment alerts across clients
        founder_pay = _payment_alerts(today=self.today, user=self.founder)
        self.assertEqual({a["source_id"] for a in founder_pay}, {str(self.invoice_a_overdue.pk), str(self.invoice_b.pk)})

    # ------------------------------------------------------------------
    # 3. Reports View vs Export Separation & Project Summary Audit
    # ------------------------------------------------------------------

    def test_reports_view_vs_export_separation_and_financial_scrubbing(self):
        # Admin with reports.view ONLY can call view selectors (finance scrubbed), denied on get_report_data
        proj_rep = get_project_summary_report(user=self.admin_reports_only)
        self.assertGreaterEqual(proj_rep["summary"]["total_projects"], 2)
        # Verify Project Summary contains zero financial keys
        for key in proj_rep["summary"]:
            self.assertFalse(any(word in key for word in ("amount", "total_boq", "revenue", "expense", "payment", "invoice")))
        boq_rep = get_boq_summary_report(user=self.admin_reports_only)
        self.assertNotIn("total_boq_value", boq_rep["summary"])
        cp_rep = get_client_portfolio_report(user=self.admin_reports_only)
        self.assertNotIn("invoice_total", cp_rep["clients"][0])
        with self.assertRaises(PermissionDenied):
            get_financial_summary_report(user=self.admin_reports_only)
        with self.assertRaises(PermissionDenied):
            get_report_data(ReportType.PROJECT_SUMMARY, user=self.admin_reports_only)

        # Admin with reports.export ONLY can export non-financial reports, denied on view selectors and financial export
        exported_proj = get_report_data(ReportType.PROJECT_SUMMARY, user=self.admin_export_only)
        self.assertGreaterEqual(exported_proj["summary"]["total_projects"], 2)
        exported_boq = get_report_data(ReportType.BOQ_SUMMARY, user=self.admin_export_only)
        self.assertNotIn("total_boq_value", exported_boq["summary"])
        exported_cp = get_report_data(ReportType.CLIENT_PORTFOLIO, user=self.admin_export_only)
        self.assertNotIn("invoice_total", exported_cp["clients"][0])

        with self.assertRaises(PermissionDenied):
            get_report_data(ReportType.FINANCIAL_SUMMARY, user=self.admin_export_only)
        for view_fn in (
            get_project_summary_report,
            get_boq_summary_report,
            get_client_portfolio_report,
            get_financial_summary_report,
        ):
            with self.assertRaises(PermissionDenied):
                view_fn(user=self.admin_export_only)

        # Admin with reports.export + finance.view can export FINANCIAL_SUMMARY, still denied view-only reports without reports.view
        exported_fin = get_report_data(ReportType.FINANCIAL_SUMMARY, user=self.admin_export_with_fin)
        self.assertEqual(exported_fin["summary"]["invoice_total"], Decimal("115000.00"))
        with self.assertRaises(PermissionDenied):
            get_financial_summary_report(user=self.admin_export_with_fin)

        # Direct generate_report_pdf_document fails without reports.export, succeeds with it
        with patch("apps.dashboard.services.generate_report_pdf", return_value=BytesIO(b"%PDF-1.4 ok")), patch(
            "apps.dashboard.services.upload_pdf_buffer",
            return_value={
                "secure_url": "https://example.test/r.pdf",
                "cloudinary_public_id": "reports/test",
                "resource_type": "raw",
                "original_filename": "r.pdf",
                "file_type": "application/pdf",
                "file_size": 100,
            },
        ):
            with self.assertRaises(PermissionDenied):
                generate_report_pdf_document(
                    user=self.admin_reports_only,
                    report_type=ReportType.PROJECT_SUMMARY,
                    client_id=self.client_a.pk,
                )
            pdf_res = generate_report_pdf_document(
                user=self.admin_export_only,
                report_type=ReportType.PROJECT_SUMMARY,
                client_id=self.client_a.pk,
            )
            self.assertIn("document_id", pdf_res)

    # ------------------------------------------------------------------
    # 4. Company Settings & Other Domain Selector Families
    # ------------------------------------------------------------------

    def test_company_settings_selector_authorization(self):
        for unauth in (None, AnonymousUser(), self.admin_inactive):
            self.assertIsNone(get_company_settings(user=unauth, required_permission="settings.view"))
            self.assertIsNone(get_company_settings(user=unauth, required_permission="settings.update"))

        for denied in (self.client_user_a, self.cofounder, self.invalid_role_user, self.admin_empty):
            with self.assertRaises(PermissionDenied):
                get_company_settings(user=denied, required_permission="settings.view")

        self.assertEqual(
            get_company_settings(user=self.admin_settings_view, required_permission="settings.view"),
            self.settings_obj,
        )
        with self.assertRaises(PermissionDenied):
            get_company_settings(user=self.admin_settings_view, required_permission="settings.update")
        self.assertEqual(
            get_company_settings(user=self.admin_settings_update, required_permission="settings.update"),
            self.settings_obj,
        )
        self.assertEqual(
            get_company_settings(user=self.founder, required_permission="settings.update"),
            self.settings_obj,
        )
        with self.assertRaises(PermissionDenied):
            get_company_settings(user=self.founder, required_permission="settings.invalid")

    def test_remaining_selector_families_fail_closed_and_client_isolation(self):
        studio_lists = [
            lambda u: list_clients(user=u),
            lambda u: list_deleted_clients(user=u),
            lambda u: list_client_communications(self.client_a.pk, user=u),
            lambda u: list_deleted_projects(user=u),
            lambda u: list_expenses(user=u),
            lambda u: list_deleted_expenses(user=u),
            lambda u: list_deleted_invoices(user=u),
            lambda u: list_deleted_payments(user=u),
            lambda u: list_project_tasks(self.project_a.pk, user=u),
            lambda u: list_project_site_issues(self.project_a.pk, user=u),
            lambda u: list_project_daily_logs(self.project_a.pk, user=u),
            lambda u: list_deleted_designs(user=u),
            lambda u: list_boqs(user=u),
            lambda u: list_deleted_boqs(user=u),
            lambda u: list_floor_areas(boq_id=self.boq.pk, user=u),
            lambda u: list_boq_categories(floor_area_id=self.floor_area.pk, user=u),
            lambda u: list_boq_items(category_id=self.boq_cat.pk, user=u),
            lambda u: list_mat_cats(user=u),
            lambda u: list_deleted_mat_cats(user=u),
            lambda u: list_subcategories(user=u),
            lambda u: list_deleted_subcategories(user=u),
            lambda u: list_materials(user=u),
            lambda u: list_deleted_materials(user=u),
            lambda u: list_quotations(user=u),
            lambda u: list_deleted_quotations(user=u),
            lambda u: list_quotation_versions(quotation_id=self.quotation_a.pk, user=u),
            lambda u: list_line_items(version_id=self.q_version.pk, user=u),
            lambda u: list_calendar_events(user=u),
            lambda u: get_upcoming_calendar_events(user=u),
        ]
        scoped_lists = [
            lambda u: list_projects(user=u),
            lambda u: list_active_projects(user=u),
            lambda u: list_completed_projects(user=u),
            lambda u: list_invoices(user=u),
            lambda u: list_payments(user=u),
            lambda u: list_designs(user=u),
            lambda u: list_project_queries(self.project_a.pk, user=u),
            lambda u: list_query_comments(self.query_a.pk, user=u),
            lambda u: list_project_milestones(project_id=self.project_a.pk, user=u),
        ]

        # All list selectors return empty (.none()) for None / anon / inactive
        for u in (None, AnonymousUser(), self.admin_inactive, self.inactive_founder):
            for fn in studio_lists + scoped_lists:
                self.assertEqual(fn(u).count(), 0)

        # Studio lists raise PermissionDenied for unauthorized Admin, CO_FOUNDER, invalid role, AND Client
        for bad in (self.admin_empty, self.cofounder, self.invalid_role_user, self.client_user_a):
            for fn in studio_lists:
                with self.assertRaises(PermissionDenied):
                    fn(bad)

        # Scoped lists raise PermissionDenied for unauthorized Admin, CO_FOUNDER, invalid role (not Client)
        for bad in (self.admin_empty, self.cofounder, self.invalid_role_user):
            for fn in scoped_lists:
                with self.assertRaises(PermissionDenied):
                    fn(bad)

        # Object selectors fail closed: None for unauth/missing/inactive; PermissionDenied for unauthorized Admin/CO_FOUNDER/invalid
        studio_objects = [
            lambda u: get_active_client(self.client_a.pk, user=u),
            lambda u: get_deleted_client(self.deleted_client.pk, user=u),
            lambda u: get_client_communication(self.comm_a.pk, user=u),
            lambda u: get_deleted_project(self.deleted_project.pk, user=u),
            lambda u: get_deleted_invoice(self.deleted_invoice.pk, user=u),
            lambda u: get_deleted_expense(self.deleted_expense.pk, user=u),
            lambda u: get_deleted_payment(self.deleted_payment.pk, user=u),
            lambda u: get_project_task(self.task_a.pk, user=u),
            lambda u: get_site_issue(self.issue_a.pk, user=u),
            lambda u: get_daily_log(self.daily_log_a.pk, user=u),
            lambda u: get_active_design_project(self.project_a.pk, user=u),
            lambda u: get_deleted_design(self.del_design.pk, user=u),
            lambda u: get_any_design(self.design_a.pk, user=u),
            lambda u: get_active_boq(self.boq.pk, user=u),
            lambda u: get_deleted_boq(self.del_boq.pk, user=u),
            lambda u: get_active_floor_area(self.floor_area.pk, user=u),
            lambda u: get_active_boq_category(self.boq_cat.pk, user=u),
            lambda u: get_active_boq_item(self.boq_item.pk, user=u),
            lambda u: get_active_boq_project(self.project_a.pk, user=u),
            lambda u: get_active_mat_cat(self.mat_cat.pk, user=u),
            lambda u: get_deleted_mat_cat(self.del_mat_cat.pk, user=u),
            lambda u: get_active_subcategory(self.mat_sub.pk, user=u),
            lambda u: get_deleted_subcategory(self.del_mat_sub.pk, user=u),
            lambda u: get_active_material(self.material.pk, user=u),
            lambda u: get_deleted_material(self.del_material.pk, user=u),
            lambda u: get_active_quotation(self.quotation_a.pk, user=u),
            lambda u: get_deleted_quotation(self.del_quotation.pk, user=u),
            lambda u: get_quotation_version(self.q_version.pk, user=u),
            lambda u: get_current_quotation_version(self.quotation_a.pk, user=u),
            lambda u: get_line_item(self.q_line_item.pk, user=u),
            lambda u: get_boq_item_for_quotation(project_id=self.project_a.pk, boq_item_id=self.boq_item.pk, user=u),
            lambda u: get_active_calendar_event(self.event_a.pk, user=u),
            lambda u: get_active_project_milestone(self.milestone_a.pk, user=u),
        ]
        scoped_objects = [
            lambda u: get_active_project(self.project_a.pk, user=u),
            lambda u: get_project_site_progress(self.project_a.pk, user=u),
            lambda u: get_query(self.query_a.pk, user=u),
            lambda u: get_query_comment(self.query_a.pk, self.query_comment_public.pk, user=u),
            lambda u: get_active_design(self.design_a.pk, user=u),
        ]

        for u in (None, AnonymousUser(), self.admin_inactive, self.inactive_founder):
            for fn in studio_objects + scoped_objects:
                self.assertIsNone(fn(u))

        for bad in (self.admin_empty, self.cofounder, self.invalid_role_user):
            for fn in studio_objects + scoped_objects:
                with self.assertRaises(PermissionDenied):
                    fn(bad)

        # Studio objects raise PermissionDenied for active Client callers (including get_daily_log)
        for fn in studio_objects:
            with self.assertRaises(PermissionDenied):
                fn(self.client_user_a)

        # Client scoping & internal visibility checks
        self.assertEqual(set(list_projects(user=self.client_user_a).values_list("pk", flat=True)), {self.project_a.pk, self.project_a_hold.pk})
        self.assertEqual(set(list_designs(user=self.client_user_a).values_list("pk", flat=True)), {self.design_a.pk})
        self.assertEqual(set(list_project_milestones(user=self.client_user_a).values_list("pk", flat=True)), {self.milestone_a.pk})
        self.assertEqual(set(list_documents(user=self.client_user_a).values_list("pk", flat=True)), {self.doc_a_public.pk})
        self.assertIsNone(get_active_document(self.doc_a_internal.pk, user=self.client_user_a))
        self.assertEqual(set(list_query_comments(self.query_a.pk, user=self.client_user_a).values_list("pk", flat=True)), {self.query_comment_public.pk})
        self.assertIsNone(get_query_comment(self.query_a.pk, self.query_comment_internal.pk, user=self.client_user_a))
        self.assertIsNone(get_active_project(self.project_b.pk, user=self.client_user_a))
        self.assertIsNone(get_active_design(self.design_b.pk, user=self.client_user_a))

        # Daily logs fail closed for Client & unpermitted staff
        with self.assertRaises(PermissionDenied):
            list_project_daily_logs(self.project_a.pk, user=self.client_user_a)
        with self.assertRaises(PermissionDenied):
            get_daily_log(self.daily_log_a.pk, user=self.client_user_a)

        # Founder succeeds across all selectors
        for fn in studio_objects + scoped_objects:
            self.assertIsNotNone(fn(self.founder))
        for fn in studio_lists + scoped_lists:
            self.assertIsNotNone(fn(self.founder))
        self.assertEqual(list_deleted_documents(user=self.client_user_a).count(), 0)
        self.assertIsNone(get_deleted_document(self.doc_a_public.pk, user=self.client_user_a))

    def test_boq_totals_and_dashboard_aggregate_helpers_authorization(self):
        # Create an Admin with boq.view only (not boq.restore/boq.delete)
        admin_boq_view = User.objects.create_user(
            email="m3.boq.view@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={"boq.view": True},
        )
        # Create an active Client with no projects (different from client_a) -> should get 0
        self.project_b.progress_percent = 100
        self.project_b.save(update_fields=["progress_percent"])

        # 1. BOQ total helpers deny None/anon/inactive/Client/CO_FOUNDER/invalid/unpermitted Admin
        for denied in (
            None,
            AnonymousUser(),
            self.admin_inactive,
            self.inactive_founder,
            self.client_user_a,
            self.cofounder,
            self.invalid_role_user,
            self.admin_empty,
            self.admin_reports_only,
        ):
            with self.assertRaises(PermissionDenied):
                get_category_total(self.boq_cat.pk, user=denied)
            with self.assertRaises(PermissionDenied):
                get_floor_area_total(self.floor_area.pk, user=denied)
            with self.assertRaises(PermissionDenied):
                get_boq_total(self.boq.pk, user=denied)
            with self.assertRaises(PermissionDenied):
                get_boq_total(self.del_boq.pk, include_deleted_boq=True, user=denied)

        # boq.view Admin succeeds on active totals, denied on deleted BOQ total
        self.assertEqual(get_category_total(self.boq_cat.pk, user=admin_boq_view), Decimal("3000.00"))
        self.assertEqual(get_floor_area_total(self.floor_area.pk, user=admin_boq_view), Decimal("3000.00"))
        self.assertEqual(get_boq_total(self.boq.pk, user=admin_boq_view), Decimal("3000.00"))
        with self.assertRaises(PermissionDenied):
            get_boq_total(self.del_boq.pk, include_deleted_boq=True, user=admin_boq_view)

        # Founder succeeds on active and deleted BOQ totals
        self.assertEqual(get_boq_total(self.boq.pk, user=self.founder), Decimal("3000.00"))
        self.assertEqual(get_boq_total(self.del_boq.pk, include_deleted_boq=True, user=self.founder), Decimal("0.00"))

        # 2. Dashboard aggregate helpers fail closed on direct calls
        for denied in (
            None,
            AnonymousUser(),
            self.admin_inactive,
            self.inactive_founder,
            self.client_user_a,
            self.cofounder,
            self.invalid_role_user,
            self.admin_empty,
            self.admin_fin_view,
        ):
            with self.assertRaises(PermissionDenied):
                get_pending_approvals_count(user=denied)

        for denied in (
            None,
            AnonymousUser(),
            self.admin_inactive,
            self.inactive_founder,
            self.cofounder,
            self.invalid_role_user,
            self.admin_empty,
            self.admin_fin_view,
        ):
            with self.assertRaises(PermissionDenied):
                get_execution_progress_percent(user=denied)

        # Permitted studio users see studio totals: (40 + 100) / 2 = 70
        self.assertEqual(get_pending_approvals_count(user=self.admin_reports_only), 3)
        self.assertEqual(get_pending_approvals_count(user=self.founder), 3)
        self.assertEqual(get_execution_progress_percent(user=self.admin_reports_only), 70)
        self.assertEqual(get_execution_progress_percent(user=self.founder), 70)

        # Active Client calling get_execution_progress_percent cannot escape own-client scope
        self.assertEqual(get_execution_progress_percent(user=self.client_user_a), 40)
        self.assertEqual(
            get_execution_progress_percent(projects=Project.objects.all(), user=self.client_user_a),
            40,
        )
        self.assertEqual(get_execution_progress_percent(user=self.client_user_deleted_profile), 0)
        self.assertEqual(get_execution_progress_percent(user=self.client_user_no_profile), 0)
