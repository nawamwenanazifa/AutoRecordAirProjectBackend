"""
core/management/commands/record_latest_migrations.py
====================================================

Write each app's newest migration to ``<app>/migrations/latest.txt``.

    python manage.py record_latest_migrations

Run it after ``makemigrations`` and commit the file. When two branches both
add a migration to one app, both change this line, so git reports a conflict
before the second one is merged. Without it both merge cleanly and ``migrate``
then refuses to run. The tests fail when the file is out of date.
"""
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db.migrations.loader import MigrationLoader

FILE_NAME = "latest.txt"


def latest_migrations():
    """{path of latest.txt: names of the app's newest migrations}, for our own
    apps. More than one name means two migrations clash."""
    graph = MigrationLoader(None).graph
    result = {}
    for config in apps.get_app_configs():
        folder = Path(config.path) / "migrations"
        names = sorted(name for _, name in graph.leaf_nodes(config.label))
        if names and Path(settings.BASE_DIR) in folder.parents and "site-packages" not in folder.parts:
            result[folder / FILE_NAME] = names
    return result


class Command(BaseCommand):
    help = "Record each app's newest migration, so clashing branches conflict in git."

    def handle(self, *args, **options):
        for path, names in latest_migrations().items():
            if len(names) > 1:
                raise CommandError(
                    f"{path.parent}: {' and '.join(names)} both come last. Rename yours to follow the other "
                    "if it is not merged yet, or run: python manage.py makemigrations --merge"
                )
            path.write_text(f"{names[0]}\n", encoding="utf-8")
        self.stdout.write(self.style.SUCCESS("Recorded the newest migration of every app."))
