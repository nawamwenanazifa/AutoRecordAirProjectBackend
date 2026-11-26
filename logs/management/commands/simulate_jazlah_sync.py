from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
import random
from logs.models import BroadcastLog

class Command(BaseCommand):
    help = "Simulates fetching broadcast logs from the Jazlah Soho API."

    def handle(self, *args, **kwargs):
        self.stdout.write("Connecting to Jazlah Soho API...")
        
        programs = [
            "Morning Drive", "Mid-Morning Show", "Lunchtime News", 
            "Afternoon Drive", "Evening Show", "Night Show", "Weekend Hits"
        ]
        
        logs_created = 0

        # Simulate fetching 15 logs from the API
        for i in range(15):
            program = random.choice(programs)
            # Random date within the last 7 days
            air_date = timezone.now() - timedelta(days=random.randint(0, 7), hours=random.randint(1, 12))
            # Random duration between 30 mins (1800s) and 2 hours (7200s)
            duration = random.randint(1800, 7200)
            
            BroadcastLog.objects.create(
                program_name=program,
                air_date=air_date,
                duration_seconds=duration,
                log_details={
                    "source": "jazlah_soho_api", 
                    "sync_id": f"js-{random.randint(10000, 99999)}",
                    "status": "aired"
                }
            )
            logs_created += 1

        self.stdout.write(self.style.SUCCESS(f"Successfully synced {logs_created} broadcast logs from Jazlah Soho!"))