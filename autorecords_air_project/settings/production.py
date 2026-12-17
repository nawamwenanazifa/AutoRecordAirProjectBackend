"""Production settings. Every value that matters is required from the
environment - this file intentionally has no safe fallback for
secrets, unlike development.py."""
from .base import *  # noqa: F401,F403
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .base import BASE_DIR, MIDDLEWARE, env

DEBUG = False

# No fallback: refuse to start without a real secret key.
SECRET_KEY = env("SECRET_KEY")

ALLOWED_HOSTS = env.list("ALLOWED_HOSTS")

DATABASES = {"default": env.db("DATABASE_URL")}

CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS")

# --- Security hardening -----------------------------------------------------
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=CORS_ALLOWED_ORIGINS)

# Refuse to start with a wide-open CORS list.
if not CORS_ALLOWED_ORIGINS or any(o.strip() in {"*", ""} for o in CORS_ALLOWED_ORIGINS):
    raise ImproperlyConfigured("Set CORS_ALLOWED_ORIGINS to the frontend's exact origin(s).")

# --- Static files via whitenoise -------------------------------------------
MIDDLEWARE = MIDDLEWARE[:1] + ["whitenoise.middleware.WhiteNoiseMiddleware"] + MIDDLEWARE[1:]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# --- Email -------------------------------------------------------------------
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_USE_TLS = True
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")

# --- Error tracking ----------------------------------------------------------
SENTRY_DSN = env("SENTRY_DSN", default="")
if SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(dsn=SENTRY_DSN, integrations=[DjangoIntegration()], traces_sample_rate=0.2)

# --- File logging in addition to console ------------------------------------
# Not BASE_DIR / "logs": that folder is the Django app for broadcast logs.
LOG_DIR = Path(env("LOG_DIR", default=str(BASE_DIR / "var" / "log")))
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOGGING["handlers"]["file"] = {  # noqa: F405
    "class": "logging.handlers.RotatingFileHandler",
    "filename": LOG_DIR / "app.log",
    "maxBytes": 10 * 1024 * 1024,
    "backupCount": 5,
    "formatter": "verbose",
}
LOGGING["root"]["handlers"].append("file")  # noqa: F405
# Load balancers often probe over plain HTTP; let the health check answer
# instead of redirecting it to HTTPS.
SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]

# The refresh-token cookie is HTTPS-only in production.
REFRESH_COOKIE_SECURE = True
