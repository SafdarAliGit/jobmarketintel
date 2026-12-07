from django.core.management.base import BaseCommand

from jmi_shared.logging_setup import configure


class Command(BaseCommand):
    help = "Run the online job collector (search APIs / permitted scraping) and its scheduler."

    def handle(self, *args, **opts):
        configure("collector")
        from backend.apps.core.worker import Loop
        from backend.apps.online.tasks import schedule_due
        Loop("collector", include=("online.",), tick=schedule_due).run()
