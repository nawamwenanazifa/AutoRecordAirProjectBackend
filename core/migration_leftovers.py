"""core/migration_leftovers.py - let migrations run on a database that already
has the column or table they are about to add.

Some databases carry columns from early local versions of the project that
never reached the repository, so nothing says what they hold. Such a column is
renamed, not dropped and not reused: its values stay in ``<name>_old`` for
someone to look at, and the migration then adds its own.

Put ``set_aside(...)`` first in ``operations``. It does nothing when there is
no leftover. PostgreSQL only: that is where these databases are.
"""
import sys

from django.db import migrations

_COLUMN = """
    SELECT a.attnum, format_type(a.atttypid, a.atttypmod)
    FROM pg_attribute a
    WHERE a.attrelid = to_regclass(%s) AND a.attname = %s AND NOT a.attisdropped
"""
_FOREIGN_KEYS = """
    SELECT conname FROM pg_constraint
    WHERE conrelid = to_regclass(%s) AND contype = 'f'
      AND (%s::int IS NULL OR %s::int = ANY (conkey))
"""
# Renaming the index of a unique or primary key also renames the constraint.
_INDEXES = """
    SELECT c.relname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid
    WHERE i.indrelid = to_regclass(%s)
      AND (%s::int IS NULL OR %s::int = ANY (i.indkey::int[]))
"""


def _say(text):
    sys.stdout.write(f"\n    {text}")


def _rows(cursor, sql, params):
    cursor.execute(sql, params)
    return cursor.fetchall()


def _free_name(cursor, sql, name, *before):
    """``name_old``, or ``name_old2`` and so on when that is taken too."""
    number = 1
    while True:
        suffix = "_old" if number == 1 else f"_old{number}"
        candidate = name[: 63 - len(suffix)] + suffix
        if not _rows(cursor, sql, [*before, candidate]):
            return candidate
        number += 1


def _release_names(cursor, quote, table, attnum=None):
    """Drop the foreign keys, which would still stop records being deleted, and
    rename the indexes, whose names the migration may be about to use."""
    params = [quote(table), attnum, attnum]
    for (name,) in _rows(cursor, _FOREIGN_KEYS, params):
        cursor.execute(f"ALTER TABLE {quote(table)} DROP CONSTRAINT {quote(name)}")
    for (name,) in _rows(cursor, _INDEXES, params):
        new = _free_name(cursor, "SELECT 1 FROM pg_class WHERE relname = %s", name)
        cursor.execute(f"ALTER INDEX {quote(name)} RENAME TO {quote(new)}")


def _set_aside_column(cursor, quote, table, column):
    found = _rows(cursor, _COLUMN, [quote(table), column])
    if not found:
        return
    attnum, column_type = found[0]
    _release_names(cursor, quote, table, attnum)
    new = _free_name(cursor, _COLUMN, column, quote(table))
    alter = f"ALTER TABLE {quote(table)}"
    cursor.execute(f"{alter} RENAME COLUMN {quote(column)} TO {quote(new)}")
    # Django no longer fills it in, so new rows must be allowed to leave it empty.
    cursor.execute(
        f"{alter} ALTER COLUMN {quote(new)} DROP DEFAULT, ALTER COLUMN {quote(new)} DROP NOT NULL"
    )
    cursor.execute(f"SELECT count({quote(new)}) FROM {quote(table)}")
    _say(
        f"{table}.{column} ({column_type}) was already in this database. "
        f"Kept as {new}, with {cursor.fetchone()[0]} value(s)."
    )


def _set_aside_table(cursor, quote, table):
    if _rows(cursor, "SELECT to_regclass(%s)", [quote(table)])[0][0] is None:
        return
    _release_names(cursor, quote, table)
    new = _free_name(cursor, "SELECT 1 FROM pg_class WHERE relname = %s", table)
    cursor.execute(f"ALTER TABLE {quote(table)} RENAME TO {quote(new)}")
    _say(f"Table {table} was already in this database. Kept as {new}.")


def set_aside(columns=(), tables=()):
    """Operation for ``columns``, given as (table, column) pairs, and ``tables``."""

    def forwards(apps, schema_editor):
        if schema_editor.connection.vendor != "postgresql":
            return
        quote = schema_editor.quote_name
        with schema_editor.connection.cursor() as cursor:
            for table, column in columns:
                _set_aside_column(cursor, quote, table, column)
            for table in tables:
                _set_aside_table(cursor, quote, table)

    return migrations.RunPython(forwards, migrations.RunPython.noop)
