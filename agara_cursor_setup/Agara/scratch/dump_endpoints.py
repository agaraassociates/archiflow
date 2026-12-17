import os
import sys
import json
import django

sys.path.insert(0, r"c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.urls import get_resolver

resolver = get_resolver()

def extract_all(patterns, prefix=""):
    items = []
    for pattern in patterns:
        if hasattr(pattern, "url_patterns"):
            items.extend(extract_all(pattern.url_patterns, prefix + str(pattern.pattern)))
        else:
            url = prefix + str(pattern.pattern)
            callback = pattern.callback
            view_cls = getattr(callback, "cls", None)
            initkwargs = getattr(callback, "initkwargs", {})
            actions = initkwargs.get("actions", {})
            
            module_name = ""
            if view_cls:
                module_name = view_cls.__module__
            elif hasattr(callback, "__module__"):
                module_name = callback.__module__

            perm_classes = []
            if view_cls:
                perm_classes = [getattr(p, "__name__", str(p)) for p in getattr(view_cls, "permission_classes", [])]

            methods = []
            if actions:
                for m, act in actions.items():
                    methods.append({"method": m.upper(), "action": act})
            elif view_cls:
                for m in ["get", "post", "put", "patch", "delete"]:
                    if hasattr(view_cls, m):
                        methods.append({"method": m.upper(), "action": m})
            else:
                methods.append({"method": "GET", "action": "function"})

            items.append({
                "url": url,
                "name": pattern.name or "",
                "view": view_cls.__name__ if view_cls else str(callback),
                "module": module_name,
                "perm_classes": perm_classes,
                "methods": methods,
                "is_api": url.startswith("api/") or "/api/" in url
            })
    return items

all_routes = extract_all(resolver.url_patterns)
api_routes = [r for r in all_routes if r["is_api"]]

with open(r"c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\scratch\endpoints_dump.json", "w") as f:
    json.dump(api_routes, f, indent=2)

print(f"Dumped {len(api_routes)} API routes successfully.")
