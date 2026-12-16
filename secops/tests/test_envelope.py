"""Uji untuk kontrak `Envelope` dan taksonomi.

Berjalan tanpa Django:
    .venv/bin/python -m unittest discover -s secops/tests -t .
"""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from secops import taxonomy
from secops.envelope import Actor, Envelope, Network, build, ensure_utc, iso_z


class EnvelopeContractTests(unittest.TestCase):
    def test_naive_datetime_dianggap_utc(self):
        naive = datetime(2026, 12, 16, 4, 39, 48, 390000)
        self.assertEqual(ensure_utc(naive).tzinfo, timezone.utc)

    def test_zona_lain_dikonversi_ke_utc(self):
        jakarta = timezone(timedelta(hours=7))
        value = datetime(2026, 12, 16, 11, 39, 48, tzinfo=jakarta)
        self.assertEqual(ensure_utc(value).hour, 4)

    def test_iso_z_presisi_milidetik(self):
        value = datetime(2026, 12, 16, 4, 39, 48, 390000, tzinfo=timezone.utc)
        self.assertEqual(iso_z(value), "2026-12-16T04:39:48.390Z")

    def test_kategori_dan_severity_diisi_taksonomi(self):
        env = build(
            uid="db:1",
            kind="audit",
            ts=datetime(2026, 12, 16, tzinfo=timezone.utc),
            event_type="MAKER_CHECKER_VIOLATION",
        )
        self.assertEqual(env.category, taxonomy.CAT_RBAC)
        self.assertEqual(env.severity, taxonomy.CRITICAL)

    def test_event_tidak_dikenal_tidak_melempar(self):
        env = build(
            uid="db:2",
            kind="audit",
            ts=datetime.now(timezone.utc),
            event_type="EVENT_DARI_MASA_DEPAN",
        )
        self.assertEqual(env.category, taxonomy.CAT_OTHER)
        self.assertEqual(env.severity, taxonomy.INFO)

    def test_severity_eksplisit_menang(self):
        env = build(
            uid="db:3",
            kind="audit",
            ts=datetime.now(timezone.utc),
            event_type="LOGIN_SUCCESS",
            severity=taxonomy.HIGH,
        )
        self.assertEqual(env.severity, taxonomy.HIGH)

    def test_raw_tidak_ikut_secara_default(self):
        env = build(
            uid="log:x",
            kind="log",
            ts=datetime.now(timezone.utc),
            event_type="LOGIN_FAILED",
            raw="baris mentah berisi NIK 3301123456789012",
        )
        self.assertNotIn("raw", env.to_dict())
        self.assertIn("raw", env.to_dict(include_raw=True))

    def test_fingerprint_stabil_dan_membedakan_aktor(self):
        stamp = datetime(2026, 12, 16, 4, 39, 48, tzinfo=timezone.utc)

        def make(uid: str, ip: str) -> Envelope:
            return build(
                uid=uid,
                kind="audit",
                ts=stamp,
                event_type="LOGIN_FAILED",
                status="FAILURE",
                actor=Actor(user_id=7),
                network=Network(ip=ip),
            )

        a = make("db:1", "10.0.0.1")
        b = make("db:2", "10.0.0.1")
        c = make("db:3", "10.0.0.2")
        self.assertEqual(a.fingerprint, b.fingerprint)
        self.assertNotEqual(a.fingerprint, c.fingerprint)

    def test_objek_immutable(self):
        env = build(uid="db:9", kind="audit", ts=datetime.now(timezone.utc),
                    event_type="LOGOUT")
        with self.assertRaises(Exception):
            env.event_type = "LOGIN_SUCCESS"  # type: ignore[misc]


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
