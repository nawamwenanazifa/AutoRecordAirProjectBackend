#!/bin/sh
# Bring the database schema and roles up to date, then start the server.
set -e
if [ "${RUN_MIGRATIONS:-1}" = "1" ] && [ "$1" = "gunicorn" ]; then
    python manage.py migrate --noinput
    python manage.py seed_roles
fi
exec "$@"
