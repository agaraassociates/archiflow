# Generated for two-Founder architecture with slot constraints

from django.db import migrations, models


def populate_founder_slots(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    # Slot 1 for Agara Associates
    User.objects.filter(email__iexact="agaraassociates@gmail.com").update(founder_slot=1)
    # Slot 2 for Rohit Sharma
    User.objects.filter(email__iexact="rohitsharma45@gmail.com").update(founder_slot=2)

    # Any remaining founder accounts in test suites or local databases
    assigned_slots = set(User.objects.filter(founder_slot__isnull=False).values_list("founder_slot", flat=True))
    unassigned_founders = User.objects.filter(role="founder", founder_slot__isnull=True).order_by("id")
    for founder in unassigned_founders:
        for slot in (1, 2):
            if slot not in assigned_slots:
                founder.founder_slot = slot
                founder.save(update_fields=["founder_slot"])
                assigned_slots.add(slot)
                break

    # Ensure non-founders have founder_slot=None
    User.objects.exclude(role="founder").update(founder_slot=None)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0004_user_unique_client_user_account"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="founder_slot",
            field=models.PositiveSmallIntegerField(
                blank=True,
                choices=[(1, "Founder Slot 1"), (2, "Founder Slot 2")],
                help_text="Slot designation for two equal Founders (Slot 1 or Slot 2).",
                null=True,
            ),
        ),
        migrations.RunPython(populate_founder_slots, reverse_code=migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.CheckConstraint(
                check=models.Q(founder_slot__in=[1, 2]) | models.Q(founder_slot__isnull=True),
                name="valid_founder_slot_range",
            ),
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.UniqueConstraint(
                condition=models.Q(founder_slot__isnull=False),
                fields=["founder_slot"],
                name="unique_founder_slot_occupancy",
            ),
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.CheckConstraint(
                check=(
                    (models.Q(role="founder") & models.Q(founder_slot__isnull=False))
                    | (~models.Q(role="founder") & models.Q(founder_slot__isnull=True))
                ),
                name="founder_role_slot_consistency",
            ),
        ),
    ]
