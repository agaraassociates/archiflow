from decimal import Decimal, ROUND_HALF_UP

from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import SoftDeleteModel, TimeStampedModel
from apps.materials.models import Material
from apps.projects.models import Project


class ActiveBoqManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class BOQ(TimeStampedModel, SoftDeleteModel):
    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="boqs",
    )

    objects = ActiveBoqManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "is_deleted"]),
        ]
        verbose_name = "BOQ"
        verbose_name_plural = "BOQs"

    def __str__(self):
        return f"BOQ #{self.pk} — {self.project.name}"


class ActiveBoqFloorAreaManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class BOQFloorArea(TimeStampedModel, SoftDeleteModel):
    boq = models.ForeignKey(
        BOQ,
        on_delete=models.PROTECT,
        related_name="floor_areas",
    )
    name = models.CharField(max_length=255)

    objects = ActiveBoqFloorAreaManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["boq", "is_deleted"]),
        ]
        verbose_name = "BOQ floor/area"
        verbose_name_plural = "BOQ floors/areas"

    def __str__(self):
        return self.name


class ActiveBoqCategoryManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class BOQCategory(TimeStampedModel, SoftDeleteModel):
    floor_area = models.ForeignKey(
        BOQFloorArea,
        on_delete=models.PROTECT,
        related_name="categories",
    )
    name = models.CharField(max_length=255)

    objects = ActiveBoqCategoryManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["floor_area", "is_deleted"]),
        ]

    def __str__(self):
        return self.name


class ActiveBoqItemManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class BOQItem(TimeStampedModel, SoftDeleteModel):
    category = models.ForeignKey(
        BOQCategory,
        on_delete=models.PROTECT,
        related_name="items",
    )
    material = models.ForeignKey(
        Material,
        on_delete=models.PROTECT,
        related_name="boq_items",
    )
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

    objects = ActiveBoqItemManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["id"]
        indexes = [
            models.Index(fields=["category", "is_deleted"]),
            models.Index(fields=["material"]),
        ]

    def __str__(self):
        return f"{self.material.name} ({self.quantity} {self.unit})"


def calculate_boq_item_amount(quantity, rate):
    """Calculate BOQ item amount using Decimal arithmetic."""
    total = (Decimal(quantity) * Decimal(rate)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )
    return total
