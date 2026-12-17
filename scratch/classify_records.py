import json

with open('scratch/all_designs_audit_dump.json', 'r', encoding='utf-8') as f:
    records = json.load(f)

classification_counts = {
    "Likely genuine business record": 0,
    "Likely test/sample record": 0,
    "Needs manual confirmation": 0
}

results = []

for r in records:
    rid = r['id']
    name = r['name']
    fn = r['original_filename']
    cat = r['design_type']
    status = r['status']
    uploader = r['uploaded_by']
    size = r['file_size']
    url = r['secure_url']
    pub_id = r['cloudinary_public_id']
    is_del = r['is_deleted']
    created = r['created_at'][:19]
    proj = r['project_name']
    client = r['client_name']
    audit_count = len(r['audit_logs'])

    # Determine classification & evidence
    if rid in [1, 2, 3, 4, 6, 7, 8]:
        # Initial Seed Demo records
        classification = "Needs manual confirmation"
        evidence = (
            f"Initial system seed record created {created}. Has realistic architectural title ('{name}') "
            f"and valid project/client ('{proj}' / '{client}'), but file is a 1024-byte placeholder SVG ('{fn}') "
            f"hosted on Cloudinary demo environment ('{url}'). Needs confirmation whether to retain as sample showcase or replace."
        )
    elif rid in [9, 10, 12, 13]:
        # Soft-deleted API/verification test records
        classification = "Likely test/sample record"
        evidence = (
            f"Soft-deleted verification test upload created by {uploader} on {created}. "
            f"File: '{fn}' ({size} bytes). Cloudinary Public ID: '{pub_id}'. Audit logs show immediate update/delete testing."
        )
    elif rid == 11:
        # Postman Test Design (Active)
        classification = "Likely test/sample record"
        evidence = (
            f"Explicit Postman API upload test created by {uploader} on {created}. "
            f"Name '{name}' and file '{fn}' (nature wallpaper, {size} bytes) indicate non-architectural test payload."
        )
    elif 14 <= rid <= 61:
        # Batch test uploads from 2026-10-01
        classification = "Likely test/sample record"
        batch_num = 1 if rid <= 29 else (2 if rid <= 45 else 3)
        evidence = (
            f"Automated test batch {batch_num} generated on 2026-10-01. File is a dummy 1024-byte 'test_file.png' "
            f"pointing to mock Cloudinary endpoint '{url}'. Repeated across all 16 design types."
        )
    elif rid == 62:
        # Manual testing / accidental wallpaper upload
        classification = "Needs manual confirmation"
        evidence = (
            f"Created recently ({created}) by {uploader} during interactive UI manual testing. "
            f"File is a 4K religious wallpaper ('{fn}', {size} bytes) uploaded under category '{cat}' for project '{proj}'. "
            f"Needs confirmation to determine if it should be purged as an accidental upload or replaced."
        )
    else:
        classification = "Needs manual confirmation"
        evidence = f"Unclassified record created on {created}."

    classification_counts[classification] += 1
    results.append({
        "id": rid,
        "name": name,
        "category": cat,
        "status": status,
        "client": client,
        "project": proj,
        "file": fn,
        "size": size,
        "uploader": uploader,
        "created": created,
        "is_deleted": is_del,
        "classification": classification,
        "evidence": evidence
    })

print("=== CLASSIFICATION TOTALS ===")
for k, v in classification_counts.items():
    print(f"{k}: {v}")

with open('scratch/classified_designs.json', 'w', encoding='utf-8') as f:
    json.dump(results, f, indent=2)

