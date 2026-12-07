import os

import pytest


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    from backend.apps.jobs.seed import seed_reference
    with django_db_blocker.unblock():
        seed_reference()


def make_user(username, role, org=None, password="Str0ng-pass!"):
    from backend.apps.accounts.models import Role, User
    u = User.objects.create(username=username, role=Role.objects.get(code=role), organization=org,
                            is_superuser=role == "admin", is_staff=role == "admin")
    u.set_password(password)
    u.save()
    return u


@pytest.fixture
def admin_user(db):
    return make_user("admin1", "admin")


@pytest.fixture
def student_user(db):
    return make_user("student1", "student")


@pytest.fixture
def admin_client(client, admin_user):
    client.force_login(admin_user)
    return client


@pytest.fixture
def student_client(db, student_user):
    from django.test import Client
    c = Client()
    c.force_login(student_user)
    return c


FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
