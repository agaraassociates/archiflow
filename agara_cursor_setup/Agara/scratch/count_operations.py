import json

with open(r"c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\scratch\endpoints_dump.json", "r") as f:
    routes = json.load(f)

# Count every operation
operations = []
for r in routes:
    for m in r["methods"]:
        if m["method"] not in ("OPTIONS", "HEAD"):
            operations.append({
                "url": r["url"],
                "method": m["method"],
                "view": r["view"],
                "action": m["action"],
                "perm_classes": r["perm_classes"]
            })

print(f"Total operations: {len(operations)}")
