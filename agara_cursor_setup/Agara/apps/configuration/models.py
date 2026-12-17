from django.db import models

from apps.core.models import TimeStampedModel

COMPANY_SETTINGS_PK = 1


class CompanySettings(TimeStampedModel):
    """
    Singleton company/application settings for Agara Architect.

    Agara has one organization and one Admin. This model stores a single
    configuration record enforced via a fixed primary key.
    """

    name = models.CharField(max_length=255)
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=32, blank=True, default="")

    class Meta:
        verbose_name = "Company settings"
        verbose_name_plural = "Company settings"

    def save(self, *args, **kwargs):
        self.pk = COMPANY_SETTINGS_PK

        if self._state.adding:
            existing = CompanySettings.objects.filter(pk=COMPANY_SETTINGS_PK).first()
            if existing is not None:
                existing.name = self.name
                existing.email = self.email
                existing.phone = self.phone
                existing.save(update_fields=["name", "email", "phone", "updated_at"])
                self.created_at = existing.created_at
                self.updated_at = existing.updated_at
                self._state.adding = False
                return

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name or "Company settings"
