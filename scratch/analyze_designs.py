import json
import os

with open('scratch/all_designs_audit_dump.json', 'r', encoding='utf-8') as f:
    records = json.load(f)

print(f"Total loaded: {len(records)}")

for r in records:
    audit_actions = [l['action'] for l in r['audit_logs']]
    print(f"ID {r['id']:2d} | Name: {r['name']:<35} | Type: {r['design_type']:<18} | Status: {r['status']:<12} | "
          f"Client: {str(r['client_name']):<22} | Proj: {str(r['project_name']):<24} | "
          f"File: {r['original_filename']:<25} | Size: {r['file_size']:<8} | "
          f"Uploader: {str(r['uploaded_by']):<25} | Created: {r['created_at'][:19]} | Del: {r['is_deleted']} | Logs: {audit_actions}")

