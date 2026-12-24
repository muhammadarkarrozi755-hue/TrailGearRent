"""Uji registry: penggabungan k-way, isolasi kegagalan, dan dedupe.

Memakai sumber palsu (`_FakeSource`) supaya tes tidak bergantung pada Django
maupun berkas nyata.
"""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone
from typing import Iterator

from secops.envelope import Actor, Network, Envelope, build
from secops.registry import SourceRegistry
from secops.sources.base import STATUS_DOWN, STATUS_OK, Source

BASE = datetime(2026, 12, 16, 4, 0, 0, tzinfo=timezone.utc)


def _env(kind: str, offset_s: int, event_type: str = "LOGIN_FAILED", ip: str = "10.0.0.1") -> Envelope:
    return build(
        uid=f"{kind}:{offset_s}",
        kind=kind,
        ts=BASE + timedelta(seconds=offset_s),
        event_type=event_type,
        status="FAILURE",
        network=Network(ip=ip),
    )


class _FakeSource(Source):
    def __init__(self, kind: str, events: list[Envelope], *, broken: bool = False) -> None:
        self.kind = kind
        self.name = f"fake-{kind}"
        self._events = sorted(events, key=lambda e: e.ts, reverse=True)
        self._broken = broken

    def fetch(self, *, since=None, until=None, limit=200) -> Iterator[Envelope]:
        if self._broken:
            raise RuntimeError("sumber mati")
        count = 0
        for event in self._events:
            if since is not None and event.ts < since:
                break
            yield event
            count += 1
            if count >= limit:
                break

    def health(self) -> dict:
        return {
            "source": self.name,
            "kind": self.kind,
            "status": STATUS_DOWN if self._broken else STATUS_OK,
        }


class RegistryTests(unittest.TestCase):
    def test_dua_sumber_digabung_terurut_menurun(self):
        registry = SourceRegistry(
            [
                _FakeSource("audit", [_env("audit", 10), _env("audit", 30)]),
                _FakeSource("log", [_env("log", 20), _env("log", 40)]),
            ]
        )
        timestamps = [e.ts for e in registry.fetch(limit=10)]
        self.assertEqual(timestamps, sorted(timestamps, reverse=True))
        self.assertEqual(len(timestamps), 4)

    def test_limit_diterapkan_setelah_penggabungan(self):
        registry = SourceRegistry(
            [
                _FakeSource("audit", [_env("audit", i) for i in range(0, 100, 2)]),
                _FakeSource("log", [_env("log", i) for i in range(1, 100, 2)]),
            ]
        )
        result = registry.merged(limit=5)
        self.assertEqual(len(result), 5)
        self.assertEqual(result[0].ts, BASE + timedelta(seconds=99))

    def test_satu_sumber_mati_tidak_menggagalkan_semua(self):
        registry = SourceRegistry(
            [_FakeSource("audit", [_env("audit", 1)], broken=True),
             _FakeSource("log", [_env("log", 2)])]
        )
        # health() tidak boleh melempar, dan sumber sehat tetap terbaca
        events = list(registry.by_kind("log")[0].fetch())
        self.assertEqual(len(events), 1)
        statuses = {item["kind"]: item["status"] for item in registry.health()}
        self.assertEqual(statuses["audit"], STATUS_DOWN)

    def test_availability_menandai_sumber_hidup(self):
        registry = SourceRegistry(
            [_FakeSource("audit", [], broken=False), _FakeSource("log", [], broken=True)]
        )
        availability = registry.availability()
        self.assertTrue(availability["audit"])
        self.assertFalse(availability["log"])

    def test_dedupe_mengutamakan_db(self):
        registry = SourceRegistry()
        duplicate_from_db = _env("audit", 5, event_type="LOGIN_FAILED", ip="10.0.0.9")
        duplicate_from_log = _env("log", 5, event_type="LOGIN_FAILED", ip="10.0.0.9")
        kept = registry.deduplicated([duplicate_from_log, duplicate_from_db])
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0].kind, "audit")

    def test_dedupe_tidak_menggabungkan_event_berbeda(self):
        registry = SourceRegistry()
        kept = registry.deduplicated([_env("audit", 5), _env("audit", 50)])
        self.assertEqual(len(kept), 2)

    def test_by_kind_all_mengembalikan_semua(self):
        registry = SourceRegistry([_FakeSource("audit", []), _FakeSource("http", [])])
        self.assertEqual(len(registry.by_kind("all")), 2)
        self.assertEqual(len(registry.by_kind("http")), 1)
        self.assertEqual(registry.kinds(), ["audit", "http"])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
