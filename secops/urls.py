"""Routing Security Console.

Dipasang di `config/urls.py` tanpa prefiks sehingga URL-nya persis seperti
yang disepakati:

    /dashboard/admin/security-console/     halaman
    /api/secops/events                     JSON umpan peristiwa
    /api/secops/summary                    JSON agregat
    /api/secops/health                     JSON kesehatan sumber
"""

from __future__ import annotations

from django.urls import path

from config.url_prefixes import get_secops_api_prefix, get_staff_portal_prefix

from . import api, views

app_name = "secops"

_STAFF = get_staff_portal_prefix()
_API = get_secops_api_prefix()

urlpatterns = [
    path(f"{_STAFF}admin/security-console/", views.console, name="console"),
    path(f"{_API}events", api.events, name="api_events"),
    path(f"{_API}detections", api.detections, name="api_detections"),
    path(f"{_API}summary", api.summary, name="api_summary"),
    path(f"{_API}health", api.health, name="api_health"),
]
