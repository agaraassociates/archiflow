---
description: Django and Django REST Framework standards
globs:
  - "**/*.py"
alwaysApply: true
---

# Django Standards

- Use ForeignKey/OneToOne/ManyToMany relationships appropriately.
- Do not duplicate foreign-key IDs in separate fields.
- Use DecimalField for money.
- Use timezone-aware timestamps.
- Use database constraints for structural invariants.
- Add indexes based on actual query patterns.
- Use select_related() for single-valued relationships.
- Use prefetch_related() for collections.
- Avoid N+1 queries.
- Paginate large collections.
- Keep migrations deterministic.
- Keep migrations reviewable.
- Use serializers for API validation.
- Use services for complex workflows.
- Use permissions for access control.
- Use SQLite as the database for Current Implementation.
- Register exactly 13 domain apps; do not add finance, site_progress, reports, or tenant apps.

Never expose:

- passwords
- tokens
- API secrets
- Cloudinary credentials
- stack traces
- infrastructure credentials