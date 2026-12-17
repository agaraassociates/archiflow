---
description: Admin-only authentication with DRF Token
globs:
  - "apps/accounts/**/*.py"
  - "apps/**/permissions.py"
  - "config/**/*.py"
alwaysApply: true
---

# Authentication and Authorization

Only one Admin has application access.

Clients are business records and do not log in.

There are no project-team users. No roles in Current Implementation.

## Authentication

- Email + password login
- DRF TokenAuthentication for API requests
- Header: `Authorization: Token <key>`
- Admin created via Django admin or seed command only
- **No public signup endpoint**

Allowed:

- Django credential authentication
- DRF TokenAuthentication

Do not introduce:

- JWT
- OAuth
- social login
- API-key authentication
- client authentication
- project-member authentication

## Authorization

All private business endpoints require Admin authentication.

Use `IsAuthenticated` plus a single-admin access check.

Admin can create, read, update, soft delete, restore, manage quotations, documents, projects, clients, and settings.
