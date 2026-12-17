import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.materials.models import Material, MaterialCategory, MaterialSubcategory


def category_name_from_import(category_id):
    return category_id.replace("_", " ").strip().title()


def subcategory_name_from_import(item):
    return (item.get("excelSubcategory") or item.get("subcategoryId", "")).strip().title()


class Command(BaseCommand):
    help = "Import the material library JSON into MaterialCategory, MaterialSubcategory, and Material records."

    def add_arguments(self, parser):
        default_path = (
            Path(settings.BASE_DIR).parent
            / "frontend_code"
            / "src"
            / "lib"
            / "mock"
            / "material-library-imported.json"
        )
        parser.add_argument(
            "--file",
            default=str(default_path),
            help="Path to material-library-imported.json",
        )

    def handle(self, *args, **options):
        file_path = Path(options["file"])
        if not file_path.exists():
            raise CommandError(f"Import file not found: {file_path}")

        with file_path.open(encoding="utf-8") as handle:
            items = json.load(handle)

        if not isinstance(items, list):
            raise CommandError("Import file must contain a JSON array of material records.")

        stats = {
            "categories_created": 0,
            "categories_existing": 0,
            "subcategories_created": 0,
            "subcategories_existing": 0,
            "materials_created": 0,
            "materials_updated": 0,
            "materials_skipped": 0,
        }

        category_cache = {}
        subcategory_cache = {}

        with transaction.atomic():
            for item in items:
                category_id = item.get("categoryId")
                subcategory_id = item.get("subcategoryId")
                name = (item.get("name") or "").strip()
                unit = (item.get("unit") or "").strip()
                supplier = (item.get("supplier") or "").strip()

                if not category_id or not subcategory_id or not name or not unit:
                    stats["materials_skipped"] += 1
                    continue

                try:
                    rate = Decimal(str(item.get("currentPrice", "0")))
                except (InvalidOperation, TypeError):
                    stats["materials_skipped"] += 1
                    continue

                category_key = category_id.strip().lower()
                if category_key not in category_cache:
                    category_name = category_name_from_import(category_id)
                    category, created = MaterialCategory.all_objects.get_or_create(
                        name=category_name,
                        defaults={"is_deleted": False},
                    )
                    if created:
                        stats["categories_created"] += 1
                    else:
                        stats["categories_existing"] += 1
                    category_cache[category_key] = category
                category = category_cache[category_key]

                subcategory_key = (category_key, subcategory_id.strip().lower())
                if subcategory_key not in subcategory_cache:
                    subcategory_name = subcategory_name_from_import(item)
                    subcategory, created = MaterialSubcategory.all_objects.get_or_create(
                        category=category,
                        name=subcategory_name,
                        defaults={"is_deleted": False},
                    )
                    if created:
                        stats["subcategories_created"] += 1
                    else:
                        stats["subcategories_existing"] += 1
                    subcategory_cache[subcategory_key] = subcategory
                subcategory = subcategory_cache[subcategory_key]

                material_qs = Material.all_objects.filter(
                    subcategory=subcategory,
                    name__iexact=name,
                    supplier=supplier,
                )
                if material_qs.exists():
                    material = material_qs.first()
                    changed = False
                    if material.unit != unit:
                        material.unit = unit
                        changed = True
                    if material.rate != rate:
                        material.rate = rate
                        changed = True
                    if material.is_deleted:
                        material.is_deleted = False
                        material.deleted_at = None
                        material.deleted_by = None
                        changed = True
                    if changed:
                        material.save()
                        stats["materials_updated"] += 1
                    else:
                        stats["materials_skipped"] += 1
                    continue

                Material.objects.create(
                    subcategory=subcategory,
                    name=name,
                    unit=unit,
                    rate=rate,
                    supplier=supplier,
                )
                stats["materials_created"] += 1

        self.stdout.write(self.style.SUCCESS("Material library import completed."))
        for key, value in stats.items():
            self.stdout.write(f"{key}: {value}")
