import os
import sys
import django
from collections import defaultdict

sys.path.insert(0, r"c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.urls import get_resolver
from rest_framework.viewsets import ViewSetMixin

resolver = get_resolver()

def analyze_patterns(patterns, prefix=""):
    results = []
    for pattern in patterns:
        if hasattr(pattern, "url_patterns"):
            results.extend(analyze_patterns(pattern.url_patterns, prefix + str(pattern.pattern)))
        else:
            url = prefix + str(pattern.pattern)
            callback = pattern.callback
            view_cls = getattr(callback, "cls", None)
            
            perm_classes = []
            if view_cls:
                perm_classes = [getattr(p, "__name__", str(p)) for p in getattr(view_cls, "permission_classes", [])]
            
            # Module name
            module_name = ""
            if view_cls:
                module_name = view_cls.__module__
            elif hasattr(callback, "__module__"):
                module_name = callback.__module__
                
            results.append({
                "url": url,
                "name": pattern.name,
                "view_cls": view_cls.__name__ if view_cls else str(callback),
                "module": module_name,
                "perm_classes": perm_classes,
                "is_api": url.startswith("api/") or "/api/" in url
            })
    return results

routes = analyze_patterns(resolver.url_patterns)
api_routes = [r for r in routes if r["is_api"]]

# Group by app
app_routes = defaultdict(list)
for r in api_routes:
    # identify app
    parts = r["module"].split(".")
    app_label = parts[1] if len(parts) > 1 and parts[0] == "apps" else parts[0]
    app_routes[app_label].append(r)

print("=== API ROUTES BY MODULE ===")
for app_label, r_list in sorted(app_routes.items()):
    print(f"\nApp: {app_label} ({len(r_list)} routes)")
    for r in r_list:
        print(f"  {r['url']:<55} | {r['view_cls']:<28} | {r['perm_classes']}")
