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

from . import api, views

app_name = "secops"

urlpatterns = [
    path("dashboard/admin/security-console/", views.console, name="console"),
    path("api/secops/events", api.events, name="api_events"),
    path("api/secops/detections", api.detections, name="api_detections"),
    path("api/secops/summary", api.summary, name="api_summary"),
    path("api/secops/health", api.health, name="api_health"),
]
