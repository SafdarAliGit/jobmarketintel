from django.apps import AppConfig


class Config(AppConfig):
    name = "backend.apps.online"
    label = "online"
    default_auto_field = "django.db.models.BigAutoField"
