"""Uji parser berkas log terhadap bentuk baris yang benar-benar dipakai
`accounts/security.py`, `django.request`, dan `django.security.csrf`.
"""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from secops.sources.log_tail import LogParser, LogTailSource

APP_LINE = (
    "2026-12-16 11:39:48,390 | INFO | trailgear.security | "
    "event=ACCESS_DENIED status=BLOCKED ip=127.0.0.1 user_id=313 "
    "desc=path=/dashboard/orders/lookup/ role=Customer butuh=Cashier,Admin"
)
PII_LINE = (
    "2026-12-16 11:39:48,503 | INFO | trailgear.security | "
    "event=PII_REVEALED status=SUCCESS ip=127.0.0.1 user_id=314 "
    "desc=order=TG-20261216-L8JP nik=3301********0099 jalur=staff_order_lookup"
)
CSRF_LINE = "2026-12-16 11:40:01,000 | WARNING | django.security.csrf | Forbidden (CSRF token missing.)"
REQ_500_LINE = "2026-12-16 11:41:03,102 | ERROR | django.request | Internal Server Error: /catalog/search/"
FAIL_LINE = (
    "2026-12-16 11:42:00,000 | ERROR | trailgear.security | "
    "Gagal menyimpan SecurityEvent event_type=LOGIN_FAILED"
)


class LogParserTests(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = LogParser(tz_name="Asia/Jakarta", source_name="security.log")

    def test_event_aplikasi_terparse_lengkap(self):
        env = self.parser.parse(APP_LINE)
        assert env is not None
        self.assertEqual(env.event_type, "ACCESS_DENIED")
        self.assertEqual(env.status, "BLOCKED")
        self.assertEqual(env.network.ip, "127.0.0.1")
        self.assertEqual(env.actor.user_id, 313)
        self.assertEqual(env.actor.role, "Customer")
        self.assertEqual(env.target["path"], "/dashboard/orders/lookup/")
        self.assertEqual(env.attrs["butuh"], "Cashier,Admin")
        self.assertEqual(env.severity, "medium")
        self.assertEqual(env.category, "rbac")

    def test_zona_waktu_lokal_dikonversi_ke_utc(self):
        env = self.parser.parse(APP_LINE)
        assert env is not None
        # 11:39:48 WIB == 04:39:48 UTC
        self.assertEqual(env.ts.hour, 4)
        self.assertEqual(env.ts.tzinfo, timezone.utc)

    def test_pii_dan_order_masuk_target(self):
        env = self.parser.parse(PII_LINE)
        assert env is not None
        self.assertEqual(env.event_type, "PII_REVEALED")
        self.assertEqual(env.target["order"], "TG-20261216-L8JP")
        self.assertEqual(env.attrs["jalur"], "staff_order_lookup")
        self.assertEqual(env.severity, "high")

    def test_json_quoted_desc_from_accounts_security_is_unquoted(self):
        quoted_line = (
            "2026-12-24 19:37:55,577 | INFO | trailgear.security | "
            "event=PII_REVEALED status=SUCCESS ip=127.0.0.1 user_id=1 "
            'desc="order=TG-20261224-0001 nik=3301********0099 phone=0812****8899 jalur=order_detail"'
        )
        env = self.parser.parse(quoted_line)
        assert env is not None
        self.assertEqual(env.target["order"], "TG-20261224-0001")
        self.assertEqual(env.attrs["jalur"], "order_detail")
        self.assertEqual(env.attrs["phone"], "0812****8899")

    def test_ip_none_string_normalized_to_none(self):
        line = (
            "2026-12-24 19:37:55,577 | INFO | trailgear.security | "
            'event=ADMIN_USER_UPDATED status=SUCCESS ip=None user_id=2 desc="action=cli"'
        )
        env = self.parser.parse(line)
        assert env is not None
        self.assertIsNone(env.network.ip)

    def test_csrf_dari_logger_lain_diklasifikasikan(self):
        env = self.parser.parse(CSRF_LINE)
        assert env is not None
        self.assertEqual(env.event_type, "CSRF_FAILED")
        self.assertEqual(env.category, "http")
        self.assertEqual(env.severity, "high")

    def test_http_500_dari_django_request(self):
        env = self.parser.parse(REQ_500_LINE)
        assert env is not None
        self.assertEqual(env.event_type, "HTTP_5XX")
        self.assertEqual(env.target["path"], "/catalog/search/")
        self.assertEqual(env.severity, "medium")

    def test_kegagalan_simpan_audit_terdeteksi(self):
        env = self.parser.parse(FAIL_LINE)
        assert env is not None
        self.assertEqual(env.event_type, "LOG_WRITE_FAILED")
        self.assertEqual(env.severity, "critical")
        self.assertEqual(env.category, "integrity")

    def test_traceback_dilewati_bukan_jadi_event(self):
        self.assertIsNone(self.parser.parse("Traceback (most recent call last):"))
        self.assertIsNone(self.parser.parse('  File "x.py", line 1, in <module>'))
        self.assertIsNone(self.parser.parse("           ~~~~~~~~~~~~~~~~~^^^"))
        self.assertEqual(self.parser.continuation_lines, 3)

    def test_baris_tak_dikenal_tidak_melempar(self):
        env = self.parser.parse("baris acak tanpa format")
        assert env is not None
        self.assertEqual(env.event_type, "UNPARSED")

    def test_baris_kosong_dilewati(self):
        self.assertIsNone(self.parser.parse("   \n"))

    def test_uid_unik_untuk_baris_berbeda_pada_detik_sama(self):
        a = self.parser.parse(APP_LINE)
        b = self.parser.parse(PII_LINE)
        assert a and b
        self.assertNotEqual(a.uid, b.uid)


class LogTailSourceTests(unittest.TestCase):
    def _write(self, lines: list[str]) -> Path:
        handle = tempfile.NamedTemporaryFile("w", suffix=".log", delete=False, encoding="utf-8")
        handle.write("\n".join(lines) + "\n")
        handle.close()
        return Path(handle.name)

    def test_urutan_terbaru_lebih_dulu(self):
        path = self._write([APP_LINE, PII_LINE])
        try:
            events = list(LogTailSource(path).fetch(limit=10))
            self.assertEqual(len(events), 2)
            self.assertGreaterEqual(events[0].ts, events[1].ts)
            self.assertEqual(events[0].event_type, "PII_REVEALED")
        finally:
            path.unlink(missing_ok=True)

    def test_filter_since_menghentikan_pembacaan(self):
        path = self._write([APP_LINE, PII_LINE])
        cutoff = datetime(2026, 12, 16, 4, 39, 48, 450000, tzinfo=timezone.utc)
        try:
            events = list(LogTailSource(path).fetch(since=cutoff, limit=10))
            self.assertFalse([e for e in events if e.ts < cutoff])
        finally:
            path.unlink(missing_ok=True)

    def test_limit_dihormati(self):
        path = self._write([APP_LINE] * 50)
        try:
            self.assertEqual(len(list(LogTailSource(path).fetch(limit=5))), 5)
        finally:
            path.unlink(missing_ok=True)

    def test_berkas_hilang_tidak_melempar(self):
        source = LogTailSource(Path(tempfile.gettempdir()) / "tidak-ada-secops.log")
        self.assertEqual(list(source.fetch(limit=5)), [])
        self.assertEqual(source.health()["status"], "down")

    def test_rotasi_terdeteksi(self):
        path = self._write([APP_LINE] * 10)
        try:
            source = LogTailSource(path)
            list(source.fetch(limit=2))            # rekam state awal
            path.write_text("", encoding="utf-8")  # berkas menyusut = rotasi
            events = list(source.fetch(limit=2))
            self.assertTrue(any(e.event_type == "LOG_ROTATED" for e in events))
        finally:
            path.unlink(missing_ok=True)

    def test_health_berisi_ukuran_berkas(self):
        path = self._write([APP_LINE])
        try:
            health = LogTailSource(path).health()
            self.assertEqual(health["status"], "ok")
            self.assertGreater(health["size_bytes"], 0)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
