from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.boq.models import BOQItem
from apps.core.models import SoftDeleteModel, TimeStampedModel
from apps.projects.models import Project
from apps.quotations.constants import LineItemSource, QuotationStatus


class ActiveQuotationManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class Quotation(TimeStampedModel, SoftDeleteModel):
    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="quotations",
    )
    title = models.CharField(max_length=255)
    status = models.CharField(
        max_length=32,
        choices=QuotationStatus.CHOICES,
        default=QuotationStatus.DEFAULT,
    )
    tax_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
    )
    valid_until = models.DateField(null=True, blank=True)

    objects = ActiveQuotationManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "is_deleted"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return self.title


class QuotationVersion(TimeStampedModel):
    quotation = models.ForeignKey(
        Quotation,
        on_delete=models.PROTECT,
        related_name="versions",
    )
    version_number = models.PositiveIntegerField()
    revision_notes = models.CharField(max_length=255, blank=True, default="")
    discount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    grand_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    is_current = models.BooleanField(default=True)
    is_superseded = models.BooleanField(default=False)
    is_frozen = models.BooleanField(default=False)
    pdf_cloudinary_public_id = models.CharField(max_length=255, blank=True, default="")
    pdf_secure_url = models.URLField(max_length=500, blank=True, default="")
    pdf_resource_type = models.CharField(max_length=32, blank=True, default="")

    class Meta:
        ordering = ["quotation_id", "version_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["quotation", "version_number"],
                name="unique_quotation_version_number",
            ),
        ]
        indexes = [
            models.Index(fields=["quotation", "is_current"]),
            models.Index(fields=["quotation", "is_superseded"]),
        ]

    def __str__(self):
        return f"{self.quotation.title} v{self.version_number}"


class QuotationLineItem(TimeStampedModel):
    version = models.ForeignKey(
        QuotationVersion,
        on_delete=models.PROTECT,
        related_name="line_items",
    )
    source = models.CharField(max_length=16, choices=LineItemSource.CHOICES)
    boq_item = models.ForeignKey(
        BOQItem,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="quotation_line_items",
    )
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    unit = models.CharField(max_length=32)
    rate = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        ordering = ["id"]
        indexes = [
            models.Index(fields=["version"]),
            models.Index(fields=["boq_item"]),
        ]

    def __str__(self):
        return self.description
