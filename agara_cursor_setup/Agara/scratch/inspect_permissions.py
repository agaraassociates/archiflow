import os
import sys
import inspect
import django
from collections import defaultdict

sys.path.insert(0, r"c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.urls import get_resolver

resolver = get_resolver()

def analyze_url_patterns(patterns, prefix=""):
    results = []
    for pattern in patterns:
        if hasattr(pattern, "url_patterns"):
            results.extend(analyze_url_patterns(pattern.url_patterns, prefix + str(pattern.pattern)))
        else:
            url = prefix + str(pattern.pattern)
            callback = pattern.callback
            view_cls = getattr(callback, "cls", None)
            
            perm_classes = []
            if view_cls:
                perm_classes = [getattr(p, "__name__", str(p)) for p in getattr(view_cls, "permission_classes", [])]
            
            results.append({
                "url": url,
                "name": pattern.name,
                "view_cls": view_cls.__name__ if view_cls else str(callback),
                "module": view_cls.__module__ if view_cls else getattr(callback, "__module__", ""),
                "perm_classes": perm_classes,
                "is_api": url.startswith("api/") or "/api/" in url
            })
    return results

routes = analyze_url_patterns(resolver.url_patterns)
api_routes = [r for r in routes if r["is_api"]]

print(f"Total API routes: {len(api_routes)}")

perm_usage = defaultdict(list)
for r in api_routes:
    perms = tuple(r["perm_classes"])
    perm_usage[perms].append(r["url"])

print("\n=== PERMISSION COMBINATIONS IN API ROUTES ===")
for p, urls in sorted(perm_usage.items(), key=lambda x: len(x[1]), reverse=True):
    print(f"\nPermissions: {p} (Count: {len(urls)})")
    for u in urls[:5]:
        print(f"   {u}")
    if len(urls) > 5:
        print(f"   ... and {len(urls) - 5} more")

# Find occurrences of CoFounder restriction permissions in routes
print("\n=== COFOUNDER RESTRICTION PERMISSIONS IN ROUTES ===")
for r in api_routes:
    has_res = any("Can" in p for p in r["perm_classes"])
    if has_res:
        print(f"{r['url']} -> {r['view_cls']} : {r['perm_classes']}")

