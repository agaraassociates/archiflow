import os
import sys
import django
from django.db import transaction

# Setup Django environment
sys.path.insert(0, os.path.abspath("."))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from rest_framework.test import APIClient
from apps.accounts.models import User, UserRole
from apps.clients.models import Client
from apps.projects.models import Project
from apps.audit.models import AuditLog
from apps.documents.models import Document
from apps.documents.constants import DocumentType
from apps.projects.constants import ProjectStatus
from django.utils import timezone
from apps.projects.selectors import list_projects, get_active_project, list_deleted_projects
from apps.projects.services import update_project_progress

print("================================================================================")
print("  PROJECTS MANUAL TESTING GAP RESOLUTION — BACKEND VERIFICATION SUITE")
print("================================================================================\n")

passed = 0
failed = 0

def assert_check(condition, message):
    global passed, failed
    if condition:
        print(f"[PASS] {message}")
        passed += 1
    else:
        print(f"[FAIL] {message}")
        failed += 1

# Setup test clients
admin_user = User.objects.filter(role=UserRole.FOUNDER).first()
if not admin_user:
    admin_user = User.objects.filter(role=UserRole.ADMIN).first()

client_user = User.objects.filter(role=UserRole.CLIENT).first()

api_admin = APIClient()
api_admin.force_authenticate(user=admin_user)

api_client = APIClient()
api_client.force_authenticate(user=client_user)

api_anon = APIClient()

print(f"Test Actors: Admin/Founder ID={admin_user.id if admin_user else None}, Client ID={client_user.id if client_user else None}\n")

# ─── Suite 1: TC-PROJ-023: Project Progress Update Persistence & Audit ───────
print("--- Suite 1: TC-PROJ-023: Project Progress Update Persistence & Audit ---")
# Use atomic transaction rollback so NO real database records are modified
with transaction.atomic():
    sid = transaction.savepoint()
    try:
        # Create an isolated temporary project
        c = Client.objects.filter(is_deleted=False).first()
        test_proj = Project.objects.create(
            client=c,
            name="TC-PROJ-023 Isolated Test Project",
            status=ProjectStatus.IN_PROGRESS,
            progress_percent=25,
        )

        initial_val = test_proj.progress_percent
        assert_check(initial_val == 25, "Initial isolated project progress is 25%")

        # Test updating via service
        updated_proj = update_project_progress(
            user=admin_user,
            project=test_proj,
            progress_percent=85,
        )
        test_proj.refresh_from_db()
        assert_check(test_proj.progress_percent == 85, "Service persists progress_percent=85 in database")

        # Test updating via API (PATCH /api/projects/<id>/progress/)
        patch_res = api_admin.patch(f"/api/projects/{test_proj.id}/progress/", {"progress_percent": 90}, format="json")
        assert_check(patch_res.status_code == 200, f"API PATCH /api/projects/{test_proj.id}/progress/ returns 200 OK (Got {patch_res.status_code})")
        test_proj.refresh_from_db()
        assert_check(test_proj.progress_percent == 90, "API persists progress_percent=90 in database")

        # Verify audit log was recorded
        audit = AuditLog.objects.filter(entity_type="Project", entity_id=str(test_proj.id), action="UPDATE").first()
        assert_check(audit is not None, "AuditLog UPDATE record was created for progress update")
        if audit:
            assert_check(audit.user_id == admin_user.id, "AuditLog records correct acting user")
            assert_check(audit.new_value.get("progress_percent") == 90, "AuditLog captures new progress_percent value")

    finally:
        transaction.savepoint_rollback(sid)
print("Rollback complete — zero persistent test data created for TC-PROJ-023.")

# ─── Suite 2: TC-PROJ-026: Project Document Association & Upload Workflow ────
print("\n--- Suite 2: TC-PROJ-026: Project Document Association & Upload Workflow ---")
with transaction.atomic():
    sid = transaction.savepoint()
    try:
        c = Client.objects.filter(is_deleted=False).first()
        test_proj = Project.objects.create(
            client=c,
            name="TC-PROJ-026 Isolated Document Test Project",
            status=ProjectStatus.PLANNING,
        )

        # Create isolated test documents: one internal, one client portal
        doc_internal = Document.objects.create(
            project=test_proj,
            client=c,
            name="Structural Calculations.pdf",
            document_type=DocumentType.CONTRACT,
            is_internal=True,
            uploaded_by=admin_user,
            uploaded_at=timezone.now(),
            file_size=1024,
            original_filename="calc.pdf",
            file_type="application/pdf",
            cloudinary_public_id="sample_internal_id",
            secure_url="https://res.cloudinary.com/sample/doc.pdf",
            resource_type="raw",
        )
        doc_client = Document.objects.create(
            project=test_proj,
            client=c,
            name="Floor Plan Proposal.pdf",
            document_type=DocumentType.DRAWING,
            is_internal=False,
            uploaded_by=admin_user,
            uploaded_at=timezone.now(),
            file_size=2048,
            original_filename="plan.pdf",
            file_type="application/pdf",
            cloudinary_public_id="sample_client_id",
            secure_url="https://res.cloudinary.com/sample/drawing.pdf",
            resource_type="raw",
        )

        assert_check(doc_internal.project_id == test_proj.id, "Document correctly associates with target Project ID")
        assert_check(doc_internal.is_internal is True, "Document supports is_internal=True (Staff Only)")
        assert_check(doc_client.is_internal is False, "Document supports is_internal=False (Client Portal visible)")

        # Verify staff sees both via project documents API or selector
        staff_docs_res = api_admin.get(f"/api/documents/?project_id={test_proj.id}")
        staff_doc_list = staff_docs_res.data.get("data", staff_docs_res.data) if hasattr(staff_docs_res, "data") else []
        if isinstance(staff_doc_list, dict) and "results" in staff_doc_list:
            staff_doc_list = staff_doc_list["results"]
        assert_check(len(staff_doc_list) >= 2, f"Staff retrieves all documents for project (Found {len(staff_doc_list)})")

        # Verify client only sees is_internal=False
        if client_user:
            client_docs_res = api_client.get(f"/api/documents/?project_id={test_proj.id}")
            client_doc_list = client_docs_res.data.get("data", client_docs_res.data) if hasattr(client_docs_res, "data") else []
            if isinstance(client_doc_list, dict) and "results" in client_doc_list:
                client_doc_list = client_doc_list["results"]
            internal_leaked = any(d.get("is_internal") is True for d in client_doc_list)
            assert_check(not internal_leaked, "Client receives zero internal documents (is_internal filter enforced)")

    finally:
        transaction.savepoint_rollback(sid)
print("Rollback complete — zero persistent test data created for TC-PROJ-026.")

# ─── Suite 3: TC-PROJ-029: Soft-Deleted Project Exclusion ───────────────────
print("\n--- Suite 3: TC-PROJ-029: Soft-Deleted Project Exclusion ---")
# Use the already soft-deleted project from TC-PROJ-028 (ID 53)
soft_deleted_proj = Project.all_objects.filter(is_deleted=True).first()
if soft_deleted_proj:
    deleted_id = soft_deleted_proj.id
    # 1. Active list does NOT contain it
    active_qs = list_projects()
    assert_check(not active_qs.filter(id=deleted_id).exists(), f"Active list_projects() excludes soft-deleted project ID {deleted_id}")

    # 2. get_active_project returns None
    assert_check(get_active_project(deleted_id) is None, f"get_active_project({deleted_id}) returns None for soft-deleted project")

    # 3. GET /api/projects/<id>/ returns 404
    detail_res = api_admin.get(f"/api/projects/{deleted_id}/")
    assert_check(detail_res.status_code == 404, f"GET /api/projects/{deleted_id}/ returns 404 Not Found (Got {detail_res.status_code})")
else:
    print("[WARN] No soft-deleted project found to test TC-PROJ-029")

# ─── Suite 4: TC-PROJ-030: Deleted Projects API Metadata Fields ──────────────
print("\n--- Suite 4: TC-PROJ-030: Deleted Projects API Metadata Fields ---")
del_res = api_admin.get("/api/projects/deleted/")
assert_check(del_res.status_code == 200, f"GET /api/projects/deleted/ returns 200 OK (Got {del_res.status_code})")
del_data = del_res.data
items = del_data.get("data", [])
if isinstance(items, dict) and "results" in items:
    items = items["results"]
assert_check(isinstance(items, list) and len(items) > 0, f"GET /api/projects/deleted/ returns non-empty list of soft-deleted projects ({len(items)} items)")
if items:
    first_item = items[0]
    assert_check("is_deleted" in first_item or "isDeleted" in first_item, "Deleted project item includes is_deleted/isDeleted metadata")
    assert_check("deleted_at" in first_item or "deletedAt" in first_item, "Deleted project item includes deleted_at/deletedAt timestamp")
    assert_check("deleted_by" in first_item or "deletedBy" in first_item, "Deleted project item includes deleted_by/deletedBy user reference")

# ─── Suite 5: TC-PROJ-031: Client Restrictions on Deleted Endpoints ─────────
print("\n--- Suite 5: TC-PROJ-031: Client Restrictions on Deleted Endpoints ---")
if client_user:
    client_del_res = api_client.get("/api/projects/deleted/")
    assert_check(client_del_res.status_code == 403, f"Client GET /api/projects/deleted/ returns 403 Forbidden (Got {client_del_res.status_code})")

    client_filter_res = api_client.get("/api/projects/?deleted=true")
    c_items = client_filter_res.data.get("data", [])
    if isinstance(c_items, dict) and "results" in c_items:
        c_items = c_items["results"]
    assert_check(len(c_items) == 0, f"Client GET /api/projects/?deleted=true returns empty queryset (Count: {len(c_items)})")

# ─── Suite 6: TC-PROJ-046: Unauthenticated Access (HTTP 401) ─────────────────
print("\n--- Suite 6: TC-PROJ-046: Unauthenticated Access (HTTP 401) ---")
anon_list = api_anon.get("/api/projects/")
assert_check(anon_list.status_code == 401, f"Unauthenticated GET /api/projects/ returns 401 (Got {anon_list.status_code})")

anon_post = api_anon.post("/api/projects/", {"name": "Unauthorized Project"}, format="json")
assert_check(anon_post.status_code == 401, f"Unauthenticated POST /api/projects/ returns 401 (Got {anon_post.status_code})")

anon_detail = api_anon.get("/api/projects/1/")
assert_check(anon_detail.status_code == 401, f"Unauthenticated GET /api/projects/1/ returns 401 (Got {anon_detail.status_code})")

anon_delete = api_anon.delete("/api/projects/1/")
assert_check(anon_delete.status_code == 401, f"Unauthenticated DELETE /api/projects/1/ returns 401 (Got {anon_delete.status_code})")

print(f"\n================================================================================")
print(f"  VERIFICATION RESULTS: {passed} PASSED, {failed} FAILED")
print(f"================================================================================\n")

if failed > 0:
    sys.exit(1)
