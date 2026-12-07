from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from database.backup import backup_sqlite
from jmi_shared.paths import get_paths


class Command(BaseCommand):
    help = "Create a verified database backup."

    def add_arguments(self, parser):
        parser.add_argument("--label", default="manual")

    def handle(self, *args, **o):
        db = settings.DATABASES["default"]
        if db["ENGINE"].endswith("sqlite3"):
            out = backup_sqlite(db["NAME"], get_paths().backups, o["label"])
        else:
            from database.backup import backup_postgres
            from jmi_shared.config import load_config
            out = backup_postgres(load_config()["database"], db["PASSWORD"], get_paths().backups, o["label"])
        if not out:
            raise CommandError("backup failed")
        self.stdout.write(str(out))
