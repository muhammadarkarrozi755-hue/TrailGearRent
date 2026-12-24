"""Registry: satu pintu masuk untuk banyak sumber data.

Inilah yang membuat paket ini "terpisah tetapi satu kesatuan":

- `sources/` tetap terpisah dan tidak saling tahu;
- `registry` yang menyatukan mereka menjadi satu aliran terurut;
- mesin deteksi & API hanya berbicara dengan registry, tidak pernah dengan
  tabel atau berkas secara langsung.

Kontrak penting: setiap sumber menghasilkan event **terbaru lebih dulu**, dan
registry menggabungkannya dengan `heapq.merge(reverse=True)` — k-way merge,
bukan `UNION` di database. Konsekuensinya: sumber bisa diganti (mis. tabel
HTTP dipindah ke TimescaleDB) tanpa mengubah mesin atau UI.
"""

from __future__ import annotations

import heapq
from datetime import datetime
from itertools import islice
from typing import Iterable, Iterator, Sequence

from .envelope import Envelope
from .sources.base import STATUS_DOWN, STATUS_OK, Source

ALL_KINDS = "all"


class SourceRegistry:
    """Kumpulan sumber + penggabungan aliran."""

    def __init__(self, sources: Sequence[Source] | None = None) -> None:
        self._sources: list[Source] = list(sources or [])

    # ------------------------------------------------------------------ setup
    def add(self, source: Source) -> "SourceRegistry":
        self._sources.append(source)
        return self

    @property
    def sources(self) -> tuple[Source, ...]:
        return tuple(self._sources)

    def by_kind(self, kind: str = ALL_KINDS) -> list[Source]:
        if not kind or kind == ALL_KINDS:
            return list(self._sources)
        return [s for s in self._sources if s.kind == kind]

    def kinds(self) -> list[str]:
        return sorted({s.kind for s in self._sources})

    # ------------------------------------------------------------------ query
    def fetch(
        self,
        *,
        kind: str = ALL_KINDS,
        since: datetime | None = None,
        until: datetime | None = None,
        limit: int = 200,
    ) -> Iterator[Envelope]:
        """Gabungkan semua sumber terpilih, terbaru lebih dulu."""
        streams = [
            source.fetch(since=since, until=until, limit=limit)
            for source in self.by_kind(kind)
        ]
        if not streams:
            return iter(())
        merged = heapq.merge(*streams, key=lambda env: env.ts, reverse=True)
        return islice(merged, limit)

    def merged(
        self,
        *,
        kind: str = ALL_KINDS,
        since: datetime | None = None,
        limit: int = 200,
    ) -> list[Envelope]:
        return list(self.fetch(kind=kind, since=since, limit=limit))

    def deduplicated(self, events: Iterable[Envelope]) -> list[Envelope]:
        """Buang event yang tercatat di dua gudang (DB dan berkas log).

        DB diutamakan: ia punya id primer dan kolom terstruktur. Berkas log
        hanya menyumbang event yang tidak ada di DB (mis. kegagalan simpan).

        Urutan hasil tetap menurun berdasarkan waktu. Untuk timestamp yang
        sama, entri `audit` diperiksa lebih dulu — `sorted` stabil, tetapi
        dua kali `sort` global akan merusak urutan lintas waktu, jadi
        pengelompokan per detik dilakukan eksplisit.
        """
        # Pengelompokan kasar (10 detik) lalu PEMASANGAN SATU-SATU:
        # satu baris audit hanya membatalkan satu baris log.
        #
        # Kenapa kasar dan bukan presisi milidetik: `log_event()` menulis ke DB
        # lebih dulu, baru ke berkas log, sehingga timestamp dua catatan yang
        # sama bisa berbeda ~15 ms. Pencocokan presisi membuat pasangan tidak
        # pernah ketemu (dan event jadi terhitung dua kali).
        #
        # Kenapa pemasangan, bukan himpunan: dengan himpunan, tiga percobaan
        # login identik dalam sedetik saling menimpa sehingga brute force
        # ter-undercount. Pemasangan satu-satu hanya membatalkan sebanyak
        # pasangan yang benar-benar ada.
        buckets: dict[tuple, list[Envelope]] = {}
        for event in events:
            key = (
                event.event_type,
                event.status,
                event.actor.user_id,
                event.network.ip,
                int(event.ts.timestamp()) // 10,
            )
            buckets.setdefault(key, []).append(event)

        kept: list[Envelope] = []
        for group in buckets.values():
            audits = [e for e in group if e.kind == "audit"]
            others = [e for e in group if e.kind != "audit"]
            paired = min(len(audits), len(others))
            kept.extend(audits)          # audit selalu dipertahankan
            kept.extend(others[paired:])  # sisa log yang tidak punya pasangan
        kept.sort(key=lambda e: e.ts, reverse=True)
        return kept

    # ----------------------------------------------------------------- health
    def health(self) -> list[dict]:
        report: list[dict] = []
        for source in self._sources:
            try:
                report.append(source.health())
            except Exception as exc:  # pragma: no cover - health tidak boleh melempar
                report.append(
                    {
                        "source": source.name,
                        "kind": source.kind,
                        "status": STATUS_DOWN,
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                )
        return report

    def degraded(self) -> bool:
        return any(item.get("status") != STATUS_OK for item in self.health())

    def availability(self) -> dict[str, bool]:
        """Peta `kind -> hidup?`, dipakai untuk menandai rule yang tak dapat dinilai."""
        result: dict[str, bool] = {}
        for item in self.health():
            kind = str(item.get("kind", ""))
            result[kind] = result.get(kind, False) or item.get("status") == STATUS_OK
        return result


def default_registry(
    log_path,
    *,
    tz_name: str = "Asia/Jakarta",
    log_enabled: bool = True,
    http_enabled: bool = True,
) -> SourceRegistry:
    """Registry siap pakai: audit DB + berkas log + telemetri HTTP.

    Ini SATU-SATUNYA tempat komposisi sumber ditentukan. `api.build_registry()`
    hanya membaca settings lalu memanggil fungsi ini — sebelumnya komposisinya
    ditulis dua kali, dan salinannya di sini tertinggal tanpa sumber HTTP.
    Akibatnya setiap pemanggil `default_registry()` (mis. perintah management
    atau skrip analisis) diam-diam kehilangan seluruh telemetri L2.

    `log_enabled`/`http_enabled` memungkinkan pemanggil mematikan sumber yang
    tidak diinginkan (mis. `secops_purge` tidak perlu membaca log).
    """
    from .sources.db_events import DbEventsSource  # impor lokal: hindari siklus
    from .sources.log_tail import LogTailSource

    sources: list[Source] = [DbEventsSource()]
    if log_path and log_enabled:
        sources.append(LogTailSource(log_path, tz_name=tz_name))
    if http_enabled:
        from .sources.http_events import HttpEventsSource

        sources.append(HttpEventsSource())
    return SourceRegistry(sources)
