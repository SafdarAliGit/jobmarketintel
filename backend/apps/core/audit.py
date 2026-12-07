from jmi_shared.logging_setup import redact

from .models import AuditLog

SENSITIVE = {"password", "api_key", "credentials", "secret", "token", "app_key"}


def _clean(obj):
    if isinstance(obj, dict):
        return {k: ("[REDACTED]" if any(s in k.lower() for s in SENSITIVE) else _clean(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean(v) for v in obj]
    if isinstance(obj, str):
        return redact(obj)
    return obj


def client_ip(request):
    if request is None:
        return None
    return request.META.get("REMOTE_ADDR")


def audit(request_or_user, action: str, obj=None, changes: dict | None = None, object_type="", object_id=""):
    user, ip = None, None
    if hasattr(request_or_user, "META"):
        user = getattr(request_or_user, "user", None)
        ip = client_ip(request_or_user)
    else:
        user = request_or_user
    if user is not None and not getattr(user, "is_authenticated", False):
        user = None
    if obj is not None:
        object_type = object_type or obj.__class__.__name__
        object_id = object_id or str(getattr(obj, "pk", ""))
    return AuditLog.objects.create(actor=user, action=action, object_type=object_type, object_id=str(object_id),
                                   ip=ip, changes=_clean(changes or {}))
