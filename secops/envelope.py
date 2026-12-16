"""Kontrak data tunggal (`Envelope`) untuk semua sumber.

Inilah satu-satunya hal yang "disepakati" antara sumber data dan mesin
deteksi. Sumber boleh berbeda tabel/berkas/protokol, tetapi begitu data masuk
ke `Envelope`, mesin tidak tahu (dan tidak boleh tahu) asalnya.

Aturan yang dijaga di sini:

- `ts` **selalu** `datetime` ber-zona, dinormalisasi ke UTC. Perbandingan
  waktu lintas sumber (DB UTC vs berkas log lokal) hanya benar kalau aturan
  ini dipatuhi.
- `raw` disimpan untuk forensik, tetapi tidak pernah ikut dikirim ke UI
  secara default (`to_dict(include_raw=False)`).
- Objek bersifat *frozen*: satu event tidak boleh bermutasi setelah dibuat,
  supaya agregasi/korelasi tidak menghasilkan hasil yang berbeda-beda.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .taxonomy import INFO, classify

# Jenis sumber. Dipakai pada `kind`, query API (`?kind=`), dan badge UI.
KIND_AUDIT = "audit"   # tabel accounts_securityevent
KIND_HTTP = "http"     # tabel secops_requestevent (L2)
KIND_LOG = "log"       # berkas logs/security.log (pelengkap + error HTTP)


def ensure_utc(value: datetime) -> datetime:
    """Naif -> dianggap UTC; aware -> dikonversi ke UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def iso_z(value: datetime) -> str:
    """ISO-8601 dengan sufiks `Z`, presisi milidetik."""
    return ensure_utc(value).strftime("%Y-%m-%dT%H:%M:%S.") + f"{value.microsecond // 1000:03d}Z"


def short_hash(text: str, length: int = 12) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:length]


@dataclass(frozen=True, slots=True)
class Actor:
    """Siapa pelakunya. `user_id=None` berarti anonim / belum login."""

    user_id: int | None = None
    username: str = ""
    role: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"user_id": self.user_id, "username": self.username, "role": self.role}


@dataclass(frozen=True, slots=True)
class Network:
    """Dari mana asalnya."""

    ip: str | None = None
    user_agent: str = ""
    session_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "ip": self.ip,
            "user_agent": self.user_agent,
            "session_hash": self.session_hash,
        }


@dataclass(frozen=True, slots=True)
class Envelope:
    """Satu peristiwa keamanan, apa pun sumbernya."""

    uid: str                      # unik & stabil: "db:123", "log:abc:hash"
    kind: str                     # audit | http | log
    ts: datetime                  # WAJIB aware (UTC)
    event_type: str
    status: str = ""              # SUCCESS | FAILURE | BLOCKED | "403" | ...
    severity: str = INFO
    category: str = "other"
    actor: Actor = field(default_factory=Actor)
    network: Network = field(default_factory=Network)
    target: dict[str, Any] = field(default_factory=dict)
    attrs: dict[str, Any] = field(default_factory=dict)
    message: str = ""
    raw: str = ""

    # ------------------------------------------------------------------ util
    def to_dict(self, *, include_raw: bool = False) -> dict[str, Any]:
        out: dict[str, Any] = {
            "uid": self.uid,
            "kind": self.kind,
            "ts": iso_z(self.ts),
            "event_type": self.event_type,
            "status": self.status,
            "severity": self.severity,
            "category": self.category,
            "actor": self.actor.to_dict(),
            "network": self.network.to_dict(),
            "target": dict(self.target),
            "attrs": dict(self.attrs),
            "message": self.message,
        }
        if include_raw:
            out["raw"] = self.raw
        return out

    @property
    def fingerprint(self) -> str:
        """Kunci pencocokan lintas sumber (DB vs berkas log mencatat event sama).

        Presisi **milidetik**: berkas log hanya mencatat milidetik, sedangkan
        DB menyimpan mikrodetik — memotong ke detik (versi sebelumnya) membuat
        percobaan brute force yang beruntun dalam satu detik saling menimpa,
        sehingga jumlah event jadi jauh lebih kecil dari kenyataan.
        """
        base = "|".join(
            [
                self.event_type,
                self.status,
                self.actor.user_id and str(self.actor.user_id) or "",
                self.network.ip or "",
                self.ts.strftime("%Y-%m-%dT%H:%M:%S.") + f"{self.ts.microsecond // 1000:03d}",
            ]
        )
        return short_hash(base, 20)


def build(
    *,
    uid: str,
    kind: str,
    ts: datetime,
    event_type: str,
    status: str = "",
    severity: str | None = None,
    category: str | None = None,
    actor: Actor | None = None,
    network: Network | None = None,
    target: dict[str, Any] | None = None,
    attrs: dict[str, Any] | None = None,
    message: str = "",
    raw: str = "",
) -> Envelope:
    """Pembuat `Envelope` yang mengisi kategori/severity dari taksonomi.

    Severity/kategori eksplisit tetap dihormati (dipakai rule yang ingin
    menaikkan tingkat, mis. eskalasi peran).
    """
    cat, sev = classify(event_type)
    return Envelope(
        uid=uid,
        kind=kind,
        ts=ensure_utc(ts),
        event_type=event_type or "UNPARSED",
        status=str(status or ""),
        severity=severity or sev,
        category=category or cat,
        actor=actor or Actor(),
        network=network or Network(),
        target=target or {},
        attrs=attrs or {},
        message=message,
        raw=raw,
    )
