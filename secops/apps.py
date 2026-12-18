"""AppConfig untuk Security Console.

Terdaftar di `INSTALLED_APPS` sejak F3 (bersamaan dengan migrasi tabel
`secops_requestevent` dan middleware telemetri HTTP). Sebelum itu paket ini
sengaja berdiri sebagai *library* murni tanpa menyentuh konfigurasi Django.
"""

from __future__ import annotations

from django.apps import AppConfig


class SecopsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "secops"
    verbose_name = "Security Console"

    def ready(self) -> None:  # pragma: no cover - belum ada signal
        """Tempat mendaftarkan signal bila kelak dibutuhkan."""
        return None
