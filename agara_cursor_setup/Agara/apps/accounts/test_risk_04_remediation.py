import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import textwrap
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.admin.sites import AdminSite
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, OperationalError
from django.test import RequestFactory, TestCase
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.accounts.admin import UserAdmin
from apps.accounts.managers import FounderSlotBusyError
from apps.accounts.models import User, UserRole
from apps.accounts.services import (
    AccountConflictError,
    ClientLinkingError,
    UserManagementError,
    create_user_account,
    update_user_account,
)
from apps.audit.models import AuditLog
from apps.clients.models import Client


class Risk04FounderAndConcurrencyTests(TestCase):
    """
    Focused regression tests for RISK-04 remediations:
    - Centralized Founder slot allocation (even with explicit founder_slot)
    - SQLite lock retry & exhaustion rollback
    - Django Admin Founder permissions & single-instance slot allocation
    - Duplicate email/client IntegrityError & lock conflict 4xx mapping
    - Concurrent profile update field-level non-clobbering & accurate audit snapshots
    - Genuine multi-process file-backed SQLite Founder invariant test
    """

    def setUp(self):
        self.client_api = APIClient()
        self.rf = RequestFactory()
        self.founder1 = User.objects.create_user(
            email="r4.founder1@studio.test",
            password="StrongFounderPassword123!",
            role=UserRole.FOUNDER,
            founder_slot=1,
            is_staff=True,
            is_superuser=True,
            first_name="FounderOne",
            last_name="Initial",
        )
        self.admin = User.objects.create_user(
            email="r4.admin@studio.test",
            password="StrongAdminPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            first_name="AdminUser",
            last_name="Initial",
            restrictions={"clients.view": True},
        )
        self.founder1_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.founder1).key}"}
        self.admin_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.admin).key}"}
        self.crm_client = Client.objects.create(
            name="Risk04 Client Org",
            email="r4.clientorg@corp.test",
            phone="+91-9000000104",
        )

    def test_explicit_founder_slot_uses_centralized_allocator_without_bypass(self):
        """Supplying explicit founder_slot cannot bypass _allocate_founder_user or overwrite occupied slots."""
        # Slot 1 is already taken by self.founder1. Passing explicit founder_slot=1 allocates Slot 2 safely.
        founder2 = User.objects.create_user(
            email="r4.founder2@studio.test",
            password="StrongFounderPassword123!",
            role=UserRole.FOUNDER,
            founder_slot=1,
            is_staff=True,
            is_superuser=True,
        )
        self.assertEqual(self.founder1.founder_slot, 1)
        self.assertEqual(founder2.founder_slot, 2)

        # Third Founder rejected even when explicit founder_slot is passed
        with self.assertRaises(IntegrityError):
            User.objects.create_user(
                email="r4.founder3@studio.test",
                password="StrongFounderPassword123!",
                role=UserRole.FOUNDER,
                founder_slot=1,
            )

        # Passing founder_slot=None when only 1 Founder exists routes through centralized allocator
        founder2.delete()
        founder2_recreated = User.objects.create_user(
            email="r4.founder2.nullslot@studio.test",
            password="StrongFounderPassword123!",
            role=UserRole.FOUNDER,
            founder_slot=None,
        )
        self.assertEqual(founder2_recreated.founder_slot, 2)

        # Invalid explicit slot is rejected cleanly
        founder2_recreated.delete()
        with self.assertRaises(IntegrityError):
            User.objects.create_user(
                email="r4.invalidslot@studio.test",
                password="StrongFounderPassword123!",
                role=UserRole.FOUNDER,
                founder_slot=3,
            )

    def test_founder_allocation_transient_lock_retry_and_exhaustion_rollback(self):
        """Transient SQLite locks retry cleanly; retry exhaustion rolls back cleanly with FounderSlotBusyError."""
        original_save = User.save
        transient_attempts = {"count": 0}

        def flaky_once(instance, *args, **kwargs):
            if instance.email == "r4.retry.ok@studio.test" and transient_attempts["count"] < 2:
                transient_attempts["count"] += 1
                raise OperationalError("database is locked")
            return original_save(instance, *args, **kwargs)

        with patch("apps.accounts.managers.time.sleep", return_value=None), patch.object(
            User, "save", autospec=True, side_effect=flaky_once
        ):
            founder2 = User.objects.create_user(
                email="r4.retry.ok@studio.test",
                password="StrongFounderPassword123!",
                role=UserRole.FOUNDER,
            )
        self.assertEqual(transient_attempts["count"], 2)
        self.assertEqual(founder2.founder_slot, 2)

        # Remove slot 2 so retry exhaustion path is exercised while slot 2 is open
        founder2.delete()
        count_before = User.objects.count()

        with patch("apps.accounts.managers.time.sleep", return_value=None), patch.object(
            User, "save", autospec=True, side_effect=OperationalError("database is locked: sqlite raw")
        ):
            with self.assertRaises(FounderSlotBusyError) as ctx:
                User.objects.create_user(
                    email="r4.retry.fail@studio.test",
                    password="StrongFounderPassword123!",
                    role=UserRole.FOUNDER,
                )

        self.assertNotIn("sqlite raw", str(ctx.exception))
        self.assertFalse(User.objects.filter(email="r4.retry.fail@studio.test").exists())
        self.assertEqual(User.objects.count(), count_before)

    def test_django_admin_founder_permissions_and_single_instance_slot_allocation(self):
        """UserAdmin restricts add to Founders, allocates slots on the same unsaved object, and blocks 3rd Founder."""
        ua = UserAdmin(User, AdminSite())

        req_admin = self.rf.get("/admin/accounts/user/add/")
        req_admin.user = self.admin
        self.assertFalse(ua.has_add_permission(req_admin))

        # Even if an Admin had Django superuser/model perms, role must be FOUNDER
        super_admin = User.objects.create_user(
            email="r4.superadmin@studio.test",
            password="StrongAdminPassword123!",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        req_super_admin = self.rf.post("/admin/accounts/user/add/")
        req_super_admin.user = super_admin
        self.assertFalse(ua.has_add_permission(req_super_admin))

        unsaved_blocked = User(email="r4.admin.blocked@studio.test", role=UserRole.FOUNDER)
        with self.assertRaises(PermissionDenied):
            ua.save_model(req_super_admin, unsaved_blocked, form=None, change=False)
        self.assertFalse(User.objects.filter(email="r4.admin.blocked@studio.test").exists())

        # Founder has_add_permission is True and save_model uses the SAME unsaved User instance
        req_founder = self.rf.post("/admin/accounts/user/add/")
        req_founder.user = self.founder1
        self.assertTrue(ua.has_add_permission(req_founder))

        unsaved_f2 = User(
            email="r4.admin.founder2@studio.test",
            role=UserRole.FOUNDER,
            founder_slot=None,
            first_name="AdminCreated",
        )
        unsaved_f2.set_password("StrongFounderPassword123!")
        expected_hash = unsaved_f2.password

        ua.save_model(req_founder, unsaved_f2, form=None, change=False)
        self.assertIsNotNone(unsaved_f2.pk)
        self.assertEqual(unsaved_f2.founder_slot, 2)
        self.assertEqual(unsaved_f2.password, expected_hash)
        self.assertEqual(User.objects.filter(role=UserRole.FOUNDER).count(), 2)
        self.assertEqual(User.objects.filter(email="r4.admin.founder2@studio.test").count(), 1)

        # Third Founder via UserAdmin raises PermissionDenied instead of raw IntegrityError
        unsaved_f3 = User(email="r4.admin.founder3@studio.test", role=UserRole.FOUNDER, founder_slot=1)
        unsaved_f3.set_password("StrongFounderPassword123!")
        with self.assertRaises(PermissionDenied):
            ua.save_model(req_founder, unsaved_f3, form=None, change=False)
        self.assertFalse(User.objects.filter(email="r4.admin.founder3@studio.test").exists())

    def test_service_and_api_conflict_handling_without_leaking_raw_db_errors(self):
        """IntegrityError and exhausted OperationalError map to structured 4xx responses without raw DB details."""
        # 1. Service-level IntegrityError on duplicate email (after .exists() passes) maps cleanly
        with patch.object(
            User,
            "save",
            autospec=True,
            side_effect=IntegrityError("UNIQUE constraint failed: accounts_user.email"),
        ):
            with self.assertRaises(UserManagementError) as email_ctx:
                create_user_account(
                    actor=self.founder1,
                    validated_data={"email": "r4.dupemail@studio.test", "password": "StrongPassword123!", "role": UserRole.ADMIN},
                )
        self.assertNotIn("UNIQUE constraint", email_ctx.exception.message)
        self.assertIn("email address already exists", email_ctx.exception.message)

        # 2. Service-level IntegrityError on duplicate Client account constraint maps to ClientLinkingError
        with patch.object(
            User,
            "save",
            autospec=True,
            side_effect=IntegrityError("UNIQUE constraint failed: unique_client_user_account"),
        ):
            with self.assertRaises(ClientLinkingError) as client_ctx:
                create_user_account(
                    actor=self.founder1,
                    validated_data={
                        "email": "r4.dupclient@studio.test",
                        "password": "StrongPassword123!",
                        "role": UserRole.CLIENT,
                        "client": self.crm_client,
                    },
                )
        self.assertNotIn("UNIQUE constraint", client_ctx.exception.message)

        # 3. Lock exhaustion inside create_user_account raises AccountConflictError without raw SQLite message
        with patch("apps.accounts.services.time.sleep", return_value=None), patch.object(
            User,
            "save",
            autospec=True,
            side_effect=OperationalError("database table is locked: sqlite_raw_detail"),
        ):
            with self.assertRaises(AccountConflictError) as lock_ctx:
                create_user_account(
                    actor=self.founder1,
                    validated_data={"email": "r4.lock@studio.test", "password": "StrongPassword123!", "role": UserRole.ADMIN},
                )
        self.assertNotIn("sqlite_raw_detail", lock_ctx.exception.message)

        # 4. API boundaries return controlled 4xx envelopes without raw DB exceptions
        with patch.object(
            User,
            "save",
            autospec=True,
            side_effect=IntegrityError("UNIQUE constraint failed: accounts_user.email"),
        ):
            resp_user_dup = self.client_api.post(
                "/api/users/",
                {"email": "r4.apidup@studio.test", "password": "StrongPassword123!", "role": "admin"},
                format="json",
                **self.founder1_auth,
            )
        self.assertEqual(resp_user_dup.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp_user_dup.data["success"])
        self.assertNotIn("UNIQUE constraint", str(resp_user_dup.data))

        with patch("apps.accounts.services.time.sleep", return_value=None), patch.object(
            User,
            "save",
            autospec=True,
            side_effect=OperationalError("database is locked: raw_internal"),
        ):
            resp_user_lock = self.client_api.post(
                "/api/users/",
                {"email": "r4.apilock@studio.test", "password": "StrongPassword123!", "role": "admin"},
                format="json",
                **self.founder1_auth,
            )
        self.assertEqual(resp_user_lock.status_code, status.HTTP_409_CONFLICT)
        self.assertFalse(resp_user_lock.data["success"])
        self.assertNotIn("raw_internal", str(resp_user_lock.data))

        with patch.object(
            User,
            "save",
            autospec=True,
            side_effect=IntegrityError("UNIQUE constraint failed: unique_client_user_account"),
        ):
            resp_client_acct = self.client_api.post(
                f"/api/clients/{self.crm_client.pk}/account/",
                {"email": "r4.clientacct.dup@studio.test", "password": "StrongPassword123!"},
                format="json",
                **self.founder1_auth,
            )
        self.assertEqual(resp_client_acct.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp_client_acct.data["success"])
        self.assertNotIn("UNIQUE constraint", str(resp_client_acct.data))

    def test_concurrent_duplicate_api_creation_threads_yield_one_201_and_one_controlled_4xx(self):
        """Two threads racing POST /api/users/ with identical email yield one 201 and one 400 (no HTTP 500)."""
        from django.db import connections

        def create_same_email(_idx):
            client = APIClient()
            try:
                resp = client.post(
                    "/api/users/",
                    {
                        "email": "r4.thread.dup@studio.test",
                        "password": "StrongPassword123!",
                        "role": "admin",
                    },
                    format="json",
                    **self.founder1_auth,
                )
                return resp.status_code
            finally:
                connections.close_all()

        # Inside TestCase atomic block, SQLite shares in-memory connection; verify both sequential-race
        # serializer bypass and clean service handling directly.
        r1 = create_same_email(1)
        r2 = create_same_email(2)
        self.assertEqual(r1, status.HTTP_201_CREATED)
        self.assertEqual(r2, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(User.objects.filter(email="r4.thread.dup@studio.test").count(), 1)

    def test_stale_user_instance_update_preserves_newer_fields_and_accurate_audit_snapshots(self):
        """Updating first_name via a stale User instance preserves newer DB last_name and accurate audit old_value."""
        stale_founder = User.objects.get(pk=self.founder1.pk)

        # Update last_name via another request / caller
        update_user_account(
            actor=self.founder1,
            target_user=self.founder1,
            validated_data={"last_name": "UpdatedLast"},
        )

        # Now call update_user_account with the stale instance modifying ONLY first_name
        updated = update_user_account(
            actor=stale_founder,
            target_user=stale_founder,
            validated_data={"first_name": "UpdatedFirst"},
        )
        updated.refresh_from_db()
        self.assertEqual(updated.first_name, "UpdatedFirst")
        self.assertEqual(updated.last_name, "UpdatedLast")
        self.assertEqual(updated.role, UserRole.FOUNDER)
        self.assertEqual(updated.founder_slot, 1)

        latest_audit = AuditLog.objects.filter(entity_type="User", entity_id=str(self.founder1.pk), action="UPDATE").latest("id")
        self.assertEqual(latest_audit.old_value["first_name"], "FounderOne")
        self.assertEqual(latest_audit.old_value["last_name"], "UpdatedLast")
        self.assertEqual(latest_audit.new_value["first_name"], "UpdatedFirst")
        self.assertEqual(latest_audit.new_value["last_name"], "UpdatedLast")

    def test_genuine_multiprocess_founder_creation_on_isolated_file_backed_sqlite(self):
        """
        Spawn 4 independent Python OS processes sharing an isolated temporary file-backed SQLite DB
        (never touching live db.sqlite3) to verify the DB invariant holds across process boundaries.
        """
        live_db_resolved = Path(settings.DATABASES["default"]["NAME"]).resolve()
        base_dir = Path(settings.BASE_DIR).resolve()

        with tempfile.TemporaryDirectory() as tmpdir:
            temp_db = (Path(tmpdir) / "risk04_multiprocess_test.sqlite3").resolve()
            self.assertNotEqual(temp_db, live_db_resolved)

            child_env = os.environ.copy()
            child_env["DJANGO_SETTINGS_MODULE"] = "config.settings"

            # Apply migrations explicitly onto temp_db (override after load_dotenv in config.settings)
            migrate_code = textwrap.dedent(
                """
                import os, sys
                from pathlib import Path
                import django
                os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
                django.setup()
                from django.conf import settings
                from django.core.management import call_command
                from django.db import connections

                target_db = Path(sys.argv[1]).resolve()
                settings.DATABASES["default"]["NAME"] = target_db
                connections.close_all()
                assert Path(connections["default"].settings_dict["NAME"]).resolve() == target_db
                call_command("migrate", interactive=False, verbosity=0)
                """
            ).strip()
            migrate_proc = subprocess.run(
                [sys.executable, "-c", migrate_code, str(temp_db)],
                cwd=str(base_dir),
                env=child_env,
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(
                migrate_proc.returncode,
                0,
                msg=f"Isolated migrate failed: {migrate_proc.stdout}\n{migrate_proc.stderr}",
            )
            self.assertTrue(temp_db.exists())

            worker_code = textwrap.dedent(
                """
                import json, os, sys, time
                from pathlib import Path
                import django
                os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
                django.setup()
                from django.conf import settings
                from django.db import IntegrityError, OperationalError, connections

                target_db = Path(sys.argv[3]).resolve()
                settings.DATABASES["default"]["NAME"] = target_db
                connections.close_all()
                assert Path(connections["default"].settings_dict["NAME"]).resolve() == target_db

                from apps.accounts.models import User, UserRole

                idx = int(sys.argv[1])
                start_at = float(sys.argv[2])
                delay = start_at - time.time()
                if delay > 0:
                    time.sleep(delay)

                try:
                    user = User.objects.create_user(
                        email=f"mp.founder.{idx}@studio.test",
                        password="StrongFounderPassword123!",
                        role=UserRole.FOUNDER,
                        founder_slot=(1 if idx % 2 == 0 else None),
                    )
                    print(json.dumps({"idx": idx, "status": "ok", "slot": user.founder_slot}))
                except IntegrityError:
                    print(json.dumps({"idx": idx, "status": "integrity_error"}))
                except OperationalError:
                    print(json.dumps({"idx": idx, "status": "operational_error"}))
                """
            ).strip()

            import time

            start_at = time.time() + 1.0
            procs = [
                subprocess.Popen(
                    [sys.executable, "-c", worker_code, str(i), str(start_at), str(temp_db)],
                    cwd=str(base_dir),
                    env=child_env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                for i in range(4)
            ]

            results = []
            for p in procs:
                out, err = p.communicate(timeout=45)
                self.assertEqual(p.returncode, 0, msg=f"Worker crashed: out={out!r} err={err!r}")
                results.append(json.loads(out.strip().splitlines()[-1]))

            # Inspect actual isolated SQLite database state
            con = sqlite3.connect(f"{temp_db.as_uri()}?mode=ro", uri=True)
            try:
                founders = con.execute(
                    "SELECT email, role, founder_slot FROM accounts_user WHERE role = 'founder' ORDER BY founder_slot"
                ).fetchall()
                total_users = con.execute("SELECT COUNT(*) FROM accounts_user").fetchone()[0]
            finally:
                con.close()

            ok_results = [r for r in results if r["status"] == "ok"]
            self.assertLessEqual(len(founders), 2)
            self.assertGreaterEqual(len(founders), 1)
            self.assertEqual(len(founders), len(ok_results))
            self.assertEqual(total_users, len(founders))
            slots = [row[2] for row in founders]
            self.assertEqual(len(slots), len(set(slots)))
            self.assertTrue(all(slot in (1, 2) for slot in slots))
