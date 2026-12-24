"""Security Console (secops) — lapisan analitik di atas audit trail TrailGear.

Prinsip paket ini:

1. **Tidak menulis ke tabel audit.** `accounts_securityevent` hanya dibaca.
2. **Terpisah tapi satu kesatuan.** Setiap sumber data (audit DB, telemetri
   HTTP, berkas log) hidup di modul sendiri (`secops.sources.*`) dan tidak
   saling mengimpor. Yang menyatukan mereka adalah satu kontrak
   (`secops.envelope.Envelope`) dan satu registry (`secops.registry`).
3. **Tidak mengimpor Django saat modul dimuat.** Semua akses ORM terjadi di
   dalam fungsi, sehingga paket ini bisa diuji tanpa `DJANGO_SETTINGS_MODULE`.
"""

__version__ = "0.1.0"
