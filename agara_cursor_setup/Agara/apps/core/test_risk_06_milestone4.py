from datetime import date, time, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import User, UserRole
from apps.accounts.services import PrivilegeEscalationError
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.boq.models import BOQ, BOQCategory, BOQFloorArea, BOQItem
from apps.boq.services import (
    create_boq,
    create_boq_item,
    create_category as create_boq_category,
    create_floor_area,
    permanent_delete_boq,
    restore_boq,
    soft_delete_boq,
    soft_delete_boq_item,
    soft_delete_category as soft_delete_boq_category,
    soft_delete_floor_area,
    update_boq_item,
    update_category as update_boq_category,
    update_floor_area,
)
from apps.calendar.constants import CalendarEventType, MilestoneStatus
from apps.calendar.models import CalendarEvent, ProjectMilestone
from apps.calendar.services import (
    create_calendar_event,
    create_project_milestone,
    permanent_delete_calendar_event,
    permanent_delete_project_milestone,
    soft_delete_calendar_event,
    soft_delete_project_milestone,
    update_calendar_event,
    update_project_milestone,
)
from apps.clients.models import Client, ClientCommunication
from apps.clients.services import (
    create_client,
    create_client_account,
    create_client_communication,
    permanent_delete_client,
    restore_client,
    soft_delete_client,
    soft_delete_client_communication,
    update_client,
)
from apps.configuration.models import CompanySettings
from apps.configuration.services import update_company_settings
from apps.core.permissions import CANONICAL_PERMISSIONS
from apps.dashboard.constants import ReportType
from apps.dashboard.services import generate_report_pdf_document
from apps.designs.constants import DesignStatus, DesignType
from apps.designs.models import Design
from apps.designs.services import (
    create_design,
    permanent_delete_design,
    restore_design,
    soft_delete_design,
    update_design,
)
from apps.documents.constants import DocumentStatus, DocumentType
from apps.documents.models import Document
from apps.documents.services import (
    create_document,
    permanent_delete_document,
    restore_document,
    soft_delete_document,
    update_document,
)
from apps.materials.models import Material, MaterialCategory, MaterialSubcategory
from apps.materials.services import (
    create_category as create_mat_category,
    create_material,
    create_subcategory,
    permanent_delete_category as permanent_delete_mat_category,
    permanent_delete_material,
    permanent_delete_subcategory,
    restore_category as restore_mat_category,
    restore_material,
    restore_subcategory,
    soft_delete_category as soft_delete_mat_category,
    soft_delete_material,
    soft_delete_subcategory,
    update_category as update_mat_category,
    update_material,
    update_subcategory,
)
from apps.projects.constants import (
    CommentVisibility,
    InvoiceStatus,
    ProjectStatus,
    QueryStatus,
    TaskColumn,
)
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
from apps.projects.services import (
    CommentNotFoundError,
    CommentPermissionDeniedError,
    InternalCommentForbiddenError,
    QueryPermissionDeniedError,
    create_daily_log,
    create_expense,
    create_invoice,
    create_payment,
    create_project,
    create_project_task,
    create_query,
    create_query_comment,
    create_site_issue,
    delete_query,
    delete_query_comment,
    permanent_delete_expense,
    permanent_delete_invoice,
    permanent_delete_payment,
    permanent_delete_project,
    restore_expense,
    restore_invoice,
    restore_payment,
    restore_project,
    soft_delete_daily_log,
    soft_delete_expense,
    soft_delete_invoice,
    soft_delete_payment,
    soft_delete_project,
    soft_delete_project_task,
    soft_delete_site_issue,
    update_daily_log,
    update_expense,
    update_invoice,
    update_payment,
    update_project,
    update_project_progress,
    update_project_task,
    update_query,
    update_query_comment,
    update_query_status,
    update_site_issue,
)
from apps.quotations.constants import LineItemSource, QuotationStatus
from apps.quotations.models import Quotation, QuotationLineItem, QuotationVersion
from apps.quotations.services import (
    add_boq_line_item,
    add_boq_line_items,
    add_manual_line_item,
    create_quotation,
    create_quotation_version,
    create_quotation_with_boq_items,
    delete_line_item,
    freeze_quotation_version,
    generate_quotation_version_pdf,
    permanent_delete_quotation,
    restore_quotation,
    soft_delete_quotation,
    update_line_item,
    update_quotation,
    update_quotation_status,
    update_quotation_version,
    update_quotation_version_discount,
)


BUSINESS_MUTATION_ACTIONS = (
    AuditAction.CREATE,
    AuditAction.UPDATE,
    AuditAction.DELETE,
    "DEACTIVATE",
)


class Risk06Milestone4MutationAuthorizationTests(TestCase):
    """Comprehensive service-level authorization tests for RISK-06 Milestone 4."""

    def setUp(self):
        self.today = timezone.localdate()

        self.founder = User.objects.create_user(
            email="m4.founder@agara.test",
            password="StrongPass123!",
            role=UserRole.FOUNDER,
            is_staff=True,
            is_superuser=True,
        )
        self.inactive_founder = User.objects.create_user(
            email="m4.inactive.founder@agara.test",
            password="StrongPass123!",
            role=UserRole.FOUNDER,
            is_staff=True,
            is_superuser=True,
            is_active=False,
        )
        self.admin_empty = User.objects.create_user(
            email="m4.empty.admin@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={},
        )
        self.admin_inactive = User.objects.create_user(
            email="m4.inactive.admin@agara.test",
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            is_active=False,
            restrictions={perm: True for perm in CANONICAL_PERMISSIONS},
        )
        self.cofounder = User(
            email="m4.legacy.cofounder@agara.test",
            role=UserRole.CO_FOUNDER,
            is_staff=True,
            is_superuser=True,
            is_active=True,
            restrictions={perm: True for perm in CANONICAL_PERMISSIONS},
        )
        self.cofounder.set_password("StrongPass123!")
        self.cofounder.save()

        self.invalid_role_user = SimpleNamespace(
            pk=999904,
            is_authenticated=True,
            is_active=True,
            is_superuser=True,
            role="superadmin",
            restrictions={perm: True for perm in CANONICAL_PERMISSIONS},
        )

        # Clients & Client Portal users
        self.client_a = Client.objects.create(name="M4 Client A", email="m4a@agara.test")
        self.client_b = Client.objects.create(name="M4 Client B", email="m4b@agara.test")
        self.deleted_client_c = Client.all_objects.create(
            name="M4 Deleted Client",
            email="m4del@agara.test",
            is_deleted=True,
            deleted_at=timezone.now(),
            deleted_by=self.founder,
        )

        self.client_user_a = User.objects.create_user(
            email="m4.client.a@agara.test",
            password="StrongPass123!",
            role=UserRole.CLIENT,
            client=self.client_a,
        )
        self.client_user_b = User.objects.create_user(
            email="m4.client.b@agara.test",
            password="StrongPass123!",
            role=UserRole.CLIENT,
            client=self.client_b,
        )
        self.client_user_deleted = User.objects.create_user(
            email="m4.client.del@agara.test",
            password="StrongPass123!",
            role=UserRole.CLIENT,
            client=self.deleted_client_c,
        )

        # Projects
        self.project_a = Project.objects.create(
            client=self.client_a,
            name="M4 Project A",
            status=ProjectStatus.IN_PROGRESS,
        )
        self.project_b = Project.objects.create(
            client=self.client_b,
            name="M4 Project B",
            status=ProjectStatus.IN_PROGRESS,
        )

    def _make_admin(self, email, *perms):
        return User.objects.create_user(
            email=email,
            password="StrongPass123!",
            role=UserRole.ADMIN,
            is_staff=True,
            restrictions={perm: True for perm in perms},
        )

    def _standard_denied_studio_actors(self, extra_admins=()):
        return (
            None,
            AnonymousUser(),
            self.admin_inactive,
            self.inactive_founder,
            self.cofounder,
            self.invalid_role_user,
            self.client_user_a,
            self.admin_empty,
            *extra_admins,
        )

    def _assert_no_business_audit(self, fn):
        before = AuditLog.objects.filter(action__in=BUSINESS_MUTATION_ACTIONS).count()
        with self.assertRaises(PermissionDenied):
            fn()
        after = AuditLog.objects.filter(action__in=BUSINESS_MUTATION_ACTIONS).count()
        self.assertEqual(before, after)

    # ------------------------------------------------------------------
    # 1. Projects, Finance, and Configuration
    # ------------------------------------------------------------------

    def test_projects_finance_and_settings_mutation_authorization(self):
        admin_proj_view = self._make_admin("m4.proj.view@agara.test", "projects.view")
        admin_proj_create = self._make_admin("m4.proj.create@agara.test", "projects.create")
        admin_proj_update = self._make_admin("m4.proj.update@agara.test", "projects.update")

        proj_count_before = Project.all_objects.count()
        for bad in self._standard_denied_studio_actors((admin_proj_view, admin_proj_update)):
            self._assert_no_business_audit(
                lambda u=bad: create_project(
                    user=u,
                    validated_data={"client": self.client_a, "name": "Blocked Project"},
                )
            )
        self.assertEqual(Project.all_objects.count(), proj_count_before)

        created_proj = create_project(
            user=admin_proj_create,
            validated_data={"client": self.client_a, "name": "Created By Admin"},
        )
        self.assertEqual(created_proj.name, "Created By Admin")

        for bad in self._standard_denied_studio_actors((admin_proj_view, admin_proj_create)):
            self._assert_no_business_audit(
                lambda u=bad: update_project(
                    user=u,
                    project=created_proj,
                    validated_data={"name": "Hijacked Name"},
                )
            )
        created_proj.refresh_from_db()
        self.assertEqual(created_proj.name, "Created By Admin")

        update_project(user=admin_proj_update, project=created_proj, validated_data={"name": "Updated Name"})
        created_proj.refresh_from_db()
        self.assertEqual(created_proj.name, "Updated Name")

        # Soft delete / restore / permanent delete already enforced; confirm Founder succeeds
        soft_delete_project(user=self.founder, project=created_proj)
        restore_project(user=self.founder, project_id=created_proj.pk)
        soft_delete_project(user=self.founder, project=created_proj)
        for bad in self._standard_denied_studio_actors((admin_proj_create, admin_proj_update)):
            self._assert_no_business_audit(
                lambda u=bad: permanent_delete_project(user=u, project_id=created_proj.pk)
            )
        self.assertTrue(permanent_delete_project(user=self.founder, project_id=created_proj.pk))

        # Finance granular distinction: finance.view != create != update != delete != restore; Founder-only permanent delete
        admin_fin_view = self._make_admin("m4.fin.view@agara.test", "finance.view")
        admin_fin_create = self._make_admin("m4.fin.create@agara.test", "finance.create")
        admin_fin_update = self._make_admin("m4.fin.update@agara.test", "finance.update")
        admin_fin_delete = self._make_admin("m4.fin.delete@agara.test", "finance.delete")
        admin_fin_restore = self._make_admin("m4.fin.restore@agara.test", "finance.restore")

        inv_payload = {
            "invoice_number": "INV-M4-1",
            "amount": Decimal("5000.00"),
            "issued_date": self.today,
            "due_date": self.today + timedelta(days=7),
            "status": InvoiceStatus.PENDING,
        }
        exp_payload = {
            "category": "materials",
            "description": "Steel",
            "amount": Decimal("1200.00"),
            "expense_date": self.today,
        }
        pay_payload = {
            "amount": Decimal("500.00"),
            "payment_date": self.today,
            "reference": "M4-PAY-1",
        }

        for bad in self._standard_denied_studio_actors((admin_fin_view, admin_fin_update, admin_fin_delete)):
            self._assert_no_business_audit(
                lambda u=bad: create_invoice(user=u, project_id=self.project_a.pk, validated_data=dict(inv_payload))
            )
            self._assert_no_business_audit(
                lambda u=bad: create_expense(user=u, project_id=self.project_a.pk, validated_data=dict(exp_payload))
            )
            self._assert_no_business_audit(
                lambda u=bad: create_payment(user=u, project_id=self.project_a.pk, validated_data=dict(pay_payload))
            )

        invoice = create_invoice(user=admin_fin_create, project_id=self.project_a.pk, validated_data=dict(inv_payload))
        expense = create_expense(user=admin_fin_create, project_id=self.project_a.pk, validated_data=dict(exp_payload))
        payment = create_payment(
            user=admin_fin_create,
            project_id=self.project_a.pk,
            validated_data={**pay_payload, "invoice": invoice},
        )

        # Update requires finance.update (create/view/delete denied)
        for bad in self._standard_denied_studio_actors((admin_fin_view, admin_fin_create, admin_fin_delete)):
            self._assert_no_business_audit(
                lambda u=bad: update_invoice(user=u, invoice=invoice, validated_data={"notes": "bad"})
            )
            self._assert_no_business_audit(
                lambda u=bad: update_expense(user=u, expense=expense, validated_data={"notes": "bad"})
            )
            self._assert_no_business_audit(
                lambda u=bad: update_payment(user=u, payment=payment, validated_data={"notes": "bad"})
            )

        update_invoice(user=admin_fin_update, invoice=invoice, validated_data={"notes": "ok"})
        update_expense(user=admin_fin_update, expense=expense, validated_data={"notes": "ok"})
        update_payment(user=admin_fin_update, payment=payment, validated_data={"notes": "ok"})

        # Delete requires finance.delete; Restore requires finance.restore; Permanent delete is Founder-only
        for bad in self._standard_denied_studio_actors((admin_fin_view, admin_fin_create, admin_fin_update)):
            self._assert_no_business_audit(lambda u=bad: soft_delete_payment(user=u, payment=payment))
            self._assert_no_business_audit(lambda u=bad: soft_delete_expense(user=u, expense=expense))
            self._assert_no_business_audit(lambda u=bad: soft_delete_invoice(user=u, invoice=invoice))

        soft_delete_payment(user=admin_fin_delete, payment=payment)
        soft_delete_expense(user=admin_fin_delete, expense=expense)
        soft_delete_invoice(user=admin_fin_delete, invoice=invoice)

        for bad in self._standard_denied_studio_actors((admin_fin_view, admin_fin_delete)):
            self._assert_no_business_audit(lambda u=bad: restore_payment(user=u, payment_id=payment.pk))
            self._assert_no_business_audit(lambda u=bad: restore_expense(user=u, expense_id=expense.pk))
            self._assert_no_business_audit(lambda u=bad: restore_invoice(user=u, invoice_id=invoice.pk))

        restore_invoice(user=admin_fin_restore, invoice_id=invoice.pk)
        restore_expense(user=admin_fin_restore, expense_id=expense.pk)
        restore_payment(user=admin_fin_restore, payment_id=payment.pk)

        soft_delete_payment(user=self.founder, payment=payment)
        soft_delete_expense(user=self.founder, expense=expense)
        soft_delete_invoice(user=self.founder, invoice=invoice)

        for non_founder in (admin_fin_view, admin_fin_create, admin_fin_update, admin_fin_delete, admin_fin_restore, self.cofounder):
            self._assert_no_business_audit(lambda u=non_founder: permanent_delete_payment(user=u, payment_id=payment.pk))
            self._assert_no_business_audit(lambda u=non_founder: permanent_delete_expense(user=u, expense_id=expense.pk))
            self._assert_no_business_audit(lambda u=non_founder: permanent_delete_invoice(user=u, invoice_id=invoice.pk))

        self.assertTrue(permanent_delete_payment(user=self.founder, payment_id=payment.pk))
        self.assertTrue(permanent_delete_expense(user=self.founder, expense_id=expense.pk))
        self.assertTrue(permanent_delete_invoice(user=self.founder, invoice_id=invoice.pk))

        # Company settings: fails closed before DB get_or_create / update
        admin_settings_view = self._make_admin("m4.settings.view@agara.test", "settings.view")
        admin_settings_update = self._make_admin("m4.settings.upd@agara.test", "settings.update")
        self.assertEqual(CompanySettings.objects.count(), 0)
        for bad in self._standard_denied_studio_actors((admin_settings_view,)):
            self._assert_no_business_audit(
                lambda u=bad: update_company_settings(user=u, validated_data={"name": "Unauthorized"})
            )
        self.assertEqual(CompanySettings.objects.count(), 0)

        updated_settings = update_company_settings(user=admin_settings_update, validated_data={"name": "Authorized Co"})
        self.assertEqual(updated_settings.name, "Authorized Co")

    # ------------------------------------------------------------------
    # 2. Clients & Client Communications (clients.delete requirement)
    # ------------------------------------------------------------------

    def test_clients_and_communications_authorization(self):
        admin_cli_create = self._make_admin("m4.cli.create@agara.test", "clients.create")
        admin_cli_update = self._make_admin("m4.cli.update@agara.test", "clients.update")
        admin_cli_delete = self._make_admin("m4.cli.delete@agara.test", "clients.delete")
        admin_cli_restore = self._make_admin("m4.cli.restore@agara.test", "clients.restore")
        admin_comm_create = self._make_admin("m4.comm.create@agara.test", "communications.create")

        for bad in self._standard_denied_studio_actors((admin_cli_update, admin_cli_delete)):
            self._assert_no_business_audit(
                lambda u=bad: create_client(user=u, validated_data={"name": "Nope"})
            )

        c = create_client(user=admin_cli_create, validated_data={"name": "Valid Client"})

        for bad in self._standard_denied_studio_actors((admin_cli_create, admin_cli_delete)):
            self._assert_no_business_audit(
                lambda u=bad: update_client(user=u, client=c, validated_data={"name": "Mutated"})
            )
        c.refresh_from_db()
        self.assertEqual(c.name, "Valid Client")
        update_client(user=admin_cli_update, client=c, validated_data={"name": "Updated Client"})

        # Communications: create requires communications.create; soft_delete MUST require clients.delete (not communications.create)
        for bad in self._standard_denied_studio_actors((admin_cli_create, admin_cli_delete)):
            self._assert_no_business_audit(
                lambda u=bad: create_client_communication(
                    user=u,
                    client_id=c.pk,
                    type="call",
                    subject="Intro",
                    summary="Summary",
                    communication_date=self.today,
                )
            )
        comm = create_client_communication(
            user=admin_comm_create,
            client_id=c.pk,
            type="call",
            subject="Intro",
            summary="Summary",
            communication_date=self.today,
        )

        # Explicitly verify communications.create-only Admin is DENIED soft_delete_client_communication
        for bad in self._standard_denied_studio_actors((admin_comm_create, admin_cli_create, admin_cli_update)):
            self._assert_no_business_audit(
                lambda u=bad: soft_delete_client_communication(user=u, communication_id=comm.pk)
            )
        comm.refresh_from_db()
        self.assertFalse(comm.is_deleted)

        self.assertTrue(soft_delete_client_communication(user=admin_cli_delete, communication_id=comm.pk))
        comm_check = ClientCommunication.all_objects.get(pk=comm.pk)
        self.assertTrue(comm_check.is_deleted)

        # Client soft_delete / restore / permanent_delete & Client account creation
        for bad in self._standard_denied_studio_actors((admin_cli_create, admin_cli_update, admin_comm_create)):
            self._assert_no_business_audit(lambda u=bad: soft_delete_client(user=u, client=c))
        soft_delete_client(user=admin_cli_delete, client=c)

        for bad in self._standard_denied_studio_actors((admin_cli_delete,)):
            self._assert_no_business_audit(lambda u=bad: restore_client(user=u, client_id=c.pk))
        restore_client(user=admin_cli_restore, client_id=c.pk)

        with self.assertRaises(PrivilegeEscalationError):
            create_client_account(
                actor=admin_cli_create,
                client=c,
                validated_data={"email": "newcli@agara.test", "password": "StrongPass123!"},
            )

        soft_delete_client(user=self.founder, client=c)
        self.assertTrue(permanent_delete_client(user=self.founder, client_id=c.pk))

    # ------------------------------------------------------------------
    # 3. Client Queries & Comments (Effective shadowed definitions)
    # ------------------------------------------------------------------

    def test_client_queries_and_comments_service_authorization(self):
        admin_queries_view = self._make_admin("m4.queries.view@agara.test", "queries.view")
        admin_proj_view = self._make_admin("m4.q.projview@agara.test", "projects.view")
        admin_queries_manage = self._make_admin("m4.queries.manage@agara.test", "queries.manage")

        # Denied direct callers for create_query (note Client B on Project A is also denied!)
        for bad in (
            None,
            AnonymousUser(),
            self.admin_inactive,
            self.inactive_founder,
            self.cofounder,
            self.invalid_role_user,
            self.admin_empty,
            admin_queries_view,
            admin_proj_view,
            self.client_user_b,
            self.client_user_deleted,
        ):
            self._assert_no_business_audit(
                lambda u=bad: create_query(
                    user=u,
                    project_id=self.project_a.pk,
                    subject="Blocked Query",
                    description="Should fail",
                )
            )

        # Approved Client Portal create_query succeeds on own active project
        q_client = create_query(
            user=self.client_user_a,
            project_id=self.project_a.pk,
            subject="Client Question",
            description="Own project",
        )
        # Permitted staff create_query succeeds
        q_staff = create_query(
            user=admin_queries_manage,
            project_id=self.project_a.pk,
            subject="Staff Note",
            description="Admin query",
        )

        # update_query_status is studio-only (queries.manage required; Clients and queries.view-only denied)
        for bad in self._standard_denied_studio_actors((admin_queries_view, admin_proj_view)):
            self._assert_no_business_audit(
                lambda u=bad: update_query_status(
                    user=u,
                    query_id=q_client.pk,
                    new_status=QueryStatus.IN_PROGRESS,
                )
            )
        q_client.refresh_from_db()
        self.assertEqual(q_client.status, QueryStatus.OPEN)

        update_query_status(user=admin_queries_manage, query_id=q_client.pk, new_status=QueryStatus.IN_PROGRESS)
        q_client.refresh_from_db()
        self.assertEqual(q_client.status, QueryStatus.IN_PROGRESS)

        # create_query_comment: same denial set + client internal comment blocked
        for bad in (
            None,
            AnonymousUser(),
            self.admin_inactive,
            self.inactive_founder,
            self.cofounder,
            self.invalid_role_user,
            self.admin_empty,
            admin_queries_view,
            self.client_user_b,
            self.client_user_deleted,
        ):
            self._assert_no_business_audit(
                lambda u=bad: create_query_comment(
                    user=u,
                    query_id=q_client.pk,
                    content="Unauthorized comment",
                )
            )
        with self.assertRaises(InternalCommentForbiddenError):
            create_query_comment(
                user=self.client_user_a,
                query_id=q_client.pk,
                content="Secret?",
                visibility=CommentVisibility.INTERNAL,
            )

        c_client = create_query_comment(
            user=self.client_user_a,
            query_id=q_client.pk,
            content="Client reply",
            visibility=CommentVisibility.CLIENT_VISIBLE,
        )
        c_staff = create_query_comment(
            user=admin_queries_manage,
            query_id=q_client.pk,
            content="Internal note",
            visibility=CommentVisibility.INTERNAL,
        )
        c_staff_visible = create_query_comment(
            user=admin_queries_manage,
            query_id=q_client.pk,
            content="Staff public reply",
            visibility=CommentVisibility.CLIENT_VISIBLE,
        )

        # update_query / delete_query & update_query_comment / delete_query_comment
        for bad in (None, AnonymousUser(), self.admin_inactive, self.inactive_founder, self.cofounder, self.invalid_role_user, self.admin_empty, admin_queries_view):
            self._assert_no_business_audit(
                lambda u=bad: update_query(user=u, query_id=q_client.pk, subject="X")
            )
            self._assert_no_business_audit(
                lambda u=bad: delete_query(user=u, query_id=q_client.pk)
            )
            self._assert_no_business_audit(
                lambda u=bad: update_query_comment(user=u, query_id=q_client.pk, comment_id=c_client.pk, content="X")
            )
            self._assert_no_business_audit(
                lambda u=bad: delete_query_comment(user=u, query_id=q_client.pk, comment_id=c_client.pk)
            )

        # Staff with queries.manage preserves QueryPermissionDeniedError on client-author-only query edit/delete
        with self.assertRaises(QueryPermissionDeniedError):
            update_query(user=admin_queries_manage, query_id=q_client.pk, subject="Staff hijack")
        with self.assertRaises(CommentPermissionDeniedError):
            update_query_comment(user=admin_queries_manage, query_id=q_client.pk, comment_id=c_client.pk, content="Staff edit")
        with self.assertRaises(CommentNotFoundError):
            delete_query_comment(user=self.client_user_a, query_id=q_client.pk, comment_id=c_staff.pk)
        with self.assertRaises(CommentPermissionDeniedError):
            delete_query_comment(user=self.client_user_a, query_id=q_client.pk, comment_id=c_staff_visible.pk)

        # Original client author edits/deletes own query & comment; staff deletes own reply
        update_query(user=self.client_user_a, query_id=q_client.pk, subject="Updated Subject")
        update_query_comment(user=self.client_user_a, query_id=q_client.pk, comment_id=c_client.pk, content="Edited reply")
        delete_query_comment(user=admin_queries_manage, query_id=q_client.pk, comment_id=c_staff.pk)
        delete_query_comment(user=admin_queries_manage, query_id=q_client.pk, comment_id=c_staff_visible.pk)
        delete_query_comment(user=self.client_user_a, query_id=q_client.pk, comment_id=c_client.pk)
        delete_query(user=self.client_user_a, query_id=q_client.pk)

    # ------------------------------------------------------------------
    # 4. Daily Logs, Tasks, Issues, Site Progress & Calendar/Milestones
    # ------------------------------------------------------------------

    def test_site_progress_daily_logs_and_calendar_authorization(self):
        admin_sp_view = self._make_admin("m4.sp.view@agara.test", "site_progress.view")
        admin_sp_manage = self._make_admin("m4.sp.manage@agara.test", "site_progress.manage")
        admin_cal_view = self._make_admin("m4.cal.view@agara.test", "calendar.view")
        admin_cal_manage = self._make_admin("m4.cal.manage@agara.test", "calendar.manage")

        # update_project_progress, ProjectTask, SiteIssue -> site_progress.manage only
        for bad in self._standard_denied_studio_actors((admin_sp_view, admin_cal_manage)):
            self._assert_no_business_audit(
                lambda u=bad: update_project_progress(user=u, project=self.project_a, progress_percent=55)
            )
            self._assert_no_business_audit(
                lambda u=bad: create_project_task(
                    user=u,
                    project_id=self.project_a.pk,
                    validated_data={"title": "Blocked Task", "column": TaskColumn.TODO},
                )
            )
            self._assert_no_business_audit(
                lambda u=bad: create_site_issue(
                    user=u,
                    project_id=self.project_a.pk,
                    validated_data={"title": "Blocked Issue"},
                )
            )

        update_project_progress(user=admin_sp_manage, project=self.project_a, progress_percent=55)
        task = create_project_task(
            user=admin_sp_manage,
            project_id=self.project_a.pk,
            validated_data={"title": "Task 1", "column": TaskColumn.TODO},
        )
        issue = create_site_issue(
            user=admin_sp_manage,
            project_id=self.project_a.pk,
            validated_data={"title": "Issue 1"},
        )
        for bad in self._standard_denied_studio_actors((admin_sp_view, admin_cal_manage)):
            self._assert_no_business_audit(lambda u=bad: update_project_task(user=u, task=task, validated_data={"title": "X"}))
            self._assert_no_business_audit(lambda u=bad: soft_delete_project_task(user=u, task=task))
            self._assert_no_business_audit(lambda u=bad: update_site_issue(user=u, issue=issue, validated_data={"title": "X"}))
            self._assert_no_business_audit(lambda u=bad: soft_delete_site_issue(user=u, issue=issue))

        update_project_task(user=admin_sp_manage, task=task, validated_data={"title": "Task 1B"})
        soft_delete_project_task(user=admin_sp_manage, task=task)
        update_site_issue(user=admin_sp_manage, issue=issue, validated_data={"title": "Issue 1B"})
        soft_delete_site_issue(user=admin_sp_manage, issue=issue)

        # Daily Logs: site_progress.manage ONLY (calendar.manage, Clients, view-only, unauth, CO_FOUNDER denied)
        log_payload = {"date": self.today, "workers": 6, "summary": "Concreting slab"}
        for bad in self._standard_denied_studio_actors((admin_sp_view, admin_cal_view, admin_cal_manage)):
            self._assert_no_business_audit(
                lambda u=bad: create_daily_log(user=u, project_id=self.project_a.pk, validated_data=dict(log_payload))
            )

        log_by_sp = create_daily_log(user=admin_sp_manage, project_id=self.project_a.pk, validated_data=dict(log_payload))

        for bad in self._standard_denied_studio_actors((admin_sp_view, admin_cal_view, admin_cal_manage)):
            self._assert_no_business_audit(lambda u=bad: update_daily_log(user=u, daily_log=log_by_sp, validated_data={"workers": 9}))
            self._assert_no_business_audit(lambda u=bad: soft_delete_daily_log(user=u, daily_log=log_by_sp))

        update_daily_log(user=admin_sp_manage, daily_log=log_by_sp, validated_data={"workers": 8})
        soft_delete_daily_log(user=self.founder, daily_log=log_by_sp)

        # Calendar events (calendar.manage) & Namespace-scoped milestones (calendar.manage vs site_progress.manage)
        ev_payload = {"project": self.project_a, "event_type": CalendarEventType.SITE_VISIT, "title": "Visit", "event_date": self.today}
        for bad in self._standard_denied_studio_actors((admin_cal_view, admin_sp_manage)):
            self._assert_no_business_audit(lambda u=bad: create_calendar_event(user=u, validated_data=dict(ev_payload)))

        ev = create_calendar_event(user=admin_cal_manage, validated_data=dict(ev_payload))
        for bad in self._standard_denied_studio_actors((admin_cal_view, admin_sp_manage)):
            self._assert_no_business_audit(lambda u=bad: update_calendar_event(user=u, event=ev, validated_data={"title": "No"}))
            self._assert_no_business_audit(lambda u=bad: soft_delete_calendar_event(user=u, event=ev))
        update_calendar_event(user=admin_cal_manage, event=ev, validated_data={"title": "Visit 2"})

        ms_payload = {"project": self.project_a, "title": "MS 1", "milestone_date": self.today, "status": MilestoneStatus.UPCOMING}
        for bad in self._standard_denied_studio_actors((admin_cal_view, admin_sp_view, admin_sp_manage)):
            self._assert_no_business_audit(lambda u=bad: create_project_milestone(user=u, validated_data=dict(ms_payload)))
        for bad in self._standard_denied_studio_actors((admin_cal_view, admin_sp_view, admin_cal_manage)):
            self._assert_no_business_audit(
                lambda u=bad: create_project_milestone(
                    user=u, validated_data=dict(ms_payload), required_permission="site_progress.manage"
                )
            )
        ms1 = create_project_milestone(
            user=admin_sp_manage,
            validated_data=dict(ms_payload),
            required_permission="site_progress.manage",
        )
        ms2 = create_project_milestone(
            user=admin_cal_manage,
            validated_data=dict(ms_payload),
            required_permission="calendar.manage",
        )
        self._assert_no_business_audit(
            lambda: update_project_milestone(
                user=admin_cal_manage,
                milestone=ms1,
                validated_data={"title": "Cross NS"},
                required_permission="site_progress.manage",
            )
        )
        self._assert_no_business_audit(
            lambda: soft_delete_project_milestone(
                user=admin_sp_manage,
                milestone=ms2,
                required_permission="calendar.manage",
            )
        )
        update_project_milestone(
            user=admin_sp_manage,
            milestone=ms1,
            validated_data={"title": "MS 1B"},
            required_permission="site_progress.manage",
        )
        soft_delete_project_milestone(
            user=admin_cal_manage,
            milestone=ms2,
            required_permission="calendar.manage",
        )
        soft_delete_project_milestone(user=self.founder, milestone=ms1)
        soft_delete_calendar_event(user=admin_cal_manage, event=ev)
        self.assertTrue(permanent_delete_project_milestone(user=self.founder, milestone_id=ms1.pk))
        self.assertTrue(permanent_delete_calendar_event(user=self.founder, event_id=ev.pk))

    # ------------------------------------------------------------------
    # 5. Quotations & Freeze Separation
    # ------------------------------------------------------------------

    def test_quotations_and_freeze_authorization(self):
        admin_q_view = self._make_admin("m4.q.view@agara.test", "quotations.view")
        admin_q_create = self._make_admin("m4.q.create@agara.test", "quotations.create")
        admin_q_update = self._make_admin("m4.q.update@agara.test", "quotations.update")
        admin_q_delete = self._make_admin("m4.q.delete@agara.test", "quotations.delete")
        admin_q_restore = self._make_admin("m4.q.restore@agara.test", "quotations.restore")
        admin_q_freeze = self._make_admin("m4.q.freeze@agara.test", "quotations.freeze")
        admin_q_pdf = self._make_admin("m4.q.pdf@agara.test", "quotations.generate_pdf")

        # BOQ fixture for BOQ-linked quotation items
        cat = MaterialCategory.objects.create(name="M4 Mat Cat")
        sub = MaterialSubcategory.objects.create(category=cat, name="M4 Mat Sub")
        mat = Material.objects.create(subcategory=sub, name="M4 Granite", unit="sqft", rate=Decimal("250.00"))
        boq = BOQ.objects.create(project=self.project_a)
        fa = BOQFloorArea.objects.create(boq=boq, name="Living")
        bcat = BOQCategory.objects.create(floor_area=fa, name="Stonework")
        bitem = BOQItem.objects.create(
            category=bcat,
            material=mat,
            quantity=Decimal("10.00"),
            unit="sqft",
            rate=Decimal("250.00"),
            amount=Decimal("2500.00"),
        )

        # Denied create_quotation & create_quotation_with_boq_items
        for bad in self._standard_denied_studio_actors((admin_q_view, admin_q_update, admin_q_freeze)):
            self._assert_no_business_audit(
                lambda u=bad: create_quotation(user=u, project=self.project_a, title="Q Bad")
            )
            self._assert_no_business_audit(
                lambda u=bad: create_quotation_with_boq_items(
                    user=u,
                    project=self.project_a,
                    title="Q BOQ Bad",
                    tax_rate=Decimal("18.00"),
                    boq_item_ids=[bitem.pk],
                )
            )

        # quotations.create-only Admin succeeds on create_quotation_with_boq_items (internal _freeze_quotation_version_impl)
        q_boq, v_boq = create_quotation_with_boq_items(
            user=admin_q_create,
            project=self.project_a,
            title="Q BOQ Auto-Frozen",
            tax_rate=Decimal("18.00"),
            boq_item_ids=[bitem.pk],
        )
        self.assertTrue(v_boq.is_frozen)

        # Manual draft quotation lifecycle
        q = create_quotation(user=admin_q_create, project=self.project_a, title="Draft Q")
        ver = create_quotation_version(user=admin_q_create, quotation=q, revision_notes="v1")
        item_b = add_boq_line_item(user=admin_q_create, version=ver, boq_item_id=bitem.pk)
        item_m = add_manual_line_item(
            user=admin_q_create,
            version=ver,
            description="Install",
            quantity=Decimal("1.00"),
            unit="job",
            rate=Decimal("500.00"),
        )
        add_boq_line_items(user=admin_q_create, version=ver, boq_item_ids=[bitem.pk])

        # Updates require quotations.update
        for bad in self._standard_denied_studio_actors((admin_q_view, admin_q_create, admin_q_delete, admin_q_freeze)):
            self._assert_no_business_audit(
                lambda u=bad: update_quotation(user=u, quotation=q, validated_data={"title": "X"})
            )
            self._assert_no_business_audit(
                lambda u=bad: update_quotation_status(user=u, quotation=q, status=QuotationStatus.SENT)
            )
            self._assert_no_business_audit(
                lambda u=bad: update_quotation_version(user=u, version=ver, validated_data={"revision_notes": "X"})
            )
            self._assert_no_business_audit(
                lambda u=bad: update_quotation_version_discount(user=u, version=ver, discount=Decimal("10.00"))
            )
            self._assert_no_business_audit(
                lambda u=bad: update_line_item(user=u, line_item=item_m, validated_data={"rate": Decimal("999.00")})
            )

        update_quotation(user=admin_q_update, quotation=q, validated_data={"title": "Draft Q2"})
        update_quotation_version(user=admin_q_update, version=ver, validated_data={"revision_notes": "v1 edited"})
        update_quotation_version_discount(user=admin_q_update, version=ver, discount=Decimal("50.00"))
        update_line_item(user=admin_q_update, line_item=item_m, validated_data={"rate": Decimal("600.00")})

        # Line item delete requires quotations.delete
        self._assert_no_business_audit(lambda: delete_line_item(user=admin_q_update, line_item=item_b))
        delete_line_item(user=admin_q_delete, line_item=item_b)

        # Public freeze_quotation_version strictly requires quotations.freeze (quotations.create/update DENIED!)
        for bad in self._standard_denied_studio_actors((admin_q_view, admin_q_create, admin_q_update, admin_q_pdf)):
            self._assert_no_business_audit(
                lambda u=bad: freeze_quotation_version(user=u, version=ver)
            )
        ver.refresh_from_db()
        self.assertFalse(ver.is_frozen)

        freeze_quotation_version(user=admin_q_freeze, version=ver)
        ver.refresh_from_db()
        self.assertTrue(ver.is_frozen)

        # PDF generation requires quotations.generate_pdf & triggers no external side effects when denied
        with patch("apps.quotations.services.generate_quotation_pdf") as gen_pdf_mock, patch(
            "apps.quotations.services.upload_pdf_buffer"
        ) as up_mock:
            for bad in self._standard_denied_studio_actors((admin_q_view, admin_q_create, admin_q_freeze)):
                self._assert_no_business_audit(
                    lambda u=bad: generate_quotation_version_pdf(user=u, version=ver)
                )
            gen_pdf_mock.assert_not_called()
            up_mock.assert_not_called()

            gen_pdf_mock.return_value = b"%PDF-1.4 q"
            up_mock.return_value = {
                "cloudinary_public_id": "q/pdf",
                "secure_url": "https://example.test/q.pdf",
                "resource_type": "raw",
            }
            pdf_ver = generate_quotation_version_pdf(user=admin_q_pdf, version=ver)
            self.assertEqual(pdf_ver.pdf_cloudinary_public_id, "q/pdf")

        # Soft-delete / restore / permanent_delete
        soft_delete_quotation(user=admin_q_delete, quotation=q)
        self._assert_no_business_audit(lambda: restore_quotation(user=admin_q_delete, quotation_id=q.pk))
        restore_quotation(user=admin_q_restore, quotation_id=q.pk)
        soft_delete_quotation(user=self.founder, quotation=q)
        self._assert_no_business_audit(lambda: permanent_delete_quotation(user=admin_q_delete, quotation_id=q.pk))

    # ------------------------------------------------------------------
    # 6. BOQ, Materials, Designs, Documents & Report PDF
    # ------------------------------------------------------------------

    def test_boq_materials_designs_documents_and_report_pdf_authorization(self):
        # Materials
        admin_mat_create = self._make_admin("m4.mat.create@agara.test", "materials.create")
        admin_mat_update = self._make_admin("m4.mat.update@agara.test", "materials.update")
        admin_mat_delete = self._make_admin("m4.mat.delete@agara.test", "materials.delete")
        admin_mat_restore = self._make_admin("m4.mat.restore@agara.test", "materials.restore")

        for bad in self._standard_denied_studio_actors((admin_mat_update,)):
            self._assert_no_business_audit(lambda u=bad: create_mat_category(user=u, name="BadCat"))
        mc = create_mat_category(user=admin_mat_create, name="Wood")
        update_mat_category(user=admin_mat_update, category=mc, name="Timber")
        sc = create_subcategory(user=admin_mat_create, category=mc, name="Teak")
        update_subcategory(user=admin_mat_update, subcategory=sc, validated_data={"name": "Burma Teak"})
        mat = create_material(user=admin_mat_create, validated_data={"subcategory": sc, "name": "Plank", "unit": "sqft", "rate": Decimal("400.00")})
        update_material(user=admin_mat_update, material=mat, validated_data={"rate": Decimal("450.00")})

        # BOQ
        admin_boq_view = self._make_admin("m4.boq.view@agara.test", "boq.view")
        admin_boq_create = self._make_admin("m4.boq.create@agara.test", "boq.create")
        admin_boq_update = self._make_admin("m4.boq.update@agara.test", "boq.update")
        admin_boq_delete = self._make_admin("m4.boq.delete@agara.test", "boq.delete")
        admin_boq_restore = self._make_admin("m4.boq.restore@agara.test", "boq.restore")

        for bad in self._standard_denied_studio_actors((admin_boq_view, admin_boq_update)):
            self._assert_no_business_audit(lambda u=bad: create_boq(user=u, project=self.project_a))
        boq = create_boq(user=admin_boq_create, project=self.project_a)
        fa = create_floor_area(user=admin_boq_create, boq=boq, name="Master")
        self._assert_no_business_audit(lambda: update_floor_area(user=admin_boq_create, floor_area=fa, name="X"))
        update_floor_area(user=admin_boq_update, floor_area=fa, name="Master Suite")
        cat = create_boq_category(user=admin_boq_create, floor_area=fa, name="Finish")
        update_boq_category(user=admin_boq_update, category=cat, name="Floor Finish")
        bitem = create_boq_item(user=admin_boq_create, category=cat, material=mat, quantity=Decimal("5.00"), unit="sqft")
        update_boq_item(user=admin_boq_update, item=bitem, validated_data={"quantity": Decimal("6.00")})
        self._assert_no_business_audit(lambda: soft_delete_boq_item(user=admin_boq_update, item=bitem))
        soft_delete_boq_item(user=admin_boq_delete, item=bitem)
        soft_delete_boq_category(user=admin_boq_delete, category=cat)
        soft_delete_floor_area(user=admin_boq_delete, floor_area=fa)
        soft_delete_boq(user=admin_boq_delete, boq=boq)
        restore_boq(user=admin_boq_restore, boq_id=boq.pk)
        soft_delete_boq(user=self.founder, boq=boq)
        self.assertTrue(permanent_delete_boq(user=self.founder, boq_id=boq.pk))

        soft_delete_material(user=admin_mat_delete, material=mat)
        restore_material(user=admin_mat_restore, material_id=mat.pk)
        soft_delete_material(user=admin_mat_delete, material=mat)
        self.assertTrue(permanent_delete_material(user=self.founder, material_id=mat.pk))
        soft_delete_subcategory(user=admin_mat_delete, subcategory=sc)
        restore_subcategory(user=admin_mat_restore, subcategory_id=sc.pk)
        soft_delete_subcategory(user=admin_mat_delete, subcategory=sc)
        self.assertTrue(permanent_delete_subcategory(user=self.founder, subcategory_id=sc.pk))
        soft_delete_mat_category(user=admin_mat_delete, category=mc)
        restore_mat_category(user=admin_mat_restore, category_id=mc.pk)
        soft_delete_mat_category(user=admin_mat_delete, category=mc)
        self.assertTrue(permanent_delete_mat_category(user=self.founder, category_id=mc.pk))

        # Designs: zero Cloudinary upload calls when unauthorized
        admin_des_upload = self._make_admin("m4.des.up@agara.test", "designs.upload")
        admin_des_update = self._make_admin("m4.des.upd@agara.test", "designs.update")
        admin_des_delete = self._make_admin("m4.des.del@agara.test", "designs.delete")
        admin_des_restore = self._make_admin("m4.des.res@agara.test", "designs.restore")
        sample_file = SimpleUploadedFile("render.png", b"pngbytes", content_type="image/png")

        with patch("apps.designs.services.upload_file") as up_mock, patch(
            "apps.designs.services.delete_file"
        ) as del_mock, patch("apps.designs.services.check_file_exists") as chk_mock:
            for bad in self._standard_denied_studio_actors((admin_des_update,)):
                self._assert_no_business_audit(
                    lambda u=bad: create_design(
                        user=u,
                        project=self.project_a,
                        validated_data={"name": "Bad Design", "design_type": DesignType.CAD},
                        uploaded_file=sample_file,
                    )
                )
            up_mock.assert_not_called()

            up_mock.return_value = {
                "cloudinary_public_id": "designs/m4",
                "secure_url": "https://example.test/d.png",
                "resource_type": "image",
                "original_filename": "render.png",
                "file_type": "image/png",
                "file_size": 8,
            }
            design = create_design(
                user=admin_des_upload,
                project=self.project_a,
                validated_data={"name": "M4 Design", "design_type": DesignType.CAD},
                uploaded_file=sample_file,
            )
            self._assert_no_business_audit(lambda: update_design(user=admin_des_upload, design=design, validated_data={"name": "Nope"}))
            update_design(user=admin_des_update, design=design, validated_data={"name": "M4 Design Updated"})
            soft_delete_design(user=admin_des_delete, design=design)

            self._assert_no_business_audit(lambda: restore_design(user=admin_des_delete, design_id=design.pk))
            chk_mock.assert_not_called()
            chk_mock.return_value = {"available": True, "status": "ok", "detail": "ok"}
            restore_design(user=admin_des_restore, design_id=design.pk)
            soft_delete_design(user=self.founder, design=design)
            self._assert_no_business_audit(lambda: permanent_delete_design(user=admin_des_delete, design_id=design.pk))
            del_mock.assert_not_called()
            self.assertTrue(permanent_delete_design(user=self.founder, design_id=design.pk))

        # Documents: zero Cloudinary upload calls when unauthorized + finance.view on REPORT
        admin_doc_upload = self._make_admin("m4.doc.up@agara.test", "documents.upload")
        admin_doc_update = self._make_admin("m4.doc.upd@agara.test", "documents.update")
        admin_doc_delete = self._make_admin("m4.doc.del@agara.test", "documents.delete")
        admin_doc_restore = self._make_admin("m4.doc.res@agara.test", "documents.restore")

        with patch("apps.documents.services.upload_document_file") as up_doc_mock, patch(
            "apps.documents.services.delete_file"
        ) as del_doc_mock, patch("apps.documents.services.check_file_exists") as chk_doc_mock:
            for bad in self._standard_denied_studio_actors((admin_doc_update,)):
                self._assert_no_business_audit(
                    lambda u=bad: create_document(
                        user=u,
                        validated_data={"client": self.client_a, "project": self.project_a, "name": "D1", "document_type": DocumentType.CONTRACT},
                        uploaded_file=sample_file,
                    )
                )
            # REPORT document requires finance.view in addition to documents.upload
            self._assert_no_business_audit(
                lambda: create_document(
                    user=admin_doc_upload,
                    validated_data={"client": self.client_a, "project": self.project_a, "name": "R1", "document_type": DocumentType.REPORT},
                    uploaded_file=sample_file,
                )
            )
            up_doc_mock.assert_not_called()

            up_doc_mock.return_value = {
                "cloudinary_public_id": "docs/m4",
                "secure_url": "https://example.test/doc.pdf",
                "resource_type": "raw",
                "original_filename": "doc.pdf",
                "file_type": "application/pdf",
                "file_size": 8,
            }
            doc = create_document(
                user=admin_doc_upload,
                validated_data={"client": self.client_a, "project": self.project_a, "name": "M4 Contract", "document_type": DocumentType.CONTRACT},
                uploaded_file=sample_file,
            )
            update_document(user=admin_doc_update, document=doc, validated_data={"name": "M4 Contract 2"})
            soft_delete_document(user=admin_doc_delete, document=doc)
            self._assert_no_business_audit(lambda: restore_document(user=admin_doc_delete, document_id=doc.pk))
            chk_doc_mock.assert_not_called()
            chk_doc_mock.return_value = {"available": True, "status": "ok", "detail": "ok"}
            restore_document(user=admin_doc_restore, document_id=doc.pk)
            soft_delete_document(user=self.founder, document=doc)
            self._assert_no_business_audit(lambda: permanent_delete_document(user=admin_doc_delete, document_id=doc.pk))
            del_doc_mock.assert_not_called()
            self.assertTrue(permanent_delete_document(user=self.founder, document_id=doc.pk))

        # Report PDF generation: reports.export required BEFORE DB lookups or Cloudinary upload
        admin_rep_view = self._make_admin("m4.rep.view@agara.test", "reports.view")
        admin_rep_export = self._make_admin("m4.rep.exp@agara.test", "reports.export")
        with patch("apps.dashboard.services.generate_report_pdf") as rep_pdf_mock, patch(
            "apps.dashboard.services.upload_pdf_buffer"
        ) as rep_up_mock:
            for bad in self._standard_denied_studio_actors((admin_rep_view,)):
                self._assert_no_business_audit(
                    lambda u=bad: generate_report_pdf_document(
                        user=u,
                        report_type=ReportType.PROJECT_SUMMARY,
                        client_id=self.client_a.pk,
                    )
                )
            # Financial report requires finance.view too
            self._assert_no_business_audit(
                lambda: generate_report_pdf_document(
                    user=admin_rep_export,
                    report_type=ReportType.FINANCIAL_SUMMARY,
                    client_id=self.client_a.pk,
                )
            )
            rep_pdf_mock.assert_not_called()
            rep_up_mock.assert_not_called()

            rep_pdf_mock.return_value = b"%PDF-1.4 rep"
            rep_up_mock.return_value = {
                "cloudinary_public_id": "reports/m4",
                "secure_url": "https://example.test/rep.pdf",
                "resource_type": "raw",
                "original_filename": "rep.pdf",
                "file_type": "application/pdf",
                "file_size": 12,
            }
            rep_out = generate_report_pdf_document(
                user=admin_rep_export,
                report_type=ReportType.PROJECT_SUMMARY,
                client_id=self.client_a.pk,
            )
            self.assertEqual(rep_out["report_type"], ReportType.PROJECT_SUMMARY)
