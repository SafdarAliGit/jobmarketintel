import os
import tempfile

if not os.environ.get("JMI_HOME"):
    os.environ["JMI_HOME"] = tempfile.mkdtemp(prefix="jmi-test-")
os.environ.setdefault("JMI_NLP_INPROCESS", "1")
os.environ.setdefault("JMI_TASKS_EAGER", "1")

from .base import *  # noqa: E402,F401,F403
from .base import PATHS  # noqa: E402

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": str(PATHS.data / "test.sqlite3"),
                         "TEST": {"NAME": str(PATHS.data / "test.sqlite3")},
                         "OPTIONS": {"timeout": 20}}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
LOGGING = {"version": 1, "disable_existing_loggers": False}
