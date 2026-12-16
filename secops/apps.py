"""AppConfig untuk Security Console.

Belum didaftarkan di `INSTALLED_APPS` pada tahap F1 — sengaja. Paket ini
sudah bisa dipakai sebagai *library* (CLI, tes, analisis offline) tanpa
menyentuh konfigurasi Django sama sekali. Pendaftaran dilakukan di F3
bersamaan dengan migrasi tabel HTTP.
"""

from __future__ import annotations

from django.apps import AppConfig


class SecopsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "secops"
    verbose_name = "Security Console"

    def ready(self) -> None:  # pragma: no cover - belum ada signal di F1
        """Tempat mendaftarkan signal di tahap berikutnya (F3/F4)."""
        return None
