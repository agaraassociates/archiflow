# ArchiFlow — Developer Onboarding, Environment Setup & Technical Handoff

Welcome to the **ArchiFlow** developer onboarding guide. This document provides clear, step-by-step instructions to configure your local development environment, execute backend and frontend services, run test suites, and prepare for production deployment.

---

## 1. Prerequisites & Verified Runtime Environments

The codebase has been verified against the following runtime versions:

| Runtime / Tool | Verified Version | Purpose | Minimum Requirement |
|---|---|---|---|
| **Python** | `3.12.10` | Backend API & ORM Runtime | Python $\ge 3.11$ |
| **Node.js** | `v24.14.1` | Frontend JavaScript Runtime | Node.js $\ge 20.x$ LTS |
| **npm** | `11.11.0` | Node Package Manager | npm $\ge 10.x$ |
| **Git** | `2.40+` | Source Control Management | Any modern Git version |
| **SQLite 3** | Built-in | Local Relational Database | Built into Python 3.12 |

---

## 2. Backend Setup (Django & DRF)

The Django backend is located in [`agara_cursor_setup/Agara`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara).

### Step 2.1: Navigate to Backend Directory
```bash
cd agara_cursor_setup/Agara
```

### Step 2.2: Create & Activate Virtual Environment
- **On Windows (PowerShell / Command Prompt)**:
  ```powershell
  python -m venv venv
  .\venv\Scripts\Activate.ps1
  # If using Command Prompt:
  # .\venv\Scripts\activate.bat
  ```
- **On macOS / Linux**:
  ```bash
  python3 -m venv venv
  source venv/bin/activate
  ```

### Step 2.3: Install Backend Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```
*Dependencies installed include Django 5.2, djangorestframework 3.15, cloudinary 1.41, reportlab 4.2, drf-spectacular 0.28, and python-dotenv.*

### Step 2.4: Configure Backend Environment Variables
Create a `.env` file in `agara_cursor_setup/Agara/.env` using the sanitized template below:

```ini
# ==============================================================================
# ARCHIFLOW BACKEND ENVIRONMENT CONFIGURATION (DEVELOPMENT)
# ==============================================================================

# Core Django Settings
DEBUG=True
SECRET_KEY=your-insecure-dev-secret-key-replace-for-production
ALLOWED_HOSTS=localhost,127.0.0.1,testserver

# Database Settings (Defaults to SQLite if omitted)
# DATABASE_URL=postgres://archiflow_user:password@localhost:5432/archiflow_db

# CORS Configuration
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

# Cloudinary CDN Credentials (Optional for local mockup; required for file upload)
CLOUDINARY_CLOUD_NAME=your_cloudinary_cloud_name
CLOUDINARY_API_KEY=your_cloudinary_api_key
CLOUDINARY_API_SECRET=your_cloudinary_api_secret

# Email Service (Console backend by default in development)
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
```

> [!WARNING]
> Never commit real Cloudinary secrets, production passwords, or secret keys to version control.

### Step 2.5: Apply Database Migrations
```bash
python manage.py migrate
```

### Step 2.6: Start the Django Development Server
```bash
python manage.py runserver 8000
```
The API is now live at `http://127.0.0.1:8000/api/`. Interactive Swagger documentation is available at `http://127.0.0.1:8000/api/docs/`.

---

## 3. Frontend Setup (React 19 & Vite)

The frontend Single Page Application is located in [`agara_cursor_setup/frontend_code`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code).

### Step 3.1: Navigate to Frontend Directory
Open a new terminal window:
```bash
cd agara_cursor_setup/frontend_code
```

### Step 3.2: Install NPM Dependencies
```bash
npm install
```

### Step 3.3: Configure Frontend Environment Variables
Create a `.env` file in `agara_cursor_setup/frontend_code/.env`:

```ini
# ==============================================================================
# ARCHIFLOW FRONTEND ENVIRONMENT CONFIGURATION
# ==============================================================================

VITE_API_BASE_URL=http://127.0.0.1:8000/api
VITE_ENABLE_MOCK_FALLBACKS=false
```

### Step 3.4: Start the Vite Development Server
```bash
npm run dev
```
The application will launch at `http://localhost:5173`.

---

## 4. Test Execution & Quality Auditing

### 4.1 Running Backend Security & RBAC Test Suites
Run the full 123-test security and authorization suite:
```bash
cd agara_cursor_setup/Agara
python manage.py test apps.accounts.test_cofounder_restrictions apps.accounts.test_user_management apps.projects.test_client_isolation
```

### 4.2 Running Backend Reports Engine Test Suite
Run the 19-test dynamic reports suite:
```bash
python manage.py test apps.dashboard.test_reports
```

### 4.3 Running Frontend Linter (Oxlint)
```bash
cd agara_cursor_setup/frontend_code
npm run lint
```

### 4.4 Running Frontend Production Build
```bash
cd agara_cursor_setup/frontend_code
npm run build
```
Verify that the output bundle builds cleanly with zero errors in `dist/`.

---

## 5. Development Troubleshooting Guide

| Issue / Symptom | Probable Cause | Recommended Resolution |
|---|---|---|
| `OperationalError: database is locked` (SQLite) | Multiple concurrent write operations or an active debugger holding a write lock. | Terminate hanging Python worker processes; ensure only one `runserver` instance is running. |
| `CORS Error: No 'Access-Control-Allow-Origin' header` | Frontend origin is not whitelisted in `config/settings.py`. | Ensure `http://localhost:5173` is listed in `CORS_ALLOWED_ORIGINS` in `settings.py` or `.env`. |
| `HTTP 401 Unauthorized` on all API requests | Token missing or expired in browser `localStorage`. | Navigate to `/login`, re-authenticate, and verify `Authorization: Token <token>` is attached in Network tab. |
| `HTTP 403 Forbidden: Permission Denied` (Co-Founder) | Missing explicit restriction key in `user.restrictions`. | Co-Founders are default-denied; check the user's record via `/api/auth/users/<pk>/` and toggle the required restriction key to `True`. |
| Port `8000` or `5173` already in use | Previous server process did not release socket. | On Windows: `netstat -ano \| findstr :8000` and `taskkill /PID <PID> /F`. On Unix: `lsof -ti:8000 \| xargs kill -9`. |
| Cloudinary Upload Fails | Missing or invalid API credentials in `.env`. | Ensure `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, and `CLOUDINARY_API_SECRET` are set with valid credentials. |

---

## 6. Local Development vs. Production Requirements

| Component | Local Development (Current) | Production Release Requirement |
|---|---|---|
| **Database Engine** | File-based SQLite (`db.sqlite3`) | PostgreSQL 16+ with persistent connection pool |
| **Static & Media Files** | Direct local dev server | WhiteNoise / Nginx CDN reverse proxy with caching |
| **Application Server** | Django `manage.py runserver` (Single thread) | Gunicorn / Uvicorn with 4+ worker processes behind Nginx |
| **SSL / HTTPS** | Plain HTTP (`localhost`) | Enforced TLS/SSL with Let's Encrypt certificates |
| **DEBUG Mode** | `DEBUG = True` | Strictly `DEBUG = False` |
| **SECRET_KEY** | Default dev string | Cryptographically strong key injected via environment secret manager |
| **Audit Logs** | SQLite table `audit_auditlog` | PostgreSQL partitioned tables or Elasticsearch/OpenSearch archive |
| **Task Queue** | Synchronous inside HTTP handler | Celery worker cluster backed by Redis |

