import json

with open('scratch/all_designs_audit_dump.json', 'r', encoding='utf-8') as f:
    records = json.load(f)

for r in records:
    print(f"ID {r['id']:2d} | ResType: {r['resource_type']:<6} | PubID: {r['cloudinary_public_id']:<35} | URL: {r['secure_url']}")

