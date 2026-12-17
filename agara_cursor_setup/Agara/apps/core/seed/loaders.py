import json
import os
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime, parse_time

from apps.accounts.models import User
from apps.boq.models import BOQ, BOQCategory, BOQFloorArea, BOQItem
from apps.boq.services import create_boq, create_boq_item, create_category, create_floor_area
from apps.calendar.constants import CalendarEventType
from apps.calendar.models import CalendarEvent, ProjectMilestone
from apps.calendar.services import create_calendar_event, create_project_milestone
from apps.clients.models import Client
from apps.clients.services import create_client
from apps.configuration.services import update_company_settings
from apps.core.seed.mappings import (
    DESIGN_STATUS_MAP,
    DESIGN_TYPE_MAP,
    DOCUMENT_TYPE_MAP,
    INVOICE_STATUS_MAP,
    MILESTONE_STATUS_MAP,
    PROJECT_STATUS_MAP,
    QUOTATION_STATUS_MAP,
    SEED_MARKER_CLIENT_NAME,
)
from apps.designs.models import Design
from apps.documents.constants import DocumentStatus
from apps.documents.models import Document
from apps.materials.models import Material, MaterialCategory, MaterialSubcategory
from apps.projects.models import Expense, Invoice, Payment, Project
from apps.projects.services import create_expense, create_invoice, create_payment, create_project
from apps.quotations.models import Quotation, QuotationLineItem, QuotationVersion
from apps.quotations.services import (
    add_manual_line_item,
    create_quotation,
    create_quotation_version,
    freeze_quotation_version,
    update_quotation_status,
)

SEED_DATA_DIR = Path(settings.BASE_DIR) / "seed_data"
SEED_MATERIAL_CATEGORY = "Seed Materials"
SEED_MATERIAL_SUBCATEGORY = "BOQ Items"
BOQ_CATEGORY_NAME = "General"
DEFAULT_SEED_ADMIN_EMAIL = "admin@agara.local"
DEFAULT_SEED_ADMIN_PASSWORD = "agara-demo-admin"


def seed_data_path(filename):
    return SEED_DATA_DIR / filename


def load_json(filename):
    path = seed_data_path(filename)
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def is_demo_data_loaded():
    return Client.objects.filter(name=SEED_MARKER_CLIENT_NAME).exists()


def get_or_create_admin_user():
    founder = User.objects.filter(role="founder", is_active=True).order_by("founder_slot", "id").first()
    if founder:
        return founder

    from apps.core.permissions import CANONICAL_PERMISSIONS
    seed_perms = {k: True for k in CANONICAL_PERMISSIONS}

    user = User.objects.filter(is_superuser=True, is_active=True).order_by("id").first()
    if user:
        if user.role == "admin" and not user.restrictions:
            user.restrictions = seed_perms
            user.save(update_fields=["restrictions"])
        return user

    email = os.environ.get("ADMIN_EMAIL", DEFAULT_SEED_ADMIN_EMAIL)
    password = os.environ.get("ADMIN_PASSWORD", DEFAULT_SEED_ADMIN_PASSWORD)
    return User.objects.create_superuser(email=email, password=password, restrictions=seed_perms)


def clear_demo_data():
    with transaction.atomic():
        QuotationLineItem.objects.all().delete()
        QuotationVersion.objects.all().delete()
        Quotation.objects.all().delete()
        Payment.objects.all().delete()
        Invoice.objects.all().delete()
        Expense.objects.all().delete()
        Design.objects.all().delete()
        Document.objects.all().delete()
        BOQItem.objects.all().delete()
        BOQCategory.objects.all().delete()
        BOQFloorArea.objects.all().delete()
        BOQ.objects.all().delete()
        ProjectMilestone.objects.all().delete()
        CalendarEvent.objects.all().delete()
        Project.objects.all().delete()
        Client.objects.all().delete()


def _parse_decimal(value, default="0"):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError):
        return Decimal(default)


def _parse_seed_datetime(date_value):
    parsed = parse_datetime(f"{date_value}T12:00:00")
    if parsed is None:
        return timezone.now()
    if timezone.is_naive(parsed):
        return timezone.make_aware(parsed)
    return parsed


def _get_seed_material_subcategory():
    category, _ = MaterialCategory.all_objects.get_or_create(
        name=SEED_MATERIAL_CATEGORY,
        defaults={"is_deleted": False},
    )
    subcategory, _ = MaterialSubcategory.all_objects.get_or_create(
        category=category,
        name=SEED_MATERIAL_SUBCATEGORY,
        defaults={"is_deleted": False},
    )
    return subcategory


def _get_or_create_seed_material(*, name, unit, rate):
    subcategory = _get_seed_material_subcategory()
    material = Material.all_objects.filter(
        subcategory=subcategory,
        name__iexact=name.strip(),
    ).first()
    if material:
        if material.is_deleted:
            material.is_deleted = False
            material.deleted_at = None
            material.deleted_by = None
        if material.unit != unit or material.rate != rate:
            material.unit = unit
            material.rate = rate
            material.save()
        return material

    return Material.objects.create(
        subcategory=subcategory,
        name=name.strip(),
        unit=unit.strip(),
        rate=rate,
        supplier="Seed",
    )


def _seed_company_settings(*, user):
    payload = load_json("company_settings.json")
    update_company_settings(user=user, validated_data=payload, request=None)


def _seed_clients(*, user):
    clients_by_mock_id = {}
    for row in load_json("clients.json"):
        client = Client.all_objects.filter(name=row["name"].strip()).first()
        if client:
            if client.is_deleted:
                client.is_deleted = False
                client.deleted_at = None
                client.deleted_by = None
            client.email = row.get("email", "")
            client.phone = row.get("phone", "")
            client.company = row.get("company", "")
            client.gstin = row.get("gstin", "")
            client.city = row.get("city", "")
            client.type = row.get("type", "")
            client.notes = row.get("notes", "")
            client.save()
        else:
            client = create_client(
                user=user,
                validated_data={
                    "name": row["name"],
                    "email": row.get("email", ""),
                    "phone": row.get("phone", ""),
                    "company": row.get("company", ""),
                    "gstin": row.get("gstin", ""),
                    "city": row.get("city", ""),
                    "type": row.get("type", ""),
                    "notes": row.get("notes", ""),
                },
                request=None,
            )
        clients_by_mock_id[row["mock_id"]] = client
    return clients_by_mock_id


def _seed_projects(*, user, clients_by_mock_id):
    risks_by_project = {}
    for risk in load_json("risks.json"):
        risks_by_project.setdefault(risk["project_mock_id"], []).append(
            {
                "type": risk["type"],
                "severity": risk["severity"],
                "description": risk["description"],
            }
        )

    projects_by_mock_id = {}
    for row in load_json("projects.json"):
        client = clients_by_mock_id[row["client_mock_id"]]
        metadata = dict(row.get("metadata") or {})
        metadata["seed_mock_id"] = row["mock_id"]
        project_risks = risks_by_project.get(row["mock_id"], [])
        if project_risks:
            metadata["risks"] = project_risks

        project = Project.all_objects.filter(name=row["name"].strip(), client=client).first()
        if not project:
            project = Project.all_objects.filter(name=row["name"].strip()).first()

        if project:
            if project.is_deleted:
                project.is_deleted = False
                project.deleted_at = None
                project.deleted_by = None
            project.client = client
            project.type = row.get("type", "")
            project.status = PROJECT_STATUS_MAP[row["frontend_status"]],
            if isinstance(project.status, tuple):
                project.status = project.status[0]
            project.progress_percent = row.get("progress_percent")
            existing_meta = dict(project.construction_metadata or {})
            existing_meta.update(metadata)
            project.construction_metadata = existing_meta
            project.save()
        else:
            project = create_project(
                user=user,
                validated_data={
                    "client": client,
                    "name": row["name"],
                    "type": row.get("type", ""),
                    "status": PROJECT_STATUS_MAP[row["frontend_status"]],
                    "progress_percent": row.get("progress_percent"),
                    "construction_metadata": metadata,
                },
                request=None,
            )
        projects_by_mock_id[row["mock_id"]] = project
    return projects_by_mock_id


def _seed_material_library(*, stdout=None):
    import_file = (
        Path(settings.BASE_DIR).parent
        / "frontend_code"
        / "src"
        / "lib"
        / "mock"
        / "material-library-imported.json"
    )
    if not import_file.exists():
        return False

    call_command("import_material_library", file=str(import_file), stdout=stdout)
    return True


def _seed_boqs(*, user, projects_by_mock_id):
    boq_count = 0
    item_count = 0
    floor_cache = {}
    category_cache = {}

    for row in load_json("boqs.json"):
        project = projects_by_mock_id[row["project_mock_id"]]
        boq = BOQ.all_objects.filter(project=project, is_deleted=False).first()
        if not boq:
            boq = create_boq(user=user, project=project, request=None)
        boq_count += 1

        for item_row in row.get("items", []):
            room = item_row["room"].strip()
            floor_key = (boq.pk, room)
            if floor_key not in floor_cache:
                floor_area = BOQFloorArea.all_objects.filter(boq=boq, name=room, is_deleted=False).first()
                if not floor_area:
                    floor_area = create_floor_area(
                        user=user,
                        boq=boq,
                        name=room,
                        request=None,
                    )
                floor_cache[floor_key] = floor_area
            floor_area = floor_cache[floor_key]

            category_key = floor_area.pk
            if category_key not in category_cache:
                category = BOQCategory.all_objects.filter(floor_area=floor_area, name=BOQ_CATEGORY_NAME, is_deleted=False).first()
                if not category:
                    category = create_category(
                        user=user,
                        floor_area=floor_area,
                        name=BOQ_CATEGORY_NAME,
                        request=None,
                    )
                category_cache[category_key] = category
            category = category_cache[category_key]

            material = _get_or_create_seed_material(
                name=item_row["item"],
                unit=item_row["unit"],
                rate=_parse_decimal(item_row["rate"]),
            )
            boq_item = BOQItem.all_objects.filter(category=category, material=material, is_deleted=False).first()
            if not boq_item:
                create_boq_item(
                    user=user,
                    category=category,
                    material=material,
                    quantity=_parse_decimal(item_row["quantity"]),
                    unit=item_row["unit"],
                    rate=_parse_decimal(item_row["rate"]),
                    request=None,
                )
            else:
                qty = _parse_decimal(item_row["quantity"])
                rate = _parse_decimal(item_row["rate"])
                if boq_item.quantity != qty or boq_item.rate != rate:
                    boq_item.quantity = qty
                    boq_item.rate = rate
                    boq_item.save()
            item_count += 1

    return {"boqs": boq_count, "boq_items": item_count}


def _event_end_time(start_time):
    if not start_time:
        return None
    end_dt = datetime.combine(datetime.today(), start_time) + timedelta(hours=1)
    return end_dt.time()


def _create_calendar_event_row(*, user, projects_by_mock_id, row):
    project = projects_by_mock_id[row["project_mock_id"]]
    start_time = parse_time(row["start_time"]) if row.get("start_time") else None
    event_type = row.get("event_type", CalendarEventType.SITE_VISIT)
    event_date = parse_date(row["event_date"])
    title = row["title"].strip()

    event = CalendarEvent.all_objects.filter(
        project=project,
        event_date=event_date,
        title=title,
        is_deleted=False,
    ).first()

    if event:
        event.event_type = event_type
        event.start_time = start_time
        event.end_time = _event_end_time(start_time)
        event.location = row.get("location", "")
        event.description = row.get("description", "")
        event.save()
        return event

    return create_calendar_event(
        user=user,
        validated_data={
            "project": project,
            "event_type": event_type,
            "title": title,
            "event_date": event_date,
            "start_time": start_time,
            "end_time": _event_end_time(start_time),
            "location": row.get("location", ""),
            "description": row.get("description", ""),
        },
        request=None,
    )


def _seed_site_visits(*, user, projects_by_mock_id):
    count = 0
    for row in load_json("site_visits.json"):
        _create_calendar_event_row(user=user, projects_by_mock_id=projects_by_mock_id, row=row)
        count += 1
    return count


def _seed_calendar_events(*, user, projects_by_mock_id):
    count = 0
    for row in load_json("calendar_events.json"):
        _create_calendar_event_row(user=user, projects_by_mock_id=projects_by_mock_id, row=row)
        count += 1
    return count


def _seed_milestones(*, user, projects_by_mock_id):
    count = 0
    for row in load_json("milestones.json"):
        project = projects_by_mock_id[row["project_mock_id"]]
        title = row["title"].strip()
        milestone_date = parse_date(row["milestone_date"])
        status = MILESTONE_STATUS_MAP[row["frontend_status"]]

        cal_event = CalendarEvent.all_objects.filter(
            project=project,
            event_type=CalendarEventType.MILESTONE,
            title=title,
            is_deleted=False,
        ).first()

        if not cal_event:
            cal_event = create_calendar_event(
                user=user,
                validated_data={
                    "project": project,
                    "event_type": CalendarEventType.MILESTONE,
                    "title": title,
                    "event_date": milestone_date,
                    "start_time": None,
                    "end_time": None,
                    "location": "",
                    "description": f"Milestone: {title}",
                },
                request=None,
            )

        milestone = ProjectMilestone.all_objects.filter(
            project=project,
            title=title,
            is_deleted=False,
        ).first()

        if milestone:
            if (
                milestone.calendar_event_id != cal_event.id
                or milestone.status != status
                or milestone.milestone_date != milestone_date
            ):
                milestone.calendar_event = cal_event
                milestone.status = status
                milestone.milestone_date = milestone_date
                milestone.save()
        else:
            create_project_milestone(
                user=user,
                validated_data={
                    "project": project,
                    "title": title,
                    "milestone_date": milestone_date,
                    "status": status,
                    "calendar_event": cal_event,
                },
                request=None,
            )
        count += 1

    # Safety check: Ensure any other existing milestones have a linked CalendarEvent
    unlinked_milestones = ProjectMilestone.all_objects.filter(
        calendar_event__isnull=True,
        is_deleted=False,
    )
    for ms in unlinked_milestones:
        cal_event = CalendarEvent.all_objects.filter(
            project=ms.project,
            event_type=CalendarEventType.MILESTONE,
            title=ms.title,
            is_deleted=False,
        ).first()
        if not cal_event:
            cal_event = create_calendar_event(
                user=user,
                validated_data={
                    "project": ms.project,
                    "event_type": CalendarEventType.MILESTONE,
                    "title": ms.title,
                    "event_date": ms.milestone_date,
                    "start_time": None,
                    "end_time": None,
                    "location": "",
                    "description": f"Milestone: {ms.title}",
                },
                request=None,
            )
        ms.calendar_event = cal_event
        ms.save()

    return count


def _add_quotation_line_items(*, user, version, line_items):
    for line in line_items:
        add_manual_line_item(
            user=user,
            version=version,
            description=line["description"],
            quantity=Decimal("1"),
            unit="lot",
            rate=_parse_decimal(line["amount"]),
            request=None,
        )


def _seed_quotations(*, user, projects_by_mock_id):
    count = 0
    for row in load_json("quotations.json"):
        project = projects_by_mock_id[row["project_mock_id"]]
        tax_rate = _parse_decimal(row.get("tax_rate", "0"))

        quotation = Quotation.all_objects.filter(
            project=project,
            title=row["title"],
            is_deleted=False,
        ).first()

        if not quotation:
            quotation = create_quotation(
                user=user,
                project=project,
                title=row["title"],
                tax_rate=tax_rate,
                request=None,
            )

            versions = row.get("versions") or []
            if versions:
                for index, version_row in enumerate(versions):
                    is_last = index == len(versions) - 1
                    version = create_quotation_version(
                        user=user,
                        quotation=quotation,
                        revision_notes=version_row.get("revision_notes", ""),
                        request=None,
                    )
                    if is_last:
                        _add_quotation_line_items(
                            user=user,
                            version=version,
                            line_items=row.get("line_items", []),
                        )
                    else:
                        add_manual_line_item(
                            user=user,
                            version=version,
                            description="Package estimate",
                            quantity=Decimal("1"),
                            unit="lot",
                            rate=_parse_decimal(version_row["amount"]),
                            request=None,
                        )
                    freeze_quotation_version(user=user, version=version, request=None)
            else:
                version = create_quotation_version(
                    user=user,
                    quotation=quotation,
                    revision_notes="Initial demo seed version",
                    request=None,
                )
                _add_quotation_line_items(
                    user=user,
                    version=version,
                    line_items=row.get("line_items", []),
                )
                freeze_quotation_version(user=user, version=version, request=None)

            target_status = QUOTATION_STATUS_MAP.get(row.get("frontend_status", "draft"))
            if target_status and target_status != quotation.status:
                update_quotation_status(
                    user=user,
                    quotation=quotation,
                    status=target_status,
                    request=None,
                )

        count += 1
    return count


def _seed_expenses(*, user, projects_by_mock_id):
    count = 0
    for row in load_json("expenses.json"):
        project = projects_by_mock_id[row["project_mock_id"]]
        amt = _parse_decimal(row["amount"])
        exp_date = parse_date(row["expense_date"])
        desc = row["description"].strip()

        expense = Expense.all_objects.filter(
            project=project,
            description=desc,
            amount=amt,
            expense_date=exp_date,
            is_deleted=False,
        ).first()

        if not expense:
            create_expense(
                user=user,
                project_id=project.pk,
                validated_data={
                    "category": row.get("category", ""),
                    "description": desc,
                    "amount": amt,
                    "expense_date": exp_date,
                    "notes": row.get("notes", ""),
                },
                request=None,
            )
        count += 1
    return count


def _seed_designs(*, user, projects_by_mock_id):
    count = 0
    for row in load_json("designs.json"):
        project = projects_by_mock_id[row["project_mock_id"]]
        uploaded_at = _parse_seed_datetime(row["updated_at"])

        design = Design.all_objects.filter(
            project=project,
            name=row["name"],
            is_deleted=False,
        ).first()

        if not design:
            Design.objects.create(
                project=project,
                name=row["name"],
                design_type=DESIGN_TYPE_MAP[row["frontend_type"]],
                status=DESIGN_STATUS_MAP[row["frontend_status"]],
                version_label=row.get("version", ""),
                cloudinary_public_id=f"seed/designs/{row['mock_id']}",
                secure_url=f"https://res.cloudinary.com/demo/image/upload/seed/{row['mock_id']}.svg",
                resource_type="image",
                original_filename=f"{row['mock_id']}.svg",
                file_type="image/svg+xml",
                file_size=1024,
                uploaded_by=user,
                uploaded_at=uploaded_at,
            )
        else:
            design.design_type = DESIGN_TYPE_MAP[row["frontend_type"]]
            design.status = DESIGN_STATUS_MAP[row["frontend_status"]]
            design.version_label = row.get("version", "")
            design.save()
        count += 1
    return count


def _seed_documents(*, user, projects_by_mock_id, clients_by_mock_id):
    count = 0
    for row in load_json("documents.json"):
        project = projects_by_mock_id[row["project_mock_id"]]
        client = clients_by_mock_id.get(row.get("client_mock_id")) or project.client
        uploaded_at = _parse_seed_datetime(row["updated_at"])

        document = Document.all_objects.filter(
            project=project,
            name=row["name"],
            is_deleted=False,
        ).first()

        if not document:
            Document.objects.create(
                client=client,
                project=project,
                name=row["name"],
                document_type=DOCUMENT_TYPE_MAP[row["frontend_type"]],
                status=DocumentStatus.DEFAULT,
                cloudinary_public_id=f"seed/documents/{row['mock_id']}",
                secure_url=f"https://res.cloudinary.com/demo/raw/upload/seed/{row['mock_id']}.pdf",
                resource_type="raw",
                original_filename=f"{row['mock_id']}.pdf",
                file_type="application/pdf",
                file_size=row.get("file_size", 1024),
                uploaded_by=user,
                uploaded_at=uploaded_at,
            )
        else:
            document.document_type = DOCUMENT_TYPE_MAP[row["frontend_type"]]
            document.file_size = row.get("file_size", document.file_size)
            document.save()
        count += 1
    return count


def _seed_invoices(*, user, projects_by_mock_id):
    invoice_count = 0
    payment_count = 0

    for row in load_json("invoices.json"):
        project = projects_by_mock_id[row["project_mock_id"]]
        frontend_status = row.get("frontend_status", "pending")

        invoice = Invoice.all_objects.filter(
            invoice_number=row["invoice_number"],
            is_deleted=False,
        ).first()

        if not invoice:
            invoice = create_invoice(
                user=user,
                project_id=project.pk,
                validated_data={
                    "invoice_number": row["invoice_number"],
                    "amount": _parse_decimal(row["amount"]),
                    "issued_date": parse_date(row["issued_date"]),
                    "due_date": parse_date(row["due_date"]),
                    "status": INVOICE_STATUS_MAP[frontend_status],
                },
                request=None,
            )
        invoice_count += 1

        if frontend_status == "paid":
            payment_date = parse_date(row.get("payment_date") or row["due_date"])
            payment = Payment.all_objects.filter(
                invoice=invoice,
                is_deleted=False,
            ).first()
            if not payment:
                create_payment(
                    user=user,
                    project_id=project.pk,
                    validated_data={
                        "invoice": invoice,
                        "amount": invoice.amount,
                        "payment_date": payment_date,
                        "reference": row["invoice_number"],
                    },
                    request=None,
                )
            payment_count += 1

    return {"invoices": invoice_count, "payments": payment_count}


def seed_demo_data(*, user, skip_materials=False, stdout=None):
    stats = {
        "clients": 0,
        "projects": 0,
        "boqs": 0,
        "boq_items": 0,
        "site_visits": 0,
        "calendar_events": 0,
        "milestones": 0,
        "quotations": 0,
        "quotation_versions": 0,
        "invoices": 0,
        "payments": 0,
        "expenses": 0,
        "designs": 0,
        "documents": 0,
        "material_library_imported": False,
    }

    with transaction.atomic():
        _seed_company_settings(user=user)

        clients_by_mock_id = _seed_clients(user=user)
        stats["clients"] = len(clients_by_mock_id)

        projects_by_mock_id = _seed_projects(user=user, clients_by_mock_id=clients_by_mock_id)
        stats["projects"] = len(projects_by_mock_id)

        if not skip_materials:
            stats["material_library_imported"] = _seed_material_library(stdout=stdout)

        boq_stats = _seed_boqs(user=user, projects_by_mock_id=projects_by_mock_id)
        stats["boqs"] = boq_stats["boqs"]
        stats["boq_items"] = boq_stats["boq_items"]

        stats["site_visits"] = _seed_site_visits(
            user=user,
            projects_by_mock_id=projects_by_mock_id,
        )
        stats["calendar_events"] = _seed_calendar_events(
            user=user,
            projects_by_mock_id=projects_by_mock_id,
        )
        stats["milestones"] = _seed_milestones(
            user=user,
            projects_by_mock_id=projects_by_mock_id,
        )
        stats["quotations"] = _seed_quotations(
            user=user,
            projects_by_mock_id=projects_by_mock_id,
        )
        stats["quotation_versions"] = QuotationVersion.objects.count()

        invoice_stats = _seed_invoices(user=user, projects_by_mock_id=projects_by_mock_id)
        stats["invoices"] = invoice_stats["invoices"]
        stats["payments"] = invoice_stats["payments"]

        stats["expenses"] = _seed_expenses(user=user, projects_by_mock_id=projects_by_mock_id)
        stats["designs"] = _seed_designs(user=user, projects_by_mock_id=projects_by_mock_id)
        stats["documents"] = _seed_documents(
            user=user,
            projects_by_mock_id=projects_by_mock_id,
            clients_by_mock_id=clients_by_mock_id,
        )

    return stats
