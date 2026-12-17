import os
import sys
import django

# Setup Django environment
sys.path.insert(0, os.path.abspath("."))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from apps.projects.models import Project
from apps.audit.models import AuditLog
from apps.accounts.models import User

target_name = "TC-PROJ-028 Soft Delete Test"

try:
    project = Project.all_objects.select_related("deleted_by").get(name=target_name)
    found = True
except Project.DoesNotExist:
    found = False
    project = None

print("=== TC-PROJ-028 READ-ONLY DATABASE VERIFICATION RESULTS ===\n")

if not found:
    print(f"Target Project '{target_name}': NOT FOUND")
    sys.exit(0)

# Project Verification
print(f"1. Target Project Record:")
print(f"   - Model: apps.projects.models.Project")
print(f"   - Table: projects_project")
print(f"   - Record ID: {project.id}")
print(f"   - Name: {project.name}")
print(f"   - Client ID: {project.client_id}")
print(f"   - Status: {project.status}")
print(f"   - Created At: {project.created_at}")
print(f"   - Updated At: {project.updated_at}")

# Field verifications
print(f"\n2. Field Validations:")
is_deleted_status = "PASS" if project.is_deleted is True else "FAIL"
print(f"   - [ {is_deleted_status} ] Field 'is_deleted': Expected=True, Actual={project.is_deleted}")

deleted_at_status = "PASS" if project.deleted_at is not None else "FAIL"
print(f"   - [ {deleted_at_status} ] Field 'deleted_at': Expected=Not Null, Actual={project.deleted_at}")

deleted_by_user = project.deleted_by
deleted_by_status = "PASS" if deleted_by_user is not None else "FAIL"
acting_user_masked_email = f"{deleted_by_user.email[:3]}***@{deleted_by_user.email.split('@')[-1]}" if deleted_by_user and deleted_by_user.email else "N/A"
acting_user_role = getattr(deleted_by_user, "role", "N/A") if deleted_by_user else "N/A"
print(f"   - [ {deleted_by_status} ] Field 'deleted_by': User ID={deleted_by_user.id if deleted_by_user else 'None'}, Role={acting_user_role}, Email={acting_user_masked_email}")

# Audit verification
print(f"\n3. Audit Record Validations:")
print(f"   - Model: apps.audit.models.AuditLog")
print(f"   - Table: audit_auditlog")

audit_record = AuditLog.objects.filter(
    entity_type="Project",
    entity_id=str(project.id),
    action="DELETE"
).select_related("user").first()

if audit_record:
    audit_exists = "PASS"
    print(f"   - [ PASS ] Audit Record Exists: AuditLog ID={audit_record.id}")
    print(f"   - [ PASS ] Entity Reference: entity_type='{audit_record.entity_type}', entity_id='{audit_record.entity_id}' (matches Project PK {project.id})")
    print(f"   - [ PASS ] Action/Event: Recorded as '{audit_record.action}' on entity_type='{audit_record.entity_type}' (Corresponds to business event PROJECT_DELETED)")
    user_match = audit_record.user_id == project.deleted_by_id
    user_match_status = "PASS" if user_match else "FAIL"
    audit_user_masked_email = f"{audit_record.user.email[:3]}***@{audit_record.user.email.split('@')[-1]}" if audit_record.user and audit_record.user.email else "N/A"
    print(f"   - [ {user_match_status} ] Acting User Match: AuditLog.user_id={audit_record.user_id} vs Project.deleted_by_id={project.deleted_by_id} (Role={getattr(audit_record.user, 'role', 'N/A')}, Email={audit_user_masked_email})")
    print(f"   - Additional Audit Details: Created At={audit_record.created_at}, IP Address={audit_record.ip_address}")
    print(f"   - Old Value Snapshot: {audit_record.old_value}")
    print(f"   - New Value Snapshot: {audit_record.new_value}")
else:
    print(f"   - [ FAIL ] No DELETE audit record found for Project ID {project.id}")

print("\n=== VERIFICATION COMPLETE ===")
