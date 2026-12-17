from django.conf import settings
from django.db import models

from apps.core.models import SoftDeleteModel, TimeStampedModel
from apps.designs.constants import DesignStatus, DesignType
from apps.projects.models import Project


class ActiveDesignManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class Design(TimeStampedModel, SoftDeleteModel):
    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="designs",
    )
    name = models.CharField(max_length=255)
    design_type = models.CharField(max_length=32, choices=DesignType.CHOICES)
    status = models.CharField(
        max_length=32,
        choices=DesignStatus.CHOICES,
        default=DesignStatus.DEFAULT,
    )
    version_label = models.CharField(max_length=64, blank=True, default="")

    cloudinary_public_id = models.CharField(max_length=255)
    secure_url = models.URLField(max_length=500)
    resource_type = models.CharField(max_length=32)
    original_filename = models.CharField(max_length=255)
    file_type = models.CharField(max_length=128)
    file_size = models.PositiveIntegerField()
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_designs",
    )
    uploaded_at = models.DateTimeField()

    objects = ActiveDesignManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["-uploaded_at"]
        indexes = [
            models.Index(fields=["project", "is_deleted"]),
            models.Index(fields=["design_type"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return self.name
