from django.conf import settings
from django.db import models

from apps.clients.constants import CommunicationType
from apps.core.models import SoftDeleteModel, TimeStampedModel


class ActiveClientManager(models.Manager):
    """Return only non-deleted clients for normal business queries."""

    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class Client(TimeStampedModel, SoftDeleteModel):
    """
    Business client record for Agara Architect.

    Field set aligned with the prototype reference data and domain requirements.
    Aggregates such as project counts belong in selectors, not on this model.
    """

    name = models.CharField(max_length=255)
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=32, blank=True, default="")
    company = models.CharField(max_length=255, blank=True, default="")
    gstin = models.CharField(max_length=15, blank=True, default="")
    city = models.CharField(max_length=128, blank=True, default="")
    type = models.CharField(max_length=64, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    objects = ActiveClientManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["name"]),
            models.Index(fields=["email"]),
            models.Index(fields=["is_deleted"]),
        ]

    def __str__(self):
        return self.name


class ActiveCommunicationManager(models.Manager):
    """Return only non-deleted communications for normal business queries."""

    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class ClientCommunication(TimeStampedModel, SoftDeleteModel):
    """
    CRM Client Communication log for interaction history (meetings, calls, WhatsApp, email).
    Client-level record, distinct from project-level queries and activities.
    """

    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name="communications",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="client_communications",
    )
    type = models.CharField(
        max_length=32,
        choices=CommunicationType.CHOICES,
    )
    subject = models.CharField(max_length=255)
    summary = models.TextField()
    communication_date = models.DateField()

    objects = ActiveCommunicationManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["-communication_date", "-created_at", "-id"]
        indexes = [
            models.Index(fields=["client", "-communication_date"]),
            models.Index(fields=["type"]),
            models.Index(fields=["is_deleted"]),
        ]

    def __str__(self):
        return f"{self.type.title()}: {self.subject} ({self.client.name})"

