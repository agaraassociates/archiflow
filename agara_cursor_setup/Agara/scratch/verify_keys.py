import json

with open(r"c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\scratch\endpoints_dump.json", "r") as f:
    routes = json.load(f)

# The 56 keys
keys = [
    # projects (5)
    "projects.view", "projects.create", "projects.update", "projects.delete", "projects.restore",
    # queries (2)
    "queries.view", "queries.manage",
    # site_progress (2)
    "site_progress.view", "site_progress.manage",
    # clients (6)
    "clients.view", "clients.create", "clients.update", "clients.delete", "clients.restore", "clients.manage_portal",
    # communications (2)
    "communications.view", "communications.create",
    # finance (5)
    "finance.view", "finance.create", "finance.update", "finance.delete", "finance.restore",
    # boq (5)
    "boq.view", "boq.create", "boq.update", "boq.delete", "boq.restore",
    # quotations (7)
    "quotations.view", "quotations.create", "quotations.update", "quotations.delete", "quotations.restore", "quotations.freeze", "quotations.generate_pdf",
    # materials (5)
    "materials.view", "materials.create", "materials.update", "materials.delete", "materials.restore",
    # designs (5)
    "designs.view", "designs.upload", "designs.update", "designs.delete", "designs.restore",
    # documents (5)
    "documents.view", "documents.upload", "documents.update", "documents.delete", "documents.restore",
    # calendar (2)
    "calendar.view", "calendar.manage",
    # reports (2)
    "reports.view", "reports.export",
    # settings (2)
    "settings.view", "settings.update",
    # users (1)
    "users.view"
]

print(f"Total canonical keys: {len(keys)}")
assert len(keys) == len(set(keys)), "Duplicate keys found!"
print("All keys are unique.")
