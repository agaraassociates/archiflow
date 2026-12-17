import os
import sys
import ast

views_dir = r"c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\apps"
direct_orm_views = []

for root, dirs, files in os.walk(views_dir):
    for f in files:
        if f.endswith(".py") and ("view" in f or f == "views.py"):
            path = os.path.join(root, f)
            with open(path, "r", encoding="utf-8", errors="ignore") as fp:
                content = fp.read()
            
            lines = content.splitlines()
            for idx, line in enumerate(lines):
                # look for .delete(), .save(), .create(), .update() on models
                stripped = line.strip()
                if any(k in stripped for k in [".delete()", ".save()", "objects.create(", "objects.filter(", ".update("]):
                    # filter out common non-ORM
                    if not any(ign in stripped for ign in ["logger.", "serializer.", "request.", "errors.", "Response(", "super().", "form."]):
                        direct_orm_views.append({
                            "file": os.path.relpath(path, views_dir),
                            "line": idx + 1,
                            "code": stripped
                        })

print(f"Total potential direct ORM lines in views: {len(direct_orm_views)}")
for item in direct_orm_views[:30]:
    print(f"{item['file']}:{item['line']} -> {item['code']}")
