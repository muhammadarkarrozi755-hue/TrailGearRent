"""View halaman Security Console.

Halaman ini **tidak** memperluas `accounts/admin/_base.html` karena tata
letaknya tiga kolom penuh (graf di tengah) — memaksanya ke dalam grid dashboard
akan merusak dua-duanya. Yang dipakai ulang adalah aset visual proyek
(fonts.css, style.css, admin.css) ditambah `secops/console.css`.

Proteksi: `role_required(ROLE_ADMIN)` — memakai dekorator yang sudah ada di
`accounts.permissions`, sehingga percobaan akses non-admin otomatis tercatat
sebagai `ACCESS_DENIED` oleh jalur audit yang sudah teruji.
"""

from __future__ import annotations

from datetime import datetime, timezone

from django.shortcuts import render
from django.urls import reverse

from accounts.models import SecurityEvent
from accounts.permissions import role_required
from accounts.roles import ROLE_ADMIN
from accounts.security import log_event

from .api import _summary_cached, build_registry
from .envelope import iso_z


@role_required(ROLE_ADMIN)
def console(request):
    """Halaman utama console (data awal dikirim lewat `json_script`)."""
    summary = _summary_cached(24)
    registry = build_registry()

    bootstrap = {
        "as_of": iso_z(datetime.now(timezone.utc)),
        "summary": summary,
        "health": {
            "sources": registry.health(),
            "availability": registry.availability(),
        },
        "endpoints": {
            "events": reverse("secops:api_events"),
            "summary": reverse("secops:api_summary"),
            "health": reverse("secops:api_health"),
        },
    }

    # Meta-audit: siapa membuka console. Memakai tipe event sendiri
    # (SECURITY_CONSOLE_VIEWED), bukan menumpang ACCESS_DENIED — menumpang
    # akan mengotori deteksi ACC-01 dan membuat statistik salah.
    log_event(
        request,
        SecurityEvent.SECURITY_CONSOLE_VIEWED,
        SecurityEvent.STATUS_SUCCESS,
        user=request.user,
        description="jalur=secops_console aksi=view",
    )

    return render(request, "secops/console.html", {"bootstrap": bootstrap})
