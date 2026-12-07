from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.http import Http404
from ninja import NinjaAPI

from backend.apps.accounts.api import router as accounts_router
from backend.apps.analytics.api import router as analytics_router
from backend.apps.core.api import router as core_router
from backend.apps.imports.api import router as imports_router
from backend.apps.jobs.api import router as jobs_router
from backend.apps.online.api import router as online_router

def staff_only(view):
    """Interactive API docs are for administrators; anonymous users are sent to the login page and back."""
    from functools import wraps

    from django.http import HttpResponseForbidden, HttpResponseRedirect

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return HttpResponseRedirect(f"/?next={request.path}")
        if not request.user.is_staff:
            return HttpResponseForbidden("API documentation is available to administrators only.")
        return view(request, *args, **kwargs)
    return wrapper


api = NinjaAPI(title="JMI API", version="1.0", description="REST API of the AI Job Market Intelligence system",
               docs_url="/docs", openapi_url="/openapi.json", docs_decorator=staff_only)
for r in (core_router, accounts_router, jobs_router, imports_router, analytics_router, online_router):
    api.add_router("", r)


@api.exception_handler(ObjectDoesNotExist)
def _not_found(request, exc):
    return api.create_response(request, {"detail": "not found"}, status=404)


@api.exception_handler(Http404)
def _404(request, exc):
    return api.create_response(request, {"detail": "not found"}, status=404)


@api.exception_handler(ValidationError)
def _invalid(request, exc):
    return api.create_response(request, {"detail": "; ".join(exc.messages)}, status=400)
