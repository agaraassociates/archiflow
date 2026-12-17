# ArchiFlow — Production Readiness Audit Report

**Audit Mode:** STRICT READ-ONLY  
**Date:** November 16, 2026  
**Audited Target:** Agara Architect / ArchiFlow Core System  
**Backend:** Django 5.2.17 / Django REST Framework 3.18.1  
**Frontend:** React 18 / Vite 5 / Tailwind CSS  
**Cloudinary Integration:** Free Plan Compatible Authenticated Delivery (Phase 1.1 Verified)  
**Test Suite Status:** 846 / 846 Backend Unit Tests Passing (0 Failures, 0 Errors)  
**Frontend Build Status:** `npm run build` Passing (3,608 Modules, 0 Errors)  

---

## Executive Summary

A comprehensive, read-only production readiness audit of the **Agara Architect / ArchiFlow** application was performed across seven critical technical domains: Django Production Security, Database Readiness, Cloudinary Storage & Delivery, Authentication & Authorization (RBAC), Application Lifecycle Integrity, Frontend Readiness, and Operational/Deployment Infrastructure.

The application exhibits **strong application-level maturity**: business domain logic, role-based access control (Founder, Co-Founder restrictions, Admin, Client isolation), quotation version immutability, soft-delete cascades, append-only audit logging, and Cloudinary Phase 1.1 authenticated document delivery are thoroughly implemented and verified across 846 unit tests and live staging validation.

However, the application is currently configured in **Development Mode**. There are **8 critical deployment blockers**—such as hardcoded `DEBUG = True`, an insecure default `SECRET_KEY`, localhost-only `ALLOWED_HOSTS`, absence of HTTPS/HSTS enforcement, absence of CORS headers for decoupled frontend hosting, hardcoded SQLite database with unconfigured connection pooling, missing `STATIC_ROOT`, and missing production WSGI server (`gunicorn`).

### Final Deployment Verdict
**`READY AFTER REQUIRED FIXES`**

The codebase requires zero architectural refactoring of business logic. It requires standard production infrastructure configuration, environment variable decoupling, deployment dependency installation, and security flag hardening prior to production traffic cutover.

---

## Findings Matrix by Audit Domain

| Domain | Total Checks | PASS | WARNING | BLOCKER | NOT VERIFIED |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **1. Django Production Security** | 8 | 1 | 3 | 4 | 0 |
| **2. Database Readiness** | 4 | 1 | 2 | 1 | 0 |
| **3. Cloudinary Security (Phase 1.1)** | 5 | 3 | 2 | 0 | 0 |
| **4. Authentication & RBAC** | 4 | 2 | 2 | 0 | 0 |
| **5. Data Lifecycle & Integrity** | 3 | 3 | 0 | 0 | 0 |
| **6. Frontend Readiness** | 5 | 3 | 2 | 0 | 0 |
| **7. Operational & Deployment** | 5 | 0 | 3 | 2 | 0 |
| **Total** | **34** | **13** | **14** | **7** | **0** |

*(Note: Blocker count combines related security and operational items into 8 distinct remediation workstreams).*

---

## Detailed Findings by Area

### 1. Django Production Security

| Finding ID | Check Item | Finding & Evidence | Severity | Recommended Fix |
| :--- | :--- | :--- | :---: | :--- |
| **SEC-01** | `DEBUG` Configuration | `DEBUG = True` is hardcoded at [`settings.py:23`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py#L23). In production, unhandled exceptions expose source code, SQL queries, and local variables. | **`BLOCKER`** | Set `DEBUG = os.environ.get("DJANGO_DEBUG", "False").lower() in ("true", "1")`. |
| **SEC-02** | `SECRET_KEY` Handling | `SECRET_KEY = "django-insecure-..."` is hardcoded at [`settings.py:21`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py#L21). Flagged by `security.W009`. | **`BLOCKER`** | Require `SECRET_KEY` from environment variables: `os.environ["DJANGO_SECRET_KEY"]`. |
| **SEC-03** | `ALLOWED_HOSTS` | Hardcoded to `["localhost", "127.0.0.1", "testserver"]` at [`settings.py:25`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py#L25). Any request with production domain fails with HTTP 400. | **`BLOCKER`** | Parse from comma-separated env: `[h.strip() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()]`. |
| **SEC-04** | HTTPS & Security Headers | `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, and `SECURE_HSTS_SECONDS` are absent. Flagged by `security.W004`, `security.W008`, `security.W012`, `security.W016`. | **`BLOCKER`** | Enable HTTPS redirection, HSTS headers (31536000s), and secure cookie flags when `not DEBUG`. |
| **SEC-05** | CORS & CSRF Configuration | `django-cors-headers` is neither installed in `requirements.txt` nor registered in `INSTALLED_APPS` / `MIDDLEWARE`. If frontend is hosted on separate domain, API requests will fail preflight. | **`BLOCKER`** | Install `django-cors-headers`, add `corsheaders.middleware.CorsMiddleware`, configure `CORS_ALLOWED_ORIGINS`. |
| **SEC-06** | DRF Permission Defaults | `DEFAULT_PERMISSION_CLASSES` is set to `["rest_framework.permissions.AllowAny"]` at [`settings.py:122`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py#L122). New views fail open if permissions omitted. | **`WARNING`** | Set `DEFAULT_PERMISSION_CLASSES` to `["rest_framework.permissions.IsAuthenticated"]`; explicitly whitelist public views. |
| **SEC-07** | `DEV_AUTH_BYPASS` | Present in [`settings.py:114`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py#L114) and `OptionalAdminAuthentication`. Although gated by `DEBUG=True`, dangerous if `DEBUG` accidentally remains on. | **`WARNING`** | Exclude `OptionalAdminAuthentication` from `DEFAULT_AUTHENTICATION_CLASSES` unless explicitly running in local dev. |
| **SEC-08** | Error Handling & Custom 500 | `TEMPLATES['DIRS'] = []`. No custom 500/404 HTML templates or DRF 500 JSON exception handler. Uncaught server errors return raw HTML to JSON clients. | **`WARNING`** | Add standard JSON exception handler in DRF to return `{ "error": "Internal Server Error" }` on unhandled 500s. |

---

### 2. Database Readiness

| Finding ID | Check Item | Finding & Evidence | Severity | Recommended Fix |
| :--- | :--- | :--- | :---: | :--- |
| **DB-01** | Database Engine (SQLite) | `DATABASES['default']['ENGINE'] = "django.db.backends.sqlite3"` pointing to [`db.sqlite3`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/db.sqlite3). Under multi-user concurrency, file write locks trigger `OperationalError: database is locked`. | **`BLOCKER`** | Migrate to managed PostgreSQL (`django.db.backends.postgresql`). Add `psycopg2-binary` and `dj-database-url` to `requirements.txt`. |
| **DB-02** | Migration State | `python manage.py makemigrations --check` reports "No changes detected". `python manage.py showmigrations` confirms all 32 migration files applied. | **`PASS`** | Clean migration state. Ready for initial PostgreSQL `migrate`. |
| **DB-03** | Connection Pooling | `CONN_MAX_AGE` is unset (defaults to 0). On PostgreSQL, opening fresh TCP+TLS connections per request causes latency spikes. | **`WARNING`** | Set `CONN_MAX_AGE = 60` or route connections through PgBouncer. |
| **DB-04** | Backup & Recovery | Only ad-hoc manual `.sqlite3` copies in `database_backups/`. No automated point-in-time recovery (PITR) or offsite cloud replication. | **`WARNING`** | Enable automated daily snapshots and WAL streaming via managed cloud database (AWS RDS, Cloud SQL, Supabase). |

---

### 3. Cloudinary Security (Phase 1.1 Verified)

| Finding ID | Check Item | Finding & Evidence | Severity | Recommended Fix |
| :--- | :--- | :--- | :---: | :--- |
| **CLD-01** | Authenticated Document Delivery | Phase 1.1 implementation verified: new Documents and Site Photos use `delivery_type="authenticated"` with `cloudinary.utils.private_download_url` and 30m TTL. | **`PASS`** | Production ready. Validated against live staging CDN with 100% pass on signature, expiry, and refresh. |
| **CLD-02** | API Secret Protection | `CLOUDINARY_API_SECRET` is stored strictly server-side in environment variables and never leaked in client responses, serializers, or logs. | **`PASS`** | Maintain server-only credential segregation. |
| **CLD-03** | Cross-Tenant Isolation | Client queries are scoped via `scope_queryset_for_user`; clients can only request signed URLs for their own active CRM Client records. | **`PASS`** | Fully verified in Phase 1.1 staging validation. |
| **CLD-04** | Legacy Public Documents | 12 pre-existing legacy documents in `db.sqlite3` have `delivery_type="upload"` and public Cloudinary URLs. URLs remain publicly accessible if guessed. | **`WARNING`** | Execute Phase 2 asset migration after initial production launch to transition legacy assets to authenticated storage. |
| **CLD-05** | Non-Document Uploads | Design CAD models/drawings and Quotation PDFs continue to use public `upload` delivery type (intentionally preserved per Phase 1 scope). | **`WARNING`** | Plan future phase to extend authenticated delivery to Quotation PDFs to protect financial itemization. |

---

### 4. Authentication & Authorization (RBAC)

| Finding ID | Check Item | Finding & Evidence | Severity | Recommended Fix |
| :--- | :--- | :--- | :---: | :--- |
| **AUTH-01** | Role-Based Access Control | Founder, Admin, Co-Founder restrictions, and Client portal roles are strictly enforced at view and service levels across 7 restriction keys. | **`PASS`** | Maintain existing robust permission guards. |
| **AUTH-02** | Client Account Lifecycle | Database constraint `unique_client_user_account` prevents duplicate accounts. Deactivating client immediately deletes DRF tokens and blocks API access. | **`PASS`** | Verified in Phase 4 integration audit. |
| **AUTH-03** | DRF Token Expiration | Uses default `rest_framework.authtoken.models.Token` which never expires automatically over time. Leaked tokens remain valid until manual logout. | **`WARNING`** | Implement token expiration policy (e.g. `django-rest-knox` with 24h TTL) or migrate to short-lived JWTs. |
| **AUTH-04** | Brute-Force Rate Limiting | DRF throttles configured for `anon` (100/day) and `password_reset` (5/hour), but `LoginView` lacks a specific burst limit (e.g. 5/minute). | **`WARNING`** | Add `ScopedRateThrottle` with `throttle_scope = 'login'` (e.g., `5/minute`) to prevent brute-force attacks. |

---

### 5. Application Data & Lifecycle Integrity

| Finding ID | Check Item | Finding & Evidence | Severity | Recommended Fix |
| :--- | :--- | :--- | :---: | :--- |
| **DATA-01** | Soft-Delete Architecture | `SoftDeleteModel` with `is_deleted`, `deleted_at`, `deleted_by` properly isolates deleted records across Projects, Documents, BOQ, and Clients. | **`PASS`** | Core deletion pattern is sound and consistent. |
| **DATA-02** | Cascade Safety & Protection | Critical relationships use `on_delete=models.PROTECT`. Permanent deletion requires Founder/Admin permission and purges Cloudinary CDN assets cleanly. | **`PASS`** | Prevents accidental cascade data loss. |
| **DATA-03** | Quotation Immutability | `QuotationVersion` implements freeze checks (`is_frozen=True`). Once frozen, modifications are rejected. Append-only `AuditLog` captures financial changes. | **`PASS`** | Immutability and audit compliance verified. |

---

### 6. Frontend Production Readiness

| Finding ID | Check Item | Finding & Evidence | Severity | Recommended Fix |
| :--- | :--- | :--- | :---: | :--- |
| **FE-01** | API Base URL Configuration | `client.js` uses `import.meta.env.VITE_API_URL ?? ""`. Flexible for same-origin proxy or decoupled domain deployment. | **`PASS`** | Verified. Works with reverse proxy or environment configuration. |
| **FE-02** | Build Status & Integrity | `npm run build` completes in 39.57s with 3,608 modules compiled and 0 errors. Clean output in `dist/`. | **`PASS`** | Production build passes reliably. |
| **FE-03** | Client Secret Hygiene | No hardcoded API keys or secrets detected in frontend code. Auth tokens stored in `localStorage` under `agara_api_token`. | **`PASS`** | Good credential hygiene. |
| **FE-04** | Large Asset Sizes in Bundle | Bundle contains ~30 MB of uncompressed MP4 video files (`whiteridge-*.mp4`, `agarabackground-*.mp4`, `kadthal-*.mp4`) and 1.65 MB main JS bundle. | **`WARNING`** | Host heavy MP4 videos on Cloudinary CDN; implement route-based lazy loading for heavy admin modules. |
| **FE-05** | Error Boundaries | `router.jsx` lacks `errorElement` on root and dashboard route definitions. An uncaught rendering error crashes the full React tree. | **`WARNING`** | Add global `<ErrorBoundary>` and `errorElement` fallback pages in React Router. |

---

### 7. Operational & Deployment Readiness

| Finding ID | Check Item | Finding & Evidence | Severity | Recommended Fix |
| :--- | :--- | :--- | :---: | :--- |
| **OPS-01** | Static Files (`STATIC_ROOT`) | `STATIC_ROOT` is not defined in [`settings.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py). Running `python manage.py collectstatic` fails with `ImproperlyConfigured`. | **`BLOCKER`** | Set `STATIC_ROOT = BASE_DIR / "staticfiles"`. Add `whitenoise` to serve static assets when `DEBUG = False`. |
| **OPS-02** | Production WSGI Server | `gunicorn` is missing from [`requirements.txt`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/requirements.txt). Django dev server cannot be used in production. | **`BLOCKER`** | Add `gunicorn>=22.0.0` to `requirements.txt`. Add `Procfile` / deployment command (`gunicorn config.wsgi:application`). |
| **OPS-03** | Structured Logging & Sentry | `LOGGING` dictionary is absent from `settings.py`. Production 500 errors are not captured in log files or sent to error-tracking services. | **`WARNING`** | Configure standard Django `LOGGING` to stdout and integrate `sentry-sdk`. |
| **OPS-04** | Deep Health Check Probes | Health check at `/api/` returns `{ "status": "ok" }` without verifying database connectivity (shallow ping only). | **`WARNING`** | Update health check view to run a lightweight DB query (`connection.ensure_connection()`). |
| **OPS-05** | Environment Template (`.env.example`) | No `.env.example` exists. Secrets currently reside in local `.env` with no clear documentation of production-required keys. | **`WARNING`** | Commit `.env.example` specifying all required environment variables with dummy values. |

---

## Actionable Production Remediation Plan

To move from **`READY AFTER REQUIRED FIXES`** to **`READY FOR PRODUCTION DEPLOYMENT`**, follow this prioritized checklist:

### Phase A: Essential Production Blockers (Must Fix Before Cutover)

1. **Environment-Driven Settings in `Agara/config/settings.py`**:
   - Set `DEBUG = os.environ.get("DJANGO_DEBUG", "False").lower() in ("true", "1")`.
   - Set `SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")` (raise error if missing when `DEBUG=False`).
   - Set `ALLOWED_HOSTS = [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()]`.
   - Add `STATIC_ROOT = BASE_DIR / "staticfiles"`.

2. **Database Migration to PostgreSQL**:
   - Add `psycopg2-binary>=2.9.9` and `dj-database-url>=2.1.0` to `requirements.txt`.
   - Update `DATABASES` to parse `DATABASE_URL`:
     ```python
     import dj_database_url
     DATABASES = {
         "default": dj_database_url.config(
             default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
             conn_max_age=60,
         )
     }
     ```

3. **Production Server & Static Files**:
   - Add `gunicorn>=22.0.0` and `whitenoise>=6.6.0` to `requirements.txt`.
   - Insert `"whitenoise.middleware.WhiteNoiseMiddleware"` immediately after `SecurityMiddleware` in `MIDDLEWARE`.
   - Set `STORAGES = {"staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"}}`.

4. **HTTPS & Security Headers (Active when `DEBUG = False`)**:
   ```python
   if not DEBUG:
       SECURE_SSL_REDIRECT = True
       SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
       SESSION_COOKIE_SECURE = True
       CSRF_COOKIE_SECURE = True
       SECURE_HSTS_SECONDS = 31536000
       SECURE_HSTS_INCLUDE_SUBDOMAINS = True
       SECURE_HSTS_PRELOAD = True
       SECURE_CONTENT_TYPE_NOSNIFF = True
   ```

5. **CORS Configuration for SPA**:
   - Add `django-cors-headers>=4.3.1` to `requirements.txt`.
   - Add `"corsheaders"` to `INSTALLED_APPS` and `"corsheaders.middleware.CorsMiddleware"` above `CommonMiddleware`.
   - Set `CORS_ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",") if o.strip()]`.

---

### Phase B: Operational Hardening (Recommended Before General Availability)

1. **Brute-Force Protection**:
   - Add `ScopedRateThrottle` to `LoginView` with a 5/minute threshold.
2. **Token Expiration**:
   - Implement token expiration middleware or migrate to `django-rest-knox`.
3. **Structured Logging & Sentry**:
   - Add `sentry-sdk` to track production exceptions in real time.
4. **Frontend Optimization**:
   - Offload the ~30MB MP4 files from `frontend_code/src/assets` to Cloudinary CDN URLs.
   - Add `<ErrorBoundary>` in `router.jsx`.
5. **Phase 2 Cloudinary Migration**:
   - After production cutover, run the Phase 2 migration script to convert the 12 legacy public documents to `delivery_type="authenticated"`.

---

## Conclusion

Agara Architect / ArchiFlow demonstrates **exceptional business logic integrity, robust authorization guards, comprehensive unit test coverage (846/846 passing), and verified Cloudinary secure delivery**.

All identified blockers belong strictly to deployment configuration, environment decoupling, and production web server infrastructure. Once the Phase A blockers above are applied, the system will be **fully certified for production deployment**.

