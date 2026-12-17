---
description: Testing requirements
globs:
  - "**/tests.py"
  - "**/test_*.py"
  - "tests/**/*.py"
alwaysApply: true
---

# Testing

## Model tests

Test:

- Client -> Project
- BOQ hierarchy
- mandatory Material
- calculations
- quotation relationships
- version relationships
- soft deletion
- client delete blocked with projects
- material hard delete blocked when referenced

## API tests

Test:

- CRUD
- authentication
- Admin permissions
- validation
- filtering
- pagination
- status codes
- error responses
- soft delete

## Workflow tests

Test:

- BOQ -> quotation
- manual quotation
- quotation versioning
- quotation PDF
- design upload
- Cloudinary integration
- document upload
- calendar events
- dashboard aggregation
- finance CRUD and finance-summary
- project progress and milestones
- report selector endpoints and report PDF generation

## Security

Test that:

- unauthenticated users are rejected
- Admin is allowed
- clients cannot log in
- project-team users do not exist
- secrets are never returned