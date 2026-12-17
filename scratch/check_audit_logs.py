import json

with open('scratch/all_designs_audit_dump.json', 'r', encoding='utf-8') as f:
    records = json.load(f)

for r in records:
    if r['audit_logs']:
        summary = [(l['action'], l['created_at'][:19], l['user']) for l in r['audit_logs']]
        print(f"ID {r['id']:2d} ({r['name']}): {len(r['audit_logs'])} log(s) -> {summary}")

