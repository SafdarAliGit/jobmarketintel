from django.contrib import admin
from django.urls import path, re_path

from backend.apps.core.views import spa_index

from .api import api

admin.site.site_header = "AI Job Market Intelligence — Django administration"
admin.site.site_title = "JMI admin"
admin.site.index_title = "Database administration"

urlpatterns = [
    path("admin/", admin.site.urls),          # Django admin (staff users)
    path("api/v1/", api.urls),                # REST API (+ /api/v1/docs for administrators)
    re_path(r"^(?!api/|static/|admin/).*$", spa_index, name="spa"),   # React web app
]
