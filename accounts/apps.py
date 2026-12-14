from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = 'accounts'

    def ready(self):
        # Memuat admin_site mengganti kelas admin.site tunggal dengan
        # TrailGearAdminSite (rate limit + audit di /admin/login/, temuan
        # C2 & C1b). Import di sini — bukan di config/urls.py — supaya
        # aturan ikut terpasang juga pada proses test & migrate.
        from . import admin_site  # noqa: F401

        # System check keamanan (mis. profil dev dipakai di host jaringan).
        from . import checks  # noqa: F401