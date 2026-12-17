import json

with open(r"c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\scratch\endpoints_dump.json", "r") as f:
    routes = json.load(f)

print(f"Total routes loaded: {len(routes)}")

by_app = {}
for r in routes:
    parts = r["module"].split(".")
    app = parts[1] if len(parts) > 1 and parts[0] == "apps" else parts[0]
    by_app.setdefault(app, []).append(r)

for app, r_list in sorted(by_app.items()):
    print(f"\n==================== {app.upper()} ({len(r_list)} routes) ====================")
    for r in r_list:
        methods_str = ", ".join([m["method"] for m in r["methods"] if m["method"] not in ("OPTIONS", "HEAD")])
        print(f"  {r['url']:<55} | [{methods_str}] | {r['view']} | {r['perm_classes']}")
