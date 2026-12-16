"""
autorecords_air_project/settings/development.py
===============================================

Local development settings. Extends base.py with:

  - DEBUG=True and permissive ALLOWED_HOSTS
  - SQLite database (fallback when DATABASE_URL is not set in .env)
  - CORS origins for the local Vite dev server
  - Console email backend (emails print to the terminal, not sent)

Everything else — INSTALLED_APPS, MIDDLEWARE, DRF, SIMPLE_JWT, LOGGING —
is inherited unchanged from base.py.

Note on optional dev tools
--------------------------
django_extensions and debug_toolbar are deliberately NOT enabled here.
The debug toolbar's middleware intercepts every request — including
the browser's CORS preflight OPTIONS — and fails when its URL namespace
isn't wired. That breaks browser-based frontend development.

Once the app is stable, we can add the toolbar back with proper URL
wiring. For now, `runserver` and `manage.py` are enough.
"""
from .base import *  # noqa: F401,F403
from .base import env, BASE_DIR


# ============================================================
# CORE
# ============================================================

DEBUG = True
ALLOWED_HOSTS = ["*"]

# Admin site on for local work unless .env says otherwise.
ADMIN_ENABLED = env.bool("ADMIN_ENABLED", default=True)


# ============================================================
# DATABASE
# ------------------------------------------------------------
# Falls back to a local SQLite file when DATABASE_URL isn't set in
# .env. Production uses Postgres (see production.py).
# ============================================================

DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
    )
}


# ============================================================
# CORS — origins the browser will accept requests from
# ============================================================

CORS_ALLOWED_ORIGINS = [
    # Vite defaults (we added 5174 to handle the auto-port switch)
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    # CRA / Next.js default (kept for compatibility)
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


# ============================================================
# EMAIL
# ------------------------------------------------------------
# Console backend: emails print to the terminal. Useful for verifying
# notification flows without a real SMTP server.
# ============================================================

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"