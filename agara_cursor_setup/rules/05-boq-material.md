---
description: BOQ and mandatory Material relationship
globs:
  - "apps/boq/**/*.py"
  - "apps/materials/**/*.py"
alwaysApply: true
---

# BOQ and Material

Hierarchy:

Project
  -> Floor / Area
      -> Category
          -> BOQ Item
              -> Material (mandatory, exactly one)

## Mandatory Material

Every BOQ Item MUST have a Material.

Do not make `BOQItem.material` nullable.

Material hard delete is blocked if referenced by any BOQ Item. Soft delete is allowed.

## Units

BOQ item unit is independent from Material unit.

## Calculation

BOQ level only:

- item: `amount = quantity × rate`
- category: `category_total = sum(item.amount)`
- project: `project_boq_total = sum(category_total)`

No tax, labour, or margin at BOQ level. Use Decimal arithmetic.

## Validation

Validate:

- quantity
- rate
- material (required)
- category ownership
- project ownership
- deleted parent records

Never allow a BOQ item under a deleted parent.

## Quotation linkage

BOQ changes do not alter existing quotation versions. Admin selects BOQ items when creating quotation from BOQ.
