import os
import sys

# Previous proposed catalog from ARCHIFLOW_ADMIN_PERMISSION_MATRIX_FINALIZATION_REPORT.md
proposed = {
    # 1. PROJECTS & CLIENT QUERIES (8 Permissions)
    "projects.view": "View projects listing, details, and activity timeline",
    "projects.create": "Create new projects",
    "projects.update": "Edit project metadata, status, budget, and dates",
    "projects.delete": "Soft-delete projects (move to recycle bin)",
    "projects.restore": "Restore soft-deleted projects from recycle bin",
    "projects.permanent_delete": "Permanently destroy project records from database",
    "queries.view": "View client queries and comment threads",
    "queries.manage": "Respond to client queries, change status, and add comments",

    # 2. SITE PROGRESS TRACKING (2 Permissions)
    "site_progress.view": "View milestones, Kanban tasks, issues, and daily logs",
    "site_progress.manage": "Create, update, move, and delete milestones, tasks, issues, and logs",

    # 3. CLIENTS & CRM (7 Permissions)
    "clients.view": "View client directory and profiles",
    "clients.create": "Create new client profiles",
    "clients.update": "Edit client profile information",
    "clients.delete": "Soft-delete client profiles",
    "clients.restore": "Restore soft-deleted client profiles",
    "clients.permanent_delete": "Permanently destroy client profiles",
    "clients.manage_portal": "Create, activate, and deactivate client portal login accounts",
    "communications.view": "View client communication logs",
    "communications.create": "Log client communications (calls, meetings, notes)",

    # 4. FINANCE (6 Permissions)
    "finance.view": "View invoices, expenses, payments, and financial summaries",
    "finance.create": "Create invoices, record expenses, and log payments",
    "finance.update": "Modify invoices, expenses, and payments",
    "finance.delete": "Soft-delete invoices, expenses, and payments",
    "finance.restore": "Restore soft-deleted invoices, expenses, and payments",
    "finance.permanent_delete": "Permanently destroy invoices, expenses, and payments",

    # 5. BOQ - BILL OF QUANTITIES (6 Permissions)
    "boq.view": "View BOQ sheets, floors, categories, and items",
    "boq.create": "Create new BOQ sheets and floors",
    "boq.update": "Modify BOQ structure, measurements, and line items",
    "boq.delete": "Soft-delete BOQ sheets",
    "boq.restore": "Restore soft-deleted BOQ sheets",
    "boq.permanent_delete": "Permanently destroy BOQ sheets and items",

    # 6. QUOTATIONS (6 Permissions)
    "quotations.view": "View quotations, versions, and line items",
    "quotations.create": "Create quotations and new versions",
    "quotations.update": "Modify quotation line items and margins",
    "quotations.freeze": "Freeze/lock quotation versions",
    "quotations.generate_pdf": "Generate customer-facing quotation PDFs",
    "quotations.delete": "Soft-delete quotations",
    "quotations.restore": "Restore soft-deleted quotations",
    "quotations.permanent_delete": "Permanently destroy quotations",

    # 7. MATERIALS CATALOG (5 Permissions)
    "materials.view": "Browse materials catalog, categories, and subcategories",
    "materials.create": "Create materials, categories, and subcategories",
    "materials.update": "Modify material specifications, rates, and suppliers",
    "materials.delete": "Soft-delete materials, categories, and subcategories",
    "materials.restore": "Restore soft-deleted materials and categories",
    "materials.permanent_delete": "Permanently destroy materials and categories",

    # 8. DESIGNS & DOCUMENTS (8 Permissions)
    "designs.view": "View design files and metadata",
    "designs.upload": "Upload new design revisions",
    "designs.update": "Modify design metadata",
    "designs.delete": "Soft-delete design records",
    "designs.permanent_delete": "Permanently destroy design records and cloud assets",
    "documents.view": "View and download project documents",
    "documents.upload": "Upload new project documents",
    "documents.update": "Modify document metadata",
    "documents.delete": "Soft-delete documents",
    "documents.permanent_delete": "Permanently destroy documents and cloud assets",

    # 9. CALENDAR & SCHEDULING (2 Permissions)
    "calendar.view": "View calendar events and schedules",
    "calendar.manage": "Create, update, reschedule, and delete calendar events",

    # 10. REPORTS & DASHBOARD (2 Permissions)
    "reports.view": "View dashboard analytics and operational reports",
    "reports.export": "Export report data to PDF/CSV",

    # 11. STUDIO SETTINGS (2 Permissions)
    "settings.view": "View company settings and studio profile",
    "settings.update": "Modify company settings, branding, and contact details",

    # 12. USER MANAGEMENT (1 Permission - Strictly Scoped)
    "users.view": "View studio team member roster (Admins cannot manage permissions)",
}

print(f"Total keys in previous dictionary: {len(proposed)}")

# Count by module prefix
from collections import defaultdict
by_mod = defaultdict(list)
for k in proposed:
    mod = k.split(".")[0]
    by_mod[mod].append(k)

print("\nKeys by prefix module:")
for m, keys in sorted(by_mod.items()):
    print(f"  {m:<16} ({len(keys)}): {', '.join(keys)}")

# Check permanent_delete keys
perm_delete_keys = [k for k in proposed if "permanent_delete" in k]
print(f"\nPermanent delete keys ({len(perm_delete_keys)}):")
for k in perm_delete_keys:
    print(f"  {k}")
