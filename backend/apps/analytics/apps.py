from django.apps import AppConfig


class Config(AppConfig):
    name = "backend.apps.analytics"
    label = "analytics"
    default_auto_field = "django.db.models.BigAutoField"
