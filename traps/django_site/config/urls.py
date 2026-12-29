"""config/urls.py - routing utama trailgear-api"""
from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

from config import views as config_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("accounts.urls")),
    path("api/v1/", include("catalog.urls")),
    path("restore/", TemplateView.as_view(template_name="restore.html"), name="restore"),
    path("healthz", config_views.healthz),
]
