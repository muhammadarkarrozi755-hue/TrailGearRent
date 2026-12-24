"""Uji perintah `secops_purge` (retensi telemetri HTTP).

Butuh Django (ORM). Jalankan lewat:
    .venv/bin/python manage.py test secops.tests.test_purge

Kontrak yang diuji:
1. baris lebih tua dari retensi dihapus, yang lebih baru TIDAK;
2. `--dry-run` tidak menghapus apa pun;
3. tabel audit `accounts_securityevent` tidak pernah disentuh;
4. retensi < 1 hari ditolak (mencegah "purge semuanya" karena salah ketik).
"""

from __future__ import annotations

import io
import unittest
import uuid
from datetime import timedelta

try:
    from django.conf import settings

    HAS_DJANGO = bool(settings.configured)
except Exception:  # pragma: no cover - tanpa Django
    HAS_DJANGO = False

if HAS_DJANGO:  # pragma: no branch
    from django.core.management import call_command
    from django.core.management.base import CommandError
    from django.test import TestCase
    from django.utils import timezone
else:  # pragma: no cover
    TestCase = object  # type: ignore[assignment,misc]


def _run(*args):
    out = io.StringIO()
    call_command("secops_purge", *args, stdout=out)
    return out.getvalue()


@unittest.skipUnless(HAS_DJANGO, "butuh Django")
class PurgeTests(TestCase):
    def setUp(self):
        from secops.models import RequestEvent

        self.model = RequestEvent
        self.model.objects.all().delete()

    def _row(self, age_days: float, path: str = "/x/"):
        row = self.model.objects.create(method="GET", path=path, status=200, request_id=uuid.uuid4())
        # `ts` punya default; setelah dibuat kita geser agar tidak bergantung
        # pada jam mesin saat INSERT.
        self.model.objects.filter(pk=row.pk).update(ts=timezone.now() - timedelta(days=age_days))
        return row

    def test_hanya_baris_lama_yang_dihapus(self):
        lama = self._row(40)
        baru = self._row(1)

        _run("--days", "30")

        self.assertFalse(self.model.objects.filter(pk=lama.pk).exists())
        self.assertTrue(self.model.objects.filter(pk=baru.pk).exists())

    def test_dry_run_tidak_menghapus(self):
        lama = self._row(40)
        keluaran = _run("--days", "30", "--dry-run")

        self.assertTrue(self.model.objects.filter(pk=lama.pk).exists())
        self.assertIn("dry-run", keluaran)

    def test_default_retensi_dari_settings(self):
        """Tanpa --days, nilai SECOPS['HTTP_RETENTION_DAYS'] yang dipakai."""
        umur = int((getattr(settings, "SECOPS", {}) or {}).get("HTTP_RETENTION_DAYS", 30))
        lama = self._row(umur + 10)
        baru = self._row(max(0, umur - 1))

        _run()

        self.assertFalse(self.model.objects.filter(pk=lama.pk).exists())
        self.assertTrue(self.model.objects.filter(pk=baru.pk).exists())

    def test_audit_tidak_tersentuh(self):
        from accounts.models import SecurityEvent

        self._row(40)
        sebelum = SecurityEvent.objects.count()

        _run("--days", "30")

        self.assertEqual(SecurityEvent.objects.count(), sebelum)

    def test_retensi_nol_ditolak(self):
        self._row(1)
        with self.assertRaises(CommandError):
            _run("--days", "0")
        self.assertEqual(self.model.objects.count(), 1)

    def test_batch_kecil_tetap_menghapus_semua(self):
        for _ in range(7):
            self._row(40)
        _run("--days", "30", "--batch", "2")
        self.assertEqual(self.model.objects.count(), 0)
