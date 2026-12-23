from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import environ
from corsheaders.defaults import default_headers

# ============================================================
# PATHS
# ============================================================

# settings/base.py -> settings -> autorecords_air_project -> backend
BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

DEFAULT_TAX_RATE = Decimal(env("DEFAULT_TAX_RATE", default="0"))
STATION_NAME = env("STATION_NAME", default="Busoga One 90.6 FM Ltd")
STATION_ADDRESS = env("STATION_ADDRESS", default="Plot 10, Kyesimira Rd, P.O. Box 691, Jinja, Uganda")
STATION_PHONES = env.list("STATION_PHONES", default=["0200907907", "0393216518", "Toll free: 0800190690"])
STATION_EMAILS = env.list("STATION_EMAILS", default=["news@busogaone.com", "admin@busogaone.com"])
STATION_WEBSITE = env("STATION_WEBSITE", default="www.busogaone.com")

# Notifications (§8): in-app always; by email and SMS the moment they happen.
NOTIFICATIONS_EMAIL_ENABLED = env.bool("NOTIFICATIONS_EMAIL_ENABLED", default=True)
NOTIFICATIONS_SMS_ENABLED = env.bool("NOTIFICATIONS_SMS_ENABLED", default=True)
# Staff get an SMS for notifications of at least this priority: low, normal, high, urgent.
NOTIFICATIONS_SMS_MIN_PRIORITY = env("NOTIFICATIONS_SMS_MIN_PRIORITY", default="normal")
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:5173")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="AutoRecords Air <no-reply@autorecords.local>")

# --- Contact details: only real numbers and addresses are accepted -----------
# Local numbers (0772 123456) are read as numbers in this country.
PHONE_DEFAULT_REGION = env("PHONE_DEFAULT_REGION", default="UG")
# Check that an email's domain exists and receives mail (DNS lookup).
EMAIL_DOMAIN_CHECK = env.bool("EMAIL_DOMAIN_CHECK", default=True)
EMAIL_DOMAIN_CHECK_TIMEOUT = env.float("EMAIL_DOMAIN_CHECK_TIMEOUT", default=4)
# Extra throwaway-mail domains to refuse, on top of the built-in list.
DISPOSABLE_EMAIL_DOMAINS = env.list("DISPOSABLE_EMAIL_DOMAINS", default=[])

# --- Outgoing email and SMS (outbox app) --------------------------------------
# Sent straight after the action commits, on a background thread. Failed
# sends are retried by `python manage.py send_pending_messages`.
EMAIL_ENABLED = env.bool("EMAIL_ENABLED", default=True)
OUTBOX_EMAIL_TIMEOUT = env.int("OUTBOX_EMAIL_TIMEOUT", default=20)
SMS_ENABLED = env.bool("SMS_ENABLED", default=True)
# Until a provider is set, texts are only written to the server log.
#   EgoSMS: outbox.sms_backends.egosms.EgoSmsBackend
#   Twilio: outbox.sms_backends.twilio.TwilioSmsBackend
SMS_BACKEND = env("SMS_BACKEND", default="outbox.sms_backends.console.ConsoleSmsBackend")
SMS_STATION_NAME = env("SMS_STATION_NAME", default="Busoga One FM")
SMS_TIMEOUT_SECONDS = env.float("SMS_TIMEOUT_SECONDS", default=15)
CLIENT_SMS_ENABLED = env.bool("CLIENT_SMS_ENABLED", default=True)
CLIENT_EMAIL_ENABLED = env.bool("CLIENT_EMAIL_ENABLED", default=True)
OUTBOX_SEND_IN_BACKGROUND = env.bool("OUTBOX_SEND_IN_BACKGROUND", default=True)
OUTBOX_MAX_ATTEMPTS = env.int("OUTBOX_MAX_ATTEMPTS", default=5)
EGOSMS_USERNAME = env("EGOSMS_USERNAME", default="")
EGOSMS_PASSWORD = env("EGOSMS_PASSWORD", default="")
EGOSMS_SENDER_ID = env("EGOSMS_SENDER_ID", default="")
EGOSMS_API_URL = env("EGOSMS_API_URL", default="")
# 0 is the most urgent, 4 is "send later". Receipts should go at once.
EGOSMS_PRIORITY = env.int("EGOSMS_PRIORITY", default=0)
# True sends to the EgoSMS test platform (comms-test.pahappa.net): no real texts.
EGOSMS_SANDBOX = env.bool("EGOSMS_SANDBOX", default=False)
TWILIO_ACCOUNT_SID = env("TWILIO_ACCOUNT_SID", default="")
TWILIO_AUTH_TOKEN = env("TWILIO_AUTH_TOKEN", default="")
TWILIO_FROM = env("TWILIO_FROM", default="")
TWILIO_MESSAGING_SERVICE_SID = env("TWILIO_MESSAGING_SERVICE_SID", default="")


# ============================================================
# CORE SECURITY
# ============================================================

SECRET_KEY = env("SECRET_KEY", default="unsafe-dev-key-change-me")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])

# ============================================================
# INSTALLED APPS
# ============================================================

DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",  # needed for BLACKLIST_AFTER_ROTATION and logout
    "corsheaders",
    "django_filters",
    "drf_spectacular",
    # django_extensions is dev-only — enabled in development.py.
]

LOCAL_APPS = [
    # --- Foundation ------------------------------------------------
    "core",
    "accounts.apps.AccountsConfig",

    # --- Business modules (§2.A–§2.F + Requisition) -----------------
    "clients.apps.ClientsConfig",
    "programs.apps.ProgramsConfig",
    "finance.apps.FinanceConfig",
    "hr.apps.HRConfig",
    "requisitions.apps.RequisitionsConfig",
    "reports.apps.ReportsConfig",
    "notifications.apps.NotificationsConfig",

    # --- Front-desk products & Jazlah Soho logs (new) --------------
    "products.apps.ProductsConfig",
    "logs.apps.LogsConfig",
    "messaging.apps.MessagingConfig",
    "outbox.apps.OutboxConfig",

    # --- Facade applications (reusable domain APIs) -----------------
    "company.apps.CompanyConfig",
    "user.apps.UserConfig",
    "membership.apps.MembershipConfig",
    "employee.apps.EmployeeConfig",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

# ============================================================
# MIDDLEWARE
# ============================================================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.CurrentUserMiddleware",
    "core.middleware.RequestLoggingMiddleware",
    "core.middleware.StaffActivityLogMiddleware",  # <-- ADDED HERE
]

ROOT_URLCONF = "autorecords_air_project.urls"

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

WSGI_APPLICATION = "autorecords_air_project.wsgi.application"
ASGI_APPLICATION = "autorecords_air_project.asgi.application"

# ============================================================
# AUTH
# ============================================================

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

AUTH_USER_MODEL = "accounts.User"

# Account lockout: this many wrong passwords for one username within the
# window locks that username for the same number of minutes.
LOGIN_LOCKOUT_THRESHOLD = env.int("LOGIN_LOCKOUT_THRESHOLD", default=5)
LOGIN_LOCKOUT_MINUTES = env.int("LOGIN_LOCKOUT_MINUTES", default=15)
# Roles that must use two-step sign-in (authenticator app). Superusers
# always must. Set to an empty value to make it optional for everyone.
TWO_FACTOR_REQUIRED_ROLES = env.list(
    "TWO_FACTOR_REQUIRED_ROLES",
    default=["director", "station_manager", "admin", "finance_manager", "finance", "accountant", "hr_officer"],
)
# Emailed password-reset links expire after this many seconds.
PASSWORD_RESET_TIMEOUT = env.int("PASSWORD_RESET_TIMEOUT", default=3600)

# Employees without system access cannot sign in (accounts.auth).
AUTHENTICATION_BACKENDS = ["accounts.auth.SystemUserBackend"]

# ============================================================
# I18N
# ============================================================

LANGUAGE_CODE = "en-us"
TIME_ZONE = env("TIME_ZONE", default="Africa/Kampala")
USE_I18N = True
USE_TZ = True

# ============================================================
# STATIC / MEDIA
# ============================================================

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = Path(env("MEDIA_ROOT", default=str(BASE_DIR / "media")))
# Uploads: size limit, and how long a signed download link works.
# Files are never served from MEDIA_URL; see core/files.py.
MAX_UPLOAD_MB = env.int("MAX_UPLOAD_MB", default=10)
FILE_LINK_MAX_AGE = env.int("FILE_LINK_MAX_AGE", default=600)
# Backups (python manage.py backup / verify_backup; docs/BACKUPS.md).
BACKUP_DIR = Path(env("BACKUP_DIR", default=str(BASE_DIR / "var" / "backups")))
BACKUP_KEEP = env.int("BACKUP_KEEP", default=14)
# Retention (python manage.py apply_retention; docs/DATA_PROTECTION.md).
ACTIVITY_LOG_RETENTION_DAYS = env.int("ACTIVITY_LOG_RETENTION_DAYS", default=365)
NOTIFICATION_RETENTION_DAYS = env.int("NOTIFICATION_RETENTION_DAYS", default=180)
# Requests above this are refused before they reach a view.
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ============================================================
# DJANGO REST FRAMEWORK
# ============================================================

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "accounts.auth.SystemUserJWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_PAGINATION_CLASS": "core.pagination.StandardPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    # JSON only: no browsable HTML API that lists and demonstrates
    # endpoints to whoever opens them in a browser.
    "DEFAULT_RENDERER_CLASSES": ("rest_framework.renderers.JSONRenderer",),
    "DEFAULT_PARSER_CLASSES": (
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
        "rest_framework.parsers.FormParser",
    ),
    "DEFAULT_THROTTLE_RATES": {
        # Per client address. Staff behind one office connection share an
        # address, so keep "auth" (sign-in) above the busiest morning rush.
        "auth": env("AUTH_THROTTLE_RATE", default="20/min"),
        "token": env("TOKEN_THROTTLE_RATE", default="240/min"),
        # Crash reports from the browser app (POST /api/v1/client-errors/).
        "client_errors": env("CLIENT_ERROR_THROTTLE_RATE", default="30/min"),
    },
    # Behind a reverse proxy set NUM_PROXIES (usually 1) so the limit
    # counts the real client address, not the proxy's.
    "NUM_PROXIES": env.int("NUM_PROXIES", default=None),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "core.api.exceptions.custom_exception_handler",
}

SIMPLE_JWT = {
    "UPDATE_LAST_LOGIN": True,  # shown on the System users page
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# The refresh token travels only in an HttpOnly cookie (accounts/api/
# token_cookie.py). Secure (HTTPS-only) unless DEBUG; SameSite=Strict
# assumes the app and the API share a site. If they live on different
# sites, set REFRESH_COOKIE_SAMESITE=None (HTTPS required).
REFRESH_COOKIE_NAME = "ara_refresh"
REFRESH_COOKIE_SAMESITE = env("REFRESH_COOKIE_SAMESITE", default="Strict")

# The Django admin site is an extra way into the data. It is off unless
# ADMIN_ENABLED is set, and can live at an unguessable path (ADMIN_URL).
ADMIN_ENABLED = env.bool("ADMIN_ENABLED", default=False)
ADMIN_URL = env("ADMIN_URL", default="admin/")

# The API schema and docs are never served over HTTP (no schema or docs
# URLs are mounted); generate the schema offline with
# `python manage.py spectacular` when it is needed.
SPECTACULAR_SETTINGS = {
    "TITLE": "AutoRecords Air API",
    "DESCRIPTION": "HR & finance management system for radio station operations.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# ============================================================
# CORS (Cross-Origin Resource Sharing)
# ============================================================

CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOW_CREDENTIALS = True
# Only the API is meant for the browser app.
CORS_URLS_REGEX = r"^/api/.*$"
CORS_ALLOW_HEADERS = (*default_headers, "idempotency-key")

CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
]

# ============================================================
# LOGGING
# ============================================================

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {"format": "[{asctime}] {levelname} {name} {module}: {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "verbose"},
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "django.db.backends": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "core": {"handlers": ["console"], "level": "DEBUG", "propagate": False},
        "outbox": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
