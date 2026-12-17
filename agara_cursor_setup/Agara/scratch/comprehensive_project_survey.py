import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
sys.path.insert(0, os.path.abspath("."))
import django
django.setup()

from django.apps import apps

print("=== BACKEND APPS & MODELS ===")
for app_config in apps.get_app_configs():
    if "apps." in app_config.name:
        models = [m.__name__ for m in app_config.get_models()]
        print(f"App: {app_config.name} | Models ({len(models)}): {', '.join(models)}")

print("\n=== RECORD COUNTS IN DATABASE ===")
for app_config in apps.get_app_configs():
    if "apps." in app_config.name:
        for model in app_config.get_models():
            try:
                # Check if soft delete model
                if hasattr(model, "all_objects"):
                    count_active = model.objects.count()
                    count_all = model.all_objects.count()
                    print(f"  {model.__name__}: active={count_active}, total={count_all}")
                else:
                    count = model.objects.count()
                    print(f"  {model.__name__}: count={count}")
            except Exception as e:
                print(f"  {model.__name__}: error counting ({e})")
