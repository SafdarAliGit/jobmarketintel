import os

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from backend.apps.accounts.models import Role, User
from backend.apps.jobs.seed import seed_reference


class Command(BaseCommand):
    help = "Create (or reset) the administrator account. Password is read from JMI_ADMIN_PASSWORD."

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)
        parser.add_argument("--email", default="")
        parser.add_argument("--reset", action="store_true", help="reset password if the user exists")

    def handle(self, *args, **o):
        password = os.environ.get("JMI_ADMIN_PASSWORD")
        if not password:
            raise CommandError("JMI_ADMIN_PASSWORD environment variable is required")
        seed_reference()
        role = Role.objects.get(code="admin")
        user = User.objects.filter(username=o["username"]).first()
        if user and not o["reset"]:
            raise CommandError(f"user {o['username']} already exists (use --reset)")
        try:
            validate_password(password, user)
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from exc
        if user is None:
            user = User(username=o["username"])
        user.email = o["email"] or user.email
        user.role = role
        user.is_staff = user.is_superuser = True
        user.is_active = True
        user.set_password(password)
        user.save()
        self.stdout.write(self.style.SUCCESS(f"Administrator '{user.username}' ready"))
