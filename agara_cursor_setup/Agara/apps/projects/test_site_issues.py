from datetime import date
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.clients.services import create_client
from apps.projects.constants import IssuePriority, IssueStatus, ProjectStatus
from apps.projects.models import Project, SiteIssue
from apps.projects.selectors import get_site_issue, list_project_site_issues
from apps.projects.services import (
    InvalidProjectError,
    InvalidSiteIssueError,
    ProjectNotFoundError,
    ProjectPermanentDeleteBlockedError,
    SiteIssueNotFoundError,
    create_project,
    create_site_issue,
    permanent_delete_project,
    soft_delete_project,
    soft_delete_site_issue,
    update_site_issue,
)


class SiteIssueModelTests(TestCase):
    """
    Focused unit tests for the SiteIssue model, choices, defaults,
    managers, and relationships.
    """

    def setUp(self):
        self.staff_user = User.objects.create_superuser(
            email="staff.issues@agaraprojects.test",
            password="test-staff-password-secure",
            role=UserRole.ADMIN,
            restrictions={"clients.create": True, "projects.view": True, "projects.create": True, "projects.delete": True, "site_progress.view": True, "site_progress.manage": True},
        )
        self.client_record = create_client(
            user=self.staff_user,
            validated_data={"name": "Issue Test Client"},
            request=None,
        )
        self.project = create_project(
            user=self.staff_user,
            validated_data={
                "client": self.client_record,
                "name": "Site Issue Test Project",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )

    def test_constants_and_choices(self):
        """Verify priority and status constant choices."""
        self.assertEqual(IssuePriority.LOW, "low")
        self.assertEqual(IssuePriority.MEDIUM, "medium")
        self.assertEqual(IssuePriority.HIGH, "high")
        self.assertEqual(
            IssuePriority.CHOICES,
            [("low", "Low"), ("medium", "Medium"), ("high", "High")],
        )

        self.assertEqual(IssueStatus.OPEN, "open")
        self.assertEqual(IssueStatus.IN_PROGRESS, "in_progress")
        self.assertEqual(IssueStatus.RESOLVED, "resolved")
        self.assertEqual(
            IssueStatus.CHOICES,
            [("open", "Open"), ("in_progress", "In Progress"), ("resolved", "Resolved")],
        )

    def test_model_defaults_and_fields(self):
        """Verify field defaults when creating a minimal SiteIssue."""
        issue = SiteIssue.objects.create(
            project=self.project,
            title="Slab crack observed",
        )

        self.assertEqual(issue.title, "Slab crack observed")
        self.assertEqual(issue.description, "")
        self.assertEqual(issue.priority, IssuePriority.MEDIUM)
        self.assertEqual(issue.status, IssueStatus.OPEN)
        self.assertEqual(issue.assignee, "")
        self.assertIsNone(issue.due_date)
        self.assertIsNone(issue.resolved_at)
        self.assertIsNone(issue.resolved_by)
        self.assertFalse(issue.is_deleted)
        self.assertIsNone(issue.deleted_at)
        self.assertIsNone(issue.deleted_by)
        self.assertIsNotNone(issue.created_at)
        self.assertIsNotNone(issue.updated_at)
        self.assertEqual(str(issue), f"[Open] Slab crack observed ({self.project.name})")

    def test_project_relation_and_reverse_relation(self):
        """Verify ForeignKey to Project and related_name 'site_issues'."""
        issue = SiteIssue.objects.create(
            project=self.project,
            title="Electrical conduit missing",
        )

        self.assertEqual(issue.project, self.project)
        self.assertIn(issue, self.project.site_issues.all())

    def test_soft_delete_manager_behavior(self):
        """Verify objects excludes soft-deleted records and all_objects includes them."""
        active_issue = SiteIssue.objects.create(
            project=self.project,
            title="Active issue",
        )
        deleted_issue = SiteIssue.objects.create(
            project=self.project,
            title="Deleted issue",
            is_deleted=True,
            deleted_at=timezone.now(),
            deleted_by=self.staff_user,
        )

        active_pks = list(SiteIssue.objects.values_list("pk", flat=True))
        all_pks = list(SiteIssue.all_objects.values_list("pk", flat=True))

        self.assertIn(active_issue.pk, active_pks)
        self.assertNotIn(deleted_issue.pk, active_pks)

        self.assertIn(active_issue.pk, all_pks)
        self.assertIn(deleted_issue.pk, all_pks)

    def test_resolved_by_relationship(self):
        """Verify resolved_by foreign key and reverse related_name."""
        now = timezone.now()
        issue = SiteIssue.objects.create(
            project=self.project,
            title="Plumbing leak repaired",
            status=IssueStatus.RESOLVED,
            resolved_at=now,
            resolved_by=self.staff_user,
        )

        self.assertEqual(issue.resolved_by, self.staff_user)
        self.assertIn(issue, self.staff_user.resolved_site_issues.all())


class SiteIssueServiceTests(TestCase):
    """
    Focused unit tests for create, update, soft-delete, resolution metadata,
    and audit logging for SiteIssue.
    """

    def setUp(self):
        self.staff_user = User.objects.create_superuser(
            email="staff.service@agaraprojects.test",
            password="test-staff-password-secure",
            role=UserRole.ADMIN,
            restrictions={"clients.create": True, "projects.view": True, "projects.create": True, "projects.delete": True, "site_progress.view": True, "site_progress.manage": True},
        )
        self.client_record = create_client(
            user=self.staff_user,
            validated_data={"name": "Service Test Client"},
            request=None,
        )
        self.project = create_project(
            user=self.staff_user,
            validated_data={
                "client": self.client_record,
                "name": "Service Test Project",
                "status": ProjectStatus.IN_PROGRESS,
                "progress_percent": 35,
            },
            request=None,
        )
        self.other_project = create_project(
            user=self.staff_user,
            validated_data={
                "client": self.client_record,
                "name": "Other Unrelated Project",
                "status": ProjectStatus.IN_PROGRESS,
                "progress_percent": 15,
            },
            request=None,
        )

    def test_create_site_issue_success(self):
        """Verify successful creation with full attributes and audit log."""
        issue = create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={
                "title": "Marble delivery delay",
                "description": "Supplier delayed shipment by 5 days.",
                "priority": IssuePriority.HIGH,
                "status": IssueStatus.OPEN,
                "assignee": "Ramesh Stone Suppliers",
                "due_date": date(2026, 11, 25),
            },
        )

        self.assertEqual(issue.title, "Marble delivery delay")
        self.assertEqual(issue.description, "Supplier delayed shipment by 5 days.")
        self.assertEqual(issue.priority, IssuePriority.HIGH)
        self.assertEqual(issue.status, IssueStatus.OPEN)
        self.assertEqual(issue.assignee, "Ramesh Stone Suppliers")
        self.assertEqual(issue.due_date, date(2026, 11, 25))
        self.assertIsNone(issue.resolved_at)
        self.assertIsNone(issue.resolved_by)

        # Audit log verification
        audit = AuditLog.objects.filter(
            entity_type="SiteIssue",
            entity_id=str(issue.pk),
            action=AuditAction.CREATE,
        ).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.new_value["title"], "Marble delivery delay")
        self.assertEqual(audit.new_value["priority"], "high")

        # Progress invariant: Project progress must not change
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 35)

    def test_create_site_issue_directly_resolved(self):
        """Creating an issue directly as resolved auto-sets resolution metadata."""
        issue = create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={
                "title": "Pre-resolved safety check",
                "status": IssueStatus.RESOLVED,
            },
        )

        self.assertEqual(issue.status, IssueStatus.RESOLVED)
        self.assertIsNotNone(issue.resolved_at)
        self.assertEqual(issue.resolved_by, self.staff_user)

    def test_create_site_issue_validation(self):
        """Verify validation errors for missing title, invalid choices, and deleted project."""
        # Missing title
        with self.assertRaises(InvalidSiteIssueError):
            create_site_issue(
                user=self.staff_user,
                project_id=self.project.pk,
                validated_data={"title": "   "},
            )

        # Invalid priority
        with self.assertRaises(InvalidSiteIssueError):
            create_site_issue(
                user=self.staff_user,
                project_id=self.project.pk,
                validated_data={"title": "Test", "priority": "critical"},
            )

        # Invalid status
        with self.assertRaises(InvalidSiteIssueError):
            create_site_issue(
                user=self.staff_user,
                project_id=self.project.pk,
                validated_data={"title": "Test", "status": "closed"},
            )

        # Non-existent project
        with self.assertRaises(ProjectNotFoundError):
            create_site_issue(
                user=self.staff_user,
                project_id=999999,
                validated_data={"title": "Test"},
            )

        # Soft-deleted project
        soft_delete_project(user=self.staff_user, project=self.other_project)
        with self.assertRaises(ProjectNotFoundError):
            create_site_issue(
                user=self.staff_user,
                project_id=self.other_project.pk,
                validated_data={"title": "Test"},
            )

    def test_update_site_issue_fields(self):
        """Verify updating title, description, priority, assignee, due_date."""
        issue = create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"title": "Original Title"},
        )

        updated = update_site_issue(
            user=self.staff_user,
            issue=issue,
            validated_data={
                "title": "Updated Title",
                "description": "Updated notes",
                "priority": IssuePriority.LOW,
                "assignee": "Subcontractor A",
                "due_date": date(2026, 12, 1),
            },
        )
        updated.refresh_from_db()

        self.assertEqual(updated.title, "Updated Title")
        self.assertEqual(updated.description, "Updated notes")
        self.assertEqual(updated.priority, IssuePriority.LOW)
        self.assertEqual(updated.assignee, "Subcontractor A")
        self.assertEqual(updated.due_date, date(2026, 12, 1))

        # Audit log verification
        audit = AuditLog.objects.filter(
            entity_type="SiteIssue",
            entity_id=str(issue.pk),
            action=AuditAction.UPDATE,
        ).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.old_value["title"], "Original Title")
        self.assertEqual(audit.new_value["title"], "Updated Title")

    def test_update_status_open_to_in_progress(self):
        """Verify transitioning open to in_progress preserves empty resolution metadata."""
        issue = create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"title": "Paint mismatch", "status": IssueStatus.OPEN},
        )

        updated = update_site_issue(
            user=self.staff_user,
            issue=issue,
            validated_data={"status": IssueStatus.IN_PROGRESS},
        )
        updated.refresh_from_db()

        self.assertEqual(updated.status, IssueStatus.IN_PROGRESS)
        self.assertIsNone(updated.resolved_at)
        self.assertIsNone(updated.resolved_by)

    def test_resolve_and_reopen_status_transitions(self):
        """Verify resolving sets resolution metadata and reopening clears it."""
        issue = create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"title": "Tile gap issue", "status": IssueStatus.IN_PROGRESS},
        )

        # 1. Resolve issue
        resolved = update_site_issue(
            user=self.staff_user,
            issue=issue,
            validated_data={"status": IssueStatus.RESOLVED},
        )
        resolved.refresh_from_db()

        self.assertEqual(resolved.status, IssueStatus.RESOLVED)
        self.assertIsNotNone(resolved.resolved_at)
        self.assertEqual(resolved.resolved_by, self.staff_user)
        saved_resolved_at = resolved.resolved_at

        # 2. Update without changing status: resolution metadata must be preserved
        updated_notes = update_site_issue(
            user=self.staff_user,
            issue=resolved,
            validated_data={"description": "Additional signoff comment"},
        )
        updated_notes.refresh_from_db()
        self.assertEqual(updated_notes.status, IssueStatus.RESOLVED)
        self.assertEqual(updated_notes.resolved_at, saved_resolved_at)
        self.assertEqual(updated_notes.resolved_by, self.staff_user)

        # 3. Reopen issue to open: resolution metadata cleared
        reopened = update_site_issue(
            user=self.staff_user,
            issue=updated_notes,
            validated_data={"status": IssueStatus.OPEN},
        )
        reopened.refresh_from_db()

        self.assertEqual(reopened.status, IssueStatus.OPEN)
        self.assertIsNone(reopened.resolved_at)
        self.assertIsNone(reopened.resolved_by)

    def test_soft_delete_site_issue(self):
        """Verify soft deletion, idempotency, and audit logging."""
        issue = create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"title": "Temporary observation"},
        )

        deleted = soft_delete_site_issue(user=self.staff_user, issue=issue)
        deleted.refresh_from_db()

        self.assertTrue(deleted.is_deleted)
        self.assertIsNotNone(deleted.deleted_at)
        self.assertEqual(deleted.deleted_by, self.staff_user)

        # Audit log verification
        audit = AuditLog.objects.filter(
            entity_type="SiteIssue",
            entity_id=str(issue.pk),
            action=AuditAction.DELETE,
        ).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.old_value["title"], "Temporary observation")

        # Idempotency: calling soft delete on already deleted issue returns it safely
        same_deleted = soft_delete_site_issue(user=self.staff_user, issue=deleted)
        self.assertTrue(same_deleted.is_deleted)

    def test_cannot_update_deleted_issue(self):
        """Attempting to update a soft-deleted issue raises SiteIssueNotFoundError."""
        issue = create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"title": "To be deleted"},
        )
        soft_delete_site_issue(user=self.staff_user, issue=issue)

        with self.assertRaises(SiteIssueNotFoundError):
            update_site_issue(
                user=self.staff_user,
                issue=issue,
                validated_data={"title": "Should fail"},
            )

    def test_cannot_update_issue_with_deleted_project(self):
        """Attempting to update an issue whose project is deleted raises InvalidProjectError."""
        issue = create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"title": "Project will be deleted"},
        )
        soft_delete_project(user=self.staff_user, project=self.project)

        with self.assertRaises(InvalidProjectError):
            update_site_issue(
                user=self.staff_user,
                issue=issue,
                validated_data={"title": "Should fail"},
            )

    def test_cannot_reassign_issue_to_another_project(self):
        """Site issue cannot be moved to a different project."""
        issue = create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"title": "Fixed to project"},
        )

        with self.assertRaises(InvalidProjectError):
            update_site_issue(
                user=self.staff_user,
                issue=issue,
                validated_data={"project": self.other_project},
            )

        with self.assertRaises(InvalidProjectError):
            update_site_issue(
                user=self.staff_user,
                issue=issue,
                validated_data={"project_id": self.other_project.pk},
            )


class SiteIssueSelectorTests(TestCase):
    """
    Focused unit tests for selector functions: list_project_site_issues and get_site_issue.
    """

    def setUp(self):
        self.staff_user = User.objects.create_superuser(
            email="staff.selectors@agaraprojects.test",
            password="test-staff-password-secure",
            role=UserRole.ADMIN,
            restrictions={"clients.create": True, "projects.view": True, "projects.create": True, "projects.delete": True, "site_progress.view": True, "site_progress.manage": True},
        )
        self.client_record = create_client(
            user=self.staff_user,
            validated_data={"name": "Selector Test Client"},
            request=None,
        )
        self.project = create_project(
            user=self.staff_user,
            validated_data={
                "client": self.client_record,
                "name": "Selector Project 1",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )
        self.other_project = create_project(
            user=self.staff_user,
            validated_data={
                "client": self.client_record,
                "name": "Selector Project 2",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )

    def test_list_project_site_issues_active_only(self):
        """list_project_site_issues returns only active issues for the requested project."""
        issue1 = create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"title": "Issue 1"},
        )
        issue2 = create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"title": "Issue 2"},
        )
        # Soft-deleted issue on same project
        deleted_issue = create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"title": "Deleted Issue"},
        )
        soft_delete_site_issue(user=self.staff_user, issue=deleted_issue)

        # Issue on other project
        other_issue = create_site_issue(
            user=self.staff_user,
            project_id=self.other_project.pk,
            validated_data={"title": "Other Project Issue"},
        )

        p1_issues = list(list_project_site_issues(self.project.pk, user=self.staff_user))
        self.assertEqual(len(p1_issues), 2)
        p1_pks = [i.pk for i in p1_issues]
        self.assertIn(issue1.pk, p1_pks)
        self.assertIn(issue2.pk, p1_pks)
        self.assertNotIn(deleted_issue.pk, p1_pks)
        self.assertNotIn(other_issue.pk, p1_pks)

    def test_list_project_site_issues_filters(self):
        """Filter issues by status and priority."""
        create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={
                "title": "High Open",
                "priority": IssuePriority.HIGH,
                "status": IssueStatus.OPEN,
            },
        )
        create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={
                "title": "Low In Progress",
                "priority": IssuePriority.LOW,
                "status": IssueStatus.IN_PROGRESS,
            },
        )

        high_issues = list(list_project_site_issues(self.project.pk, priority=IssuePriority.HIGH, user=self.staff_user))
        self.assertEqual(len(high_issues), 1)
        self.assertEqual(high_issues[0].title, "High Open")

        open_issues = list(list_project_site_issues(self.project.pk, status=IssueStatus.OPEN, user=self.staff_user))
        self.assertEqual(len(open_issues), 1)
        self.assertEqual(open_issues[0].title, "High Open")

    def test_get_site_issue(self):
        """get_site_issue returns active issue and excludes soft-deleted or cross-project."""
        issue = create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"title": "Single active issue"},
        )

        # Successful retrieval
        found = get_site_issue(issue.pk, user=self.staff_user)
        self.assertIsNotNone(found)
        self.assertEqual(found.pk, issue.pk)

        # Scoped to matching project_id
        self.assertIsNotNone(get_site_issue(issue.pk, project_id=self.project.pk, user=self.staff_user))

        # Cross-project prevention: wrong project_id returns None
        self.assertIsNone(get_site_issue(issue.pk, project_id=self.other_project.pk, user=self.staff_user))

        # Soft-deleted issue returns None
        soft_delete_site_issue(user=self.staff_user, issue=issue)
        self.assertIsNone(get_site_issue(issue.pk, user=self.staff_user))


class ProjectPermanentDeleteSiteIssueProtectionTests(TestCase):
    """
    Verify that active and soft-deleted SiteIssue records block permanent Project deletion.
    """

    def setUp(self):
        self.staff_user = User.objects.create_superuser(
            email="staff.permdelete@agaraprojects.test",
            password="test-staff-password-secure",
            role=UserRole.FOUNDER,
        )
        self.client_record = create_client(
            user=self.staff_user,
            validated_data={"name": "Perm Delete Test Client"},
            request=None,
        )
        self.project = create_project(
            user=self.staff_user,
            validated_data={
                "client": self.client_record,
                "name": "Project With Issues",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )

    def test_active_site_issue_blocks_permanent_project_deletion(self):
        """Active SiteIssue blocks permanent Project deletion."""
        create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"title": "Active blocking issue"},
        )

        soft_delete_project(user=self.staff_user, project=self.project)
        self.project.refresh_from_db()
        self.assertTrue(self.project.is_deleted)

        with self.assertRaises(ProjectPermanentDeleteBlockedError) as ctx:
            permanent_delete_project(user=self.staff_user, project_id=self.project.pk)

        self.assertIn("site issue", str(ctx.exception))
        self.assertTrue(Project.all_objects.filter(pk=self.project.pk).exists())

    def test_soft_deleted_site_issue_also_blocks_permanent_project_deletion(self):
        """Soft-deleted SiteIssue also blocks permanent Project deletion (via all_objects)."""
        issue = create_site_issue(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"title": "Soft-deleted blocking issue"},
        )
        soft_delete_site_issue(user=self.staff_user, issue=issue)
        issue.refresh_from_db()
        self.assertTrue(issue.is_deleted)

        soft_delete_project(user=self.staff_user, project=self.project)
        self.project.refresh_from_db()
        self.assertTrue(self.project.is_deleted)

        with self.assertRaises(ProjectPermanentDeleteBlockedError) as ctx:
            permanent_delete_project(user=self.staff_user, project_id=self.project.pk)

        self.assertIn("site issue", str(ctx.exception))
        self.assertTrue(Project.all_objects.filter(pk=self.project.pk).exists())

    def test_permanent_project_deletion_succeeds_when_no_site_issues(self):
        """Permanent Project deletion succeeds when no site issues or other blocking records exist."""
        clean_project = create_project(
            user=self.staff_user,
            validated_data={
                "client": self.client_record,
                "name": "Clean Project for Deletion",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )

        soft_delete_project(user=self.staff_user, project=clean_project)
        clean_project.refresh_from_db()
        self.assertTrue(clean_project.is_deleted)

        result = permanent_delete_project(user=self.staff_user, project_id=clean_project.pk)
        self.assertTrue(result)
        self.assertFalse(Project.all_objects.filter(pk=clean_project.pk).exists())


class SiteIssueAPITests(APITestCase):
    """
    Comprehensive REST API tests for SiteIssue endpoints:
    - Permissions: Founder 1, Founder 2, Admin, Client (403), Unauthenticated (401)
    - GET /api/projects/<id>/issues/ (filtering, scoping, 404)
    - POST /api/projects/<id>/issues/ (creation, validation, audit, progress invariance)
    - GET /api/issues/<id>/ (detail retrieval, 404)
    - PATCH /api/issues/<id>/ (updates, transitions, audit, progress invariance)
    - DELETE /api/issues/<id>/ (soft deletion, audit, progress invariance)
    """

    def setUp(self):
        # 1. Founder 1
        self.founder1 = User.objects.create_superuser(
            email="founder1.api@agaraprojects.test",
            password="test-founder1-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.founder1_token = Token.objects.create(user=self.founder1)
        self.founder1_auth = {"HTTP_AUTHORIZATION": f"Token {self.founder1_token.key}"}

        # 2. Founder 2
        self.founder2 = User.objects.create_superuser(
            email="founder2.api@agaraprojects.test",
            password="test-founder2-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.founder2_token = Token.objects.create(user=self.founder2)
        self.founder2_auth = {"HTTP_AUTHORIZATION": f"Token {self.founder2_token.key}"}

        # 3. Admin user
        self.admin = User.objects.create_superuser(
            email="admin.api@agaraprojects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"clients.create": True, "projects.view": True, "projects.create": True, "projects.delete": True, "site_progress.view": True, "site_progress.manage": True},
        )
        self.admin_token = Token.objects.create(user=self.admin)
        self.admin_auth = {"HTTP_AUTHORIZATION": f"Token {self.admin_token.key}"}

        # 4. Client user
        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "API Issues Client"},
            request=None,
        )
        self.client_user = User.objects.create_user(
            email="client.api@agaraprojects.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
            is_superuser=False,
        )
        self.client_token = Token.objects.create(user=self.client_user)
        self.client_auth = {"HTTP_AUTHORIZATION": f"Token {self.client_token.key}"}

        # 5. Project
        self.project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "API Site Issue Project",
                "status": ProjectStatus.IN_PROGRESS,
                "progress_percent": 40,
            },
            request=None,
        )

        # 6. Other Project
        self.other_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Other API Issue Project",
                "status": ProjectStatus.IN_PROGRESS,
                "progress_percent": 60,
            },
            request=None,
        )

    def test_01_founder1_can_access_all_operations(self):
        """Founder 1 can list, create, view, update, and soft-delete site issues."""
        list_url = reverse("project-issue-list-create", kwargs={"project_id": self.project.pk})

        # List
        resp_list = self.client.get(list_url, **self.founder1_auth)
        self.assertEqual(resp_list.status_code, status.HTTP_200_OK)

        # Create
        resp_create = self.client.post(
            list_url,
            {"title": "Founder 1 Issue", "priority": IssuePriority.HIGH},
            format="json",
            **self.founder1_auth,
        )
        self.assertEqual(resp_create.status_code, status.HTTP_201_CREATED)
        issue_id = resp_create.data["data"]["id"]

        # Detail
        detail_url = reverse("issue-detail", kwargs={"issue_id": issue_id})
        resp_detail = self.client.get(detail_url, **self.founder1_auth)
        self.assertEqual(resp_detail.status_code, status.HTTP_200_OK)

        # Update
        resp_update = self.client.patch(
            detail_url,
            {"status": IssueStatus.RESOLVED},
            format="json",
            **self.founder1_auth,
        )
        self.assertEqual(resp_update.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_update.data["data"]["status"], IssueStatus.RESOLVED)

        # Delete
        resp_delete = self.client.delete(detail_url, **self.founder1_auth)
        self.assertEqual(resp_delete.status_code, status.HTTP_200_OK)

    def test_02_founder2_can_access_all_operations(self):
        """Founder 2 can list, create, view, update, and soft-delete site issues."""
        list_url = reverse("project-issue-list-create", kwargs={"project_id": self.project.pk})

        # List
        resp_list = self.client.get(list_url, **self.founder2_auth)
        self.assertEqual(resp_list.status_code, status.HTTP_200_OK)

        # Create
        resp_create = self.client.post(
            list_url,
            {"title": "Founder 2 Issue", "priority": IssuePriority.LOW},
            format="json",
            **self.founder2_auth,
        )
        self.assertEqual(resp_create.status_code, status.HTTP_201_CREATED)
        issue_id = resp_create.data["data"]["id"]

        # Detail
        detail_url = reverse("issue-detail", kwargs={"issue_id": issue_id})
        resp_detail = self.client.get(detail_url, **self.founder2_auth)
        self.assertEqual(resp_detail.status_code, status.HTTP_200_OK)

        # Update
        resp_update = self.client.patch(
            detail_url,
            {"title": "Founder 2 Issue Updated"},
            format="json",
            **self.founder2_auth,
        )
        self.assertEqual(resp_update.status_code, status.HTTP_200_OK)

        # Delete
        resp_delete = self.client.delete(detail_url, **self.founder2_auth)
        self.assertEqual(resp_delete.status_code, status.HTTP_200_OK)

    def test_03_admin_can_access_all_operations(self):
        """Admin can list, create, view, update, and soft-delete site issues."""
        list_url = reverse("project-issue-list-create", kwargs={"project_id": self.project.pk})

        # List
        resp_list = self.client.get(list_url, **self.admin_auth)
        self.assertEqual(resp_list.status_code, status.HTTP_200_OK)

        # Create
        resp_create = self.client.post(
            list_url,
            {"title": "Admin Issue", "priority": IssuePriority.MEDIUM},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(resp_create.status_code, status.HTTP_201_CREATED)
        issue_id = resp_create.data["data"]["id"]

        # Detail
        detail_url = reverse("issue-detail", kwargs={"issue_id": issue_id})
        resp_detail = self.client.get(detail_url, **self.admin_auth)
        self.assertEqual(resp_detail.status_code, status.HTTP_200_OK)

        # Update
        resp_update = self.client.patch(
            detail_url,
            {"status": IssueStatus.IN_PROGRESS},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(resp_update.status_code, status.HTTP_200_OK)

        # Delete
        resp_delete = self.client.delete(detail_url, **self.admin_auth)
        self.assertEqual(resp_delete.status_code, status.HTTP_200_OK)

    def test_04_client_receives_403_for_all_issue_endpoints(self):
        """Client users receive HTTP 403 Forbidden on all SiteIssue endpoints."""
        issue = create_site_issue(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Internal Issue"},
        )
        list_url = reverse("project-issue-list-create", kwargs={"project_id": self.project.pk})
        detail_url = reverse("issue-detail", kwargs={"issue_id": issue.pk})

        # GET list
        resp = self.client.get(list_url, **self.client_auth)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # POST create
        resp = self.client.post(list_url, {"title": "Client Post Attempt"}, format="json", **self.client_auth)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # GET detail
        resp = self.client.get(detail_url, **self.client_auth)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # PATCH update
        resp = self.client.patch(detail_url, {"title": "Client Patch Attempt"}, format="json", **self.client_auth)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # DELETE
        resp = self.client.delete(detail_url, **self.client_auth)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_05_unauthenticated_requests_receive_401(self):
        """Unauthenticated requests receive HTTP 401 Unauthorized."""
        issue = create_site_issue(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Auth Test Issue"},
        )
        list_url = reverse("project-issue-list-create", kwargs={"project_id": self.project.pk})
        detail_url = reverse("issue-detail", kwargs={"issue_id": issue.pk})

        self.assertEqual(self.client.get(list_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.post(list_url, {"title": "X"}).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.patch(detail_url, {"title": "X"}).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_06_get_list_scoping_and_filters(self):
        """GET list returns only active issues for the project and supports filtering."""
        issue1 = create_site_issue(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "High Open", "priority": IssuePriority.HIGH, "status": IssueStatus.OPEN},
        )
        issue2 = create_site_issue(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Low In Progress", "priority": IssuePriority.LOW, "status": IssueStatus.IN_PROGRESS},
        )
        # Soft-deleted issue on same project
        deleted_issue = create_site_issue(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Deleted Issue"},
        )
        soft_delete_site_issue(user=self.admin, issue=deleted_issue)

        # Issue on other project
        create_site_issue(
            user=self.admin,
            project_id=self.other_project.pk,
            validated_data={"title": "Other Project Issue"},
        )

        list_url = reverse("project-issue-list-create", kwargs={"project_id": self.project.pk})

        # Base list
        resp = self.client.get(list_url, **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["count"], 2)
        returned_ids = [item["id"] for item in resp.data["data"]]
        self.assertIn(issue1.pk, returned_ids)
        self.assertIn(issue2.pk, returned_ids)
        self.assertNotIn(deleted_issue.pk, returned_ids)

        # Filter by status
        resp_status = self.client.get(f"{list_url}?status=open", **self.admin_auth)
        self.assertEqual(resp_status.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_status.data["count"], 1)
        self.assertEqual(resp_status.data["data"][0]["title"], "High Open")

        # Filter by priority
        resp_prio = self.client.get(f"{list_url}?priority=low", **self.admin_auth)
        self.assertEqual(resp_prio.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_prio.data["count"], 1)
        self.assertEqual(resp_prio.data["data"][0]["title"], "Low In Progress")

        # Invalid query parameters return 400
        resp_bad_status = self.client.get(f"{list_url}?status=invalid_status", **self.admin_auth)
        self.assertEqual(resp_bad_status.status_code, status.HTTP_400_BAD_REQUEST)
        resp_bad_prio = self.client.get(f"{list_url}?priority=critical", **self.admin_auth)
        self.assertEqual(resp_bad_prio.status_code, status.HTTP_400_BAD_REQUEST)

        # Nonexistent project returns 404
        bad_url = reverse("project-issue-list-create", kwargs={"project_id": 999999})
        self.assertEqual(self.client.get(bad_url, **self.admin_auth).status_code, status.HTTP_404_NOT_FOUND)

        # Soft-deleted project returns 404
        soft_delete_project(user=self.admin, project=self.other_project)
        del_url = reverse("project-issue-list-create", kwargs={"project_id": self.other_project.pk})
        self.assertEqual(self.client.get(del_url, **self.admin_auth).status_code, status.HTTP_404_NOT_FOUND)

    def test_07_post_creates_issue_and_validates(self):
        """POST /api/projects/<id>/issues/ creates issue, enforces validation, and audits."""
        list_url = reverse("project-issue-list-create", kwargs={"project_id": self.project.pk})

        # Valid create
        payload = {
            "title": "Wall alignment issue",
            "description": "3mm deviation in drawing room partition.",
            "priority": IssuePriority.HIGH,
            "status": IssueStatus.OPEN,
            "assignee": "Masonry Contractor",
            "due_date": "2026-11-30",
        }
        resp = self.client.post(list_url, payload, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data["success"])
        issue_data = resp.data["data"]
        self.assertEqual(issue_data["title"], "Wall alignment issue")
        self.assertEqual(issue_data["priority"], "high")
        self.assertEqual(issue_data["status"], "open")
        self.assertEqual(issue_data["assignee"], "Masonry Contractor")
        self.assertEqual(issue_data["due_date"], "2026-11-30")
        self.assertIsNone(issue_data["resolved_at"])
        self.assertIsNone(issue_data["resolved_by"])

        # Progress invariant: Project progress percent remains 40
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 40)

        # Audit log verification
        audit = AuditLog.objects.filter(
            entity_type="SiteIssue",
            entity_id=str(issue_data["id"]),
            action=AuditAction.CREATE,
        ).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.new_value["title"], "Wall alignment issue")

        # Missing title returns 400
        resp_missing = self.client.post(list_url, {"title": ""}, format="json", **self.admin_auth)
        self.assertEqual(resp_missing.status_code, status.HTTP_400_BAD_REQUEST)

        # Invalid priority returns 400
        resp_bad_prio = self.client.post(list_url, {"title": "X", "priority": "critical"}, format="json", **self.admin_auth)
        self.assertEqual(resp_bad_prio.status_code, status.HTTP_400_BAD_REQUEST)

        # Direct attempt to set resolved_at or resolved_by returns 400
        resp_direct = self.client.post(
            list_url,
            {"title": "Hack", "resolved_at": "2026-11-21T00:00:00Z"},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(resp_direct.status_code, status.HTTP_400_BAD_REQUEST)

    def test_08_get_detail_and_404(self):
        """GET /api/issues/<id>/ returns active issue or 404."""
        issue = create_site_issue(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Detail Issue"},
        )
        detail_url = reverse("issue-detail", kwargs={"issue_id": issue.pk})

        resp = self.client.get(detail_url, **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["data"]["id"], issue.pk)
        self.assertEqual(resp.data["data"]["title"], "Detail Issue")

        # 404 for nonexistent issue
        bad_url = reverse("issue-detail", kwargs={"issue_id": 888888})
        self.assertEqual(self.client.get(bad_url, **self.admin_auth).status_code, status.HTTP_404_NOT_FOUND)

        # 404 for soft-deleted issue
        soft_delete_site_issue(user=self.admin, issue=issue)
        self.assertEqual(self.client.get(detail_url, **self.admin_auth).status_code, status.HTTP_404_NOT_FOUND)

    def test_09_patch_updates_and_status_transitions(self):
        """PATCH /api/issues/<id>/ updates fields, manages resolution metadata, and audits."""
        issue = create_site_issue(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Original Problem", "status": IssueStatus.OPEN},
        )
        detail_url = reverse("issue-detail", kwargs={"issue_id": issue.pk})

        # 1. Update basic fields
        resp = self.client.patch(
            detail_url,
            {"title": "Updated Problem", "priority": IssuePriority.HIGH, "assignee": "Subcontractor Z"},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["data"]["title"], "Updated Problem")
        self.assertEqual(resp.data["data"]["priority"], "high")
        self.assertEqual(resp.data["data"]["assignee"], "Subcontractor Z")

        # 2. Transition status to resolved: auto-sets resolution metadata
        resp_res = self.client.patch(
            detail_url,
            {"status": IssueStatus.RESOLVED},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(resp_res.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_res.data["data"]["status"], IssueStatus.RESOLVED)
        self.assertIsNotNone(resp_res.data["data"]["resolved_at"])
        self.assertEqual(resp_res.data["data"]["resolved_by"], self.admin.pk)
        saved_resolved_at = resp_res.data["data"]["resolved_at"]

        # 3. Update description on resolved issue: preserves resolution metadata
        resp_pres = self.client.patch(
            detail_url,
            {"description": "Additional signoff details"},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(resp_pres.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_pres.data["data"]["resolved_at"], saved_resolved_at)

        # 4. Reopen issue: clears resolution metadata
        resp_reopen = self.client.patch(
            detail_url,
            {"status": IssueStatus.IN_PROGRESS},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(resp_reopen.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_reopen.data["data"]["status"], IssueStatus.IN_PROGRESS)
        self.assertIsNone(resp_reopen.data["data"]["resolved_at"])
        self.assertIsNone(resp_reopen.data["data"]["resolved_by"])

        # 5. Project reassignment rejected
        resp_reassign = self.client.patch(
            detail_url,
            {"projectId": self.other_project.pk},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(resp_reassign.status_code, status.HTTP_400_BAD_REQUEST)

        # 6. Manual resolution metadata setting rejected
        resp_manual = self.client.patch(
            detail_url,
            {"resolved_at": "2026-11-21T10:00:00Z"},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(resp_manual.status_code, status.HTTP_400_BAD_REQUEST)

        # Progress invariant: Project progress remains 40
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 40)

        # Audit log verification
        audit = AuditLog.objects.filter(
            entity_type="SiteIssue",
            entity_id=str(issue.pk),
            action=AuditAction.UPDATE,
        ).first()
        self.assertIsNotNone(audit)

    def test_10_delete_soft_deletes_issue(self):
        """DELETE /api/issues/<id>/ soft-deletes issue and creates audit log."""
        issue = create_site_issue(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"title": "Issue To Delete"},
        )
        detail_url = reverse("issue-detail", kwargs={"issue_id": issue.pk})

        resp = self.client.delete(detail_url, **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["message"], "Issue deleted successfully.")

        # Row remains present in all_objects
        issue.refresh_from_db()
        self.assertTrue(issue.is_deleted)
        self.assertEqual(issue.deleted_by_id, self.admin.pk)

        # No longer in active query or GET detail
        self.assertEqual(self.client.get(detail_url, **self.admin_auth).status_code, status.HTTP_404_NOT_FOUND)

        # Progress invariant: Project progress remains 40
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 40)

        # Audit log verification
        audit = AuditLog.objects.filter(
            entity_type="SiteIssue",
            entity_id=str(issue.pk),
            action=AuditAction.DELETE,
        ).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.old_value["title"], "Issue To Delete")

    def test_11_resolved_by_profile_name_serialization(self):
        """Verify resolvedBy serializes user profile name instead of email."""
        # 1. Founder with configured first_name and last_name (e.g. Sitaram / Adarsh)
        self.founder1.first_name = "Sitaram"
        self.founder1.last_name = "Rao"
        self.founder1.save(update_fields=["first_name", "last_name"])
        founder = self.founder1
        issue1 = create_site_issue(
            user=founder,
            project_id=self.project.pk,
            validated_data={"title": "Profile Name Resolution Test 1"},
        )
        update_site_issue(
            user=founder,
            issue=issue1,
            validated_data={"status": IssueStatus.RESOLVED},
        )
        detail_url1 = reverse("issue-detail", kwargs={"issue_id": issue1.pk})
        resp1 = self.client.get(detail_url1, **self.admin_auth)
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        resolved_by_data = resp1.data["data"]["resolvedBy"]
        self.assertIsNotNone(resolved_by_data)
        self.assertEqual(resolved_by_data["name"], "Sitaram Rao")
        self.assertEqual(resolved_by_data["full_name"], "Sitaram Rao")
        self.assertEqual(resolved_by_data["fullName"], "Sitaram Rao")
        self.assertNotEqual(resolved_by_data["name"], founder.email)

        # 2. Staff user with only first_name (e.g. 'Sitaram')
        staff_single_name = User.objects.create_user(
            email="sitaram.solo@agara.test",
            password="test-password-12345",
            role=UserRole.ADMIN,
            first_name="Sitaram",
            restrictions={"site_progress.manage": True},
        )
        issue2 = create_site_issue(
            user=staff_single_name,
            project_id=self.project.pk,
            validated_data={"title": "Profile Name Resolution Test 2"},
        )
        update_site_issue(
            user=staff_single_name,
            issue=issue2,
            validated_data={"status": IssueStatus.RESOLVED},
        )
        detail_url2 = reverse("issue-detail", kwargs={"issue_id": issue2.pk})
        resp2 = self.client.get(detail_url2, **self.admin_auth)
        self.assertEqual(resp2.data["data"]["resolvedBy"]["name"], "Sitaram")
        self.assertNotEqual(resp2.data["data"]["resolvedBy"]["name"], staff_single_name.email)

        # 3. Staff user with no name: falls back to role or neutral label, NEVER email
        staff_no_name = User.objects.create_user(
            email="unnamed.admin@agara.test",
            password="test-password-12345",
            role=UserRole.ADMIN,
            restrictions={"site_progress.manage": True},
        )
        issue3 = create_site_issue(
            user=staff_no_name,
            project_id=self.project.pk,
            validated_data={"title": "Profile Name Resolution Test 3"},
        )
        update_site_issue(
            user=staff_no_name,
            issue=issue3,
            validated_data={"status": IssueStatus.RESOLVED},
        )
        detail_url3 = reverse("issue-detail", kwargs={"issue_id": issue3.pk})
        resp3 = self.client.get(detail_url3, **self.admin_auth)
        self.assertEqual(resp3.data["data"]["resolvedBy"]["name"], "Admin")
        self.assertNotEqual(resp3.data["data"]["resolvedBy"]["name"], staff_no_name.email)


class SiteIssueAdminPermissionMatrixTests(APITestCase):
    """M5 Category B HTTP Admin permission matrix & nested project-scoping tests for Site Issues."""

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.iss.m5@issues.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_empty = User.objects.create_superuser(
            email="empty.iss.m5@issues.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={},
        )
        self.admin_view = User.objects.create_superuser(
            email="view.iss.m5@issues.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"site_progress.view": True},
        )
        self.admin_manage = User.objects.create_superuser(
            email="manage.iss.m5@issues.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"site_progress.manage": True},
        )
        self.admin_calendar = User.objects.create_superuser(
            email="cal.iss.m5@issues.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"calendar.view": True, "calendar.manage": True},
        )
        self.client_record = create_client(user=self.founder, validated_data={"name": "Issue M5 Client"}, request=None)
        self.client_user = User.objects.create_user(
            email="client.iss.m5@issues.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
        )
        self.project_a = create_project(
            user=self.founder,
            validated_data={"client": self.client_record, "name": "Issue M5 Project A", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        self.project_b = create_project(
            user=self.founder,
            validated_data={"client": self.client_record, "name": "Issue M5 Project B", "status": ProjectStatus.IN_PROGRESS},
            request=None,
        )
        self.issue_a = create_site_issue(
            user=self.founder,
            project_id=self.project_a.pk,
            validated_data={"title": "Roof Leakage"},
        )

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_site_issue_routes_nested_scoping_and_single_permission_matrix(self):
        list_url = reverse("project-issue-list-create", kwargs={"project_id": self.project_a.pk})
        nested_detail = reverse(
            "project-issue-detail",
            kwargs={"project_id": self.project_a.pk, "issue_id": self.issue_a.pk},
        )
        wrong_nested_detail = reverse(
            "project-issue-detail",
            kwargs={"project_id": self.project_b.pk, "issue_id": self.issue_a.pk},
        )
        flat_detail = reverse("issue-detail", kwargs={"issue_id": self.issue_a.pk})

        # Unauthenticated
        for method, url in (
            ("get", list_url),
            ("post", list_url),
            ("get", nested_detail),
            ("patch", nested_detail),
            ("delete", nested_detail),
            ("get", flat_detail),
            ("patch", flat_detail),
            ("delete", flat_detail),
        ):
            self.assertEqual(getattr(self.client, method)(url).status_code, status.HTTP_401_UNAUTHORIZED)

        # GET: site_progress.view only; site_progress.manage-only, calendar.*, empty, Client -> 403
        for url in (list_url, nested_detail, flat_detail):
            self.assertEqual(self.client.get(url, **self._auth(self.admin_view)).status_code, status.HTTP_200_OK)
            for denied in (self.admin_empty, self.admin_manage, self.admin_calendar, self.client_user):
                self.assertEqual(self.client.get(url, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        # Wrong project nesting -> 404 for authorized viewer/manager
        self.assertEqual(self.client.get(wrong_nested_detail, **self._auth(self.admin_view)).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.patch(wrong_nested_detail, {"title": "Wrong"}, format="json", **self._auth(self.admin_manage)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(self.client.delete(wrong_nested_detail, **self._auth(self.admin_manage)).status_code, status.HTTP_404_NOT_FOUND)

        # POST / PATCH / DELETE: site_progress.manage only; view-only, calendar.*, empty, Client -> 403
        for denied in (self.admin_empty, self.admin_view, self.admin_calendar, self.client_user):
            self.assertEqual(
                self.client.post(list_url, {"title": "Denied Issue"}, format="json", **self._auth(denied)).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.patch(nested_detail, {"title": "Denied"}, format="json", **self._auth(denied)).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(self.client.delete(nested_detail, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(
                self.client.patch(flat_detail, {"title": "Denied"}, format="json", **self._auth(denied)).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(self.client.delete(flat_detail, **self._auth(denied)).status_code, status.HTTP_403_FORBIDDEN)

        created = self.client.post(
            list_url,
            {"title": "Created Issue M5", "priority": IssuePriority.HIGH},
            format="json",
            **self._auth(self.admin_manage),
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        i2_id = created.data["data"]["id"]
        i2_nested = reverse("project-issue-detail", kwargs={"project_id": self.project_a.pk, "issue_id": i2_id})
        self.assertEqual(
            self.client.patch(i2_nested, {"title": "Patched Nested M5"}, format="json", **self._auth(self.admin_manage)).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(self.client.delete(i2_nested, **self._auth(self.admin_manage)).status_code, status.HTTP_200_OK)


