from django.core.management.base import BaseCommand, CommandError

from apps.core.seed.loaders import (
    clear_demo_data,
    get_or_create_admin_user,
    is_demo_data_loaded,
    seed_demo_data,
)


class Command(BaseCommand):
    help = (
        "Load frontend mock data from seed_data/ JSON fixtures into SQLite. "
        "Idempotent via SEED_MARKER_CLIENT_NAME unless --force is used."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Clear existing demo data and reload fixtures.",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Remove demo business data without reloading fixtures.",
        )
        parser.add_argument(
            "--skip-materials",
            action="store_true",
            help="Skip import_material_library step.",
        )

    def handle(self, *args, **options):
        if options["clear"]:
            clear_demo_data()
            self.stdout.write(self.style.SUCCESS("Demo business data cleared."))
            if not options["force"]:
                return

        if options["force"]:
            clear_demo_data()
            self.stdout.write(self.style.WARNING("Existing demo data cleared before reload."))
        elif is_demo_data_loaded():
            self.stdout.write(
                self.style.NOTICE(
                    "Demo data already loaded. Performing idempotent sync and enrichment..."
                )
            )

        user = get_or_create_admin_user()
        try:
            stats = seed_demo_data(
                user=user,
                skip_materials=options["skip_materials"],
                stdout=self.stdout,
            )
        except KeyError as exc:
            raise CommandError(f"Seed fixture mapping error: missing key {exc}") from exc
        except FileNotFoundError as exc:
            raise CommandError(f"Seed fixture file not found: {exc}") from exc

        self.stdout.write(self.style.SUCCESS("Demo data seeded successfully."))
        for key, value in stats.items():
            self.stdout.write(f"{key}: {value}")
