"""Model Security Console.

Hanya **satu** tabel di sini: `RequestEvent` (telemetri HTTP). Tabel audit
utama tetap `accounts_securityevent` dan tidak disentuh.

Kenapa dipisah dari audit (dan bukan digabung):

- **Retensi berbeda.** Audit = bukti, disimpan lama & tidak boleh hilang.
  Telemetri HTTP = berisik, 30 hari, boleh dipangkas.
- **Jaminan tulis berbeda.** Audit wajib 100% (kalau gagal, itu insiden).
  Telemetri boleh di-sample dan boleh gagal diam-diam.
- **Risiko PII berbeda.** Telemetri menyimpan potongan payload; audit tidak.

Karena itu tabel ini **tidak** diberi aturan append-only seperti
`accounts_securityevent` — ia memang harus bisa dipangkas (retensi).
Penghapusan hanya lewat perintah `secops_purge`, bukan lewat UI.
"""

from __future__ import annotations

import uuid

from django.db import models
from django.utils import timezone


class RequestEvent(models.Model):
    """Satu baris = satu request HTTP yang terekam (setelah respons selesai)."""

    ts = models.DateTimeField(default=timezone.now, db_index=True)
    request_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    method = models.CharField(max_length=8)
    path = models.CharField(max_length=300, db_index=True)
    route = models.CharField(max_length=200, blank=True, default="")

    status = models.SmallIntegerField(db_index=True)
    duration_ms = models.IntegerField(default=0)
    resp_bytes = models.IntegerField(default=0)
    content_length = models.IntegerField(default=0)

    # Nama parameter disimpan, nilainya tidak (kecuali CAPTURE_PAYLOAD aktif).
    query_keys = models.JSONField(default=list, blank=True)
    body_keys = models.JSONField(default=list, blank=True)
    payload_digest = models.CharField(max_length=64, blank=True, default="")
    body_digest = models.CharField(max_length=64, blank=True, default="")
    payload_snip = models.CharField(max_length=240, blank=True, default="")

    # Hasil pencocokan pola. **TIGA keadaan, jangan disamakan:**
    #
    #   None  -> belum diperiksa (request tanpa payload untuk dipindai)
    #   []    -> sudah dipindai, tidak ada pola (benar-benar bersih)
    #   [...] -> pola terdeteksi (mis. ["sqli_strong"])
    #
    # Versi sebelumnya memakai `default=list`, sehingga "belum diperiksa" dan
    # "bersih" sama-sama tersimpan sebagai `[]` — request yang tidak pernah
    # dipindai tampak aman. NULL menghilangkan ambiguitas itu di tingkat
    # database, bukan hanya di dokumentasi.
    signals = models.JSONField(null=True, blank=True, default=None)

    user_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    role = models.CharField(max_length=16, blank=True, default="")
    ip = models.GenericIPAddressField(null=True, blank=True, db_index=True)
    session_hash = models.CharField(max_length=32, blank=True, default="")
    ua_hash = models.CharField(max_length=32, blank=True, default="")

    class Meta:
        verbose_name = "request event"
        verbose_name_plural = "request events"
        ordering = ["-ts"]
        indexes = [
            models.Index(fields=["ip", "-ts"], name="secops_req_ip_ts"),
            models.Index(fields=["path", "-ts"], name="secops_req_path_ts"),
            models.Index(fields=["user_id", "-ts"], name="secops_req_user_ts"),
            models.Index(fields=["status", "-ts"], name="secops_req_status_ts"),
        ]

    def __str__(self) -> str:  # pragma: no cover - bantuan admin/shell
        return f"{self.ts:%Y-%m-%d %H:%M:%S} {self.method} {self.path} -> {self.status}"
