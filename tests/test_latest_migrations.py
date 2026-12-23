"""Two branches that add a migration to the same app must conflict in git."""
from core.management.commands.record_latest_migrations import latest_migrations


def test_every_app_has_one_newest_migration_and_it_is_recorded():
    wrong = {}
    for path, names in latest_migrations().items():
        recorded = path.read_text(encoding="utf-8").split() if path.exists() else []
        if recorded != names:
            wrong[path.parent.parent.name] = f"newest {names}, recorded {recorded}"
    assert wrong == {}, "Run: python manage.py record_latest_migrations"
