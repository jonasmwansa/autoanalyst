"""
AutoAnalyst Django Settings
Schema-per-tenant via django-tenants
"""

from pathlib import Path
from decouple import config
from datetime import timedelta

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = config("SECRET_KEY", default="change-me-in-production")
DEBUG = config("DEBUG", default=True, cast=bool)
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="*").split(",")

# ──────────────────────────────────────────────
# TENANT CONFIGURATION (django-tenants)
# ──────────────────────────────────────────────
SHARED_APPS = [
    "django_tenants",          # Must be first
    "tenants",                 # Our tenant/org app  — lives in public schema

    # Django built-ins that belong in public schema
    "django.contrib.admin",
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sites",

    # Third-party shared
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "allauth.socialaccount.providers.github",
    "rest_framework",
    "corsheaders",
    "drf_spectacular",
]

TENANT_APPS = [
    # Every tenant schema gets its own copy of these
    "django.contrib.auth",
    "django.contrib.contenttypes",

    # Our apps
    "users",
    "pipeline",
    "connectors",
    "core",

    # Celery results per tenant
    "django_celery_results",
    "django_celery_beat",
]

INSTALLED_APPS = list(set(SHARED_APPS + TENANT_APPS))

TENANT_MODEL = "tenants.Tenant"
TENANT_DOMAIN_MODEL = "tenants.Domain"

# ──────────────────────────────────────────────
# MIDDLEWARE
# ──────────────────────────────────────────────
MIDDLEWARE = [
    "django_tenants.middleware.main.TenantMainMiddleware",   # Must be first
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]

ROOT_URLCONF = "autoanalyst.urls"
WSGI_APPLICATION = "autoanalyst.wsgi.application"

# ──────────────────────────────────────────────
# DATABASE — PostgreSQL required for django-tenants
# ──────────────────────────────────────────────
DATABASES = {
    "default": {
        "ENGINE": "django_tenants.postgresql_backend",
        "NAME": config("DB_NAME", default="autoanalyst"),
        "USER": config("DB_USER", default="postgres"),
        "PASSWORD": config("DB_PASSWORD", default="postgres"),
        "HOST": config("DB_HOST", default="localhost"),
        "PORT": config("DB_PORT", default="5432"),
    }
}

DATABASE_ROUTERS = ["django_tenants.routers.TenantSyncRouter"]

# ──────────────────────────────────────────────
# AUTH
# ──────────────────────────────────────────────
AUTH_USER_MODEL = "users.User"

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

SITE_ID = 1

# allauth config
ACCOUNT_EMAIL_REQUIRED = True
ACCOUNT_USERNAME_REQUIRED = False
ACCOUNT_AUTHENTICATION_METHOD = "email"
ACCOUNT_EMAIL_VERIFICATION = "optional"  # Change to "mandatory" in production
SOCIALACCOUNT_AUTO_SIGNUP = True

SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "SCOPE": ["profile", "email"],
        "AUTH_PARAMS": {"access_type": "online"},
        "APP": {
            "client_id": config("GOOGLE_CLIENT_ID", default=""),
            "secret": config("GOOGLE_CLIENT_SECRET", default=""),
        },
    },
    "github": {
        "SCOPE": ["user:email"],
        "APP": {
            "client_id": config("GITHUB_CLIENT_ID", default=""),
            "secret": config("GITHUB_CLIENT_SECRET", default=""),
        },
    },
}

# ──────────────────────────────────────────────
# JWT (SimpleJWT)
# ──────────────────────────────────────────────
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=60),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# ──────────────────────────────────────────────
# DRF
# ──────────────────────────────────────────────
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

# ──────────────────────────────────────────────
# CELERY
# ──────────────────────────────────────────────
CELERY_BROKER_URL = config("REDIS_URL", default="redis://localhost:6379/0")
CELERY_RESULT_BACKEND = "django-db"
CELERY_CACHE_BACKEND = "django-cache"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "UTC"
CELERY_TASK_TRACK_STARTED = True

# ──────────────────────────────────────────────
# CORS
# ──────────────────────────────────────────────
CORS_ALLOW_ALL_ORIGINS = DEBUG
CORS_ALLOWED_ORIGINS = config(
    "CORS_ALLOWED_ORIGINS",
    default="http://localhost:3000,http://localhost:5173"
).split(",")
CORS_ALLOW_CREDENTIALS = True

# ──────────────────────────────────────────────
# FRONTEND URL (for email links, etc.)
# ──────────────────────────────────────────────
FRONTEND_URL = config("FRONTEND_URL", default="http://localhost:5173")

# Local self-hosted LLM configuration (strict privacy)
LOCAL_LLM_MODEL_PATH = config("LOCAL_LLM_MODEL_PATH", default="")

# ──────────────────────────────────────────────
# FILE STORAGE (External Storage)
# ──────────────────────────────────────────────
# Point to external storage directory outside the project
EXTERNAL_STORAGE_ROOT = Path(config(
    "EXTERNAL_STORAGE_ROOT",
    default=r"D:\JONAS\PROJECTS\analyticore_storage"
))

USE_S3 = config("USE_S3", default=False, cast=bool)

if USE_S3:
    DEFAULT_FILE_STORAGE = "storages.backends.s3boto3.S3Boto3Storage"
    AWS_ACCESS_KEY_ID = config("AWS_ACCESS_KEY_ID")
    AWS_SECRET_ACCESS_KEY = config("AWS_SECRET_ACCESS_KEY")
    AWS_STORAGE_BUCKET_NAME = config("AWS_STORAGE_BUCKET_NAME")
    AWS_S3_REGION_NAME = config("AWS_REGION", default="us-east-1")
    AWS_DEFAULT_ACL = "private"
    MEDIA_URL = f"https://{AWS_STORAGE_BUCKET_NAME}.s3.amazonaws.com/"
else:
    # Use local external storage
    MEDIA_ROOT = EXTERNAL_STORAGE_ROOT / "media"
    MEDIA_URL = "/media/"

# Ensure media directories exist
from pathlib import Path
Path(EXTERNAL_STORAGE_ROOT / "media" / "uploads" / "datasets").mkdir(parents=True, exist_ok=True)
Path(EXTERNAL_STORAGE_ROOT / "media" / "uploads" / "avatars").mkdir(parents=True, exist_ok=True)
Path(EXTERNAL_STORAGE_ROOT / "media" / "uploads" / "snapshots").mkdir(parents=True, exist_ok=True)

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# ──────────────────────────────────────────────
# TEMPLATES, I18N, MISC
# ──────────────────────────────────────────────
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ──────────────────────────────────────────────
# GOOGLE SHEETS
# ──────────────────────────────────────────────
GOOGLE_SHEETS_CREDENTIALS_FILE = config(
    "GOOGLE_SHEETS_CREDENTIALS_FILE", default="credentials/google_service_account.json"
)
GOOGLE_SHEETS_CLIENT_ID = config("GOOGLE_SHEETS_CLIENT_ID", default="")
GOOGLE_SHEETS_CLIENT_SECRET = config("GOOGLE_SHEETS_CLIENT_SECRET", default="")
GOOGLE_SHEETS_REDIRECT_URI = config("GOOGLE_SHEETS_REDIRECT_URI", default="http://localhost:8000/api/auth/google-sheets/callback")

# ──────────────────────────────────────────────
# GOOGLE DRIVE
# ──────────────────────────────────────────────
GOOGLE_DRIVE_CLIENT_ID = config("GOOGLE_DRIVE_CLIENT_ID", default="")
GOOGLE_DRIVE_CLIENT_SECRET = config("GOOGLE_DRIVE_CLIENT_SECRET", default="")
GOOGLE_DRIVE_PROJECT_ID = config("GOOGLE_DRIVE_PROJECT_ID", default="")
GOOGLE_DRIVE_REDIRECT_URI = config("GOOGLE_DRIVE_REDIRECT_URI", default="http://localhost:8000/api/auth/google-drive/callback")
GOOGLE_DRIVE_TOKEN_URI = config("GOOGLE_DRIVE_TOKEN_URI", default="https://oauth2.googleapis.com/token")
GOOGLE_DRIVE_AUTH_URI = config("GOOGLE_DRIVE_AUTH_URI", default="https://accounts.google.com/o/oauth2/auth")
GOOGLE_DRIVE_AUTH_PROVIDER_CERTIFICATE_URL = config(
    "GOOGLE_DRIVE_AUTH_PROVIDER_CERTIFICATE_URL",
    default="https://www.googleapis.com/oauth2/v1/certs"
)

# ──────────────────────────────────────────────
# EMAIL CONFIGURATION (SMTP)
# ──────────────────────────────────────────────
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = config("EMAIL_HOST", default="smtp.gmail.com")
EMAIL_PORT = config("EMAIL_PORT", default=587, cast=int)
EMAIL_USE_TLS = config("EMAIL_USE_TLS", default=True, cast=bool)
EMAIL_HOST_USER = config("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = config("EMAIL_HOST_PASSWORD", default="")
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL", default="noreply@autoanalyst.io")
SERVER_EMAIL = DEFAULT_FROM_EMAIL

# Email verification (django-allauth)
ACCOUNT_EMAIL_VERIFICATION = config("ACCOUNT_EMAIL_VERIFICATION", default="optional")

# ──────────────────────────────────────────────
# WEB PUSH NOTIFICATIONS (VAPID Keys)
# ──────────────────────────────────────────────
VAPID_PUBLIC_KEY = config("VAPID_PUBLIC_KEY", default="")
VAPID_PRIVATE_KEY = config("VAPID_PRIVATE_KEY", default="")

# Push notification settings
PUSH_NOTIFICATION_ENABLED = bool(VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY)

# ──────────────────────────────────────────────
# LOGGING
# ──────────────────────────────────────────────
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {module} {process:d} {thread:d} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
        "file": {
            "class": "logging.FileHandler",
            "filename": BASE_DIR / "logs" / "django.log",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console", "file"] if DEBUG else ["file"],
        "level": "INFO",
    },
    "loggers": {
        "django": {
            "handlers": ["console", "file"],
            "level": "DEBUG" if DEBUG else "INFO",
            "propagate": False,
        },
        "celery": {
            "handlers": ["console", "file"],
            "level": "DEBUG" if DEBUG else "INFO",
            "propagate": False,
        },
    },
}
GOOGLE_SHEETS_CREDENTIALS_FILE = config(
    "GOOGLE_SHEETS_CREDENTIALS_FILE", default="credentials/google_service_account.json"
)

# ──────────────────────────────────────────────
# MAX FILE UPLOAD SIZE: 50MB
# ──────────────────────────────────────────────
DATA_UPLOAD_MAX_MEMORY_SIZE = 52428800
FILE_UPLOAD_MAX_MEMORY_SIZE = 52428800
