from django.db import connection, migrations

BACKUP_TABLE_NAME = "_accounts_user_role_backup"
CONFIRMED_FOUNDER_EMAIL = "agaraassociates@gmail.com"


def _get_connection(schema_editor):
    return schema_editor.connection if schema_editor is not None else connection


def assign_existing_user_roles(apps, schema_editor):
    """
    Data migration for Phase B.1:
    1. Backs up existing user privileges and roles (role, is_staff, is_superuser)
       into a dedicated migration backup table to enable exact rollback.
    2. Sets all existing accounts to role='admin', is_staff=True, is_superuser=False.
    3. Promotes only the confirmed Founder email ('agaraassociates@gmail.com')
       to role='founder', is_staff=True, is_superuser=True.
    4. Handles empty databases and test databases safely without failing when
       the Founder account is not present.
    """
    User = apps.get_model("accounts", "User")
    conn = _get_connection(schema_editor)

    # Step 1: Snapshot pre-migration state for existing accounts
    with conn.cursor() as cursor:
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS {BACKUP_TABLE_NAME} (
                user_id BIGINT PRIMARY KEY,
                role VARCHAR(20),
                is_staff BOOLEAN,
                is_superuser BOOLEAN
            )
        """)
        cursor.execute(f"DELETE FROM {BACKUP_TABLE_NAME}")
        users = list(User.objects.all())
        for user in users:
            cursor.execute(
                f"INSERT INTO {BACKUP_TABLE_NAME} (user_id, role, is_staff, is_superuser) "
                "VALUES (%s, %s, %s, %s)",
                [user.id, user.role, bool(user.is_staff), bool(user.is_superuser)],
            )

    field_names = [f.name for f in User._meta.fields]
    has_slot = "founder_slot" in field_names

    # Step 2: Set all existing accounts to ADMIN role initially with is_staff=True, is_superuser=False
    admin_updates = {"role": "admin", "is_staff": True, "is_superuser": False}
    if has_slot:
        admin_updates["founder_slot"] = None
    User.objects.all().update(**admin_updates)

    # Step 3: Promote only the exact confirmed Founder email (case-insensitive safe match)
    founder_updates = {"role": "founder", "is_staff": True, "is_superuser": True}
    if has_slot:
        founder_updates["founder_slot"] = 1
    User.objects.filter(email__iexact=CONFIRMED_FOUNDER_EMAIL).update(**founder_updates)


def reverse_existing_user_roles(apps, schema_editor):
    """
    Reverse migration: restore each user's exact pre-migration role, is_staff,
    and is_superuser values from the backup table created during forward migration.
    Falls back gracefully to setting role='admin' if no backup table exists.
    """
    User = apps.get_model("accounts", "User")
    field_names = {f.name for f in User._meta.get_fields()}
    has_slot = "founder_slot" in field_names
    conn = _get_connection(schema_editor)

    with conn.cursor() as cursor:
        table_names = conn.introspection.table_names(cursor)
        if BACKUP_TABLE_NAME in table_names:
            cursor.execute(f"SELECT user_id, role, is_staff, is_superuser FROM {BACKUP_TABLE_NAME}")
            rows = cursor.fetchall()
            restored_user_ids = set()
            for user_id, role, is_staff, is_superuser in rows:
                updates = {
                    "role": role,
                    "is_staff": bool(is_staff),
                    "is_superuser": bool(is_superuser),
                }
                if has_slot:
                    if role != "founder":
                        updates["founder_slot"] = None
                User.objects.filter(id=user_id).update(**updates)
                restored_user_ids.add(user_id)

            # For any users created after migration 0003, ensure role defaults to 'admin'
            fallback_updates = {"role": "admin"}
            if has_slot:
                fallback_updates["founder_slot"] = None
            if restored_user_ids:
                User.objects.exclude(id__in=restored_user_ids).update(**fallback_updates)
            else:
                User.objects.all().update(**fallback_updates)

            cursor.execute(f"DROP TABLE IF EXISTS {BACKUP_TABLE_NAME}")
        else:
            # Fallback if reverse is called without forward backup table
            fallback_updates = {"role": "admin"}
            if has_slot:
                fallback_updates["founder_slot"] = None
            User.objects.all().update(**fallback_updates)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0002_alter_user_options_user_client_user_restrictions_and_more'),
    ]

    operations = [
        migrations.RunPython(
            assign_existing_user_roles,
            reverse_code=reverse_existing_user_roles,
        ),
    ]
