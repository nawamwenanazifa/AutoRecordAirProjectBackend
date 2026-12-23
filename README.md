# AutoRecords Air — API

The Django REST API behind AutoRecords Air, the HR, finance and operations
system for the radio station. The browser app lives in the
`autorecordairprojectfrontend` repository.

## Run it locally

Requires Python 3.13.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env              # DEBUG and the rest; SQLite is used if DATABASE_URL is unset
python manage.py migrate
python manage.py seed_roles
python manage.py seed_departments
python manage.py createsuperuser
python manage.py runserver        # http://127.0.0.1:8000
```

Development settings (`autorecords_air_project.settings.development`) are
the default for `manage.py` and the tests.

## Checks

```bash
python -m pytest -q                              # full test suite
python manage.py makemigrations --check --dry-run
```

After `makemigrations`, run `python manage.py record_latest_migrations` and
commit `<app>/migrations/latest.txt`. If two branches add a migration to the
same app, git then shows a conflict in that file before the second one merges.

Every pull request runs these, a production security-settings check and a
dependency vulnerability scan (`.github/workflows/ci.yml`).

## Deploying

The simplest route is Docker: `docker-compose.yml` runs PostgreSQL, this
API and the web app (Caddy, with automatic HTTPS) on one server. Step by
step: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Backups and restore:
[docs/BACKUPS.md](docs/BACKUPS.md). Personal data, retention and the
Data Protection and Privacy Act: [docs/DATA_PROTECTION.md](docs/DATA_PROTECTION.md).

Creating users and system administrators: [docs/USERS.md](docs/USERS.md).

Production settings (`autorecords_air_project.settings.production`)
refuse to start without `SECRET_KEY`, `ALLOWED_HOSTS`, `DATABASE_URL`
and an exact `CORS_ALLOWED_ORIGINS`; see `.env.example`.

`GET /healthz/` answers `{"status": "ok"}` (or 503 if the database is
down) without a token: point an uptime monitor at it.

## Layout

- `accounts/` — users, roles, capabilities, sign-in.
- `clients/`, `programs/`, `finance/`, `hr/`, `requisitions/`, `products/`,
  `logs/`, `messaging/`, `notifications/`, `reports/` — business areas, each
  with `models`, `services`, `api/`.
- `core/` — shared base models, access rules, middleware, error handling.
- `company/`, `user/`, `membership/`, `employee/` — facade APIs over the
  above for reuse.
- `tests/` — cross-cutting tests (access control, audit log, workflows).
