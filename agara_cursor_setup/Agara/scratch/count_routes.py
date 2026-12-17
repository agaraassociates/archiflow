import os
import sys

base_dir = r"C:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara"
sys.path.insert(0, base_dir)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

from django.urls import get_resolver
from django.urls.resolvers import URLPattern, URLResolver

resolver = get_resolver()

def list_urls(patterns, prefix=""):
    urls = []
    for pattern in patterns:
        if isinstance(pattern, URLPattern):
            full_path = prefix + str(pattern.pattern)
            name = pattern.name or ""
            urls.append((full_path, name, pattern.callback.__name__ if hasattr(pattern.callback, "__name__") else str(pattern.callback)))
        elif isinstance(pattern, URLResolver):
            nested_prefix = prefix + str(pattern.pattern)
            urls.extend(list_urls(pattern.url_patterns, nested_prefix))
    return urls

all_urls = list_urls(resolver.url_patterns)
print(f"Total registered URL routes in project: {len(all_urls)}")

api_urls = [u for u in all_urls if u[0].startswith("api/")]
print(f"Total API routes (under /api/): {len(api_urls)}")
