# AutoRecords Air API: Django + gunicorn, running as a non-root user.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_SETTINGS_MODULE=autorecords_air_project.settings.production \
    MEDIA_ROOT=/data/media \
    BACKUP_DIR=/data/backups \
    LOG_DIR=/data/log

# postgresql-client: pg_dump / pg_restore for manage.py backup.
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client \
    && apt-get clean \
    && useradd --system --uid 10001 --home /app app \
    && mkdir -p /data/media /data/backups /data/log \
    && chown -R app /data

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY --chown=app . .

# Static files for the admin site; settings need placeholder values to load.
RUN SECRET_KEY=build-only ALLOWED_HOSTS=build DATABASE_URL=sqlite:////tmp/build.db \
    CORS_ALLOWED_ORIGINS=https://build LOG_DIR=/tmp/build-log \
    python manage.py collectstatic --noinput -v0

USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz/', timeout=4).status == 200 else 1)"
ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["gunicorn", "autorecords_air_project.wsgi", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "60", "--access-logfile", "-"]
