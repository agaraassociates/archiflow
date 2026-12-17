---
description: Audit logging rules
globs:
  - "apps/**/services.py"
  - "apps/audit/**/*.py"
alwaysApply: true
---

# Audit Logging

Audit important business actions from **services** (append-only).

Examples:

- project creation and updates
- client create/update/delete/restore
- design upload and review
- BOQ changes
- quotation creation, versioning, status changes
- document upload and deletion
- invoice, expense, payment changes
- settings changes
- security events (login, logout)

Recommended fields:

- user
- action
- entity_type
- entity_id
- old_value
- new_value
- timestamp
- ip_address

Audit logs are Admin-only and **immutable**.

Never log:

- passwords
- authentication tokens
- Cloudinary secrets
- API secrets
- credentials

Do not write audit records from views directly — use services.
