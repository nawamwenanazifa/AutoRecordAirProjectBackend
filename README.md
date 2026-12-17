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

Every pull request runs these, a production security-settings check and a
dependency vulnerability scan (`.github/workflows/ci.yml`).

## Deploying

Use `DJANGO_SETTINGS_MODULE=autorecords_air_project.settings.production`.
It refuses to start without `SECRET_KEY`, `ALLOWED_HOSTS`, `DATABASE_URL`
and an exact `CORS_ALLOWED_ORIGINS`; see `.env.example` for every setting.

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
gunicorn autorecords_air_project.wsgi
```

Run it behind nginx or a load balancer that terminates HTTPS, and set
`NUM_PROXIES=1` so sign-in rate limits see real client addresses.
Set `SENTRY_DSN` to receive error reports.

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
