"""python manage.py backup — a complete, checkable backup.

Writes one folder per run to BACKUP_DIR:

    autorecords-20261217-020000/
        db.dump          PostgreSQL custom-format dump (pg_dump -Fc)
        (or db.sqlite3   for a SQLite database)
        media.tar.gz     every uploaded file
        manifest.json    when, which database, sha256 of each file

then deletes the oldest folders beyond BACKUP_KEEP. Exit code is 0 only
when everything was written; schedule it nightly (see docs/BACKUPS.md)
and copy BACKUP_DIR off the server. ``verify_backup`` checks a backup.
"""
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import tarfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone

PREFIX = "autorecords-"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def backup_root():
    return Path(getattr(settings, "BACKUP_DIR", Path(settings.BASE_DIR) / "var" / "backups"))


def list_backups(root=None):
    root = Path(root or backup_root())
    if not root.exists():
        return []
    return sorted(p for p in root.iterdir() if p.is_dir() and p.name.startswith(PREFIX))


def pg_env(db):
    env = os.environ.copy()
    if db.get("PASSWORD"):
        env["PGPASSWORD"] = str(db["PASSWORD"])  # never on the command line
    return env


def pg_args(db):
    args = []
    for flag, key in (("-h", "HOST"), ("-p", "PORT"), ("-U", "USER")):
        if db.get(key):
            args += [flag, str(db[key])]
    return args


class Command(BaseCommand):
    help = "Back up the database and uploaded files to BACKUP_DIR, keeping the newest BACKUP_KEEP."

    def add_arguments(self, parser):
        parser.add_argument("--keep", type=int, default=None, help="How many backups to keep (default BACKUP_KEEP).")
        parser.add_argument("--dir", default=None, help="Write here instead of BACKUP_DIR.")

    def handle(self, *args, **opts):
        root = Path(opts["dir"] or backup_root())
        keep = opts["keep"] if opts["keep"] is not None else int(getattr(settings, "BACKUP_KEEP", 14))
        stamp = timezone.now().strftime("%Y%m%d-%H%M%S")
        target = root / f"{PREFIX}{stamp}"
        work = root / f".partial-{stamp}"
        work.mkdir(parents=True, exist_ok=False)
        os.chmod(work, 0o700)

        try:
            engine = connection.settings_dict["ENGINE"]
            if "postgresql" in engine:
                db_file = self._dump_postgres(work)
            elif "sqlite" in engine:
                db_file = self._copy_sqlite(work)
            else:
                raise CommandError(f"Backups are not supported for {engine}.")
            media_file = self._archive_media(work)

            files = {p.name: {"sha256": sha256(p), "bytes": p.stat().st_size} for p in (db_file, media_file)}
            manifest = {
                "created_at": timezone.now().isoformat(),
                "engine": "postgresql" if "postgresql" in engine else "sqlite",
                "database": str(connection.settings_dict.get("NAME")),
                "files": files,
            }
            (work / "manifest.json").write_text(json.dumps(manifest, indent=2))
            work.rename(target)  # only a complete backup gets a real name
        except Exception:
            shutil.rmtree(work, ignore_errors=True)
            raise

        removed = self._prune(root, keep)
        total = sum(f["bytes"] for f in files.values())
        self.stdout.write(self.style.SUCCESS(
            f"Backup written to {target} ({total / 1024 / 1024:.1f} MB). Removed {removed} old backup(s)."
        ))

    def _dump_postgres(self, work):
        db = connection.settings_dict
        out = work / "db.dump"
        cmd = ["pg_dump", "-Fc", "--no-owner", "--no-privileges", "-f", str(out), *pg_args(db), str(db["NAME"])]
        result = subprocess.run(cmd, env=pg_env(db), capture_output=True, text=True)
        if result.returncode != 0:
            raise CommandError(f"pg_dump failed: {result.stderr.strip()}")
        return out

    def _copy_sqlite(self, work):
        out = work / "db.sqlite3"
        name = str(connection.settings_dict["NAME"])
        src = sqlite3.connect(name, uri=name.startswith("file:"))
        dst = sqlite3.connect(str(out))
        try:
            src.backup(dst)  # consistent copy even while the app writes
        finally:
            dst.close()
            src.close()
        return out

    def _archive_media(self, work):
        out = work / "media.tar.gz"
        media = Path(settings.MEDIA_ROOT)
        with tarfile.open(out, "w:gz") as tar:
            if media.exists():
                tar.add(media, arcname="media")
        return out

    def _prune(self, root, keep):
        backups = list_backups(root)
        old = backups[:-keep] if keep > 0 else []
        for path in old:
            shutil.rmtree(path)
        return len(old)
