---
description: Soft delete rules
globs:
  - "apps/**/models.py"
  - "apps/**/services.py"
alwaysApply: true
---

# Soft Delete

Business records use soft deletion.

Recommended fields:

- is_deleted
- deleted_at
- deleted_by

## Rules

- Normal queries exclude deleted records.
- DELETE means soft delete.
- Do not physically delete historical business data.
- Do not create children under deleted parents.
- Do not silently recreate deleted records.
- Preserve quotation versions and line items (immutable).
- Preserve audit records (immutable).

## Client delete

Block client soft delete if **any** project exists for that client (including soft-deleted projects).

## Restore

Restore is explicit where supported (clients, projects).

## Material delete

Hard delete blocked if referenced by BOQ Item. Soft delete allowed.

Restoration must be explicit if supported.
