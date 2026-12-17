import os
import sys
import inspect
import django
from collections import defaultdict

# Setup django
sys.path.insert(0, r"c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.urls import get_resolver
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSetMixin

resolver = get_resolver()

def extract_routes(patterns, prefix=""):
    results = []
    for pattern in patterns:
        if hasattr(pattern, "url_patterns"):
            results.extend(extract_routes(pattern.url_patterns, prefix + str(pattern.pattern)))
        else:
            url = prefix + str(pattern.pattern)
            callback = pattern.callback
            view_cls = getattr(callback, "cls", None)
            initkwargs = getattr(callback, "initkwargs", {})
            actions = initkwargs.get("actions", {})
            
            # Module name
            module_name = ""
            if view_cls:
                module_name = view_cls.__module__
            elif hasattr(callback, "__module__"):
                module_name = callback.__module__

            # Perm classes
            perm_classes = []
            if view_cls:
                perm_classes = [getattr(p, "__name__", str(p)) for p in getattr(view_cls, "permission_classes", [])]

            # Allowed HTTP methods
            methods = []
            if actions:
                methods = sorted(list(actions.keys()))
            elif view_cls:
                for m in ["get", "post", "put", "patch", "delete", "options", "head"]:
                    if hasattr(view_cls, m):
                        methods.append(m.upper())
            elif hasattr(callback, "view_class"):
                vc = callback.view_class
                for m in ["get", "post", "put", "patch", "delete"]:
                    if hasattr(vc, m):
                        methods.append(m.upper())
            else:
                methods = ["GET"] # default or function-based

            results.append({
                "url": url,
                "name": pattern.name or "",
                "view_cls": view_cls.__name__ if view_cls else str(callback),
                "view_cls_obj": view_cls,
                "module": module_name,
                "perm_classes": perm_classes,
                "methods": methods,
                "actions": actions,
                "is_api": url.startswith("api/") or "/api/" in url
            })
    return results

routes = extract_routes(resolver.url_patterns)
api_routes = [r for r in routes if r["is_api"]]

print(f"Total API URL patterns: {len(api_routes)}")

# Method breakdown
total_endpoint_methods = sum(len([m for m in r["methods"] if m not in ("OPTIONS", "HEAD")]) for r in api_routes)
print(f"Total endpoint HTTP method actions (excluding OPTIONS/HEAD): {total_endpoint_methods}")

# Group by app
by_app = defaultdict(list)
for r in api_routes:
    parts = r["module"].split(".")
    app_label = parts[1] if len(parts) > 1 and parts[0] == "apps" else parts[0]
    by_app[app_label].append(r)

for app, r_list in sorted(by_app.items()):
    app_methods = sum(len([m for m in r["methods"] if m not in ("OPTIONS", "HEAD")]) for r in r_list)
    print(f"App: {app:<15} | Routes: {len(r_list):<3} | Methods: {app_methods:<3}")
