# ARCHIFLOW / AGARA ARCHITECT — AUTHORIZATION MIGRATION & OPERATIONAL GUIDE

**Document ID:** ARCHIFLOW-AUTH-MIGRATE-001 (Post-Remediation Rev 2.0)  
**Project:** Agara Architect (ArchiFlow)  
**Classification:** DevOps, Database Operations & Security Administration  
**Target Release:** Authorization Architecture 2.0 (Remediated P0 + P1)  
**Date:** 03 December 2026  

---

## 1. Overview & Architecture Shift Summary

| Aspect | Previous Model | Hardened Authorization Architecture (Rev 2.0) |
| :--- | :--- | :--- |
| **Founders** | Single-founder assumptions; auto-heal in `save()`. | **Two Equal Founders** (Slots 1 & 2) with DB constraints, atomic slot allocation in `create_user()`, non-masking `User.save()`, mutual/self-protection across API, service, and Django `UserAdmin`. |
| **Superuser Flag** | `is_superuser=True` bypassed permission checks; `createsuperuser` granted all keys. | **Zero `is_superuser` authorization bypass.** `create_superuser()` provisions `role="admin"` with `restrictions={}` (default-deny). |
| **Administrators** | Implicitly unrestricted operational access. | **Default-Deny (`restrictions={}`)** across all endpoints; strictly governed by **56 canonical keys** across **15 modules** (arbitrary `can_*` wildcards rejected). |
| **Clients** | Loose read/helper endpoints exposed `/expenses/`, `/settings/`, `/deleted/`, and project budgets. | Explicit `client_allowed_methods` opt-in; budget omitted from `ClientProjectSerializer`; HTTP 403 on internal resources; `ACCESS_DENIED` audit logging on cross-project attempts (HTTP 404). |
| **Permanent Deletion** | `CanPermanentlyDeleteRecords` bypassed on `is_superuser=True`. | **Strictly Founder-Only** (`UserRole.FOUNDER`) across all **13** API routes and **14** permanent-delete services. |
| **Dashboard & Reports** | Zero-masked `"0.00"` or unguarded PDF financial leaks. | **Financial Field Omission** when lacking `finance.view` (`activeBoqValue`, `revenue`, BOQ totals, portfolio finance totals omitted entirely; `FINANCIAL_SUMMARY` PDF denied 403). |
| **Audit Logs** | Read-only in Django Admin only. | **ORM Append-Only Immutability** (`AuditLog.save()` updates and `AuditLog.delete()` raise `PermissionError`). |

---

## 2. Database Migration & Preserved Founder Verification

1. **Migration Schema (`apps/accounts/migrations/0005_user_founder_slot_and_constraints.py`):**
   - `valid_founder_slot_range`: `founder_slot IN (1, 2) OR founder_slot IS NULL`
   - `unique_founder_slot_occupancy`: `UNIQUE(founder_slot) WHERE founder_slot IS NOT NULL`
   - `founder_role_slot_consistency`: `(role = 'founder' AND founder_slot IS NOT NULL) OR (role != 'founder' AND founder_slot IS NULL)`
2. **Existing Production `db.sqlite3` State (Verified Preserved):**
   - ID `4`: `agaraassociates@gmail.com` (`role='founder'`, `founder_slot=1`, `is_active=True`)
   - ID `34`: `rohitsharma45@gmail.com` (`role='founder'`, `founder_slot=2`, `is_active=True`)
   - 4 inactive `admin` rows (`founder_slot=None`) and 3 active `client` rows (`founder_slot=None`).

---

## 3. Administrator Permission Provisioning (56 Canonical Keys)

### 3.1 Default-Deny Provisioning
Creating an Administrator without `restrictions` sets `restrictions = {}` (HTTP 403 across all protected studio modules, including `/api/users/`, `/api/settings/`, `/api/expenses/`, and `/api/clients/<id>/account/*`).

### 3.2 Approved Canonical Persona Templates

#### Persona A: Project Manager
```json
{
  "projects.view": true,
  "projects.create": true,
  "projects.update": true,
  "queries.view": true,
  "queries.manage": true,
  "site_progress.view": true,
  "site_progress.manage": true,
  "clients.view": true,
  "clients.manage_portal": true,
  "communications.view": true,
  "communications.create": true,
  "designs.view": true,
  "designs.upload": true,
  "documents.view": true,
  "documents.upload": true,
  "calendar.view": true,
  "calendar.manage": true,
  "reports.view": true,
  "reports.export": true
}
```

#### Persona B: Site Engineer / Supervisor
```json
{
  "projects.view": true,
  "queries.view": true,
  "site_progress.view": true,
  "site_progress.manage": true,
  "designs.view": true,
  "documents.view": true,
  "calendar.view": true
}
```

#### Persona C: Studio Accountant / Estimator
```json
{
  "clients.view": true,
  "projects.view": true,
  "boq.view": true,
  "boq.create": true,
  "boq.update": true,
  "quotations.view": true,
  "quotations.create": true,
  "quotations.update": true,
  "quotations.freeze": true,
  "quotations.generate_pdf": true,
  "materials.view": true,
  "materials.create": true,
  "materials.update": true,
  "finance.view": true,
  "finance.create": true,
  "finance.update": true,
  "reports.view": true,
  "reports.export": true
}
```

#### Persona D: Full General Studio Administrator (All Non-Founder-Only Operational Rights)
```python
from apps.core.permissions import CANONICAL_PERMISSIONS

full_admin_permissions = {perm: True for perm in CANONICAL_PERMISSIONS}
```
*(Note: Permanent deletion across all 13 routes remains strictly exclusive to `FOUNDER` accounts regardless of `restrictions`.)*

---

## 4. Operational Notes for Frontend & Seed Tooling
- **Financial Field Omission:** When an Admin has `reports.view=True` without `finance.view=True`, financial properties (`activeBoqValue`, `kpis.revenue`, BOQ total values, and Client Portfolio finance metrics) are **omitted** from API JSON payloads rather than populated with `"0.00"`. UI consumers should handle missing/undefined financial keys gracefully.
- **Demo Seeding (`manage.py seed_demo_data`):** `get_or_create_admin_user()` automatically selects an active `FOUNDER` first if one exists, avoiding Founder-slot conflicts and `create_superuser()` default-deny blocks.
- **Health Checks:**
  ```powershell
  Set-Location "c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara"
  .\venv\Scripts\python.exe manage.py check
  .\venv\Scripts\python.exe manage.py makemigrations --check --dry-run
  .\venv\Scripts\python.exe manage.py test apps.accounts.test_phase1_p0_remediation apps.accounts.test_phase2_p1_hardening apps.accounts.test_two_founder_admin_permissions
  ```
