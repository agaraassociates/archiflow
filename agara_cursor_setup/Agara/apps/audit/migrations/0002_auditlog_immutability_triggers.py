# Generated manually for RISK-03 AuditLog database-level append-only triggers (Option A).

from django.db import migrations


PREVENT_DELETE_TRIGGER_NAME = "audit_auditlog_prevent_delete"
PREVENT_UPDATE_TRIGGER_NAME = "audit_auditlog_prevent_update"

CREATE_PREVENT_DELETE_TRIGGER_SQL = f"""
CREATE TRIGGER IF NOT EXISTS {PREVENT_DELETE_TRIGGER_NAME}
BEFORE DELETE ON audit_auditlog
FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'AuditLog records are append-only and cannot be deleted.');
END;
"""

# Option A compatibility exception: allow ONLY Django's on_delete=SET_NULL transition
# (OLD.user_id IS NOT NULL -> NEW.user_id IS NULL) with every other column identical.
CREATE_PREVENT_UPDATE_TRIGGER_SQL = f"""
CREATE TRIGGER IF NOT EXISTS {PREVENT_UPDATE_TRIGGER_NAME}
BEFORE UPDATE ON audit_auditlog
FOR EACH ROW
WHEN NOT (
    OLD.user_id IS NOT NULL
    AND NEW.user_id IS NULL
    AND NEW.id IS OLD.id
    AND NEW.action IS OLD.action
    AND NEW.entity_type IS OLD.entity_type
    AND NEW.entity_id IS OLD.entity_id
    AND NEW.old_value IS OLD.old_value
    AND NEW.new_value IS OLD.new_value
    AND NEW.ip_address IS OLD.ip_address
    AND NEW.created_at IS OLD.created_at
)
BEGIN
    SELECT RAISE(ABORT, 'AuditLog records are append-only and cannot be updated.');
END;
"""

DROP_PREVENT_UPDATE_TRIGGER_SQL = f"DROP TRIGGER IF EXISTS {PREVENT_UPDATE_TRIGGER_NAME};"
DROP_PREVENT_DELETE_TRIGGER_SQL = f"DROP TRIGGER IF EXISTS {PREVENT_DELETE_TRIGGER_NAME};"


def apply_auditlog_immutability_triggers(apps, schema_editor):
    """
    Install SQLite BEFORE DELETE and BEFORE UPDATE immutability triggers on audit_auditlog.

    Note: Non-SQLite backends (e.g., PostgreSQL) require equivalent database-specific
    triggers and/or revoked UPDATE/DELETE grants; this migration does not claim
    DB-level enforcement outside SQLite.
    """
    if schema_editor.connection.vendor != "sqlite":
        return
    schema_editor.execute(CREATE_PREVENT_DELETE_TRIGGER_SQL)
    schema_editor.execute(CREATE_PREVENT_UPDATE_TRIGGER_SQL)


def remove_auditlog_immutability_triggers(apps, schema_editor):
    """Revert only the two SQLite immutability triggers installed by this migration."""
    if schema_editor.connection.vendor != "sqlite":
        return
    schema_editor.execute(DROP_PREVENT_UPDATE_TRIGGER_SQL)
    schema_editor.execute(DROP_PREVENT_DELETE_TRIGGER_SQL)


class Migration(migrations.Migration):

    dependencies = [
        ("audit", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            apply_auditlog_immutability_triggers,
            remove_auditlog_immutability_triggers,
        ),
    ]
