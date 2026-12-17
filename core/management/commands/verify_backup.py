"""python manage.py verify_backup [path] [--restore-into DATABASE_URL]

Checks a backup (the newest in BACKUP_DIR by default):

  * every file matches the sha256 in manifest.json;
  * the uploads archive opens and lists;
  * the database dump is readable: ``pg_restore --list`` for PostgreSQL,
    an integrity check and row counts for SQLite.

With ``--restore-into`` (PostgreSQL) it also restores the dump into
that EMPTY scratch database and counts rows in key tables: a real
restore drill. Never point it at the live database.

Exits non-zero if anything is wrong, so it can alert from cron.
"""
import json
import sqlite3
import subprocess
import tarfile
from pathlib import Path

import environ
from django.core.management.base import BaseCommand, CommandError

from core.management.commands.backup import list_backups, pg_args, pg_env, sha256

KEY_TABLES = ["accounts_user", "clients_client", "finance_invoice", "finance_payment", "core_audit_log"]


class Command(BaseCommand):
    help = "Check that a backup is complete and can be restored."

    def add_arguments(self, parser):
        parser.add_argument("path", nargs="?", help="Backup folder (default: newest in BACKUP_DIR).")
        parser.add_argument("--restore-into", default=None,
                            help="postgres:// URL of an EMPTY scratch database to restore into.")

    def handle(self, *args, **opts):
        if opts["path"]:
            folder = Path(opts["path"])
        else:
            backups = list_backups()
            if not backups:
                raise CommandError("No backups found.")
            folder = backups[-1]
        manifest_path = folder / "manifest.json"
        if not manifest_path.exists():
            raise CommandError(f"{folder} has no manifest.json.")
        manifest = json.loads(manifest_path.read_text())

        for name, info in manifest["files"].items():
            path = folder / name
            if not path.exists():
                raise CommandError(f"Missing {name}.")
            if sha256(path) != info["sha256"]:
                raise CommandError(f"{name} is damaged: checksum does not match.")
        self.stdout.write(f"Checksums match for {len(manifest['files'])} files.")

        with tarfile.open(folder / "media.tar.gz", "r:gz") as tar:
            count = sum(1 for m in tar.getmembers() if m.isfile())
        self.stdout.write(f"Uploads archive opens: {count} files.")

        if manifest["engine"] == "sqlite":
            counts = self._check_sqlite(folder / "db.sqlite3")
        else:
            counts = self._check_postgres(folder / "db.dump", opts["restore_into"])
        if counts:
            self.stdout.write("Rows: " + ", ".join(f"{t}={n}" for t, n in counts.items()))
        self.stdout.write(self.style.SUCCESS(f"Backup {folder.name} is good."))

    def _check_sqlite(self, path):
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise CommandError("The database copy failed its integrity check.")
            return self._counts(lambda t: con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0],
                                {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")})
        finally:
            con.close()

    def _check_postgres(self, dump, restore_into):
        listed = subprocess.run(["pg_restore", "--list", str(dump)], capture_output=True, text=True)
        if listed.returncode != 0:
            raise CommandError(f"The database dump cannot be read: {listed.stderr.strip()}")
        self.stdout.write(f"Database dump reads: {listed.stdout.count(' TABLE DATA ')} tables of data.")
        if not restore_into:
            return {}

        db = environ.Env.db_url_config(restore_into)
        args = pg_args(db)
        env = pg_env(db)
        existing = subprocess.run(
            ["psql", *args, "-d", db["NAME"], "-tAc",
             "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'"],
            env=env, capture_output=True, text=True,
        )
        if existing.returncode != 0:
            raise CommandError(f"Cannot reach the scratch database: {existing.stderr.strip()}")
        if existing.stdout.strip() not in ("", "0"):
            raise CommandError("The scratch database is not empty. Use a new, empty database for the drill.")
        restored = subprocess.run(
            ["pg_restore", "--no-owner", "--no-privileges", "--exit-on-error", *args, "-d", db["NAME"], str(dump)],
            env=env, capture_output=True, text=True,
        )
        if restored.returncode != 0:
            raise CommandError(f"Restore failed: {restored.stderr.strip()}")

        def count(table):
            r = subprocess.run(["psql", *args, "-d", db["NAME"], "-tAc", f'SELECT count(*) FROM "{table}"'],
                               env=env, capture_output=True, text=True)
            return int(r.stdout.strip() or 0)

        tables = subprocess.run(
            ["psql", *args, "-d", db["NAME"], "-tAc",
             "SELECT table_name FROM information_schema.tables WHERE table_schema='public'"],
            env=env, capture_output=True, text=True,
        ).stdout.split()
        self.stdout.write("Restored into the scratch database.")
        return self._counts(count, set(tables))

    @staticmethod
    def _counts(count, tables):
        return {t: count(t) for t in KEY_TABLES if t in tables}
