# ArchiFlow — Authentication, RBAC & Security Specification

## 1. Authentication Architecture

ArchiFlow employs a secure, token-based authentication mechanism powered by Django REST Framework's `TokenAuthentication` ([`rest_framework.authtoken`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py)).

### 1.1 Token Lifecycle
1. **Issuance**:
   - The user submits valid credentials (`email`, `password`) to `POST /api/auth/login/`.
   - The server validates credentials against the `accounts_user` table using Django's PBKDF2 password hashing algorithm.
   - An authentication token (`Token`) is generated or retrieved from the database.
   - A `LOGIN` audit event is logged with the client IP address.
   - The response returns `{ "token": "<token_key>", "user": { ... } }`.
2. **Transportation**:
   - The React frontend stores the token in browser storage (`localStorage` under key `archiflow_auth_token`).
   - Every outbound request sent via `src/lib/api/index.js` attaches the HTTP authorization header:
     ```http
     Authorization: Token <token_key>
     ```
3. **Revocation (Logout)**:
   - When the user clicks "Log Out", `POST /api/auth/logout/` is invoked.
   - The backend deletes the `Token` record from the database, rendering any existing token invalid immediately.
   - A `LOGOUT` event is recorded in the audit log.
4. **Current-User Verification**:
   - On page refresh, the frontend invokes `GET /api/auth/me/`.
   - The backend resolves the token to the active `User` model, returning role, profile, and restriction keys.
   - If the token is invalid or the account was deactivated (`is_active=False`), the server responds with HTTP 401 Unauthorized, prompting the frontend to clear storage and redirect to `/login`.

---

## 2. Role-Based Access Control (RBAC) Matrix

ArchiFlow enforces four strictly partitioned user roles across all endpoints, views, and frontend navigation:

| Capability / Resource Area | Founder (`founder`) | Co-Founder (`co_founder`) | Admin (`admin`) | Client (`client`) |
|---|:---:|:---:|:---:|:---:|
| **Access Dashboard KPIs** | Allowed | Allowed | Allowed | Restricted to own metrics |
| **View Active Projects** | All | Governed by `can_view_all_projects` | All Assigned | Isolated to `user.client_id` |
| **Create & Edit Projects** | Allowed | Governed by `can_edit_projects` | Allowed | Denied |
| **Delete Projects (Soft-Delete)**| Allowed | Governed by `can_delete_projects` | Denied | Denied |
| **Permanent Purge Records** | Allowed (Owner) | Denied by default | Denied | Denied |
| **Access Recycle Bin** | Full Access | Full Access | View Only | Denied |
| **Manage Clients & Leads** | Allowed | Allowed | Allowed | Denied |
| **View/Edit BOQ & Cost Rates** | Full Access | Allowed | Allowed | Denied (No cost view) |
| **Draft & Edit Quotations** | Allowed | Allowed | Allowed | Denied |
| **Freeze Quotation Version** | Allowed | Governed by `can_manage_finance` | Denied | Denied |
| **Upload Drawings & Documents** | Allowed | Allowed | Allowed | Read Only (Approved only) |
| **Manage Invoices & Expenses** | Full Access | Governed by `can_manage_finance` | View Only | Denied |
| **Export Financial Reports** | Allowed | Governed by `can_export_reports` | Denied | Denied |
| **Manage Team Users** | Full Access | Governed by `can_manage_users` | Denied | Denied |
| **Deactivate/Activate Users** | Full Access | Governed by `can_manage_users`* | Denied | Denied |
| **Modify Company Settings** | Full Access | Denied | Denied | Denied |

*\*Note: Neither Co-Founders nor Admins can ever deactivate or modify a user with role `founder`.*

---

## 3. Co-Founder Restriction Engine (Default-Deny)

To enable fine-grained delegation among executive partners without compromising data integrity, Co-Founder permissions are governed by the **Default-Deny Restriction Engine** implemented in [`apps.accounts.permissions.IsCoFounderRestricted`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/permissions.py).

### 3.1 Registered Restriction Keys
Co-Founder permissions are stored as a JSON object in `user.restrictions`:
- `can_view_all_projects`: Allows viewing projects across all studios, rather than only assigned ones.
- `can_edit_projects`: Allows creating and editing project scopes, budgets, and schedules.
- `can_delete_projects`: Allows moving projects to the Recycle Bin.
- `can_manage_users`: Allows creating new users and modifying team rosters.
- `can_manage_finance`: Allows creating invoices, approving expenses, and freezing quotation versions.
- `can_export_reports`: Allows generating and downloading financial and executive management PDFs.

### 3.2 Default-Deny Evaluation Logic
```python
def has_permission(self, request, view):
    user = request.user
    if user.role == "founder":
        return True  # Founders always bypass restriction keys
    if user.role != "co_founder":
        return False # Other roles are handled by separate permission classes

    # Default-Deny: If key is omitted, null, or False, access is denied
    restrictions = user.restrictions or {}
    if not restrictions.get(self.required_permission_key, False):
        log_audit_event(
            action=AuditAction.ACCESS_DENIED,
            user=user,
            entity_type="PermissionGuard",
            entity_id=self.required_permission_key,
            ip_address=get_client_ip(request)
        )
        return False
    return True
```
> [!IMPORTANT]
> If a Co-Founder user record has `{}` or lacks an explicit boolean flag, the system evaluates it as `False`. Access is denied, an `ACCESS_DENIED` security audit event is written, and DRF returns HTTP 403 Forbidden.

---

## 4. Multi-Tenant Client Isolation

Users with `role == 'client'` represent external property owners. Client isolation is enforced directly in the database read selectors:
1. Every client user is linked to an organization record via `user.client_id`.
2. All project selectors inspect the requesting user:
   ```python
   if user.role == "client":
       queryset = queryset.filter(client_id=user.client_id)
   ```
3. Even if a client attempts to forge an ID parameter in a URL (e.g. `GET /api/projects/999/`), the selector filters by `client_id=user.client_id`, returning HTTP 404 Not Found rather than leaking competitor or other client data.
4. Internal financial figures (contractor rates, material takeoff margins, raw overheads) are excluded from client serializers.

---

## 5. File Validation & Cloudinary Media Security

All drawings, contracts, and site media uploaded to ArchiFlow are processed through [`integrations.cloudinary`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/integrations/cloudinary.py).

### Security Measures:
- **Zero Local Disk Exposure**: Uploaded files are processed in memory and streamed directly to Cloudinary.
- **Payload Validation**: File extensions and MIME types are strictly validated against an approved whitelist (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.dwg`, `.dxf`).
- **File Size Caps**: Request payloads exceeding 25 MB are rejected at the Django parser boundary.
- **Credential Protection**:
  - Cloudinary credentials (`CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`) are loaded exclusively from server environment variables.
  - The API Secret is **never exposed** in client responses, serialized payloads, or frontend builds.
  - File deletions from Cloudinary are signed using HMAC SHA-256 on the backend.

---

## 6. Audit Logging & Sensitive Data Redaction

ArchiFlow maintains an immutable event history in `apps.audit.models.AuditLog`:
- Every mutating service call invokes `log_audit_event`.
- Tracks: `user_id`, `action`, `entity_type`, `entity_id`, `old_value`, `new_value`, `ip_address`, and `created_at`.
- **Automatic Credential Sanitization**:
  The sanitization engine recursively inspects JSON state diffs and redacts any key matching the sensitive list:
  ```python
  SENSITIVE_KEYS = {
      "password", "token", "secret", "api_key", "api_secret",
      "authorization", "cloudinary_api_secret", "new_password", "reset_token"
  }
  ```
  Matching values are replaced with `"[redacted]"`, ensuring passwords and tokens are never leaked into database logs.

---

## 7. Production Security Hardening Checklist

Prior to production deployment, the following configuration changes must be completed:

| Hardening Item | Development State | Mandatory Production Requirement |
|---|---|---|
| **Secret Key** | Hardcoded dev string in `settings.py` | Must be injected via `os.environ['SECRET_KEY']` with 64+ random characters. |
| **Debug Mode** | `DEBUG = True` | Must be set to `DEBUG = False`. |
| **Allowed Hosts** | `['localhost', '127.0.0.1', 'testserver']` | Must specify exact production domain names (e.g. `['app.archiflow.com']`). |
| **Database** | SQLite file (`db.sqlite3`) | PostgreSQL 16+ with SSL connection required (`sslmode=require`). |
| **CORS Origins** | Wide development origins allowed | Set `CORS_ALLOWED_ORIGINS` to exact frontend domain. |
| **HTTPS & Cookies** | HTTP local server | Set `SECURE_SSL_REDIRECT = True`, `SESSION_COOKIE_SECURE = True`, and `CSRF_COOKIE_SECURE = True`. |
| **Reverse Proxy** | Direct `manage.py runserver` | Run Gunicorn / Uvicorn workers behind Nginx with rate limiting. |
| **Email Backend** | Console email backend | Configure SMTP or AWS SES / SendGrid credentials in environment variables. |
| **Dev Auth Bypass** | Mock helper headers enabled | Ensure all test/development token bypasses are disabled in production build. |

