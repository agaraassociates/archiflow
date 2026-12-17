"""
Django settings for Agara Architect.

STEP 1 scaffold only — business models and APIs are added in later steps.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Safe environment-variable loading mechanism
try:
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env", override=True)
except ImportError:
    pass


def _env_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in ("true", "1", "yes", "t", "on")


def _env_str(name: str, default: str = "") -> str:
    val = os.getenv(name)
    return val.strip() if val is not None else default


SECRET_KEY = "django-insecure-agara-architect-dev-key-change-before-production"

# Fail closed by default; opt into debug mode explicitly via DJANGO_DEBUG=True (or DEBUG=True) in local dev.
DEBUG = _env_bool("DJANGO_DEBUG", _env_bool("DEBUG", False))

ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "drf_spectacular",
    "apps.core.apps.CoreConfig",
    "apps.accounts.apps.AccountsConfig",
    "apps.audit.apps.AuditConfig",
    "apps.clients.apps.ClientsConfig",
    "apps.projects.apps.ProjectsConfig",
    "apps.materials.apps.MaterialsConfig",
    "apps.boq.apps.BoqConfig",
    "apps.designs.apps.DesignsConfig",
    "apps.documents.apps.DocumentsConfig",
    "apps.quotations.apps.QuotationsConfig",
    "apps.calendar.apps.CalendarConfig",
    "apps.dashboard.apps.DashboardConfig",
    "apps.configuration.apps.ConfigurationConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / os.environ.get("AGARA_DB_NAME", "db.sqlite3"),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True

USE_TZ = True

STATIC_URL = "static/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"

# Development Authentication Bypass
# When True AND DEBUG=True, unauthenticated requests fall back to the primary Admin user
# for convenience in Swagger UI / Postman / browser testing.
# Default is False to ensure strict authentication in test and production environments.
# To enable in local development, set the AGARA_DEV_AUTH_BYPASS=True environment variable.
DEV_AUTH_BYPASS = os.environ.get("AGARA_DEV_AUTH_BYPASS", "False").lower() in ("true", "1")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
        "apps.core.authentication.OptionalAdminAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "100/day",
        "password_reset": "5/hour",
    },
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

# Email Configuration
EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend"
    if DEBUG
    else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", 25))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "False").lower() in ("true", "1")
DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL",
    "Agara Architect <noreply@agara.local>",
)

# Password Reset & Frontend Integration
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5173").rstrip("/")
PASSWORD_RESET_TIMEOUT = int(os.environ.get("PASSWORD_RESET_TIMEOUT", 3600))

SPECTACULAR_SETTINGS = {
    "TITLE": "Agara Architect API",
    "DESCRIPTION": "OpenAPI 3.0 interactive API documentation and testing interface for Agara Architect backend.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Restrict schema, Swagger UI, and ReDoc endpoints strictly to active Founders.
    "SERVE_PERMISSIONS": [
        "rest_framework.permissions.IsAuthenticated",
        "apps.core.permissions.IsFounderUser",
    ],
    # Keep schema generation independent of per-view mock permission checks: callers are already
    # restricted to active Founders via SERVE_PERMISSIONS, and SERVE_PUBLIC=True avoids invoking
    # _log_access_denied side effects during SchemaGenerator traversal.
    "SERVE_PUBLIC": True,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": "/api",
    "SWAGGER_UI_SETTINGS": {
        "deepLinking": True,
        "persistAuthorization": True,
        "displayOperationId": True,
    },
}

# Cloudinary integration settings (configured via environment variables)
CLOUDINARY_ENABLED = _env_bool("CLOUDINARY_ENABLED", False)
CLOUDINARY_CLOUD_NAME = _env_str("CLOUDINARY_CLOUD_NAME", "")
CLOUDINARY_API_KEY = _env_str("CLOUDINARY_API_KEY", "")
CLOUDINARY_API_SECRET = _env_str("CLOUDINARY_API_SECRET", "")
CLOUDINARY_AUTH_TOKEN_KEY = _env_str("CLOUDINARY_AUTH_TOKEN_KEY", "")


REPORTLAB_ENABLED = _env_bool("REPORTLAB_ENABLED", False)

# Upload settings: support uploads up to 500 MiB (500 * 1024 * 1024 = 524,288,000 bytes)
# DATA_UPLOAD_MAX_MEMORY_SIZE handles maximum request body size (550 MiB to accommodate 500 MiB file plus multipart form overhead)
DATA_UPLOAD_MAX_MEMORY_SIZE = 550 * 1024 * 1024
# FILE_UPLOAD_MAX_MEMORY_SIZE ensures files > 2.5 MiB are streamed directly to disk as TemporaryUploadedFile,
# preventing 500 MiB files from consuming system memory.
FILE_UPLOAD_MAX_MEMORY_SIZE = 2_621_440  # 2.5 MiB default
