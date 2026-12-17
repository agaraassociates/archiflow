---
description: Database integrity, constraints, indexes and performance
globs:
  - "apps/**/models.py"
  - "apps/**/selectors.py"
  - "apps/**/services.py"
alwaysApply: true
---

# Database Rules

## Integrity

Use database constraints for:

- required relationships
- uniqueness
- valid status values
- appropriate financial constraints
- appropriate quantity constraints

## Financial data

Use DecimalField.

Never use floating-point arithmetic for financial values.

## Indexing

Review indexes for:

- client_id
- project_id
- project status
- BOQ hierarchy foreign keys
- quotation project/status
- quotation version
- event project/date
- soft-delete filtering where justified

Do not add indexes blindly.

## Query optimization

Use:

select_related()

for ForeignKey/OneToOne relationships.

Use:

prefetch_related()

for collections.

Avoid:

for item in queryset:
    item.related_object

when it causes N+1 queries.

## Soft delete

Normal queries should exclude deleted records.

Historical quotation versions and audit records must remain available.

Client soft delete is blocked when any project exists (including soft-deleted projects).

Material hard delete is blocked when referenced by BOQ Item.

## SQLite

Current Implementation uses SQLite. Store business data and file metadata in SQLite; file bytes in Cloudinary.