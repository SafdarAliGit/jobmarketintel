from functools import wraps

from django.middleware.csrf import CsrfViewMiddleware
from ninja.errors import HttpError
from ninja.security import django_auth

from ..accounts.rbac import has_perm

auth = django_auth  # session cookie + CSRF enforcement on unsafe methods


def require(*perms: str):
    def deco(fn):
        @wraps(fn)
        def wrapper(request, *a, **kw):
            user = request.auth if getattr(request, "auth", None) is not None else request.user
            if not user or not user.is_authenticated:
                raise HttpError(401, "authentication required")
            missing = [p for p in perms if not has_perm(user, p)]
            if missing:
                raise HttpError(403, f"permission denied ({', '.join(missing)})")
            return fn(request, *a, **kw)
        return wrapper
    return deco


def check_csrf(request):
    reason = CsrfViewMiddleware(lambda r: None).process_view(request, None, (), {})
    if reason is not None:
        raise HttpError(403, "CSRF verification failed")


def paginate(qs, page: int, page_size: int, max_size: int = 200):
    page = max(1, int(page or 1))
    page_size = max(1, min(max_size, int(page_size or 25)))
    total = qs.count()
    items = list(qs[(page - 1) * page_size: page * page_size])
    return {"total": total, "page": page, "page_size": page_size, "items": items}
