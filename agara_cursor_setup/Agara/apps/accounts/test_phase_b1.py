import importlib
from django.apps import apps
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

migration_0003 = importlib.import_module("apps.accounts.migrations.0003_migrate_existing_user_roles")
assign_existing_user_roles = migration_0003.assign_existing_user_roles
reverse_existing_user_roles = migration_0003.reverse_existing_user_roles
from apps.accounts.models import User, UserRole
from apps.clients.models import Client


class PhaseB1RoleAndRestrictionsTests(TestCase):
    """Focused tests for Role choices, defaults, and restrictions isolation."""

    def test_01_role_choices_contain_all_approved_roles(self):
        expected_roles = {
            "founder": "Founder",
            "co_founder": "Co-Founder",
            "admin": "Admin",
            "client": "Client",
        }
        self.assertEqual(dict(UserRole.choices), expected_roles)
        self.assertEqual(UserRole.FOUNDER, "founder")
        self.assertEqual(UserRole.CO_FOUNDER, "co_founder")
        self.assertEqual(UserRole.ADMIN, "admin")
        self.assertEqual(UserRole.CLIENT, "client")

    def test_02_user_model_role_default_is_admin(self):
        user = User.objects.create_user(
            email="test-default-role@example.com",
            password="TestPassword123!",
        )
        self.assertEqual(user.role, UserRole.ADMIN)

    def test_03_user_can_be_assigned_any_valid_role(self):
        for role_choice in (UserRole.FOUNDER, UserRole.ADMIN, UserRole.CLIENT):
            user = User.objects.create_user(
                email=f"test-role-{role_choice}@example.com",
                password="TestPassword123!",
                role=role_choice,
            )
            self.assertEqual(user.role, role_choice)

        with self.assertRaises(ValueError):
            User.objects.create_user(
                email="test-role-co_founder@example.com",
                password="TestPassword123!",
                role=UserRole.CO_FOUNDER,
            )

    def test_04_restrictions_defaults_to_dict(self):
        user = User.objects.create_user(
            email="test-restrictions@example.com",
            password="TestPassword123!",
        )
        self.assertIsInstance(user.restrictions, dict)
        self.assertEqual(user.restrictions, {})

    def test_05_restrictions_default_isolation_between_instances(self):
        user1 = User.objects.create_user(
            email="user1-restrictions@example.com",
            password="TestPassword123!",
        )
        user2 = User.objects.create_user(
            email="user2-restrictions@example.com",
            password="TestPassword123!",
        )
        # Mutate user1's restrictions dict
        user1.restrictions["blocked_modules"] = ["settings", "finance"]
        user1.save()

        # Reload user2 from db and assert its restrictions remained empty
        user2.refresh_from_db()
        self.assertEqual(user2.restrictions, {})
        self.assertNotIn("blocked_modules", user2.restrictions)


class PhaseB1UserClientRelationshipTests(TestCase):
    """Focused tests for User-Client relationship and ProtectedError behavior."""

    def test_01_user_client_relationship_is_nullable(self):
        user = User.objects.create_user(
            email="orphan-user@example.com",
            password="TestPassword123!",
            client=None,
        )
        self.assertIsNone(user.client)

    def test_02_multiple_users_linked_to_same_client(self):
        client = Client.objects.create(
            name="Acme Corp",
            email="contact@acme.com",
        )
        user_a = User.objects.create_user(
            email="contact-a@acme.com",
            password="TestPassword123!",
            role=UserRole.CLIENT,
            client=client,
        )
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                User.objects.create_user(
                    email="contact-b@acme.com",
                    password="TestPassword123!",
                    role=UserRole.CLIENT,
                    client=client,
                )

        self.assertEqual(user_a.client, client)
        self.assertEqual(client.users.count(), 1)
        self.assertIn(user_a, client.users.all())

    def test_03_client_deletion_blocked_while_linked_users_exist(self):
        client = Client.objects.create(
            name="Protected Client",
            email="protected@client.com",
        )
        User.objects.create_user(
            email="linked-client-user@client.com",
            password="TestPassword123!",
            role=UserRole.CLIENT,
            client=client,
        )

        with self.assertRaises(ProtectedError):
            client.delete()


class PhaseB1MigrationBehaviorTests(TestCase):
    """Focused tests verifying data migration logic for existing accounts."""

    def test_01_founder_email_migration_behavior(self):
        # Setup existing accounts matching development database accounts
        founder = User.objects.create_superuser(
            email="agaraassociates@gmail.com",
            password="Password123!",
        )
        admin1 = User.objects.create_superuser(
            email="admin@agara.local",
            password="Password123!",
        )
        admin2 = User.objects.create_superuser(
            email="smoke@boq.test",
            password="Password123!",
        )
        admin3 = User.objects.create_superuser(
            email="auth-test@agara.test",
            password="Password123!",
        )
        admin4 = User.objects.create_superuser(
            email="admin@agaratest.com",
            password="Password123!",
        )

        # Execute migration logic
        assign_existing_user_roles(apps, None)

        # Verify founder account
        founder.refresh_from_db()
        self.assertEqual(founder.role, UserRole.FOUNDER)
        self.assertTrue(founder.is_staff)
        self.assertTrue(founder.is_superuser)

        # Verify all non-founder accounts became Admin with is_superuser=False
        for admin_acc in (admin1, admin2, admin3, admin4):
            admin_acc.refresh_from_db()
            self.assertEqual(admin_acc.role, UserRole.ADMIN)
            self.assertTrue(admin_acc.is_staff)
            self.assertFalse(admin_acc.is_superuser)

    def test_02_migration_normalizes_email_case_insensitively(self):
        founder_mixed = User.objects.create_superuser(
            email="AgaraAssociates@Gmail.COM",
            password="Password123!",
        )
        assign_existing_user_roles(apps, None)

        founder_mixed.refresh_from_db()
        self.assertEqual(founder_mixed.role, UserRole.FOUNDER)
        self.assertTrue(founder_mixed.is_staff)
        self.assertTrue(founder_mixed.is_superuser)

    def test_03_migration_empty_database_behavior(self):
        # Empty database: zero users present
        User.objects.all().delete()
        # Both forward and reverse migrations must execute cleanly without error
        assign_existing_user_roles(apps, None)
        self.assertEqual(User.objects.count(), 0)
        reverse_existing_user_roles(apps, None)
        self.assertEqual(User.objects.count(), 0)

    def test_04_migration_without_founder_account_promotes_no_one_to_founder(self):
        other_user = User.objects.create_superuser(
            email="other-user@example.com",
            password="Password123!",
        )
        assign_existing_user_roles(apps, None)

        other_user.refresh_from_db()
        self.assertEqual(other_user.role, UserRole.ADMIN)
        self.assertTrue(other_user.is_staff)
        self.assertFalse(other_user.is_superuser)
        self.assertEqual(User.objects.filter(role=UserRole.FOUNDER).count(), 0)

    def test_05_reverse_migration_restores_original_role_and_privilege_flags(self):
        # Create diverse accounts with different pre-migration roles, is_staff, and is_superuser values
        # (do not assume every previous user was a superuser)
        founder = User.objects.create_user(
            email="agaraassociates@gmail.com",
            password="Password123!",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        superuser_admin = User.objects.create_user(
            email="superuser-admin@example.com",
            password="Password123!",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        staff_only_user = User.objects.create_user(
            email="staff-only@example.com",
            password="Password123!",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=False,
        )
        regular_client_user = User.objects.create_user(
            email="client-user@example.com",
            password="Password123!",
            role=UserRole.CLIENT,
            is_staff=False,
            is_superuser=False,
        )

        # Execute forward migration
        assign_existing_user_roles(apps, None)

        # Verify forward migration state
        founder.refresh_from_db()
        superuser_admin.refresh_from_db()
        staff_only_user.refresh_from_db()
        regular_client_user.refresh_from_db()

        self.assertEqual(founder.role, UserRole.FOUNDER)
        self.assertTrue(founder.is_staff)
        self.assertTrue(founder.is_superuser)

        self.assertEqual(superuser_admin.role, UserRole.ADMIN)
        self.assertTrue(superuser_admin.is_staff)
        self.assertFalse(superuser_admin.is_superuser)

        self.assertEqual(staff_only_user.role, UserRole.ADMIN)
        self.assertTrue(staff_only_user.is_staff)
        self.assertFalse(staff_only_user.is_superuser)

        self.assertEqual(regular_client_user.role, UserRole.ADMIN)
        self.assertTrue(regular_client_user.is_staff)
        self.assertFalse(regular_client_user.is_superuser)

        # Execute reverse migration
        reverse_existing_user_roles(apps, None)

        # Verify each account's actual pre-migration values are restored
        founder.refresh_from_db()
        superuser_admin.refresh_from_db()
        staff_only_user.refresh_from_db()
        regular_client_user.refresh_from_db()

        self.assertEqual(founder.role, UserRole.ADMIN)
        self.assertTrue(founder.is_staff)
        self.assertTrue(founder.is_superuser)

        self.assertEqual(superuser_admin.role, UserRole.ADMIN)
        self.assertTrue(superuser_admin.is_staff)
        self.assertTrue(superuser_admin.is_superuser)

        self.assertEqual(staff_only_user.role, UserRole.ADMIN)
        self.assertTrue(staff_only_user.is_staff)
        self.assertFalse(staff_only_user.is_superuser)

        self.assertEqual(regular_client_user.role, UserRole.CLIENT)
        self.assertFalse(regular_client_user.is_staff)
        self.assertFalse(regular_client_user.is_superuser)

    def test_06_missing_founder_email_does_not_accidentally_promote_other_user(self):
        # Accounts with similar or tricky email strings
        similar_1 = User.objects.create_user(
            email="not-agaraassociates@gmail.com",
            password="Password123!",
            role=UserRole.ADMIN,
            is_staff=True,
            is_superuser=False,
        )
        similar_2 = User.objects.create_user(
            email="agaraassociates@gmail.com.fake",
            password="Password123!",
            role=UserRole.ADMIN,
            is_staff=False,
            is_superuser=False,
        )

        assign_existing_user_roles(apps, None)

        similar_1.refresh_from_db()
        similar_2.refresh_from_db()

        self.assertEqual(similar_1.role, UserRole.ADMIN)
        self.assertNotEqual(similar_1.role, UserRole.FOUNDER)
        self.assertEqual(similar_2.role, UserRole.ADMIN)
        self.assertNotEqual(similar_2.role, UserRole.FOUNDER)
        self.assertEqual(User.objects.filter(role=UserRole.FOUNDER).count(), 0)

        # Reverse migration restores original values
        reverse_existing_user_roles(apps, None)
        similar_1.refresh_from_db()
        similar_2.refresh_from_db()

        self.assertEqual(similar_1.role, UserRole.ADMIN)
        self.assertTrue(similar_1.is_staff)
        self.assertFalse(similar_1.is_superuser)

        self.assertEqual(similar_2.role, UserRole.ADMIN)
        self.assertFalse(similar_2.is_staff)
        self.assertFalse(similar_2.is_superuser)

    def test_07_reverse_migration_graceful_fallback_without_backup_table(self):
        user = User.objects.create_user(
            email="fallback-test@example.com",
            password="Password123!",
            role=UserRole.FOUNDER,
        )
        # Reverse called without forward migration running first
        reverse_existing_user_roles(apps, None)
        user.refresh_from_db()
        self.assertEqual(user.role, UserRole.ADMIN)
