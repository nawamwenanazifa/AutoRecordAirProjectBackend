# Deploying AutoRecords Air

One server runs everything with Docker:

| Container | What it does |
|---|---|
| `db` | PostgreSQL 16. Not reachable from outside. |
| `api` | This Django API (gunicorn), as a non-root user. Applies database updates on start. |
| `web` | Caddy: serves the web app, forwards `/api/` to `api`, and gets and renews the HTTPS certificate by itself. |

Uploaded files, the database and certificates live in Docker volumes, so
rebuilding or updating the containers keeps them.

## What you need

- A Linux server (Ubuntu 24.04 is fine) with 2 CPU, 4 GB RAM and 40 GB disk,
  with [Docker Engine and the compose plugin](https://docs.docker.com/engine/install/ubuntu/).
- A domain name, for example `records.busogaone.com`, whose DNS A record
  points at the server. Ports 80 and 443 must be open to the internet,
  so the HTTPS certificate can be issued.
- An email account the system can send from (SMTP), for password reset
  links and notifications.

## First install

```bash
sudo mkdir -p /srv/autorecords && cd /srv/autorecords
git clone https://github.com/nawamwenanazifa/autorecordairprojectbackend.git
git clone https://github.com/nawamwenanazifa/autorecordairprojectfrontend.git
cd autorecordairprojectbackend

cp .env.docker.example .env
chmod 600 .env
nano .env        # DOMAIN, SECRET_KEY, POSTGRES_PASSWORD, EMAIL_*, SMS provider keys
```

Generate `SECRET_KEY` and `POSTGRES_PASSWORD` with
`python3 -c "import secrets; print(secrets.token_urlsafe(64))"`.
**Never reuse them from another system, and never commit `.env`.**

```bash
docker compose up -d --build
docker compose ps                     # all four should be "Up"; api "healthy"
curl -fsS https://YOUR-DOMAIN/healthz/   # {"status": "ok"}
```

Create the first Director account:

```bash
docker compose exec api python manage.py createsuperuser
```

They sign in at `https://YOUR-DOMAIN/` and are asked to set up two-step
sign-in straight away.

Then create everyone else, the system administrators included: see
[USERS.md](USERS.md).

Emails and SMS are set up in `.env` too: see [MESSAGING.md](MESSAGING.md).

## Updating to a new version

```bash
cd /srv/autorecords
git -C autorecordairprojectbackend pull
git -C autorecordairprojectfrontend pull
cd autorecordairprojectbackend
docker compose exec -T api python manage.py backup    # safety copy first
docker compose up -d --build
```

The API applies database changes (migrations) when it starts. Check
`docker compose logs api` and `/healthz/` afterwards.

## Backups

Follow [docs/BACKUPS.md](BACKUPS.md). In short, add a nightly cron job:

```cron
0 2 * * * cd /srv/autorecords/autorecordairprojectbackend && docker compose exec -T api sh -c "python manage.py backup && python manage.py verify_backup"
```

Backups land in `BACKUP_HOST_DIR` (default `./backups` next to this
file). Copy that folder off the server every night.

## Monitoring

- **Uptime:** point a free uptime monitor (UptimeRobot, Better Stack,
  Uptime Kuma...) at `https://YOUR-DOMAIN/healthz/`. It returns 200 only
  when the API and the database both answer.
- **Errors:** set `SENTRY_DSN` in `.env` to get an email for every server
  error, with the details needed to fix it.
- **Logs:** `docker compose logs -f api web`. Application logs also rotate
  in the `logs` volume.

## Security checklist

- [ ] `.env` is `chmod 600` and only on the server.
- [ ] `DEBUG` is not set (production settings force it off).
- [ ] The server's firewall allows only 22, 80 and 443 (`ufw allow OpenSSH; ufw allow 80; ufw allow 443; ufw enable`).
- [ ] SSH uses keys, not passwords.
- [ ] Ubuntu security updates install automatically (`unattended-upgrades`).
- [ ] Nightly backups run, are copied off the server, and a restore drill was done.
- [ ] Every Director, Finance and HR account has two-step sign-in on (they are made to).

## Without Docker

The same parts can run directly on a server: PostgreSQL 16, the API with
`gunicorn autorecords_air_project.wsgi` (production settings, the
variables in `.env.example`), and nginx or Caddy serving the frontend's
`dist/` folder and proxying `/api/` and `/healthz/` to gunicorn over
HTTPS. Set `NUM_PROXIES=1` when a proxy is in front. Add
`python manage.py send_pending_messages` to cron every minute so failed
emails and SMS are retried ([MESSAGING.md](MESSAGING.md)).
