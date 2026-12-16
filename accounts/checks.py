"""System check TrailGear (tanpa paket pihak ketiga).

Dijalankan otomatis oleh ``manage.py check``/``runserver``/``migrate``.
Tujuannya menangkap konfigurasi yang "kelihatan jalan" tetapi sebenarnya
mematikan kontrol keamanan transport — kasus yang paling sering terjadi saat
aplikasi dev dipindah ke server tanpa mengubah .env.
"""

from django.conf import settings
from django.core.checks import Warning, register

# "0.0.0.0" di sini entri allowlist host, bukan alamat bind (B104).
_LOOPBACK = {"127.0.0.1", "localhost", "::1", "[::1]", "0.0.0.0", "testserver"}  # nosec B104


@register()
def warn_dev_profile_on_network(app_configs, **kwargs):
    """Peringatkan bila profil development dipakai untuk host non-loopback.

    Profil development mematikan SECURE_SSL_REDIRECT, HSTS, dan cookie Secure,
    sehingga sesi bisa dibajak lewat satu request HTTP. Ini bukan error karena
    masih sah untuk lab/uji lokal, tetapi harus terlihat.
    """
    issues = []

    if getattr(settings, "IS_PRODUCTION", False):
        return issues

    hosts = [h for h in getattr(settings, "ALLOWED_HOSTS", []) if h not in _LOOPBACK]
    if not hosts:
        return issues

    insecure = []
    if not getattr(settings, "SESSION_COOKIE_SECURE", False):
        insecure.append("SESSION_COOKIE_SECURE=False")
    if not getattr(settings, "CSRF_COOKIE_SECURE", False):
        insecure.append("CSRF_COOKIE_SECURE=False")
    if not getattr(settings, "SECURE_SSL_REDIRECT", False):
        insecure.append("SECURE_SSL_REDIRECT=False")
    if not getattr(settings, "SECURE_HSTS_SECONDS", 0):
        insecure.append("SECURE_HSTS_SECONDS=0")

    if insecure:
        issues.append(
            Warning(
                "Profil development dipakai untuk host non-loopback "
                f"({', '.join(hosts)}) dan kontrol transport mati: "
                f"{', '.join(insecure)}. Set DJANGO_ENV=production sebelum "
                "aplikasi ini diakses lewat jaringan.",
                hint="Lihat .env.example bagian 'Profil produksi'.",
                id="trailgear.W001",
            )
        )

    return issues
