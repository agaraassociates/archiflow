from datetime import date
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.clients.services import create_client
from apps.projects.constants import ProjectStatus
from apps.projects.models import DailyLog, Project
from apps.projects.selectors import get_daily_log, list_project_daily_logs
from apps.projects.services import (
    DailyLogNotFoundError,
    InvalidDailyLogError,
    InvalidProjectError,
    ProjectNotFoundError,
    ProjectPermanentDeleteBlockedError,
    create_daily_log,
    create_project,
    permanent_delete_project,
    soft_delete_daily_log,
    soft_delete_project,
    update_daily_log,
)


class DailyLogModelTests(TestCase):
    """
    Focused unit tests for the DailyLog model, fields, defaults,
    managers, ordering, indexes, and relationships.
    """

    def setUp(self):
        self.staff_user = User.objects.create_superuser(
            email="staff.dailylogs@agaraprojects.test",
            password="test-staff-password-secure",
            role=UserRole.ADMIN,
            first_name="Adarsh",
            last_name="P",
            restrictions={"clients.create": True, "projects.view": True, "projects.create": True, "projects.delete": True, "site_progress.view": True, "site_progress.manage": True},
        )
        self.client_record = create_client(
            user=self.staff_user,
            validated_data={"name": "Daily Log Client"},
            request=None,
        )
        self.project = create_project(
            user=self.staff_user,
            validated_data={
                "client": self.client_record,
                "name": "Daily Log Test Project",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )

    def test_01_create_valid_daily_log(self):
        """1. DailyLog creation with valid project, date, worker count, summary, and creator."""
        log_date = date(2026, 6, 30)
        log = DailyLog.objects.create(
            project=self.project,
            date=log_date,
            workers=12,
            summary="Marble polishing in master bedroom. 60% complete.",
            created_by=self.staff_user,
        )

        self.assertIsNotNone(log.pk)
        self.assertEqual(log.project, self.project)
        self.assertEqual(log.date, log_date)
        self.assertEqual(log.workers, 12)
        self.assertEqual(log.summary, "Marble polishing in master bedroom. 60% complete.")
        self.assertEqual(log.created_by, self.staff_user)
        self.assertFalse(log.is_deleted)
        self.assertIsNone(log.deleted_at)
        self.assertIsNone(log.deleted_by)
        self.assertEqual(str(log), f"Daily Log {log_date} ({self.project.name})")

    def test_02_required_project_relationship(self):
        """2. Required project relationship enforces non-null constraint."""
        with self.assertRaises(IntegrityError):
            DailyLog.objects.create(
                project=None,
                date=date(2026, 6, 30),
                workers=5,
                summary="Work with no project",
            )

    def test_03_required_date(self):
        """3. Required date enforces non-null constraint."""
        with self.assertRaises(IntegrityError):
            DailyLog.objects.create(
                project=self.project,
                date=None,
                workers=5,
                summary="Work with no date",
            )

    def test_04_worker_count_default_and_validation(self):
        """4. Worker count defaults to 0 and accepts non-negative integers."""
        log_default = DailyLog.objects.create(
            project=self.project,
            date=date(2026, 6, 29),
            summary="Observation day with no workers",
        )
        self.assertEqual(log_default.workers, 0)

        # Non-negative validation on full_clean
        log_negative = DailyLog(
            project=self.project,
            date=date(2026, 6, 29),
            workers=-5,
            summary="Invalid negative worker count",
        )
        with self.assertRaises(ValidationError):
            log_negative.full_clean()

    def test_05_required_summary_validation(self):
        """5. Required summary validation enforces non-null text."""
        with self.assertRaises(IntegrityError):
            DailyLog.objects.create(
                project=self.project,
                date=date(2026, 6, 28),
                workers=10,
                summary=None,
            )

    def test_06_active_manager_excludes_soft_deleted_records(self):
        """6. Active manager DailyLog.objects excludes soft-deleted records."""
        active_log = DailyLog.objects.create(
            project=self.project,
            date=date(2026, 6, 27),
            workers=8,
            summary="Active site inspection log",
        )
        deleted_log = DailyLog.objects.create(
            project=self.project,
            date=date(2026, 6, 26),
            workers=6,
            summary="Soft-deleted log entry",
            is_deleted=True,
            deleted_at=timezone.now(),
            deleted_by=self.staff_user,
        )

        active_pks = list(DailyLog.objects.values_list("pk", flat=True))
        self.assertIn(active_log.pk, active_pks)
        self.assertNotIn(deleted_log.pk, active_pks)

    def test_07_all_objects_manager_includes_soft_deleted_records(self):
        """7. DailyLog.all_objects includes both active and soft-deleted records."""
        active_log = DailyLog.objects.create(
            project=self.project,
            date=date(2026, 6, 25),
            workers=14,
            summary="Active concrete pour",
        )
        deleted_log = DailyLog.objects.create(
            project=self.project,
            date=date(2026, 6, 24),
            workers=4,
            summary="Soft-deleted scaffolding entry",
            is_deleted=True,
            deleted_at=timezone.now(),
            deleted_by=self.staff_user,
        )

        all_pks = list(DailyLog.all_objects.values_list("pk", flat=True))
        self.assertIn(active_log.pk, all_pks)
        self.assertIn(deleted_log.pk, all_pks)

    def test_08_project_relationship_and_related_name(self):
        """8. Project relationship and related_name 'daily_logs' behavior."""
        log1 = DailyLog.objects.create(
            project=self.project,
            date=date(2026, 6, 23),
            workers=7,
            summary="Plumbing rough-in",
        )
        log2 = DailyLog.objects.create(
            project=self.project,
            date=date(2026, 6, 22),
            workers=9,
            summary="Electrical routing",
        )

        project_logs = list(self.project.daily_logs.all())
        self.assertIn(log1, project_logs)
        self.assertIn(log2, project_logs)

    def test_09_timestamp_behavior(self):
        """9. Timestamp behavior (auto_now_add created_at, auto_now updated_at)."""
        log = DailyLog.objects.create(
            project=self.project,
            date=date(2026, 6, 21),
            workers=11,
            summary="Tile laying in kitchen",
        )
        self.assertIsNotNone(log.created_at)
        self.assertIsNotNone(log.updated_at)
        initial_updated_at = log.updated_at

        log.summary = "Tile laying in kitchen and utility"
        log.save()
        log.refresh_from_db()
        self.assertGreaterEqual(log.updated_at, initial_updated_at)

    def test_10_creator_relationship_behavior(self):
        """10. Creator relationship behavior and reverse related_name 'created_daily_logs'."""
        log = DailyLog.objects.create(
            project=self.project,
            date=date(2026, 6, 20),
            workers=15,
            summary="False ceiling installation",
            created_by=self.staff_user,
        )

        self.assertEqual(log.created_by, self.staff_user)
        self.assertIn(log, self.staff_user.created_daily_logs.all())

        # If user is deleted (e.g. set_null), log persists
        founder_to_delete = User.objects.create_user(
            email="temp.founder@agara.test",
            password="test-password-12345",
            role=UserRole.FOUNDER,
        )
        temp_log = DailyLog.objects.create(
            project=self.project,
            date=date(2026, 6, 19),
            workers=3,
            summary="Temporary site visit",
            created_by=founder_to_delete,
        )
        founder_to_delete.delete()
        temp_log.refresh_from_db()
        self.assertIsNone(temp_log.created_by)

    def test_11_ordering_and_indexes(self):
        """11. Model ordering is by date descending, created_at descending."""
        log_early = DailyLog.objects.create(
            project=self.project,
            date=date(2026, 6, 10),
            summary="Early groundwork",
        )
        log_mid = DailyLog.objects.create(
            project=self.project,
            date=date(2026, 6, 15),
            summary="Mid structural work",
        )
        log_late = DailyLog.objects.create(
            project=self.project,
            date=date(2026, 6, 20),
            summary="Late finishing work",
        )

        logs_ordered = list(DailyLog.objects.filter(project=self.project))
        self.assertEqual(logs_ordered[0], log_late)
        self.assertEqual(logs_ordered[1], log_mid)
        self.assertEqual(logs_ordered[2], log_early)

        # Verify index definitions exist
        index_fields = [list(idx.fields) for idx in DailyLog._meta.indexes]
        self.assertIn(["project", "date", "is_deleted"], index_fields)
        self.assertIn(["project", "is_deleted"], index_fields)


class DailyLogServiceTests(TestCase):
    """
    Focused unit tests for DailyLog business logic services:
    create_daily_log, update_daily_log, soft_delete_daily_log,
    validation rules, progress percent invariance, and audit logging.
    """

    def setUp(self):
        self.staff_user = User.objects.create_superuser(
            email="staff.service@agaraprojects.test",
            password="test-staff-password-secure",
            role=UserRole.ADMIN,
            first_name="Staff",
            last_name="Member",
            restrictions={"clients.create": True, "projects.view": True, "projects.create": True, "projects.delete": True, "site_progress.view": True, "site_progress.manage": True},
        )
        self.founder_user = User.objects.create_user(
            email="founder.service@agaraprojects.test",
            password="test-founder-password",
            role=UserRole.FOUNDER,
            first_name="Founder",
            last_name="Owner",
        )
        self.client_record = create_client(
            user=self.staff_user,
            validated_data={"name": "Service Test Client"},
            request=None,
        )
        self.client_user = User.objects.create_user(
            email="client.service@agaraprojects.test",
            password="test-client-password",
            role=UserRole.CLIENT,
            client_id=self.client_record.pk,
        )
        self.project = create_project(
            user=self.staff_user,
            validated_data={
                "client": self.client_record,
                "name": "Daily Log Service Project",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )
        # Set an initial progress percent to verify progress invariance
        self.project.progress_percent = 40
        self.project.save(update_fields=["progress_percent"])

        self.other_project = create_project(
            user=self.staff_user,
            validated_data={
                "client": self.client_record,
                "name": "Other Service Project",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )

    def test_create_daily_log_success(self):
        """create_daily_log creates record, assigns creator, writes audit, and leaves progress untouched."""
        log = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={
                "date": "2026-07-01",
                "workers": 14,
                "summary": "Completed foundation waterproofing.",
            },
        )

        self.assertIsNotNone(log.pk)
        self.assertEqual(log.project, self.project)
        self.assertEqual(log.date, date(2026, 7, 1))
        self.assertEqual(log.workers, 14)
        self.assertEqual(log.summary, "Completed foundation waterproofing.")
        self.assertEqual(log.created_by, self.staff_user)

        # Audit log verification
        audit = AuditLog.objects.filter(
            entity_type="DailyLog",
            entity_id=str(log.pk),
            action=AuditAction.CREATE,
        ).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.new_value["workers"], 14)
        self.assertEqual(audit.new_value["summary"], "Completed foundation waterproofing.")
        self.assertEqual(audit.new_value["date"], "2026-07-01")
        self.assertEqual(audit.new_value["project_id"], self.project.pk)
        self.assertEqual(audit.new_value["created_by_id"], self.staff_user.pk)

        # Progress invariant: project.progress_percent must remain 40
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 40)

    def test_create_daily_log_with_project_instance(self):
        """create_daily_log accepts Project model instance directly."""
        log = create_daily_log(
            user=self.founder_user,
            project_id=self.project,
            validated_data={
                "date": date(2026, 7, 2),
                "workers": 8,
                "summary": "Installed MEP conduits in slab.",
            },
        )
        self.assertEqual(log.project, self.project)
        self.assertEqual(log.created_by, self.founder_user)

    def test_create_daily_log_validation_errors(self):
        """create_daily_log raises InvalidDailyLogError for invalid date, workers, summary, and ProjectNotFoundError for deleted/missing project."""
        # Missing date
        with self.assertRaises(InvalidDailyLogError):
            create_daily_log(
                user=self.staff_user,
                project_id=self.project.pk,
                validated_data={"summary": "Valid summary", "workers": 5},
            )

        # Invalid date string
        with self.assertRaises(InvalidDailyLogError):
            create_daily_log(
                user=self.staff_user,
                project_id=self.project.pk,
                validated_data={"date": "not-a-valid-date", "summary": "Valid summary"},
            )

        # Negative workers
        with self.assertRaises(InvalidDailyLogError):
            create_daily_log(
                user=self.staff_user,
                project_id=self.project.pk,
                validated_data={"date": "2026-07-03", "workers": -1, "summary": "Valid summary"},
            )

        # Non-numeric workers
        with self.assertRaises(InvalidDailyLogError):
            create_daily_log(
                user=self.staff_user,
                project_id=self.project.pk,
                validated_data={"date": "2026-07-03", "workers": "three", "summary": "Valid summary"},
            )

        # Default workers (omitted) defaults to 0
        log = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"date": "2026-07-03", "summary": "Site closed due to rain."},
        )
        self.assertEqual(log.workers, 0)

        # Missing summary
        with self.assertRaises(InvalidDailyLogError):
            create_daily_log(
                user=self.staff_user,
                project_id=self.project.pk,
                validated_data={"date": "2026-07-03", "workers": 4, "summary": ""},
            )

        # Whitespace-only summary
        with self.assertRaises(InvalidDailyLogError):
            create_daily_log(
                user=self.staff_user,
                project_id=self.project.pk,
                validated_data={"date": "2026-07-03", "workers": 4, "summary": "    "},
            )

        # Non-existent project
        with self.assertRaises(ProjectNotFoundError):
            create_daily_log(
                user=self.staff_user,
                project_id=999999,
                validated_data={"date": "2026-07-03", "summary": "Valid summary"},
            )

        # Soft-deleted project
        soft_delete_project(user=self.staff_user, project=self.other_project)
        with self.assertRaises(ProjectNotFoundError):
            create_daily_log(
                user=self.staff_user,
                project_id=self.other_project.pk,
                validated_data={"date": "2026-07-03", "summary": "Valid summary"},
            )

    def test_create_daily_log_client_forbidden(self):
        """Clients cannot create daily logs and receive PermissionDenied."""
        with self.assertRaises(PermissionDenied):
            create_daily_log(
                user=self.client_user,
                project_id=self.project.pk,
                validated_data={"date": "2026-07-04", "workers": 2, "summary": "Client attempt"},
            )

    def test_update_daily_log_success(self):
        """update_daily_log updates fields, writes audit, and leaves progress untouched."""
        log = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={
                "date": "2026-07-05",
                "workers": 10,
                "summary": "Initial daily inspection.",
            },
        )

        updated_log = update_daily_log(
            user=self.staff_user,
            daily_log=log,
            validated_data={
                "date": "2026-07-06",
                "workers": 16,
                "summary": "Updated inspection with structural engineer.",
            },
        )

        self.assertEqual(updated_log.date, date(2026, 7, 6))
        self.assertEqual(updated_log.workers, 16)
        self.assertEqual(updated_log.summary, "Updated inspection with structural engineer.")
        self.assertEqual(updated_log.created_by, self.staff_user)

        # Audit log verification
        audit = AuditLog.objects.filter(
            entity_type="DailyLog",
            entity_id=str(log.pk),
            action=AuditAction.UPDATE,
        ).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.old_value["summary"], "Initial daily inspection.")
        self.assertEqual(audit.new_value["summary"], "Updated inspection with structural engineer.")
        self.assertEqual(audit.old_value["workers"], 10)
        self.assertEqual(audit.new_value["workers"], 16)

        # Progress invariant
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 40)

    def test_update_daily_log_validation_and_integrity(self):
        """update_daily_log enforces business integrity rules."""
        log = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={
                "date": "2026-07-07",
                "workers": 6,
                "summary": "Electrical rough-in.",
            },
        )

        # Cannot reassign project
        with self.assertRaises(InvalidProjectError):
            update_daily_log(
                user=self.staff_user,
                daily_log=log,
                validated_data={"project_id": self.other_project.pk},
            )

        with self.assertRaises(InvalidProjectError):
            update_daily_log(
                user=self.staff_user,
                daily_log=log,
                validated_data={"project": self.other_project},
            )

        # Creator is immutable: passing created_by does not change it
        update_daily_log(
            user=self.staff_user,
            daily_log=log,
            validated_data={"created_by": self.founder_user, "summary": "Changed summary."},
        )
        log.refresh_from_db()
        self.assertEqual(log.created_by, self.staff_user)

        # Invalid date
        with self.assertRaises(InvalidDailyLogError):
            update_daily_log(
                user=self.staff_user,
                daily_log=log,
                validated_data={"date": "bad-date"},
            )

        # Negative workers
        with self.assertRaises(InvalidDailyLogError):
            update_daily_log(
                user=self.staff_user,
                daily_log=log,
                validated_data={"workers": -2},
            )

        # Empty summary
        with self.assertRaises(InvalidDailyLogError):
            update_daily_log(
                user=self.staff_user,
                daily_log=log,
                validated_data={"summary": "   "},
            )

        # Cannot update soft-deleted log
        soft_delete_daily_log(user=self.staff_user, daily_log=log)
        with self.assertRaises(DailyLogNotFoundError):
            update_daily_log(
                user=self.staff_user,
                daily_log=log,
                validated_data={"summary": "Should fail on deleted"},
            )

    def test_update_daily_log_on_deleted_project(self):
        """Updating daily log whose project is deleted raises InvalidProjectError."""
        log = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"date": "2026-07-08", "workers": 4, "summary": "Prior to project deletion."},
        )
        soft_delete_project(user=self.staff_user, project=self.project)

        with self.assertRaises(InvalidProjectError):
            update_daily_log(
                user=self.staff_user,
                daily_log=log,
                validated_data={"summary": "Update after deletion"},
            )

    def test_update_daily_log_client_forbidden(self):
        """Clients cannot update daily logs and receive PermissionDenied."""
        log = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"date": "2026-07-09", "workers": 5, "summary": "Staff log."},
        )
        with self.assertRaises(PermissionDenied):
            update_daily_log(
                user=self.client_user,
                daily_log=log,
                validated_data={"summary": "Client edit attempt"},
            )

    def test_soft_delete_daily_log_success(self):
        """soft_delete_daily_log sets soft delete fields, writes audit, is idempotent, and leaves progress untouched."""
        log = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={
                "date": "2026-07-10",
                "workers": 7,
                "summary": "Observation to be deleted.",
            },
        )

        deleted = soft_delete_daily_log(user=self.staff_user, daily_log=log)
        self.assertTrue(deleted.is_deleted)
        self.assertIsNotNone(deleted.deleted_at)
        self.assertEqual(deleted.deleted_by, self.staff_user)

        # Audit log verification
        audit = AuditLog.objects.filter(
            entity_type="DailyLog",
            entity_id=str(log.pk),
            action=AuditAction.DELETE,
        ).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.old_value["summary"], "Observation to be deleted.")

        # Idempotency: repeated delete returns log safely without duplicate audit entry
        initial_audit_count = AuditLog.objects.filter(
            entity_type="DailyLog",
            entity_id=str(log.pk),
            action=AuditAction.DELETE,
        ).count()
        soft_delete_daily_log(user=self.staff_user, daily_log=deleted)
        self.assertEqual(
            AuditLog.objects.filter(
                entity_type="DailyLog",
                entity_id=str(log.pk),
                action=AuditAction.DELETE,
            ).count(),
            initial_audit_count,
        )

        # Progress invariant
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, 40)

    def test_soft_delete_daily_log_client_forbidden(self):
        """Clients cannot soft-delete daily logs and receive PermissionDenied."""
        log = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"date": "2026-07-11", "workers": 3, "summary": "Staff created."},
        )
        with self.assertRaises(PermissionDenied):
            soft_delete_daily_log(user=self.client_user, daily_log=log)

    def test_create_daily_log_audit_failure_rolls_back_transaction(self):
        """Audit failure inside create_daily_log rolls back DailyLog creation atomically."""
        initial_logs = DailyLog.objects.count()
        initial_audits = AuditLog.objects.count()

        with patch("apps.audit.services.log_create", side_effect=RuntimeError("Simulated audit create failure")):
            with self.assertRaises(RuntimeError):
                create_daily_log(
                    user=self.staff_user,
                    project_id=self.project.pk,
                    validated_data={"date": "2026-07-12", "workers": 4, "summary": "Should roll back."},
                )

        self.assertEqual(DailyLog.objects.count(), initial_logs)
        self.assertEqual(AuditLog.objects.count(), initial_audits)

    def test_update_daily_log_audit_failure_rolls_back_transaction(self):
        """Audit failure inside update_daily_log rolls back field changes atomically."""
        log = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"date": "2026-07-13", "workers": 6, "summary": "Original summary"},
        )
        initial_audits = AuditLog.objects.count()

        with patch("apps.audit.services.log_update", side_effect=RuntimeError("Simulated audit update failure")):
            with self.assertRaises(RuntimeError):
                update_daily_log(
                    user=self.staff_user,
                    daily_log=log,
                    validated_data={"workers": 99, "summary": "Mutated summary"},
                )

        log.refresh_from_db()
        self.assertEqual(log.workers, 6)
        self.assertEqual(log.summary, "Original summary")
        self.assertEqual(AuditLog.objects.count(), initial_audits)

    def test_soft_delete_daily_log_audit_failure_rolls_back_transaction(self):
        """Audit failure inside soft_delete_daily_log rolls back soft-delete flags atomically."""
        log = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"date": "2026-07-14", "workers": 5, "summary": "Must remain active"},
        )
        initial_audits = AuditLog.objects.count()

        with patch("apps.audit.services.log_delete", side_effect=RuntimeError("Simulated audit delete failure")):
            with self.assertRaises(RuntimeError):
                soft_delete_daily_log(user=self.staff_user, daily_log=log)

        log.refresh_from_db()
        self.assertFalse(log.is_deleted)
        self.assertIsNone(log.deleted_at)
        self.assertIsNone(log.deleted_by)
        self.assertEqual(AuditLog.objects.count(), initial_audits)


class DailyLogSelectorTests(TestCase):
    """
    Focused unit tests for DailyLog read selectors:
    list_project_daily_logs, get_daily_log, project scoping,
    ordering, active-only filtering, and client isolation.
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
            validated_data={"name": "Selector Client"},
            request=None,
        )
        self.client_user = User.objects.create_user(
            email="client.selectors@agaraprojects.test",
            password="test-client-password",
            role=UserRole.CLIENT,
            client_id=self.client_record.pk,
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

    def test_list_project_daily_logs_scoping_and_ordering(self):
        """list_project_daily_logs returns active logs for target project ordered by date descending."""
        log1 = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"date": "2026-06-10", "workers": 5, "summary": "Log June 10"},
        )
        log2 = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"date": "2026-06-20", "workers": 8, "summary": "Log June 20"},
        )
        log3 = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"date": "2026-06-15", "workers": 6, "summary": "Log June 15"},
        )

        # Soft-deleted log on same project
        deleted_log = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"date": "2026-06-25", "workers": 4, "summary": "Deleted Log"},
        )
        soft_delete_daily_log(user=self.staff_user, daily_log=deleted_log)

        # Log on other project
        other_log = create_daily_log(
            user=self.staff_user,
            project_id=self.other_project.pk,
            validated_data={"date": "2026-06-20", "workers": 12, "summary": "Other Project Log"},
        )

        logs = list(list_project_daily_logs(self.project.pk, user=self.staff_user))
        self.assertEqual(len(logs), 3)
        self.assertEqual(logs[0], log2)  # June 20
        self.assertEqual(logs[1], log3)  # June 15
        self.assertEqual(logs[2], log1)  # June 10

        self.assertNotIn(deleted_log, logs)
        self.assertNotIn(other_log, logs)

    def test_list_project_daily_logs_deleted_or_missing_project(self):
        """list_project_daily_logs returns empty queryset for missing or soft-deleted projects."""
        create_daily_log(
            user=self.staff_user,
            project_id=self.other_project.pk,
            validated_data={"date": "2026-06-12", "workers": 3, "summary": "Test log"},
        )
        soft_delete_project(user=self.staff_user, project=self.other_project)

        self.assertEqual(list(list_project_daily_logs(self.other_project.pk, user=self.staff_user)), [])
        self.assertEqual(list(list_project_daily_logs(999999, user=self.staff_user)), [])

    def test_list_project_daily_logs_client_isolation(self):
        """Studio-only list_project_daily_logs denies active Client callers with PermissionDenied."""
        create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"date": "2026-06-18", "workers": 10, "summary": "Active log"},
        )
        with self.assertRaises(PermissionDenied):
            list_project_daily_logs(self.project.pk, user=self.client_user)

    def test_get_daily_log(self):
        """get_daily_log returns active log, handles project scoping, soft deletion, and denies Clients."""
        log = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"date": "2026-06-14", "workers": 9, "summary": "Single log"},
        )

        # Successful retrieval
        found = get_daily_log(log.pk, user=self.staff_user)
        self.assertIsNotNone(found)
        self.assertEqual(found.pk, log.pk)

        # Scoped to matching project_id
        self.assertIsNotNone(get_daily_log(log.pk, project_id=self.project.pk, user=self.staff_user))

        # Cross-project prevention: wrong project_id returns None
        self.assertIsNone(get_daily_log(log.pk, project_id=self.other_project.pk, user=self.staff_user))

        # Client access raises PermissionDenied
        with self.assertRaises(PermissionDenied):
            get_daily_log(log.pk, user=self.client_user)

        # Soft-deleted log returns None
        soft_delete_daily_log(user=self.staff_user, daily_log=log)
        self.assertIsNone(get_daily_log(log.pk, user=self.staff_user))


class ProjectPermanentDeleteDailyLogProtectionTests(TestCase):
    """
    Verify that active and soft-deleted DailyLog records block permanent Project deletion.
    """

    def setUp(self):
        self.staff_user = User.objects.create_superuser(
            email="staff.permdeletedl@agaraprojects.test",
            password="test-staff-password-secure",
            role=UserRole.FOUNDER,
        )
        self.client_record = create_client(
            user=self.staff_user,
            validated_data={"name": "Perm Delete DL Client"},
            request=None,
        )
        self.project = create_project(
            user=self.staff_user,
            validated_data={
                "client": self.client_record,
                "name": "Project With Daily Logs",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )

    def test_active_daily_log_blocks_permanent_project_deletion(self):
        """Active DailyLog blocks permanent Project deletion."""
        create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"date": "2026-06-01", "workers": 5, "summary": "Active blocking daily log"},
        )

        soft_delete_project(user=self.staff_user, project=self.project)
        self.project.refresh_from_db()
        self.assertTrue(self.project.is_deleted)

        with self.assertRaises(ProjectPermanentDeleteBlockedError) as ctx:
            permanent_delete_project(user=self.staff_user, project_id=self.project.pk)

        self.assertIn("daily log", str(ctx.exception))
        self.assertTrue(Project.all_objects.filter(pk=self.project.pk).exists())

    def test_soft_deleted_daily_log_also_blocks_permanent_project_deletion(self):
        """Soft-deleted DailyLog also blocks permanent Project deletion (via all_objects)."""
        log = create_daily_log(
            user=self.staff_user,
            project_id=self.project.pk,
            validated_data={"date": "2026-06-02", "workers": 3, "summary": "Soft-deleted blocking daily log"},
        )
        soft_delete_daily_log(user=self.staff_user, daily_log=log)
        log.refresh_from_db()
        self.assertTrue(log.is_deleted)

        soft_delete_project(user=self.staff_user, project=self.project)
        self.project.refresh_from_db()
        self.assertTrue(self.project.is_deleted)

        with self.assertRaises(ProjectPermanentDeleteBlockedError) as ctx:
            permanent_delete_project(user=self.staff_user, project_id=self.project.pk)

        self.assertIn("daily log", str(ctx.exception))
        self.assertTrue(Project.all_objects.filter(pk=self.project.pk).exists())

    def test_permanent_delete_succeeds_when_no_daily_logs(self):
        """Project with no related records can be permanently deleted after soft delete."""
        soft_delete_project(user=self.staff_user, project=self.project)
        self.project.refresh_from_db()
        self.assertTrue(self.project.is_deleted)

        result = permanent_delete_project(user=self.staff_user, project_id=self.project.pk)
        self.assertTrue(result)
        self.assertFalse(Project.all_objects.filter(pk=self.project.pk).exists())


class DailyLogAPITests(APITestCase):
    """
    Comprehensive REST API tests for DailyLog endpoints:
    - Authentication and Permissions:
        - Founder 1 allowed.
        - Founder 2 allowed.
        - Admin allowed.
        - Client receives HTTP 403 on all endpoints (list, create, detail, update, delete).
        - Anonymous receives HTTP 401 on all endpoints.
    - CRUD Operations:
        - List active project logs.
        - Create valid Daily Log (supports camelCase and snake_case response fields).
        - Retrieve Daily Log detail.
        - Update date, workers, and summary.
        - Soft-delete Daily Log.
        - Deleted Daily Log no longer appears in list or detail.
    - Validation:
        - Missing date rejected (400).
        - Invalid date rejected (400).
        - Missing summary rejected (400).
        - Negative workers rejected (400).
        - Creator fields in payload rejected or ignored safely (400).
        - Project reassignment rejected (400).
        - Invalid/deleted project rejected (404).
    - Isolation & Scoping:
        - Cross-project log access rejected (404).
        - Deleted project logs inaccessible (404).
        - Client cannot access another project's logs.
    - Business Rules:
        - Creator is always the authenticated staff user.
        - Audit entries are generated correctly (CREATE, UPDATE, DELETE).
        - Daily Log mutations never change project.progress_percent.
        - Permanent project deletion remains blocked when active or soft-deleted Daily Logs exist.
    """

    def setUp(self):
        # 1. Founder 1
        self.founder1 = User.objects.create_superuser(
            email="founder1.dl@agaraprojects.test",
            password="test-founder1-password-secure",
            role=UserRole.FOUNDER,
            first_name="Founder",
            last_name="One",
        )
        self.founder1_token = Token.objects.create(user=self.founder1)
        self.founder1_auth = {"HTTP_AUTHORIZATION": f"Token {self.founder1_token.key}"}

        # 2. Founder 2
        self.founder2 = User.objects.create_superuser(
            email="founder2.dl@agaraprojects.test",
            password="test-founder2-password-secure",
            role=UserRole.FOUNDER,
            first_name="Founder",
            last_name="Two",
        )
        self.founder2_token = Token.objects.create(user=self.founder2)
        self.founder2_auth = {"HTTP_AUTHORIZATION": f"Token {self.founder2_token.key}"}

        # 3. Admin user
        self.admin = User.objects.create_superuser(
            email="admin.dl@agaraprojects.test",
            password="test-admin-password-secure",
            role=UserRole.ADMIN,
            first_name="Admin",
            last_name="User",
            restrictions={"clients.create": True, "projects.view": True, "projects.create": True, "projects.delete": True, "site_progress.view": True, "site_progress.manage": True},
        )
        self.admin_token = Token.objects.create(user=self.admin)
        self.admin_auth = {"HTTP_AUTHORIZATION": f"Token {self.admin_token.key}"}

        # 4. Client user
        self.client_record = create_client(
            user=self.admin,
            validated_data={"name": "Daily Log API Client"},
            request=None,
        )
        self.client_user = User.objects.create_user(
            email="client.dl@agaraprojects.test",
            password="test-client-password-secure",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
            is_superuser=False,
        )
        self.client_token = Token.objects.create(user=self.client_user)
        self.client_auth = {"HTTP_AUTHORIZATION": f"Token {self.client_token.key}"}

        # 5. Project (progress_percent = 45)
        self.project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "API Daily Log Project",
                "status": ProjectStatus.IN_PROGRESS,
                "progress_percent": 45,
            },
            request=None,
        )

        # 6. Other Project (progress_percent = 65)
        self.other_project = create_project(
            user=self.admin,
            validated_data={
                "client": self.client_record,
                "name": "Other API Daily Log Project",
                "status": ProjectStatus.IN_PROGRESS,
                "progress_percent": 65,
            },
            request=None,
        )

    def test_01_founder1_can_access_all_operations(self):
        """Founder 1 can list, create, view, update, and soft-delete daily logs."""
        list_url = reverse("project-daily-log-list-create", kwargs={"project_id": self.project.pk})

        # List
        resp_list = self.client.get(list_url, **self.founder1_auth)
        self.assertEqual(resp_list.status_code, status.HTTP_200_OK)
        self.assertTrue(resp_list.data["success"])

        # Create
        resp_create = self.client.post(
            list_url,
            {"date": "2026-07-01", "workers": 8, "summary": "Founder 1 site log."},
            format="json",
            **self.founder1_auth,
        )
        self.assertEqual(resp_create.status_code, status.HTTP_201_CREATED)
        log_id = resp_create.data["data"]["id"]

        # Detail
        detail_url = reverse("daily-log-detail", kwargs={"log_id": log_id})
        resp_detail = self.client.get(detail_url, **self.founder1_auth)
        self.assertEqual(resp_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_detail.data["data"]["summary"], "Founder 1 site log.")

        # Update
        resp_update = self.client.patch(
            detail_url,
            {"workers": 12, "summary": "Founder 1 updated site log."},
            format="json",
            **self.founder1_auth,
        )
        self.assertEqual(resp_update.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_update.data["data"]["workers"], 12)

        # Delete
        resp_delete = self.client.delete(detail_url, **self.founder1_auth)
        self.assertEqual(resp_delete.status_code, status.HTTP_200_OK)

    def test_02_founder2_can_access_all_operations(self):
        """Founder 2 can list, create, view, update, and soft-delete daily logs."""
        list_url = reverse("project-daily-log-list-create", kwargs={"project_id": self.project.pk})

        resp_create = self.client.post(
            list_url,
            {"date": "2026-07-02", "workers": 15, "summary": "Founder 2 site log."},
            format="json",
            **self.founder2_auth,
        )
        self.assertEqual(resp_create.status_code, status.HTTP_201_CREATED)
        log_id = resp_create.data["data"]["id"]

        detail_url = reverse("daily-log-detail", kwargs={"log_id": log_id})
        resp_detail = self.client.get(detail_url, **self.founder2_auth)
        self.assertEqual(resp_detail.status_code, status.HTTP_200_OK)

        resp_update = self.client.patch(
            detail_url,
            {"summary": "Founder 2 updated log."},
            format="json",
            **self.founder2_auth,
        )
        self.assertEqual(resp_update.status_code, status.HTTP_200_OK)

        resp_delete = self.client.delete(detail_url, **self.founder2_auth)
        self.assertEqual(resp_delete.status_code, status.HTTP_200_OK)

    def test_03_admin_can_access_all_operations(self):
        """Admin user can list, create, view, update, and soft-delete daily logs."""
        list_url = reverse("project-daily-log-list-create", kwargs={"project_id": self.project.pk})

        resp_create = self.client.post(
            list_url,
            {"date": "2026-07-03", "workers": 10, "summary": "Admin site log."},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(resp_create.status_code, status.HTTP_201_CREATED)
        log_id = resp_create.data["data"]["id"]

        detail_url = reverse("daily-log-detail", kwargs={"log_id": log_id})
        resp_detail = self.client.get(detail_url, **self.admin_auth)
        self.assertEqual(resp_detail.status_code, status.HTTP_200_OK)

        resp_update = self.client.patch(
            detail_url,
            {"workers": 14},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(resp_update.status_code, status.HTTP_200_OK)

        resp_delete = self.client.delete(detail_url, **self.admin_auth)
        self.assertEqual(resp_delete.status_code, status.HTTP_200_OK)

    def test_04_client_receives_403_for_all_endpoints(self):
        """Client users receive HTTP 403 Forbidden on all DailyLog endpoints."""
        log = create_daily_log(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"date": "2026-07-04", "workers": 4, "summary": "Internal staff log."},
        )
        list_url = reverse("project-daily-log-list-create", kwargs={"project_id": self.project.pk})
        detail_url = reverse("daily-log-detail", kwargs={"log_id": log.pk})

        # GET list
        resp = self.client.get(list_url, **self.client_auth)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # POST create
        resp = self.client.post(
            list_url,
            {"date": "2026-07-04", "workers": 2, "summary": "Client post attempt."},
            format="json",
            **self.client_auth,
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # GET detail
        resp = self.client.get(detail_url, **self.client_auth)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # PATCH update
        resp = self.client.patch(
            detail_url,
            {"summary": "Client patch attempt."},
            format="json",
            **self.client_auth,
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # DELETE
        resp = self.client.delete(detail_url, **self.client_auth)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_05_anonymous_receives_401_for_all_endpoints(self):
        """Unauthenticated requests receive HTTP 401 Unauthorized on all endpoints."""
        log = create_daily_log(
            user=self.admin,
            project_id=self.project.pk,
            validated_data={"date": "2026-07-05", "workers": 6, "summary": "Staff log."},
        )
        list_url = reverse("project-daily-log-list-create", kwargs={"project_id": self.project.pk})
        detail_url = reverse("daily-log-detail", kwargs={"log_id": log.pk})

        self.assertEqual(self.client.get(list_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.post(list_url, {"summary": "X"}).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.patch(detail_url, {"summary": "X"}).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_06_crud_lifecycle_and_deleted_exclusion(self):
        """Full CRUD lifecycle, contract field verification, and soft deletion exclusion."""
        list_url = reverse("project-daily-log-list-create", kwargs={"project_id": self.project.pk})

        # Create
        create_resp = self.client.post(
            list_url,
            {"date": "2026-07-06", "workers": 9, "summary": "Pouring column concrete."},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        data = create_resp.data["data"]

        # Verify contract fields (camelCase + snake_case)
        self.assertIn("id", data)
        self.assertEqual(data["projectId"], self.project.pk)
        self.assertEqual(data["project"], self.project.pk)
        self.assertEqual(data["date"], "2026-07-06")
        self.assertEqual(data["workers"], 9)
        self.assertEqual(data["summary"], "Pouring column concrete.")
        self.assertIn("createdAt", data)
        self.assertIn("updatedAt", data)
        self.assertIn("createdBy", data)
        self.assertEqual(data["createdBy"]["id"], self.admin.pk)
        self.assertEqual(data["createdBy"]["fullName"], "Admin User")
        self.assertEqual(data["createdBy"]["role"], UserRole.ADMIN)

        log_id = data["id"]
        detail_url = reverse("daily-log-detail", kwargs={"log_id": log_id})

        # List includes it
        list_resp = self.client.get(list_url, **self.admin_auth)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        returned_ids = [item["id"] for item in list_resp.data["data"]]
        self.assertIn(log_id, returned_ids)

        # Update
        update_resp = self.client.patch(
            detail_url,
            {"workers": 11, "summary": "Pouring column concrete and curing."},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(update_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(update_resp.data["data"]["workers"], 11)
        self.assertEqual(update_resp.data["data"]["summary"], "Pouring column concrete and curing.")

        # Delete
        delete_resp = self.client.delete(detail_url, **self.admin_auth)
        self.assertEqual(delete_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(delete_resp.data["success"])

        # No longer in list
        list_resp_after = self.client.get(list_url, **self.admin_auth)
        returned_ids_after = [item["id"] for item in list_resp_after.data["data"]]
        self.assertNotIn(log_id, returned_ids_after)

        # Detail returns 404
        self.assertEqual(self.client.get(detail_url, **self.admin_auth).status_code, status.HTTP_404_NOT_FOUND)

    def test_07_validation_rules(self):
        """Validation rules: required date/summary, non-negative workers, creator & project immutability."""
        list_url = reverse("project-daily-log-list-create", kwargs={"project_id": self.project.pk})

        # Missing date
        resp = self.client.post(list_url, {"workers": 5, "summary": "Missing date."}, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("date", resp.data["errors"])

        # Invalid date
        resp = self.client.post(list_url, {"date": "invalid-date", "workers": 5, "summary": "Invalid date."}, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("date", resp.data["errors"])

        # Missing summary
        resp = self.client.post(list_url, {"date": "2026-07-07", "workers": 5, "summary": ""}, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("summary", resp.data["errors"])

        # Whitespace-only summary
        resp = self.client.post(list_url, {"date": "2026-07-07", "workers": 5, "summary": "    "}, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("summary", resp.data["errors"])

        # Negative workers
        resp = self.client.post(list_url, {"date": "2026-07-07", "workers": -3, "summary": "Negative workers."}, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("workers", resp.data["errors"])

        # Creator field rejected
        resp = self.client.post(
            list_url,
            {"date": "2026-07-07", "workers": 4, "summary": "Attempt creator spoof.", "createdBy": self.founder1.pk},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("created_by", resp.data["errors"])

        # Non-existent project
        bad_list_url = reverse("project-daily-log-list-create", kwargs={"project_id": 999999})
        resp = self.client.post(bad_list_url, {"date": "2026-07-07", "summary": "Valid."}, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

        # Soft-deleted project
        soft_delete_project(user=self.admin, project=self.other_project)
        del_list_url = reverse("project-daily-log-list-create", kwargs={"project_id": self.other_project.pk})
        resp = self.client.post(del_list_url, {"date": "2026-07-07", "summary": "Valid."}, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

        # Project reassignment in update rejected
        log = create_daily_log(user=self.admin, project_id=self.project.pk, validated_data={"date": "2026-07-08", "workers": 5, "summary": "Fixed to project."})
        detail_url = reverse("daily-log-detail", kwargs={"log_id": log.pk})
        resp = self.client.patch(detail_url, {"projectId": self.other_project.pk}, format="json", **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("project", resp.data["errors"])

    def test_08_isolation_and_scoping(self):
        """Cross-project access via nested route and soft-deleted project isolation."""
        log1 = create_daily_log(user=self.admin, project_id=self.project.pk, validated_data={"date": "2026-07-09", "workers": 7, "summary": "Project 1 log."})
        log2 = create_daily_log(user=self.admin, project_id=self.other_project.pk, validated_data={"date": "2026-07-09", "workers": 8, "summary": "Project 2 log."})

        # Nested route: accessing log1 under other_project returns 404
        wrong_nested_url = reverse("project-daily-log-detail", kwargs={"project_id": self.other_project.pk, "log_id": log1.pk})
        resp = self.client.get(wrong_nested_url, **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

        # Correct nested route returns 200
        correct_nested_url = reverse("project-daily-log-detail", kwargs={"project_id": self.project.pk, "log_id": log1.pk})
        resp = self.client.get(correct_nested_url, **self.admin_auth)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        # Deleted project: list and detail return 404
        soft_delete_project(user=self.admin, project=self.other_project)
        del_list_url = reverse("project-daily-log-list-create", kwargs={"project_id": self.other_project.pk})
        self.assertEqual(self.client.get(del_list_url, **self.admin_auth).status_code, status.HTTP_404_NOT_FOUND)
        del_detail_url = reverse("daily-log-detail", kwargs={"log_id": log2.pk})
        self.assertEqual(self.client.get(del_detail_url, **self.admin_auth).status_code, status.HTTP_404_NOT_FOUND)

    def test_09_business_rules_audit_creator_and_progress_invariance(self):
        """Creator assigned from request.user, AuditLog created/updated/deleted, progress invariant."""
        list_url = reverse("project-daily-log-list-create", kwargs={"project_id": self.project.pk})

        initial_progress = self.project.progress_percent  # 45

        # 1. CREATE
        resp_create = self.client.post(
            list_url,
            {"date": "2026-07-10", "workers": 12, "summary": "Granite flooring in hall."},
            format="json",
            **self.founder1_auth,
        )
        self.assertEqual(resp_create.status_code, status.HTTP_201_CREATED)
        log_id = resp_create.data["data"]["id"]

        # Creator is founder1
        log = DailyLog.objects.get(pk=log_id)
        self.assertEqual(log.created_by, self.founder1)

        # Audit CREATE
        audit_create = AuditLog.objects.filter(
            entity_type="DailyLog",
            entity_id=str(log_id),
            action=AuditAction.CREATE,
        ).first()
        self.assertIsNotNone(audit_create)
        self.assertEqual(audit_create.user, self.founder1)
        self.assertEqual(audit_create.new_value["summary"], "Granite flooring in hall.")

        # Progress invariant after CREATE
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, initial_progress)

        # 2. UPDATE
        detail_url = reverse("daily-log-detail", kwargs={"log_id": log_id})
        resp_update = self.client.patch(
            detail_url,
            {"summary": "Granite flooring completed."},
            format="json",
            **self.admin_auth,
        )
        self.assertEqual(resp_update.status_code, status.HTTP_200_OK)

        # Audit UPDATE
        audit_update = AuditLog.objects.filter(
            entity_type="DailyLog",
            entity_id=str(log_id),
            action=AuditAction.UPDATE,
        ).first()
        self.assertIsNotNone(audit_update)
        self.assertEqual(audit_update.user, self.admin)
        self.assertEqual(audit_update.old_value["summary"], "Granite flooring in hall.")
        self.assertEqual(audit_update.new_value["summary"], "Granite flooring completed.")

        # Progress invariant after UPDATE
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, initial_progress)

        # 3. DELETE
        resp_delete = self.client.delete(detail_url, **self.founder2_auth)
        self.assertEqual(resp_delete.status_code, status.HTTP_200_OK)

        # Audit DELETE
        audit_delete = AuditLog.objects.filter(
            entity_type="DailyLog",
            entity_id=str(log_id),
            action=AuditAction.DELETE,
        ).first()
        self.assertIsNotNone(audit_delete)
        self.assertEqual(audit_delete.user, self.founder2)

        # Progress invariant after DELETE
        self.project.refresh_from_db()
        self.assertEqual(self.project.progress_percent, initial_progress)

        # Permanent project delete blocked (invoked by Founder)
        soft_delete_project(user=self.admin, project=self.project)
        with self.assertRaises(ProjectPermanentDeleteBlockedError):
            permanent_delete_project(user=self.founder1, project_id=self.project.pk)


class DailyLogNamespaceAuthorizationTests(APITestCase):
    """
    M4.1 authorization tests confirming Daily Logs belong strictly to the Site Progress
    permission namespace across HTTP views, selectors, and services.
    """

    def setUp(self):
        self.founder = User.objects.create_superuser(
            email="founder.dl.m4@agaraprojects.test",
            password="test-founder-password-not-in-source",
            role=UserRole.FOUNDER,
        )
        self.admin_sp_view = User.objects.create_superuser(
            email="sp.view.dl.m4@agaraprojects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"site_progress.view": True},
        )
        self.admin_sp_manage = User.objects.create_superuser(
            email="sp.manage.dl.m4@agaraprojects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"site_progress.manage": True},
        )
        self.admin_cal_view = User.objects.create_superuser(
            email="cal.view.dl.m4@agaraprojects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"calendar.view": True},
        )
        self.admin_cal_manage = User.objects.create_superuser(
            email="cal.manage.dl.m4@agaraprojects.test",
            password="test-admin-password-not-in-source",
            role=UserRole.ADMIN,
            restrictions={"calendar.manage": True},
        )
        self.client_record = create_client(
            user=self.founder,
            validated_data={"name": "Daily Log Auth Client"},
            request=None,
        )
        self.client_user = User.objects.create_user(
            email="client.dl.m4@agaraprojects.test",
            password="test-client-password-not-in-source",
            role=UserRole.CLIENT,
            client=self.client_record,
            is_staff=False,
        )
        self.project = create_project(
            user=self.founder,
            validated_data={
                "client": self.client_record,
                "name": "Daily Log Auth Project",
                "status": ProjectStatus.IN_PROGRESS,
            },
            request=None,
        )
        self.log = create_daily_log(
            user=self.founder,
            project_id=self.project.pk,
            validated_data={"date": "2026-07-01", "workers": 5, "summary": "Initial footing work."},
        )
        self.list_url = reverse("project-daily-log-list-create", kwargs={"project_id": self.project.pk})
        self.proj_detail_url = reverse(
            "project-daily-log-detail",
            kwargs={"project_id": self.project.pk, "log_id": self.log.pk},
        )
        self.top_detail_url = reverse("daily-log-detail", kwargs={"log_id": self.log.pk})

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def _business_audit_count(self):
        return AuditLog.objects.filter(
            entity_type="DailyLog",
            action__in=[AuditAction.CREATE, AuditAction.UPDATE, AuditAction.DELETE],
        ).count()

    def test_daily_log_http_site_progress_namespace_only(self):
        # site_progress.view Admin can GET/HEAD/OPTIONS, cannot POST/PATCH/DELETE
        for method in ("get", "head", "options"):
            self.assertEqual(getattr(self.client, method)(self.list_url, **self._auth(self.admin_sp_view)).status_code, status.HTTP_200_OK)
            self.assertEqual(getattr(self.client, method)(self.proj_detail_url, **self._auth(self.admin_sp_view)).status_code, status.HTTP_200_OK)
            self.assertEqual(getattr(self.client, method)(self.top_detail_url, **self._auth(self.admin_sp_view)).status_code, status.HTTP_200_OK)

        before_audit = self._business_audit_count()
        before_count = DailyLog.objects.count()
        self.assertEqual(
            self.client.post(
                self.list_url,
                {"date": "2026-07-02", "workers": 4, "summary": "Blocked"},
                format="json",
                **self._auth(self.admin_sp_view),
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                self.top_detail_url,
                {"workers": 99},
                format="json",
                **self._auth(self.admin_sp_view),
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(self.top_detail_url, **self._auth(self.admin_sp_view)).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(DailyLog.objects.count(), before_count)
        self.assertEqual(self._business_audit_count(), before_audit)

        # calendar.view and calendar.manage Admins are denied ALL Daily Log HTTP operations without DB/audit side effects
        for cal_admin in (self.admin_cal_view, self.admin_cal_manage):
            h = self._auth(cal_admin)
            for method in ("get", "head", "options"):
                self.assertEqual(getattr(self.client, method)(self.list_url, **h).status_code, status.HTTP_403_FORBIDDEN)
                self.assertEqual(getattr(self.client, method)(self.proj_detail_url, **h).status_code, status.HTTP_403_FORBIDDEN)
                self.assertEqual(getattr(self.client, method)(self.top_detail_url, **h).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(
                self.client.post(
                    self.list_url,
                    {"date": "2026-07-02", "workers": 4, "summary": "Cal blocked"},
                    format="json",
                    **h,
                ).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.patch(self.proj_detail_url, {"workers": 88}, format="json", **h).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(self.client.delete(self.proj_detail_url, **h).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(
                self.client.patch(self.top_detail_url, {"workers": 88}, format="json", **h).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(self.client.delete(self.top_detail_url, **h).status_code, status.HTTP_403_FORBIDDEN)

        self.log.refresh_from_db()
        self.assertEqual(self.log.workers, 5)
        self.assertFalse(self.log.is_deleted)
        self.assertEqual(DailyLog.objects.count(), before_count)
        self.assertEqual(self._business_audit_count(), before_audit)

        # site_progress.manage-only Admin can POST/PATCH/DELETE (without site_progress.view), while GET stays 403
        self.assertEqual(self.client.get(self.list_url, **self._auth(self.admin_sp_manage)).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(self.top_detail_url, **self._auth(self.admin_sp_manage)).status_code, status.HTTP_403_FORBIDDEN)

        created = self.client.post(
            self.list_url,
            {"date": "2026-07-03", "workers": 7, "summary": "Allowed create"},
            format="json",
            **self._auth(self.admin_sp_manage),
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        created_id = created.data["data"]["id"]

        patched = self.client.patch(
            reverse("daily-log-detail", kwargs={"log_id": created_id}),
            {"workers": 10},
            format="json",
            **self._auth(self.admin_sp_manage),
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        self.assertEqual(patched.data["data"]["workers"], 10)

        deleted = self.client.delete(
            reverse("daily-log-detail", kwargs={"log_id": created_id}),
            **self._auth(self.admin_sp_manage),
        )
        self.assertEqual(deleted.status_code, status.HTTP_200_OK)
        self.assertFalse(DailyLog.objects.filter(pk=created_id).exists())

    def test_daily_log_selectors_and_services_enforce_site_progress_only(self):
        # Reads via selectors require site_progress.view
        self.assertEqual(list(list_project_daily_logs(self.project.pk, user=self.admin_sp_view)), [self.log])
        self.assertEqual(get_daily_log(self.log.pk, user=self.admin_sp_view), self.log)

        for denied_reader in (self.admin_sp_manage, self.admin_cal_view, self.admin_cal_manage, self.client_user):
            with self.assertRaises(PermissionDenied):
                list_project_daily_logs(self.project.pk, user=denied_reader)
            with self.assertRaises(PermissionDenied):
                get_daily_log(self.log.pk, user=denied_reader)

        # Invalid/cross-namespace required_permission rejected even for Founder
        for bad_perm in ("calendar.view", "calendar.manage", ("site_progress.view", "site_progress.manage")):
            with self.assertRaises(PermissionDenied):
                get_daily_log(self.log.pk, user=self.founder, required_permission=bad_perm)

        # Direct service mutations require site_progress.manage ONLY
        before_audit = self._business_audit_count()
        before_count = DailyLog.objects.count()
        for denied_writer in (self.admin_sp_view, self.admin_cal_view, self.admin_cal_manage, self.client_user):
            with self.assertRaises(PermissionDenied):
                create_daily_log(
                    user=denied_writer,
                    project_id=self.project.pk,
                    validated_data={"date": "2026-07-04", "workers": 3, "summary": "Denied direct"},
                )
            with self.assertRaises(PermissionDenied):
                update_daily_log(
                    user=denied_writer,
                    daily_log=self.log,
                    validated_data={"workers": 99},
                )
            with self.assertRaises(PermissionDenied):
                soft_delete_daily_log(
                    user=denied_writer,
                    daily_log=self.log,
                )

        self.log.refresh_from_db()
        self.assertEqual(self.log.workers, 5)
        self.assertFalse(self.log.is_deleted)
        self.assertEqual(DailyLog.objects.count(), before_count)
        self.assertEqual(self._business_audit_count(), before_audit)

        # Permitted direct service calls succeed
        new_log = create_daily_log(
            user=self.admin_sp_manage,
            project_id=self.project.pk,
            validated_data={"date": "2026-07-04", "workers": 9, "summary": "Direct SP create"},
        )
        update_daily_log(user=self.admin_sp_manage, daily_log=new_log, validated_data={"workers": 11})
        soft_delete_daily_log(user=self.admin_sp_manage, daily_log=new_log)
        new_log.refresh_from_db()
        self.assertEqual(new_log.workers, 11)
        self.assertTrue(new_log.is_deleted)

