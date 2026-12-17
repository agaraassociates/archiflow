---
description: Prevent architecture drift and invented requirements
alwaysApply: true
---

# Requirement Discipline

Use `rules/`, `docs/`, and `rules/16-project-scope.md` as authoritative requirements for Agara Architect.

Do not invent:

- client portal or client authentication
- project teams, ProjectMember, ClientUser
- approvals workflow
- e-signature
- vendors or procurement modules
- Kanban site progress backend
- JWT, OAuth, or social authentication
- multi-tenant SaaS infrastructure (Tenant model)
- separate Django apps: finance, site_progress, reports, tenant
- microservices
- AI assistant backend
- marketing website backend
- public signup

If a requirement is unclear:

1. Preserve existing documented behavior.
2. Do not invent schema relationships.
3. Do not invent business rules.
4. Ask for clarification when the decision affects data integrity, security, or financial calculations.

Explicit current business requirements override older conflicting documentation.

Do not use the term "V1" in documentation. Use Project Scope, Backend Scope, Required APIs, Current Implementation, and Future / Excluded Features.

Product name is **Agara Architect**. Do not use "Agora Architect".
