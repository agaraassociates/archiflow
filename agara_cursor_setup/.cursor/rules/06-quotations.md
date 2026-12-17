---
description: Quotation creation and versioning rules
globs:
  - "apps/quotations/**/*.py"
  - "apps/boq/**/*.py"
alwaysApply: true
---

# Quotations

Two creation paths are required.

## BOQ → Quotation

Workflow:

1. Authenticate Admin.
2. Validate project.
3. Validate selected BOQ items belong to project.
4. Begin transaction.
5. Create Quotation (status Draft).
6. Create QuotationVersion 1.
7. Copy selected BOQ values into quotation lines (frozen snapshot).
8. Calculate totals.
9. Commit transaction.

Use `transaction.atomic()`. Rollback on any failure.

Admin selects which BOQ items to include.

## Manual Quotation

Manual creation must remain supported.

Project → quotation details → manual line items → Draft

## Versioning

Each revision creates a new immutable QuotationVersion.

When a new version becomes current:

- previous current version: `is_superseded=True`, `is_current=False`
- new version: `is_current=True`

Historical versions must never be overwritten or deleted.

**Superseded** applies to old QuotationVersion records only — not the quotation header status.

Header statuses: Draft, Sent, Accepted, Rejected

Existing quotation versions must not change when BOQ prices change later.

## Financial Calculations

line_amount = quantity × rate

subtotal = sum(line_amount)

total = subtotal - discount + tax

Tax rate stored on quotation. Use Decimal.

## PDF

ReportLab generates PDF for a specific QuotationVersion. PDF URL stored on version. Do not recalculate from current BOQ/Material data.

## Approval

Admin creates and manages quotations. No separate approval role.

## E-signature

Removed. Do not create signing models, endpoints, or UI.
