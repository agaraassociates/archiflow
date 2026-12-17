import os
import sys
import unittest
import django

sys.path.insert(0, r"c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from collections import defaultdict

loader = unittest.defaultTestLoader
suite = loader.discover(r"c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\apps", pattern="test*.py")

discovered = []

def extract_tests(suite_obj):
    for item in suite_obj:
        if isinstance(item, unittest.TestSuite):
            extract_tests(item)
        elif isinstance(item, unittest.TestCase):
            discovered.append(item)

extract_tests(suite)

print(f"Total discovered tests: {len(discovered)}")

by_app = defaultdict(list)
by_file = defaultdict(list)

for t in discovered:
    mod = t.__class__.__module__
    parts = mod.split(".")
    app = parts[1] if len(parts) > 1 and parts[0] == "apps" else parts[0]
    by_app[app].append(t)
    by_file[mod].append(t)

print("\n=== DISCOVERED TESTS BY APP ===")
for app, t_list in sorted(by_app.items()):
    print(f"  App: {app:<16} | Tests: {len(t_list)}")

print(f"\nTotal test files: {len(by_file)}")
