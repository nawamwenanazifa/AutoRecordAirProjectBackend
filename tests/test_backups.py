"""backup writes a complete, checksummed copy; verify_backup checks it."""
import json

import pytest
from django.core.management import CommandError, call_command

from tests.helpers import make_user

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def dirs(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.BACKUP_DIR = tmp_path / "backups"
    (settings.MEDIA_ROOT / "receipts").mkdir(parents=True)
    (settings.MEDIA_ROOT / "receipts" / "r1.pdf").write_bytes(b"%PDF-1.4 test")
    return settings.BACKUP_DIR


def _backups(root):
    return sorted(p for p in root.iterdir() if p.name.startswith("autorecords-"))


def test_backup_and_verify(dirs, capsys):
    make_user("presenter")
    call_command("backup")
    [folder] = _backups(dirs)
    manifest = json.loads((folder / "manifest.json").read_text())
    assert set(manifest["files"]) == {"db.sqlite3", "media.tar.gz"}

    call_command("verify_backup")
    out = capsys.readouterr().out
    assert "is good" in out and "Uploads archive opens: 1 files" in out
    assert "accounts_user=" in out


def test_verify_catches_damage(dirs):
    call_command("backup")
    [folder] = _backups(dirs)
    with open(folder / "db.sqlite3", "ab") as f:
        f.write(b"tampered")
    with pytest.raises(CommandError, match="damaged"):
        call_command("verify_backup")


def test_old_backups_are_pruned(dirs, monkeypatch):
    import core.management.commands.backup as backup

    stamps = iter(["20260101-000000", "20260102-000000", "20260103-000000"])

    class FakeNow:
        def strftime(self, _fmt):
            return next(stamps)

        def isoformat(self):
            return "2026-01-01T00:00:00"

    monkeypatch.setattr(backup.timezone, "now", lambda: FakeNow())
    for _ in range(3):
        call_command("backup", keep=2)
    assert [p.name for p in _backups(dirs)] == ["autorecords-20260102-000000", "autorecords-20260103-000000"]


def test_verify_without_backups(dirs):
    with pytest.raises(CommandError, match="No backups"):
        call_command("verify_backup")
