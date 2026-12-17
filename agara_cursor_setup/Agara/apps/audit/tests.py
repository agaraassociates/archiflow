import importlib

from django.contrib import admin
from django.db import DatabaseError, connection, transaction
from django.test import RequestFactory, TestCase

from apps.accounts.models import User, UserRole
from apps.accounts.services import permanent_delete_user_account
from apps.audit.admin import AuditLogAdmin
from apps.audit.models import AuditLog
from apps.audit.services import (
    AuditAction,
    log_audit,
    log_create,
    log_delete,
    log_update,
)
from apps.clients.models import Client


migration_0002 = importlib.import_module("apps.audit.migrations.0002_auditlog_immutability_triggers")


class AuditLogImmutabilityTests(TestCase):
    """
    Regression suite verifying RISK-03 (Option A):
    - ORM and Django Admin append-only controls (including positional bulk_create).
    - SQLite BEFORE DELETE / BEFORE UPDATE triggers blocking raw SQL tampering.
    - Deliberate Option A exception: user_id non-NULL -> NULL only when all other columns match,
      preserving permanent_delete_user_account() (on_delete=SET_NULL) compatibility.
    - Full INSERT compatibility across all canonical audit logging helpers.
    """

    def setUp(self):
        self.factory = RequestFactory()
        self.founder = User.objects.create_user(
            email="founder.audit@agara.test",
            password="StrongFounderPassword123!",
            role=UserRole.FOUNDER,
            founder_slot=1,
            is_staff=True,
            is_superuser=True,
            first_name="Founder",
        )
        self.admin_user = User.objects.create_user(
            email="admin.audit@agara.test",
            password="StrongAdminPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            first_name="Operational",
            last_name="Admin",
            restrictions={"clients.view": True, "documents.view": True},
        )
        self.other_admin = User.objects.create_user(
            email="other.admin.audit@agara.test",
            password="StrongOtherAdminPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            first_name="Other",
            last_name="Admin",
            restrictions={"clients.view": True},
        )
        self.crm_client = Client.objects.create(
            name="Audit Test Client Corp",
            email="corp.audit@client.test",
            phone="+91-9000000099",
        )
        self.client_user = User.objects.create_user(
            email="client.audit@agara.test",
            password="StrongClientPassword123!",
            role=UserRole.CLIENT,
            client=self.crm_client,
            is_staff=False,
            first_name="Client",
            last_name="Portal",
        )

        log_create(
            user=self.admin_user,
            entity_type="Project",
            entity_id="101",
            new_value={"name": "Alpha Villa", "budget": 500000},
            ip_address="192.168.1.10",
        )
        self.entry = AuditLog.objects.latest("id")

    def _snapshot(self, entry_id):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, user_id, action, entity_type, entity_id, old_value, new_value, ip_address, created_at
                FROM audit_auditlog
                WHERE id = %s
                """,
                [entry_id],
            )
            return cursor.fetchone()

    def test_triggers_installed_and_reversible_on_sqlite(self):
        """Both BEFORE DELETE and BEFORE UPDATE triggers are installed on migrated SQLite DB and reversible."""
        self.assertEqual(connection.vendor, "sqlite")
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT name, sql
                FROM sqlite_master
                WHERE type = 'trigger' AND tbl_name = 'audit_auditlog'
                ORDER BY name
                """
            )
            triggers = dict(cursor.fetchall())

        self.assertIn(migration_0002.PREVENT_DELETE_TRIGGER_NAME, triggers)
        self.assertIn(migration_0002.PREVENT_UPDATE_TRIGGER_NAME, triggers)
        self.assertIn("BEFORE DELETE ON audit_auditlog", triggers[migration_0002.PREVENT_DELETE_TRIGGER_NAME])
        self.assertIn("BEFORE UPDATE ON audit_auditlog", triggers[migration_0002.PREVENT_UPDATE_TRIGGER_NAME])

        # Verify reverse/apply migration functions cleanly drop and restore only those two triggers
        # without requiring SQLite SchemaEditor constraint-check toggle inside TestCase atomic().
        class _SQLiteCursorSchemaEditor:
            connection = connection

            def execute(self, sql):
                with connection.cursor() as cursor:
                    cursor.execute(sql)

        cursor_editor = _SQLiteCursorSchemaEditor()
        migration_0002.remove_auditlog_immutability_triggers(None, cursor_editor)
        with connection.cursor() as cursor:
            cursor.execute("SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'audit_auditlog'")
            self.assertEqual(cursor.fetchall(), [])

        migration_0002.apply_auditlog_immutability_triggers(None, cursor_editor)
        with connection.cursor() as cursor:
            cursor.execute("SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'audit_auditlog'")
            restored = {row[0] for row in cursor.fetchall()}
            self.assertEqual(
                restored,
                {migration_0002.PREVENT_DELETE_TRIGGER_NAME, migration_0002.PREVENT_UPDATE_TRIGGER_NAME},
            )

    def test_non_sqlite_migration_hooks_are_safe_noops(self):
        """Non-SQLite vendor check prevents running SQLite-specific DDL."""

        class FakeConnection:
            vendor = "postgresql"

        class FakeSchemaEditor:
            connection = FakeConnection()
            executed = []

            def execute(self, sql):
                self.executed.append(sql)

        fake_editor = FakeSchemaEditor()
        migration_0002.apply_auditlog_immutability_triggers(None, fake_editor)
        migration_0002.remove_auditlog_immutability_triggers(None, fake_editor)
        self.assertEqual(fake_editor.executed, [])

    def test_insert_compatibility_across_all_audit_helpers(self):
        """All legitimate AuditLog append paths succeed with DB triggers active."""
        initial_count = AuditLog.objects.count()

        log_audit(
            user=self.founder,
            action=AuditAction.LOGIN,
            entity_type="User",
            entity_id=self.founder.pk,
            new_value={"token": "raw-secret-must-be-redacted"},
            ip_address="127.0.0.1",
        )
        log_create(
            user=self.admin_user,
            entity_type="Client",
            entity_id=self.crm_client.pk,
            new_value={"name": "Audit Test Client Corp"},
            ip_address="10.0.0.5",
        )
        log_update(
            user=self.admin_user,
            entity_type="Client",
            entity_id=self.crm_client.pk,
            old_value={"name": "Old"},
            new_value={"name": "New"},
            ip_address="10.0.0.5",
        )
        log_delete(
            user=self.founder,
            entity_type="Client",
            entity_id=self.crm_client.pk,
            old_value={"name": "New"},
            ip_address="127.0.0.1",
        )
        AuditLog.objects.create(
            user=self.admin_user,
            action="ACCESS_DENIED",
            entity_type="Finance",
            entity_id="summary",
            new_value={"reason": "missing_permission"},
        )
        AuditLog.objects.bulk_create(
            [
                AuditLog(
                    user=self.admin_user,
                    action=AuditAction.CREATE,
                    entity_type="BulkCheck",
                    entity_id="1",
                    new_value={"ok": True},
                ),
                AuditLog(
                    user=self.founder,
                    action=AuditAction.CREATE,
                    entity_type="BulkCheck",
                    entity_id="2",
                    new_value={"ok": True},
                ),
            ]
        )

        self.assertEqual(AuditLog.objects.count(), initial_count + 7)
        login_entry = AuditLog.objects.filter(entity_type="User", action=AuditAction.LOGIN).latest("id")
        self.assertEqual(login_entry.new_value["token"], "[redacted]")

    def test_orm_protections_including_positional_bulk_create(self):
        """All mutating/deleting ORM operations fail closed including positional bulk_create(update_conflicts=True)."""
        before_snapshot = self._snapshot(self.entry.pk)
        initial_count = AuditLog.objects.count()

        # Instance save & delete
        self.entry.action = "TAMPERED"
        with self.assertRaises(PermissionError):
            self.entry.save()
        with self.assertRaises(PermissionError):
            self.entry.delete()

        # QuerySet update / delete / bulk_update
        with self.assertRaises(PermissionError):
            AuditLog.objects.filter(pk=self.entry.pk).update(action="TAMPERED")
        with self.assertRaises(PermissionError):
            AuditLog.objects.all().update(entity_type="TAMPERED")
        with self.assertRaises(PermissionError):
            AuditLog.objects.filter(pk=self.entry.pk).delete()
        with self.assertRaises(PermissionError):
            AuditLog.objects.all().delete()
        with self.assertRaises(PermissionError):
            AuditLog.objects.bulk_update([self.entry], ["action"])
        with self.assertRaises(PermissionError):
            AuditLog.objects.filter(pk=self.entry.pk).bulk_update([self.entry], ["action"])

        # bulk_create with keyword update_conflicts=True
        with self.assertRaises(PermissionError):
            AuditLog.objects.bulk_create(
                [self.entry],
                update_conflicts=True,
                unique_fields=["id"],
                update_fields=["action"],
            )

        # bulk_create with POSITIONAL update_conflicts=True (4th positional argument after self, objs)
        with self.assertRaises(PermissionError):
            AuditLog.objects.bulk_create(
                [self.entry],
                None,
                False,
                True,
                ["action"],
                ["id"],
            )
        with self.assertRaises(PermissionError):
            AuditLog.objects.all().bulk_create(
                [self.entry],
                None,
                False,
                True,
                ["action"],
                ["id"],
            )

        self.assertEqual(AuditLog.objects.count(), initial_count)
        self.assertEqual(self._snapshot(self.entry.pk), before_snapshot)

    def test_raw_sql_update_and_delete_blocked_with_data_preserved(self):
        """Raw SQL DELETE and raw SQL UPDATE on payload/metadata/reassignment are aborted by triggers."""
        before_snapshot = self._snapshot(self.entry.pk)
        initial_count = AuditLog.objects.count()

        null_user_log = AuditLog.objects.create(
            user=None,
            action=AuditAction.ACCESS_DENIED,
            entity_type="Document",
            entity_id="44",
            new_value={"reason": "anon"},
            ip_address="203.0.113.9",
        )
        null_snapshot = self._snapshot(null_user_log.pk)
        expected_count = initial_count + 1

        blocked_statements = [
            ("UPDATE audit_auditlog SET action = %s WHERE id = %s", ["TAMPERED", self.entry.pk]),
            (
                "UPDATE audit_auditlog SET entity_type = %s, entity_id = %s WHERE id = %s",
                ["FakeEntity", "999", self.entry.pk],
            ),
            (
                "UPDATE audit_auditlog SET old_value = %s, new_value = %s WHERE id = %s",
                ['{"tampered": true}', '{"name": "Hacked"}', self.entry.pk],
            ),
            ("UPDATE audit_auditlog SET ip_address = %s WHERE id = %s", ["10.99.99.99", self.entry.pk]),
            (
                "UPDATE audit_auditlog SET created_at = %s WHERE id = %s",
                ["2020-01-01 00:00:00", self.entry.pk],
            ),
            ("UPDATE audit_auditlog SET id = %s WHERE id = %s", [999999, self.entry.pk]),
            ("UPDATE audit_auditlog SET user_id = %s WHERE id = %s", [self.other_admin.pk, self.entry.pk]),
            ("UPDATE audit_auditlog SET user_id = %s WHERE id = %s", [self.admin_user.pk, null_user_log.pk]),
            # Even setting user_id=NULL alongside any other field modification must fail
            (
                "UPDATE audit_auditlog SET user_id = NULL, action = %s WHERE id = %s",
                ["TAMPERED", self.entry.pk],
            ),
            (
                "UPDATE audit_auditlog SET user_id = NULL, new_value = %s WHERE id = %s",
                ['{"tampered": 1}', self.entry.pk],
            ),
            # Setting user_id=NULL when OLD.user_id IS already NULL must also fail
            ("UPDATE audit_auditlog SET user_id = NULL WHERE id = %s", [null_user_log.pk]),
            # DELETE variants
            ("DELETE FROM audit_auditlog WHERE id = %s", [self.entry.pk]),
            ("DELETE FROM audit_auditlog", []),
        ]

        for sql, params in blocked_statements:
            with self.subTest(sql=sql):
                with self.assertRaises(DatabaseError):
                    with transaction.atomic():
                        with connection.cursor() as cursor:
                            cursor.execute(sql, params)

        self.assertEqual(AuditLog.objects.count(), expected_count)
        self.assertEqual(self._snapshot(self.entry.pk), before_snapshot)
        self.assertEqual(self._snapshot(null_user_log.pk), null_snapshot)

    def test_approved_option_a_sql_user_id_nullification_exception(self):
        """Option A trigger permits ONLY OLD.user_id IS NOT NULL -> NEW.user_id IS NULL when all other fields match."""
        before = self._snapshot(self.entry.pk)
        with connection.cursor() as cursor:
            cursor.execute("UPDATE audit_auditlog SET user_id = NULL WHERE id = %s", [self.entry.pk])

        after = self._snapshot(self.entry.pk)
        self.assertIsNotNone(before[1])
        self.assertIsNone(after[1])
        # id (0) and columns (2..8) are identical
        self.assertEqual(after[0], before[0])
        self.assertEqual(after[2:], before[2:])

    def test_permanent_delete_admin_preserves_audit_history_and_sets_user_null(self):
        """Deleting an Admin with AuditLog records preserves audit history with user_id set to NULL."""
        log_audit(
            user=self.admin_user,
            action=AuditAction.LOGIN,
            entity_type="User",
            entity_id=self.admin_user.pk,
            new_value={"email": self.admin_user.email},
            ip_address="192.168.1.50",
        )
        log_update(
            user=self.other_admin,
            entity_type="Project",
            entity_id="202",
            old_value={"status": "planning"},
            new_value={"status": "in_progress"},
            ip_address="192.168.1.51",
        )
        other_entry = AuditLog.objects.latest("id")
        other_snapshot = self._snapshot(other_entry.pk)

        target_logs = list(
            AuditLog.objects.filter(user=self.admin_user)
            .order_by("id")
            .values_list("id", "action", "entity_type", "entity_id", "old_value", "new_value", "ip_address", "created_at")
        )
        self.assertEqual(len(target_logs), 2)
        target_log_ids = [row[0] for row in target_logs]
        deleted_admin_id = self.admin_user.pk

        result = permanent_delete_user_account(actor=self.founder, target_user=self.admin_user)
        self.assertEqual(result["id"], deleted_admin_id)
        self.assertFalse(User.objects.filter(pk=deleted_admin_id).exists())

        # Historical logs remain intact with user_id transitioned to NULL
        for expected_row in target_logs:
            row_id = expected_row[0]
            stored = AuditLog.objects.get(pk=row_id)
            self.assertIsNone(stored.user_id)
            self.assertEqual(
                (
                    stored.id,
                    stored.action,
                    stored.entity_type,
                    stored.entity_id,
                    stored.old_value,
                    stored.new_value,
                    stored.ip_address,
                    stored.created_at,
                ),
                expected_row,
            )

        # Deletion audit records were also inserted cleanly
        self.assertTrue(
            AuditLog.objects.filter(entity_type="User", entity_id=str(deleted_admin_id), action=AuditAction.DELETE).exists()
        )
        self.assertTrue(
            AuditLog.objects.filter(entity_type="User", entity_id=str(deleted_admin_id), action="PERMANENT_DELETE").exists()
        )
        self.assertEqual(len(target_log_ids), AuditLog.objects.filter(id__in=target_log_ids).count())

        # Unrelated user's AuditLog remains completely untouched
        self.assertEqual(self._snapshot(other_entry.pk), other_snapshot)

    def test_permanent_delete_client_user_preserves_audit_history_and_sets_user_null(self):
        """Deleting a Client user with AuditLog records succeeds and preserves audit history."""
        log_audit(
            user=self.client_user,
            action=AuditAction.LOGIN,
            entity_type="User",
            entity_id=self.client_user.pk,
            new_value={"email": self.client_user.email},
            ip_address="198.51.100.7",
        )
        log_audit(
            user=self.client_user,
            action=AuditAction.ACCESS_DENIED,
            entity_type="Project",
            entity_id="999",
            new_value={"reason": "cross_project_client_access"},
            ip_address="198.51.100.7",
        )

        client_logs = list(
            AuditLog.objects.filter(user=self.client_user)
            .order_by("id")
            .values_list("id", "action", "entity_type", "entity_id", "old_value", "new_value", "ip_address", "created_at")
        )
        self.assertEqual(len(client_logs), 2)
        deleted_client_user_id = self.client_user.pk

        result = permanent_delete_user_account(actor=self.founder, target_user=self.client_user)
        self.assertEqual(result["id"], deleted_client_user_id)
        self.assertFalse(User.objects.filter(pk=deleted_client_user_id).exists())

        for expected_row in client_logs:
            stored = AuditLog.objects.get(pk=expected_row[0])
            self.assertIsNone(stored.user_id)
            self.assertEqual(
                (
                    stored.id,
                    stored.action,
                    stored.entity_type,
                    stored.entity_id,
                    stored.old_value,
                    stored.new_value,
                    stored.ip_address,
                    stored.created_at,
                ),
                expected_row,
            )

    def test_auditlog_admin_is_strictly_read_only(self):
        """AuditLogAdmin denies add, change, and delete permissions for Founder and Admin users."""
        model_admin = AuditLogAdmin(AuditLog, admin.site)
        expected_readonly = (
            "user",
            "action",
            "entity_type",
            "entity_id",
            "old_value",
            "new_value",
            "ip_address",
            "created_at",
        )
        self.assertEqual(model_admin.readonly_fields, expected_readonly)

        for actor in (self.founder, self.admin_user):
            req = self.factory.get("/admin/audit/auditlog/")
            req.user = actor
            self.assertFalse(model_admin.has_add_permission(req))
            self.assertFalse(model_admin.has_change_permission(req))
            self.assertFalse(model_admin.has_change_permission(req, obj=self.entry))
            self.assertFalse(model_admin.has_delete_permission(req))
            self.assertFalse(model_admin.has_delete_permission(req, obj=self.entry))
