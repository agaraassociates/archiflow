from django.conf import settings
from django.db import models

from apps.clients.models import Client
from apps.core.models import SoftDeleteModel, TimeStampedModel
from apps.documents.constants import DeliveryType, DocumentStatus, DocumentType
from apps.projects.models import Project


class ActiveDocumentManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class Document(TimeStampedModel, SoftDeleteModel):
    client = models.ForeignKey(
        Client,
        on_delete=models.PROTECT,
        related_name="documents",
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="documents",
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=255)
    document_type = models.CharField(max_length=32, choices=DocumentType.CHOICES)
    status = models.CharField(
        max_length=32,
        choices=DocumentStatus.CHOICES,
        default=DocumentStatus.DEFAULT,
    )
    is_internal = models.BooleanField(
        default=True,
        db_index=True,
    )
    delivery_type = models.CharField(
        max_length=32,
        choices=DeliveryType.CHOICES,
        default=DeliveryType.UPLOAD,
        db_index=True,
    )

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
        related_name="uploaded_documents",
    )
    uploaded_at = models.DateTimeField()

    objects = ActiveDocumentManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["-uploaded_at"]
        indexes = [
            models.Index(fields=["client", "is_deleted"]),
            models.Index(fields=["project", "is_deleted"]),
            models.Index(fields=["document_type"]),
            models.Index(fields=["status"]),
            models.Index(fields=["client", "is_internal", "is_deleted"]),
        ]

    def __str__(self):
        return self.name
