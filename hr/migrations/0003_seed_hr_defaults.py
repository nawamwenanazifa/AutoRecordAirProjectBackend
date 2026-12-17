"""Default HR settings, PAYE bands and employee types.

PAYE bands follow the Uganda monthly schedule in force from 1 July 2026
for residents (nil up to UGX 335,000, then 20%, 25%, 30%, plus 10% on
the part above UGX 10 million) and the non-resident schedule (10% from
the first shilling, 20%, 30%, plus 10% above UGX 10 million). HR can
change every band under HR > Settings > NSSF and PAYE.
"""
from decimal import Decimal

from django.db import migrations

D = Decimal
BANDS = {
    "ugandan": [
        (D("335000"), D("410000"), D("20")),
        (D("410000"), D("485000"), D("25")),
        (D("485000"), None, D("30")),
        (D("10000000"), None, D("10")),
    ],
    "non_ugandan": [
        (D("0"), D("335000"), D("10")),
        (D("335000"), D("410000"), D("20")),
        (D("410000"), None, D("30")),
        (D("10000000"), None, D("10")),
    ],
}

EMPLOYEE_TYPES = [
    "Administrator", "Accountant", "Cashier", "Presenter", "Producer",
    "Journalist", "Technician", "Sales and Marketing", "Driver", "Security",
    "Cleaner", "Human Resource",
]


def seed(apps, schema_editor):
    HRSettings = apps.get_model("hr", "HRSettings")
    PayeBand = apps.get_model("hr", "PayeBand")
    EmployeeType = apps.get_model("hr", "EmployeeType")

    HRSettings.objects.get_or_create(pk=1)
    if not PayeBand.objects.exists():
        for nationality, bands in BANDS.items():
            for lower, upper, rate in bands:
                PayeBand.objects.create(
                    nationality=nationality, lower_bound=lower,
                    upper_bound=upper, rate_percent=rate,
                )
    if not EmployeeType.objects.exists():
        for name in EMPLOYEE_TYPES:
            EmployeeType.objects.create(name=name)


class Migration(migrations.Migration):
    dependencies = [("hr", "0002_employee_types_and_payroll")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
