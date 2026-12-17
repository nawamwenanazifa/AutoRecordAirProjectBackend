# Backups and restore

AutoRecords Air keeps money, payroll and staff records. If the server's
disk fails or someone deletes data by mistake, these backups are the
only way back. Set this up before go-live and test a restore once a month.

## What a backup contains

`python manage.py backup` writes one folder to `BACKUP_DIR`
(default `var/backups/`):

| File | What it is |
|---|---|
| `db.dump` | The whole PostgreSQL database (`pg_dump` custom format) |
| `media.tar.gz` | Every uploaded file: receipts, documents, proofs of airing, attachments |
| `manifest.json` | Date, database name and a SHA-256 checksum of each file |

A folder only gets its final name (`autorecords-YYYYMMDD-HHMMSS`) once
everything was written. Half-written runs are removed. The newest
`BACKUP_KEEP` backups (default 14) are kept. Older ones are deleted.

`pg_dump` must be the same major version as the database server or newer
(for PostgreSQL 16: `apt install postgresql-client-16`).

## 1. Run it every night

As the user that runs the app, `crontab -e`:

```cron
# 02:00 every night: back up, then check the backup; mail on failure.
0 2 * * * cd /srv/autorecords/backend && . .venv/bin/activate && \
  DJANGO_SETTINGS_MODULE=autorecords_air_project.settings.production \
  python manage.py backup && python manage.py verify_backup \
  >> /var/log/autorecords-backup.log 2>&1 || echo "AutoRecords backup FAILED" | mail -s "Backup failed" admin@example.com
```

With Docker (see `docs/DEPLOYMENT.md`), run the same command inside the
app container:

```cron
0 2 * * * cd /srv/autorecords && docker compose exec -T api sh -c "python manage.py backup && python manage.py verify_backup"
```

## 2. Copy backups off the server

A backup on the same disk as the database is lost with that disk.
Copy `BACKUP_DIR` somewhere else every night, after the backup, with
any one of these:

- **Another machine at the station:**
  `rsync -a --delete /srv/autorecords/backups/ backup@nas.local:/backups/autorecords/`
- **Cloud storage** (Google Drive, OneDrive, Backblaze B2, S3...) with
  [rclone](https://rclone.org): `rclone sync /srv/autorecords/backups remote:autorecords-backups`
- **Encrypted copy:** wrap either with `rclone crypt`, or `gpg --symmetric`
  the folder, because backups contain salaries and personal data (Data
  Protection and Privacy Act 2019).

Keep at least one copy that the server itself cannot delete, such as a
bucket with versioning or object lock, so ransomware on the server cannot
also wipe the backups.

## 3. Check backups

`python manage.py verify_backup` checks the newest backup:

- Every file still matches its checksum.
- The uploads archive opens.
- The database dump can be read.

It exits with an error if anything is wrong.

**Monthly restore drill.** This proves a backup really restores:

```bash
createdb autorecords_drill        # a NEW, empty database
python manage.py verify_backup --restore-into postgres://USER:PASS@localhost:5432/autorecords_drill
dropdb autorecords_drill
```

The drill restores the dump into the scratch database and prints how
many users, clients, invoices, payments and audit entries came back. It
refuses to run against a database that already has tables.

## 4. Restore for real

Only after an incident, with the app stopped:

```bash
# 1. Stop the app so nothing writes during the restore.
docker compose stop api        # or: systemctl stop autorecords

# 2. Database: recreate it empty and restore the chosen backup.
dropdb autorecords && createdb autorecords
pg_restore --no-owner --no-privileges -d autorecords backups/autorecords-YYYYMMDD-HHMMSS/db.dump

# 3. Uploaded files.
tar -xzf backups/autorecords-YYYYMMDD-HHMMSS/media.tar.gz -C /tmp/restore
rsync -a --delete /tmp/restore/media/ "$MEDIA_ROOT"/

# 4. Start the app and check it.
docker compose start api
curl -fsS https://YOUR-DOMAIN/healthz/
```

Anything entered after that backup was taken is lost, so check recent
payments and receipts against paper records.
