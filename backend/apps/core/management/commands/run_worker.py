from django.core.management.base import BaseCommand

from jmi_shared.logging_setup import configure


class Command(BaseCommand):
    help = "Run the background worker (imports, NLP, analytics, reports)."

    def handle(self, *args, **opts):
        configure("worker")
        from backend.apps.core.worker import Loop
        Loop("worker", exclude=("online.",)).run()
