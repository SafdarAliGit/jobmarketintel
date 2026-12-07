import os
from pathlib import Path

from jmi_shared import netguard
from jmi_shared.config import frontend_dist, load_config
from jmi_shared.logging_setup import django_logging_dict
from jmi_shared.paths import get_paths
from jmi_shared.secrets import decrypt_str, django_secret_key

PATHS = get_paths().ensure()
JMI_CONFIG = load_config()
BASE_DIR = Path(__file__).resolve().parent.parent.parent  # backend/

SECRET_KEY = django_secret_key()
DEBUG = False
_srv = JMI_CONFIG["server"]
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "[::1]"] + (["*"] if _srv.get("allow_lan") else [])

INSTALLED_APPS = [
    "django.contrib.admin",  # Django admin interface at /admin/ (staff only)
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "ninja",  # bundled Swagger UI (served locally, no CDN)
    "backend.apps.accounts",
    "backend.apps.core",
    "backend.apps.jobs",
    "backend.apps.imports",
    "backend.apps.analytics",
    "backend.apps.online",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "backend.apps.core.middleware.SecurityHeadersMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "backend.config.urls"
WSGI_APPLICATION = "backend.config.wsgi.application"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [], "APP_DIRS": True,
    "OPTIONS": {"context_processors": ["django.template.context_processors.request",
                                       "django.contrib.auth.context_processors.auth",
                                       "django.contrib.messages.context_processors.messages"]},
}]

_db = JMI_CONFIG["database"]
if _db.get("engine") == "postgresql":
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": _db["pg_host"], "PORT": _db["pg_port"], "NAME": _db["pg_name"], "USER": _db["pg_user"],
        "PASSWORD": decrypt_str(_db.get("pg_password_encrypted")),
        "CONN_MAX_AGE": 60,
    }}
    netguard.allow_hosts([_db["pg_host"]])
else:
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("JMI_DB_PATH") or str(PATHS.db_file),  # override used for safe upgrade migrations
        "OPTIONS": {
            "timeout": 20,
            "transaction_mode": "IMMEDIATE",
            "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA busy_timeout=20000;",
        },
    }}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = PATHS.data / "static"
STATIC_ROOT.mkdir(parents=True, exist_ok=True)
FRONTEND_DIST = frontend_dist(JMI_CONFIG)
WHITENOISE_ROOT = FRONTEND_DIST if FRONTEND_DIST.exists() else None
WHITENOISE_INDEX_FILE = False
WHITENOISE_USE_FINDERS = True  # serve app static files (Swagger UI) without a collectstatic step
WHITENOISE_MAX_AGE = 3600
MEDIA_ROOT = PATHS.uploads

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Strict"
SESSION_COOKIE_AGE = 60 * 60 * 12
SESSION_COOKIE_NAME = "jmi_session"
CSRF_COOKIE_SAMESITE = "Strict"
CSRF_COOKIE_HTTPONLY = False  # SPA reads it to send X-CSRFToken
CSRF_COOKIE_NAME = "jmi_csrftoken"
CSRF_TRUSTED_ORIGINS = [f"http://127.0.0.1:{_srv['web_port']}", f"http://localhost:{_srv['web_port']}",
                        f"http://127.0.0.1:{JMI_CONFIG['frontend']['dev_port']}",
                        f"http://localhost:{JMI_CONFIG['frontend']['dev_port']}"]
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
JMI_MAX_IMPORT_BYTES = 200 * 1024 * 1024

NINJA_PAGINATION_PER_PAGE = 25

LOGGING = django_logging_dict("web")

# Defence in depth: no non-loopback sockets unless the policy allows it.
netguard.install_socket_guard()
