import os
import sys

base_dir = r"C:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara"
sys.path.insert(0, base_dir)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

from django.apps import apps

print("=== ALL REGISTERED APPS IN DJANGO ===")
all_models = []
app_models = []

for app_config in apps.get_app_configs():
    m_list = list(app_config.get_models())
    print(f"{app_config.name} ({app_config.label}): {len(m_list)} models")
    for m in m_list:
        print(f"   - {m.__name__}")
        all_models.append((app_config.label, m.__name__))
        if app_config.name.startswith("apps."):
            app_models.append((app_config.label, m.__name__))

print(f"\nTotal models in Django registry: {len(all_models)}")
print(f"Total application domain models (under apps.*): {len(app_models)}")

print("\n=== APP-BY-APP APPLICATION DOMAIN MODELS ===")
for app_label in sorted(set(x[0] for x in app_models)):
    mods = [x[1] for x in app_models if x[0] == app_label]
    print(f"{app_label} ({len(mods)}): {', '.join(mods)}")
