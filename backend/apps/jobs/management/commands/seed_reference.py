from django.core.management.base import BaseCommand

from backend.apps.jobs.seed import seed_reference


class Command(BaseCommand):
    help = "Seed reference vocabularies (roles, categories, skill taxonomy, qualifications). Idempotent."

    def add_arguments(self, parser):
        parser.add_argument("--update-permissions", action="store_true")

    def handle(self, *args, **opts):
        stats = seed_reference(update_permissions=opts["update_permissions"])
        self.stdout.write(self.style.SUCCESS(f"Reference data seeded: {stats}"))
