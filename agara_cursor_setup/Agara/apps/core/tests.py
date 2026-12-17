from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from apps.accounts.models import User
from apps.boq.models import BOQ, BOQItem
from apps.calendar.models import CalendarEvent, ProjectMilestone
from apps.clients.models import Client
from apps.configuration.models import CompanySettings
from apps.core.seed.mappings import SEED_MARKER_CLIENT_NAME
from apps.core.seed.loaders import is_demo_data_loaded
from apps.designs.models import Design
from apps.documents.models import Document
from apps.materials.models import Material
from apps.projects.models import Expense, Invoice, Payment, Project
from apps.quotations.models import Quotation, QuotationVersion


class SeedDemoDataCommandTestCase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@seed.test",
            password="test-admin-password-not-in-source",
            role="founder",
        )

    def test_seed_command_loads_demo_data(self):
        out = StringIO()
        call_command("seed_demo_data", stdout=out)

        self.assertTrue(is_demo_data_loaded())
        self.assertEqual(Client.objects.count(), 6)
        self.assertEqual(Project.objects.count(), 9)
        self.assertEqual(BOQ.objects.count(), 3)
        self.assertGreater(BOQItem.objects.count(), 0)
        self.assertEqual(CalendarEvent.objects.count(), 26)
        self.assertEqual(ProjectMilestone.objects.count(), 13)
        self.assertEqual(Quotation.objects.count(), 3)
        self.assertEqual(QuotationVersion.objects.count(), 6)
        self.assertEqual(Invoice.objects.count(), 5)
        self.assertEqual(Payment.objects.count(), 2)
        self.assertEqual(Expense.objects.count(), 27)
        self.assertEqual(Design.objects.count(), 8)
        self.assertEqual(Document.objects.count(), 8)
        self.assertTrue(
            Client.objects.filter(name=SEED_MARKER_CLIENT_NAME).exists()
        )

        settings = CompanySettings.objects.get(pk=1)
        self.assertEqual(settings.name, "Agara Associates")

        project = Project.objects.get(name="Skyline Villa")
        self.assertIsNotNone(project.construction_metadata)
        self.assertEqual(project.construction_metadata.get("seed_mock_id"), "proj-skyline-villa")
        self.assertEqual(len(project.construction_metadata.get("risks", [])), 2)
        self.assertEqual(project.construction_metadata.get("healthScore"), 82)
        self.assertEqual(project.construction_metadata.get("budget"), 8500000)

    def test_seed_command_is_idempotent_without_force(self):
        call_command("seed_demo_data", stdout=StringIO())
        client_count = Client.objects.count()

        out = StringIO()
        call_command("seed_demo_data", stdout=out)

        self.assertEqual(Client.objects.count(), client_count)
        self.assertIn("already loaded", out.getvalue())

    def test_seed_command_force_reloads(self):
        call_command("seed_demo_data", stdout=StringIO())
        call_command("seed_demo_data", "--force", stdout=StringIO())

        self.assertEqual(Client.objects.count(), 6)
        self.assertEqual(Project.objects.count(), 9)

    def test_seed_command_clear_removes_business_data(self):
        call_command("seed_demo_data", stdout=StringIO())
        call_command("seed_demo_data", "--clear", stdout=StringIO())

        self.assertEqual(Client.objects.count(), 0)
        self.assertEqual(Project.objects.count(), 0)
        self.assertFalse(is_demo_data_loaded())
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())

    def test_seed_command_skip_materials(self):
        call_command("seed_demo_data", "--skip-materials", stdout=StringIO())
        self.assertTrue(is_demo_data_loaded())
        self.assertLess(Material.objects.count(), 20)
