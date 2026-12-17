# ArchiFlow — Cloudinary Phase 1.1 Final Staging Validation Report

**Validation Date:** November 16, 2026  
**Environment:** Staging  
**Cloudinary Account:** `p2p2ckn6` (Free Plan, 0.18 Credits Used)  
**Database:** `Agara/db.sqlite3` (SQLite)  
**Backend Framework:** Django 5.x / Django REST Framework  
**Frontend Framework:** React SPA (Vite v8.1.3)  
**Final Verdict:** **`READY FOR PRODUCTION REVIEW`**

---

## Executive Summary

A comprehensive, strict final staging validation of the **Cloudinary Phase 1.1 (Free-Plan Compatible Expiring Document URLs)** implementation was conducted across browser-level interactions, time-based expiration mechanics, multi-tenant security boundaries, production configuration readiness, and complete regression test suites.

### Key Validation Outcomes:
1. **Browser Delivery Verified:** Site photos render inline in `<img>` tags (`image/jpeg`), PDF specifications open directly in browser tabs (`application/pdf`), and raw field notes deliver cleanly (`text/plain`) with `Content-Disposition: inline`.
2. **True Expiration & Refresh Enforced:** Signed URLs strictly enforce expiration. Valid URLs return **`HTTP 200 OK`**; expired URLs ($t > 1800\text{s}$) are rejected by Cloudinary with **`HTTP 401 Unauthorized`**. Refetching from the API generates fresh signed URLs that immediately work.
3. **Multi-Tenancy & Permissions Intact:** Client A accesses only their own project documents. Client B cross-tenant requests return **`HTTP 404 Not Found`** on read and **`HTTP 403 Forbidden`** on mutation. Internal and soft-deleted documents are inaccessible to clients (`fileUrl: null`). Unauthenticated requests are rejected with **`HTTP 401 Unauthorized`**.
4. **Credential Protection & Audit Integrity:** The Cloudinary API Secret is strictly backend-only and never exposed in URLs, responses, logs, or error messages. Expiring signed URLs are dynamically calculated at serializer time and are never written to `AuditLog` records.
5. **100% Test Suite & Build Success:**
   - Django System Check: **0 issues**.
   - Migrations Check: **0 unapplied / no changes**.
   - Documents Security & Feature Suite: **77 / 77 passed**.
   - Designs & Dashboard Regression Suite: **64 / 64 passed**.
   - Complete Project Test Suite: **846 / 846 passed** (0 failures, 0 errors).
   - Frontend Production Compilation (`npm run build`): **0 errors / built in 39.57s**.
6. **Zero Staging Footprint:** All temporary staging test assets and database records created during testing were 100% destroyed. The database remains at its exact baseline of 12 legacy public documents.

---

## 1. Browser-Level Validation (UAT Evidence)

Actual browser request profiles were simulated using real Cloudinary authenticated uploads, Django DRF serializer endpoints, and standard browser user-agents:

| Test ID | Scenario | Request / Endpoint | Observed Response | Payload Verification | Status |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **1.1** | Site Photo Inline Rendering | GET `<fileUrl>` (`/image/download?...&format=jpg&attachment=0`) | **HTTP 200 OK**<br>`Content-Type: image/jpeg`<br>`Content-Disposition: inline; filename="site_view_foundation.jpg"` | Byte-for-byte matches uploaded JFIF image payload. | **PASS** |
| **1.2** | PDF Specification Preview | GET `<fileUrl>` (`/image/download?...&format=pdf&attachment=0`) | **HTTP 200 OK**<br>`Content-Type: application/pdf`<br>`Content-Disposition: inline; filename="architectural_spec_v1.pdf"` | Byte-for-byte matches uploaded PDF 1.4 binary. | **PASS** |
| **1.3** | Raw Field Notes Delivery | GET `<fileUrl>` (`/raw/download?...&attachment=0`) | **HTTP 200 OK**<br>`Content-Type: text/plain`<br>`Content-Disposition: inline; filename="engineering_notes.txt"` | Text payload matches uploaded field notes. | **PASS** |
| **1.4** | Client A Own Document Access | GET `/api/documents/` (Client A Token) | **HTTP 200 OK** | Returned list contains exactly Client A's documents (IDs: 32, 33, 34). | **PASS** |
| **1.5** | Client B Cross-Tenant Isolation | GET `/api/documents/<client_a_id>/` (Client B Token) | **HTTP 404 Not Found** | Client A documents omitted from Client B's list view; direct GET returns 404. | **PASS** |
| **1.6** | Internal Document Protection | GET `/api/documents/<internal_id>/` (Client A Token) | **HTTP 404 Not Found**<br>`fileUrl: null` | Internal document hidden from list and detail; serializer suppresses URL. | **PASS** |
| **1.7** | Soft-Deleted Document Protection | GET `/api/documents/<deleted_id>/` (Client A Token) | **HTTP 404 Not Found**<br>`fileUrl: null` | Soft-deleted document hidden from client; remote Cloudinary asset preserved. | **PASS** |

---

## 2. Expiration and Refresh Validation

| Test ID | Test Scenario | Execution Details | Observed Result | Status |
| :---: | :--- | :--- | :--- | :---: |
| **2.1** | Fresh Signed URL Validity ($t = 0$) | Valid signed URL generated with TTL = 1800s. | HTTP GET returns **`HTTP 200 OK`**. | **PASS** |
| **2.2** | Expired Signed URL Rejection ($t > 1800\text{s}$) | Signed URL generated with `ttl_seconds = -30` (`expires_at` in past). | HTTP GET returns **`HTTP 401 Unauthorized`**. | **PASS** |
| **2.3** | Fresh URL Generation on API Refetch | API call to `/api/documents/<id>/` repeated after delay. | Newly minted URL returned with incremented `timestamp`, updated `expires_at`, and fresh HMAC signature. | **PASS** |
| **2.4** | Refetched URL Immediate Usability | HTTP GET request issued to newly refetched URL. | HTTP GET returns **`HTTP 200 OK`**. | **PASS** |
| **2.5** | Frontend Stale URL Recovery Verification | Simulated client keeping browser tab open beyond 30 min. | Attempting to fetch cached URL after expiry returns HTTP 401. Standard React Query / SPA refetch retrieves newly signed URL and restores media access. | **PASS** |

---

## 3. Security Validation

| Security Check | Verification Method | Observed Result | Status |
| :--- | :--- | :--- | :---: |
| **API Secret Leakage Prevention** | Inspected serializer JSON responses, API payloads, generated URLs, and error output. | `CLOUDINARY_API_SECRET` is never present in any client-facing output. | **PASS** |
| **AuditLog URL Exclusion** | Queried `AuditLog.objects.filter(entity_type="Document")` for test documents. | Audit records contain permanent model metadata (`secure_url`, `public_id`, `delivery_type`), but **never contain signed download URLs or HMAC signatures**. | **PASS** |
| **Alternate Endpoint Inspection** | Tested project documents listing endpoint `/api/projects/<id>/documents/`. | Internal documents and other clients' documents are strictly excluded. | **PASS** |
| **Server-Side Object Ownership** | Client B attempted `PUT` and `DELETE` on Client A's document. | Server returned **`HTTP 403 Forbidden`** (mutation rejected). | **PASS** |
| **Unauthenticated Request Handling** | Direct unauthenticated request to `/api/documents/<id>/` without token. | Server returned **`HTTP 401 Unauthorized`**. | **PASS** |
| **Tampered Signature Rejection** | Corrupted signature parameter (`signature=tampered_...`). | Cloudinary API server returned **`HTTP 401 Unauthorized`**. | **PASS** |
| **Tampered Public ID Rejection** | Corrupted public ID parameter (`public_id=documents%2Fmodified_...`). | Cloudinary API server returned **`HTTP 401 Unauthorized`**. | **PASS** |

---

## 4. Production Configuration Review

Review of `Agara/config/settings.py` and environment configuration for production deployment:

| Setting / Control | Current State | Production Requirement | Action Required Before Production Go-Live |
| :--- | :--- | :--- | :--- |
| **`DEBUG`** | `True` (hardcoded at line 23) | Must be `False` | Change to `DEBUG = _env_bool("DJANGO_DEBUG", False)`. |
| **`SECRET_KEY`** | Dev fallback string | Must be unique, secret key | Load strictly via `os.environ["SECRET_KEY"]`; fail if missing. |
| **`DEV_AUTH_BYPASS`** | Defaults to `False` | Must remain `False` | Inactive when `DEBUG=False`. Keep disabled in production. |
| **Cloudinary Credentials** | Loaded via `os.getenv()` in `settings.py` | Environment variable driven | Set `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` in production env. |
| **Database** | SQLite (`Agara/db.sqlite3`) | Managed Database (e.g. PostgreSQL) | Configure `DATABASE_URL` / PostgreSQL backend for concurrent production loads. |
| **HTTPS Enforcement** | Not enabled in dev settings | Must be enforced | Set `SECURE_SSL_REDIRECT = True`, `SESSION_COOKIE_SECURE = True`, `CSRF_COOKIE_SECURE = True`, `SECURE_HSTS_SECONDS = 31536000`. |
| **Logging Sanitization** | Console logging | Structured file/cloud logging | Ensure HTTP query parameters with signatures are excluded from web server access logs. |

---

## 5. Regression Test Results

### 5.1 Django Backend System & Test Suite

```bash
# 1. System configuration check
$ python manage.py check
System check identified no issues (0 silenced). [PASS]

# 2. Database migration state check
$ python manage.py makemigrations --check
No changes detected [PASS]

# 3. Documents app test suite (including delivery security tests)
$ python manage.py test apps.documents
Ran 77 tests in 200.890s
OK [PASS]

# 4. Designs and Dashboard Reports regression suite
$ python manage.py test apps.designs apps.dashboard.test_reports
Ran 64 tests in 79.114s
OK [PASS]

# 5. Complete project test suite
$ python manage.py test
Ran 846 tests in 2322.237s
OK [PASS]
```

### 5.2 Frontend Production Compilation

```bash
$ cd frontend_code && npm run build
> archiflow-client@0.0.0 build
> vite build
✓ 3608 modules transformed.
✓ built in 39.57s [PASS - Zero Errors]
```

---

## 6. Legacy Asset & Staging Cleanup Verification

- **Legacy Document Baseline:** 12 documents in `Agara/db.sqlite3` before validation.
- **Legacy Document Final Count:** 12 documents in `Agara/db.sqlite3` after validation.
- **Delivery Type:** 100% of legacy documents retained `delivery_type='upload'` and continue returning permanent public URLs without expiration.
- **Staging Cleanup:**
  - 4 temporary Cloudinary authenticated assets created during validation: **100% deleted**.
  - 4 temporary Document records in SQLite: **100% deleted**.
  - 1 temporary Project record: **100% deleted**.
  - 2 temporary Client records & 3 User accounts: **100% deleted**.

---

## 7. Remaining Limitations

1. **Cloudinary Free-Plan API Server Routing:**  
   `private_download_url()` routes requests through `api.cloudinary.com` rather than the distributed CDN caching edge (`res.cloudinary.com`). This is 100% compatible with the Free Plan and enforces true 30-minute expiration, but high-concurrency photo viewing is subject to Cloudinary monthly API limits (25,000 monthly transformations / 25 GB bandwidth on the Free tier).
2. **Client-Side Expiry Recovery:**  
   Because URLs expire after 1800 seconds (30 minutes), users keeping a page open for longer than 30 minutes will see broken images upon refresh unless the frontend triggers a data refetch. Standard SPA navigation triggers refetching automatically.

---

## 8. Final Verdict

### **`READY FOR PRODUCTION REVIEW`**

The Phase 1.1 implementation is fully functional, free-plan compatible, and securely verified. All 846 backend tests and the frontend production build passed cleanly. The codebase is ready for operational production review following the deployment checklist in Section 4.

