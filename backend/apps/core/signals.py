from django.db.models.signals import post_migrate, post_save
from django.dispatch import receiver

from jmi_shared import netguard

from .models import AppSettings


def sync_netpolicy(settings_obj: AppSettings | None = None) -> None:
    s = settings_obj or AppSettings.get()
    netguard.write_policy(s.online_mode, s.network_features())


@receiver(post_save, sender=AppSettings)
def _on_settings_saved(sender, instance, **kwargs):
    sync_netpolicy(instance)


@receiver(post_migrate)
def _on_migrate(sender, app_config=None, **kwargs):
    if app_config is not None and app_config.label == "core":
        try:
            sync_netpolicy()
        except Exception:  # pragma: no cover - table may not exist in unusual states
            pass
