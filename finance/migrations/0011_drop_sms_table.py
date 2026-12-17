"""Remove the client SMS feature's table.

The ``sms`` app (Africa's Talking integration) was taken out of the
project, so its table and migration records are removed here. Safe on a
database that never had it.
"""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("finance", "0010_invoice_program"),
    ]

    operations = [
        migrations.RunSQL(
            sql=[
                "DROP TABLE IF EXISTS sms_smsmessage",
                "DELETE FROM django_migrations WHERE app = 'sms'",
            ],
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
