---
description: Cursor workflow before modifying backend code
alwaysApply: true
---

# Cursor Engineering Workflow

Before changing backend code:

1. Identify affected domain.
2. Read `00-project-context.md` and `16-project-scope.md`.
3. Read domain-specific rules.
4. Inspect existing models.
5. Inspect migrations.
6. Trace relationships.
7. Inspect serializers.
8. Inspect services.
9. Inspect selectors.
10. Inspect permissions.
11. Inspect API routes.
12. Inspect tests.
13. Implement the smallest compatible change.
14. Add/update tests.
15. Review transaction boundaries.
16. Review soft delete.
17. Review audit logging.
18. Review query performance.
19. Run affected tests.
20. Run regression tests.

Do not rewrite working architecture simply to introduce a preferred pattern.

Do not rename existing modules unnecessarily.