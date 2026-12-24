"""Interface sumber data.

Kontrak yang harus dipatuhi setiap sumber:

1. `fetch()` menghasilkan `Envelope` **terurut dari terbaru ke terlama**.
   Urutan ini wajib karena registry menggabungkan beberapa sumber dengan
   `heapq.merge(reverse=True)` — kalau sumber tidak terurut, hasil gabungan
   salah tanpa error apa pun.
2. `fetch()` bersifat *generator*: boleh berhenti setelah `limit` item, jadi
   sumber tidak perlu memuat seluruh tabel/berkas.
3. `health()` tidak boleh melempar. Sumber yang mati harus melaporkan
   `status="down"` — console lalu menandai rule terkait "tidak dapat dinilai",
   bukan "aman".
4. Sumber tidak saling mengimpor. Yang boleh dipakai bersama hanya modul ini
   dan `secops.envelope`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Iterator

from ..envelope import Envelope

STATUS_OK = "ok"
STATUS_DEGRADED = "degraded"
STATUS_DOWN = "down"


class Source(ABC):
    """Basis semua sumber data."""

    name: str = "unnamed"
    kind: str = "unknown"
    #: Apakah sumber ini wajib ada agar console dianggap lengkap.
    required: bool = False

    @abstractmethod
    def fetch(
        self,
        *,
        since: datetime | None = None,
        until: datetime | None = None,
        limit: int = 200,
    ) -> Iterator[Envelope]:
        """Hasilkan event terbaru lebih dulu (newest-first)."""

    def health(self) -> dict[str, Any]:
        """Ringkasan kondisi sumber. Implementasi wajib tidak melempar."""
        return {"source": self.name, "kind": self.kind, "status": STATUS_OK}

    def __repr__(self) -> str:  # pragma: no cover - bantuan debug
        return f"<{type(self).__name__} kind={self.kind} name={self.name}>"
