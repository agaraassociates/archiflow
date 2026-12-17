from django.contrib.auth.models import AbstractUser
from django.db import models

from apps.accounts.managers import UserManager


class UserRole(models.TextChoices):
    FOUNDER = "founder", "Founder"
    CO_FOUNDER = "co_founder", "Co-Founder"  # Deprecated legacy role
    ADMIN = "admin", "Admin"
    CLIENT = "client", "Client"


class FounderSlot(models.IntegerChoices):
    SLOT_1 = 1, "Founder Slot 1"
    SLOT_2 = 2, "Founder Slot 2"


class User(AbstractUser):
    """
    User for Agara Architect / ArchiFlow.

    Login identifier: email + password.
    Supports application roles: FOUNDER, ADMIN, CLIENT (and legacy CO_FOUNDER).
    """

    username = None
    email = models.EmailField(unique=True)

    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.ADMIN,
    )
    founder_slot = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        choices=FounderSlot.choices,
        help_text="Slot designation for two equal Founders (Slot 1 or Slot 2).",
    )
    restrictions = models.JSONField(
        default=dict,
        blank=True,
    )
    client = models.ForeignKey(
        "clients.Client",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="users",
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        constraints = [
            models.UniqueConstraint(
                fields=["client"],
                condition=models.Q(role=UserRole.CLIENT, client__isnull=False),
                name="unique_client_user_account",
            ),
            models.CheckConstraint(
                check=models.Q(founder_slot__in=[1, 2]) | models.Q(founder_slot__isnull=True),
                name="valid_founder_slot_range",
            ),
            models.UniqueConstraint(
                fields=["founder_slot"],
                condition=models.Q(founder_slot__isnull=False),
                name="unique_founder_slot_occupancy",
            ),
            models.CheckConstraint(
                check=(
                    (models.Q(role=UserRole.FOUNDER) & models.Q(founder_slot__isnull=False))
                    | (~models.Q(role=UserRole.FOUNDER) & models.Q(founder_slot__isnull=True))
                ),
                name="founder_role_slot_consistency",
            ),
        ]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email
