from django.core.management.base import BaseCommand
from django.apps import apps

class Command(BaseCommand):
    help = "Seeds generic programs, departments, and categories from the AutoRecords Air spec."

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding generic data...\n")

        # 1. Seed Program Categories (Spec 2.B)
        try:
            ProgramCategory = apps.get_model('programs', 'ProgramCategory')
            categories = [
                "News", "Sports", "Talk Shows", "Advertisements",
                "Music", "Religious", "Community", "Entertainment",
                "Education", "Announcements"
            ]
            for cat in categories:
                ProgramCategory.objects.get_or_create(name=cat)
            self.stdout.write(self.style.SUCCESS(f"✅ Seeded {len(categories)} Program Categories"))
        except LookupError:
            self.stdout.write(self.style.WARNING("⚠️ ProgramCategory model not found. Skipped."))

        # 2. Seed Departments (Spec 3)
        try:
            Department = apps.get_model('accounts', 'Department')
            
            departments = {
                "Reception / Front Desk / Cashier": "REC",
                "Finance": "FIN",
                "Programs Director": "PROG_DIR",
                "Presenters": "PRES",
                "Station Manager / Administrator": "SM",
                "Director": "DIR",
                "Production Manager": "PROD",
                "Other Operational Units": "OTHER"
            }
            
            for name, code in departments.items():
                # 1. Check if the exact name exists
                dept = Department.objects.filter(name=name).first()
                if dept:
                    # If it exists but has no code, try to assign it
                    if not dept.code and not Department.objects.filter(code=code).exists():
                        dept.code = code
                        dept.save()
                    continue
                
                # 2. The name doesn't exist. Check if the code is already taken by something else.
                if Department.objects.filter(code=code).exists():
                    existing = Department.objects.get(code=code)
                    self.stdout.write(self.style.WARNING(f"⚠️ Skipped '{name}': code '{code}' is already used by '{existing.name}'"))
                    continue
                
                # 3. Neither the name nor the code exist. Safe to create.
                Department.objects.create(name=name, code=code)
                
            self.stdout.write(self.style.SUCCESS("✅ Department seeding finished"))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"❌ Error seeding departments: {e}"))

        # 3. Seed generic Programs
        try:
            Program = apps.get_model('programs', 'Program')
            generic_programs = [
                "Morning Drive", "Mid-Morning Show", "Lunchtime News", 
                "Afternoon Drive", "Evening Show", "Night Show", "Weekend Hits"
            ]
            
            if Program.objects.count() == 0:
                for prog_name in generic_programs:
                    try:
                        Program.objects.create(
                            name=prog_name,
                            description="Generic station program"
                        )
                    except Exception:
                        pass
                self.stdout.write(self.style.SUCCESS(f"✅ Seeded {len(generic_programs)} Generic Programs"))
            else:
                self.stdout.write(self.style.SUCCESS("ℹ️ Programs already exist. Skipped seeding programs."))
        except LookupError:
            self.stdout.write(self.style.WARNING("⚠️ Program model not found. Skipped."))
        
        self.stdout.write(self.style.SUCCESS("\n🎉 Seeding complete!"))