from django.conf import settings
from django.db import models


class AuditLogQuerySet(models.QuerySet):
    """QuerySet enforcing append-only behavior across bulk ORM operations."""

    def update(self, **kwargs):
        raise PermissionError("AuditLog records are append-only and cannot be bulk-updated.")

    def delete(self):
        raise PermissionError("AuditLog records are append-only and cannot be bulk-deleted.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise PermissionError("AuditLog records are append-only and cannot be bulk-updated.")

    def bulk_create(
        self,
        objs,
        batch_size=None,
        ignore_conflicts=False,
        update_conflicts=False,
        update_fields=None,
        unique_fields=None,
    ):
        """Allow append-only bulk inserts while blocking update_conflicts (positional or keyword)."""
        if update_conflicts:
            raise PermissionError("AuditLog records are append-only and cannot be updated on conflict.")
        return super().bulk_create(
            objs,
            batch_size=batch_size,
            ignore_conflicts=ignore_conflicts,
            update_conflicts=update_conflicts,
            update_fields=update_fields,
            unique_fields=unique_fields,
        )


class AuditLogManager(models.Manager):
    """Manager returning append-only AuditLogQuerySet."""

    def get_queryset(self):
        return AuditLogQuerySet(self.model, using=self._db)

    def bulk_update(self, objs, fields, batch_size=None):
        raise PermissionError("AuditLog records are append-only and cannot be bulk-updated.")

    def bulk_create(
        self,
        objs,
        batch_size=None,
        ignore_conflicts=False,
        update_conflicts=False,
        update_fields=None,
        unique_fields=None,
    ):
        """Delegate bulk inserts to AuditLogQuerySet so conflict-update checks apply uniformly."""
        return self.get_queryset().bulk_create(
            objs,
            batch_size=batch_size,
            ignore_conflicts=ignore_conflicts,
            update_conflicts=update_conflicts,
            update_fields=update_fields,
            unique_fields=unique_fields,
        )


class AuditLog(models.Model):
    """
    Append-only audit log for business and security events.

    ORM guards reject updates and deletes, SQLite triggers (migration 0002) block
    raw DELETE and raw UPDATE except Django's on_delete=SET_NULL user_id -> NULL
    transition, and non-SQLite backends require equivalent DB triggers/privileges.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=32)
    entity_type = models.CharField(max_length=128)
    entity_id = models.CharField(max_length=64)
    old_value = models.JSONField(null=True, blank=True)
    new_value = models.JSONField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = AuditLogManager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["entity_type", "entity_id"]),
            models.Index(fields=["action"]),
            models.Index(fields=["created_at"]),
        ]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise PermissionError("AuditLog records are append-only and cannot be modified.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("AuditLog records are append-only and cannot be deleted.")

    def __str__(self):
        return f"{self.action} {self.entity_type}:{self.entity_id}"
