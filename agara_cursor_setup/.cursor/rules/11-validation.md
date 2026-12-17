---
description: Backend validation and error handling
globs:
  - "apps/**/serializers.py"
  - "apps/**/services.py"
  - "apps/**/models.py"
alwaysApply: true
---

# Validation

Always validate on the backend.

Validate:

- required fields
- dates
- date ranges
- quantities
- rates
- monetary values
- client/project relationships
- BOQ hierarchy
- mandatory BOQ Material
- quotation state transitions
- deleted references
- uploaded file type
- uploaded file size
- Admin permissions
- document client/project consistency
- Expense.category (free-text; suggest labour, material, consultant, travel, other)
- Project.progress_percent bounds
- construction_metadata JSON shape (schemaless; validate size only)

## Errors

Prefer a consistent structure:

{
  "success": false,
  "errors": {
    "field": [
      "Validation message."
    ]
  }
}

Never return internal exceptions or stack traces.