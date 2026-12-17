import os

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User


class Command(BaseCommand):
    help = (
        "Create the Admin user from ADMIN_EMAIL and ADMIN_PASSWORD environment variables. "
        "No public signup endpoint is provided."
    )

    def handle(self, *args, **options):
        email = os.environ.get("ADMIN_EMAIL")
        password = os.environ.get("ADMIN_PASSWORD")

        if not email or not password:
            raise CommandError(
                "Set ADMIN_EMAIL and ADMIN_PASSWORD environment variables before running this command."
            )

        if User.objects.filter(email=email).exists():
            self.stdout.write(self.style.WARNING(f"Admin user already exists for {email}."))
            return

        User.objects.create_superuser(email=email, password=password)
        self.stdout.write(self.style.SUCCESS(f"Admin user created for {email}."))
