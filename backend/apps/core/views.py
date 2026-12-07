from django.conf import settings
from django.http import FileResponse, HttpResponse
from django.views.decorators.csrf import ensure_csrf_cookie

from jmi_shared.config import load_config


@ensure_csrf_cookie
def spa_index(request):
    cfg = load_config()
    index = settings.FRONTEND_DIST / "index.html"
    if not cfg["frontend"].get("serve", True):
        return HttpResponse("<h1>Frontend disabled</h1><p>Enable it in the JMI Control Board.</p>", status=503)
    if not index.exists():
        return HttpResponse("<h1>Frontend not built</h1><p>Run the installer or build the frontend "
                            "(npm run build in frontend/).</p>", status=503)
    resp = FileResponse(open(index, "rb"), content_type="text/html")
    resp["Cache-Control"] = "no-cache"
    return resp
