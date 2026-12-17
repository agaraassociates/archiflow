import os
import sys

base_dir = r"C:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara"
sys.path.insert(0, base_dir)
os.chdir(base_dir)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

import unittest
loader = unittest.TestLoader()

apps = [
    "apps.core",
    "apps.accounts",
    "apps.audit",
    "apps.clients",
    "apps.projects",
    "apps.materials",
    "apps.boq",
    "apps.designs",
    "apps.documents",
    "apps.quotations",
    "apps.calendar",
    "apps.dashboard",
    "apps.configuration",
]

total = 0
print("Discovered tests per app:")
for app in apps:
    app_path = os.path.join(base_dir, app.replace(".", os.sep))
    try:
        suite = loader.discover(app_path, pattern="test*.py", top_level_dir=base_dir)
        count = suite.countTestCases()
        total += count
        print(f"  {app}: {count} tests")
    except Exception as e:
        print(f"  {app}: ERROR {e}")

print(f"\nTotal discovered tests: {total}")
