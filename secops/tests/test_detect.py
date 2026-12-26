"""Uji mesin deteksi dengan event sintetis (tanpa database).

Fokus uji bukan "apakah rule menyala", melainkan **apakah rule diam saat
seharusnya diam** — bagian itulah yang menentukan apakah console layak
dipercaya.

Jalankan: .venv/bin/python -m unittest secops.tests.test_detect
"""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from secops.engine.detect import collapse_duplicates, run
from secops.engine.rules import RULES, by_id
from secops.envelope import Actor, Envelope, Network, build

BASE = datetime(2026, 12, 16, 3, 0, 0, tzinfo=timezone.utc)


def ev(
    event_type: str,
    offset_s: float = 0,
    *,
    user_id: int | None = 7,
    ip: str = "10.1.2.3",
    role: str = "Cashier",
    order: str = "",
    path: str = "",
    jalur: str = "",
    identifier: str = "",
    kind: str = "log",
    status: str = "SUCCESS",
) -> Envelope:
    attrs = {}
    if jalur:
        attrs["jalur"] = jalur
    if identifier:
        attrs["identifier"] = identifier
    return build(
        uid=f"{kind}:{event_type}:{offset_s}:{user_id}",
        kind=kind,
        ts=BASE + timedelta(seconds=offset_s),
        event_type=event_type,
        status=status,
        actor=Actor(user_id=user_id, role=role),
        network=Network(ip=ip),
        target={"order": order, "path": path},
        attrs=attrs,
    )


def rule_ids(events: list[Envelope], raw: list[Envelope] | None = None) -> set[str]:
    report = run(raw if raw is not None else events, events)
    return {d.rule_id for d in report.detections}


class AuthRules(unittest.TestCase):
    def test_auth01_menyala_pada_brute_force(self):
        events = [ev("LOGIN_FAILED", i, status="FAILURE") for i in range(5)]
        self.assertIn("AUTH-01", rule_ids(events))

    def test_auth01_diam_di_bawah_ambang(self):
        events = [ev("LOGIN_FAILED", i, status="FAILURE") for i in range(4)]
        self.assertNotIn("AUTH-01", rule_ids(events))

    def test_auth01_mengabaikan_loopback(self):
        events = [ev("LOGIN_FAILED", i, ip="127.0.0.1", status="FAILURE") for i in range(10)]
        self.assertNotIn("AUTH-01", rule_ids(events))

    def test_auth01l_tetap_menangkap_di_loopback(self):
        events = [
            ev("LOGIN_FAILED", i, ip="127.0.0.1", identifier="korban", status="FAILURE")
            for i in range(5)
        ]
        self.assertIn("AUTH-01L", rule_ids(events))

    def test_auth01l_memisahkan_akun_berbeda(self):
        # 5 kegagalan, tetapi untuk 5 akun berbeda: bukan brute force satu akun.
        events = [
            ev("LOGIN_FAILED", i, ip="127.0.0.1", identifier=f"user{i}", status="FAILURE")
            for i in range(5)
        ]
        self.assertNotIn("AUTH-01L", rule_ids(events))

    def test_auth02_menuntut_ip_berbeda(self):
        events = [
            ev("LOGIN_FAILED", i, ip=f"10.0.0.{i}", identifier="korban", status="FAILURE")
            for i in range(3)
        ]
        self.assertIn("AUTH-02", rule_ids(events))

    def test_auth02_diam_bila_ip_sama(self):
        events = [
            ev("LOGIN_FAILED", i, ip="10.0.0.1", identifier="korban", status="FAILURE")
            for i in range(5)
        ]
        self.assertNotIn("AUTH-02", rule_ids(events))

    def test_auth04_sukses_setelah_tiga_gagal(self):
        events = [ev("LOGIN_FAILED", i, status="FAILURE") for i in range(3)]
        events.append(ev("LOGIN_SUCCESS", 60))
        self.assertIn("AUTH-04", rule_ids(events))

    def test_auth04_diam_bila_sukses_di_luar_jendela(self):
        events = [ev("LOGIN_FAILED", i, status="FAILURE") for i in range(3)]
        events.append(ev("LOGIN_SUCCESS", 3600))
        self.assertNotIn("AUTH-04", rule_ids(events))

    def test_auth03_lockout_beruntun(self):
        events = [ev("ACCOUNT_LOCKED", i) for i in range(3)]
        self.assertIn("AUTH-03", rule_ids(events))


class PrivacyRules(unittest.TestCase):
    def test_pii01_ambang_sepuluh(self):
        events = [ev("PII_REVEALED", i, order=f"TG-{i}") for i in range(10)]
        self.assertIn("PII-01", rule_ids(events))

    def test_pii02_tiga_pesanan_dalam_sedetik(self):
        events = [ev("PII_REVEALED", i * 0.2, order=f"TG-{i}") for i in range(3)]
        self.assertIn("PII-02", rule_ids(events))

    def test_pii02_mengabaikan_inspeksi_pengembalian(self):
        events = [
            ev("PII_REVEALED", i * 0.2, order=f"TG-{i}", jalur="return_inspection")
            for i in range(6)
        ]
        self.assertNotIn("PII-02", rule_ids(events))

    def test_pii02_mengabaikan_pesanan_yang_sama(self):
        events = [ev("PII_REVEALED", i * 0.2, order="TG-SAMA") for i in range(6)]
        self.assertNotIn("PII-02", rule_ids(events))


class AccessRules(unittest.TestCase):
    def test_acc01_empat_path_berbeda(self):
        events = [
            ev("ACCESS_DENIED", i, path=f"/dashboard/admin/x{i}/", status="BLOCKED")
            for i in range(4)
        ]
        self.assertIn("ACC-01", rule_ids(events))

    def test_acc01_diam_bila_path_sama_diulang(self):
        events = [
            ev("ACCESS_DENIED", i, path="/dashboard/admin/", status="BLOCKED")
            for i in range(6)
        ]
        self.assertNotIn("ACC-01", rule_ids(events))

    def test_acc03_hanya_untuk_role_customer(self):
        customer = [
            ev("ACCESS_DENIED", i, role="Customer", path="/dashboard/admin/", status="BLOCKED")
            for i in range(3)
        ]
        staff = [
            ev("ACCESS_DENIED", i, role="Cashier", path="/dashboard/admin/", status="BLOCKED")
            for i in range(3)
        ]
        self.assertIn("ACC-03", rule_ids(customer))
        self.assertNotIn("ACC-03", rule_ids(staff))

    def test_acc03_mengabaikan_path_lain(self):
        events = [
            ev("ACCESS_DENIED", i, role="Customer", path="/pesanan/lain/", status="BLOCKED")
            for i in range(5)
        ]
        self.assertNotIn("ACC-03", rule_ids(events))

    def test_acc13_maker_checker(self):
        events = [ev("MAKER_CHECKER_VIOLATION", i * 60) for i in range(2)]
        self.assertIn("ACC-13", rule_ids(events))


class IntegrityRules(unittest.TestCase):
    def test_int02_satu_kegagalan_tulis_sudah_cukup(self):
        events = [ev("LOG_WRITE_FAILED", 0, status="FAILED")]
        self.assertIn("INT-02", rule_ids(events))

    def test_int01_mendeteksi_baris_log_tanpa_pasangan(self):
        raw = [ev(f"LOGIN_FAILED", i, kind="log", status="FAILURE") for i in range(3)]
        raw.append(ev("LOGIN_FAILED", 0, kind="audit", status="FAILURE"))
        self.assertIn("INT-01", rule_ids(raw, raw=raw))

    def test_int01_tidak_menghitung_tipe_khas_log(self):
        raw = [ev("HTTP_4XX", i, kind="log") for i in range(3)]
        self.assertNotIn("INT-01", rule_ids(raw, raw=raw))


class DuplicateCollapseTests(unittest.TestCase):
    def test_tiga_baris_identik_dalam_46ms_dirapatkan(self):
        events = [ev("PII_REVEALED", s, order="TG-1", jalur="staff_order_lookup")
                  for s in (0, 0.023, 0.046)]
        kept, collapsed = collapse_duplicates(events)
        self.assertEqual(len(kept), 1)
        self.assertEqual(collapsed, 2)

    def test_aksi_berbeda_tidak_dirapatkan(self):
        events = [
            ev("PII_REVEALED", 0, order="TG-1"),
            ev("PII_REVEALED", 0.1, order="TG-2"),
        ]
        kept, collapsed = collapse_duplicates(events)
        self.assertEqual(len(kept), 2)
        self.assertEqual(collapsed, 0)

    def test_jeda_lebih_dari_seperempat_detik_tidak_dirapatkan(self):
        events = [ev("PII_REVEALED", 0, order="TG-1"), ev("PII_REVEALED", 2, order="TG-1")]
        kept, _ = collapse_duplicates(events)
        self.assertEqual(len(kept), 2)


class ScoringTests(unittest.TestCase):
    def test_skor_naik_dengan_severity(self):
        ref_now = BASE + timedelta(minutes=5)
        low = run([ev("LOGIN_FAILED", i, status="FAILURE") for i in range(5)], now=ref_now)
        critical = run([ev("MAKER_CHECKER_VIOLATION", i * 30) for i in range(2)], now=ref_now)
        self.assertGreater(critical.score, low.score)

    def test_skor_meluruh_seiring_umur(self):
        ref_now = BASE + timedelta(minutes=5)
        fresh = run(
            [ev("MAKER_CHECKER_VIOLATION", 0), ev("MAKER_CHECKER_VIOLATION", 60)],
            now=ref_now,
        )
        old = run(
            [
                ev("MAKER_CHECKER_VIOLATION", -3600 * 48),
                ev("MAKER_CHECKER_VIOLATION", -3600 * 48 + 60),
            ],
            now=ref_now,
        )
        self.assertGreater(fresh.score, old.score)

    def test_tidak_ada_temuan_berarti_skor_nol(self):
        report = run([ev("LOGIN_SUCCESS", 0)])
        self.assertEqual(report.score, 0.0)


class RuleCatalogTests(unittest.TestCase):
    def test_semua_rule_punya_jendela_dan_ambang(self):
        for rule in RULES:
            self.assertGreater(rule.window_s, 0, rule.id)
            self.assertGreaterEqual(rule.threshold, 1, rule.id)
            self.assertTrue(0 < rule.confidence <= 1, rule.id)

    def test_id_rule_unik(self):
        ids = [r.id for r in RULES]
        self.assertEqual(len(ids), len(set(ids)))

    def test_by_id(self):
        rule = by_id("PII-02")
        self.assertIsNotNone(rule)
        assert rule is not None
        self.assertEqual(rule.category, "pii")
        self.assertIsNone(by_id("TIDAK-ADA"))


class ReviewRegressionDetectTests(unittest.TestCase):
    def test_int02_fires_on_real_log_write_failed_with_ip_none(self):
        from secops.sources.log_tail import LogParser

        line = (
            "2026-12-24 11:42:00,000 | ERROR | trailgear.security | "
            "Gagal menyimpan SecurityEvent event_type=LOGIN_FAILED"
        )
        parsed = LogParser(tz_name="Asia/Jakarta").parse(line)
        assert parsed is not None
        self.assertIsNone(parsed.network.ip)
        report = run([parsed], [parsed], now=parsed.ts + timedelta(seconds=10))
        self.assertIn("INT-02", {d.rule_id for d in report.detections})

    def test_auth01l_and_auth02_work_with_accounts_id_hash(self):
        distinct_loopback = [
            build(
                uid=f"log:lh:{i}",
                kind="log",
                ts=BASE + timedelta(seconds=i),
                event_type="LOGIN_FAILED",
                status="FAILURE",
                network=Network(ip="127.0.0.1"),
                attrs={"id_hash": f"hash_{i}"},
            )
            for i in range(5)
        ]
        self.assertNotIn(
            "AUTH-01L",
            rule_ids(distinct_loopback),
        )

        distributed = [
            build(
                uid=f"log:dist:{i}",
                kind="log",
                ts=BASE + timedelta(seconds=i),
                event_type="LOGIN_FAILED",
                status="FAILURE",
                network=Network(ip=f"10.0.0.{i}"),
                attrs={"id_hash": "same_victim_hash"},
            )
            for i in range(3)
        ]
        self.assertIn("AUTH-02", rule_ids(distributed))

    def test_pii02_excludes_return_inspection_for_db_events_and_collapses(self):
        from secops.sources.db_events import DbEventsSource

        src = DbEventsSource()
        db_envs = []
        for i in range(4):
            fake_obj = type(
                "E",
                (),
                {
                    "pk": 100 + i,
                    "timestamp": BASE + timedelta(seconds=i * 0.05),
                    "event_type": "PII_REVEALED",
                    "status": "SUCCESS",
                    "ip_address": "10.0.0.5",
                    "user_agent": "ua",
                    "description": (
                        f"order=TG-20261224-000{i} nik=3301********0099 "
                        "phone=0812****8899 jalur=return_inspection"
                    ),
                    "user": type("U", (), {"pk": 7, "username": "kasir1", "groups": type("G", (), {"all": staticmethod(lambda: [])})()})(),
                },
            )()
            db_envs.append(src._to_envelope(fake_obj))

        self.assertNotIn("PII-02", rule_ids(db_envs))
        dup_envs = [
            build(
                uid=f"db:{i}",
                kind="audit",
                ts=BASE + timedelta(seconds=i * 0.02),
                event_type="PII_REVEALED",
                status="SUCCESS",
                actor=Actor(user_id=7, role="Cashier"),
                network=Network(ip="10.0.0.5"),
                target={"order": "TG-1", "jalur": "order_detail"},
                attrs={},
            )
            for i in range(3)
        ]
        kept, collapsed = collapse_duplicates(dup_envs)
        self.assertEqual(len(kept), 1)
        self.assertEqual(collapsed, 2)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
