"""Routing Security Console.

Dipasang di `config/urls.py` tanpa prefiks sehingga URL-nya persis seperti
yang disepakati:

    /dashboard/admin/security-console/     halaman
    /api/secops/events                     JSON umpan peristiwa
    /api/secops/summary                    JSON agregat
    /api/secops/health                     JSON kesehatan sumber
"""

from __future__ import annotations

from django.conf import settings
from django.urls import path

from . import api, views

app_name = "secops"

_raw_staff = getattr(settings, "STAFF_PORTAL_PREFIX", "dashboard/").strip("/")
_STAFF = f"{_raw_staff}/" if _raw_staff else "dashboard/"

_raw_api = getattr(settings, "SECOPS_API_PREFIX", "api/secops/").strip("/")
_API = f"{_raw_api}/" if _raw_api else "api/secops/"

urlpatterns = [
    path(f"{_STAFF}admin/security-console/", views.console, name="console"),
    path(f"{_API}events", api.events, name="api_events"),
    path(f"{_API}detections", api.detections, name="api_detections"),
    path(f"{_API}summary", api.summary, name="api_summary"),
    path(f"{_API}health", api.health, name="api_health"),
]
