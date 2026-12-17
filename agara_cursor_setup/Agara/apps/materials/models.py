from django.db import models

from apps.core.models import SoftDeleteModel, TimeStampedModel


class ActiveMaterialCategoryManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class MaterialCategory(TimeStampedModel, SoftDeleteModel):
    name = models.CharField(max_length=128, unique=True)

    objects = ActiveMaterialCategoryManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["is_deleted"])]

    def __str__(self):
        return self.name


class ActiveMaterialSubcategoryManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class MaterialSubcategory(TimeStampedModel, SoftDeleteModel):
    category = models.ForeignKey(
        MaterialCategory,
        on_delete=models.PROTECT,
        related_name="subcategories",
    )
    name = models.CharField(max_length=128)

    objects = ActiveMaterialSubcategoryManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["category", "name"],
                name="unique_material_subcategory_per_category",
            )
        ]
        indexes = [
            models.Index(fields=["category", "is_deleted"]),
        ]

    def __str__(self):
        return f"{self.category.name} / {self.name}"


class ActiveMaterialManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class Material(TimeStampedModel, SoftDeleteModel):
    subcategory = models.ForeignKey(
        MaterialSubcategory,
        on_delete=models.PROTECT,
        related_name="materials",
    )
    name = models.CharField(max_length=255)
    unit = models.CharField(max_length=32)
    rate = models.DecimalField(max_digits=12, decimal_places=2)
    supplier = models.TextField(blank=True, default="")

    objects = ActiveMaterialManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["name"]),
            models.Index(fields=["subcategory", "is_deleted"]),
            models.Index(fields=["is_deleted"]),
        ]

    def __str__(self):
        return self.name
