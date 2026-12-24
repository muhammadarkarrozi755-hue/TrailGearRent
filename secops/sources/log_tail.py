"""Sumber: berkas `logs/security.log` (dan hasil rotasinya).

Dipakai untuk dua hal yang tidak dimiliki sumber DB:

1. Baris yang **tidak pernah sampai ke tabel** karena `log_event()` gagal
   menyimpan (lihat `accounts/security.py`, blok `except`). Baris seperti ini
   adalah bukti audit yang hanya hidup di berkas.
2. Peristiwa dari logger lain yang berbagi berkas sama: `django.request`
   (5xx/4xx) dan `django.security.csrf`.

Sifat implementasi:

- Dibaca **mundur** per blok 64 KB, jadi mengambil 200 baris terakhir dari
  berkas 1,5 MB tidak perlu membaca seluruh berkas.
- Timestamp di berkas bersifat *naif* (mengikuti zona waktu proses Python,
  bukan `settings.TIME_ZONE`). Karena itu zona harus dinyatakan eksplisit
  (`tz_name`) lalu dikonversi ke UTC — kalau tidak, semua korelasi lintas
  sumber akan meleset beberapa jam.
- Rotasi terdeteksi lewat perubahan inode atau ukuran berkas yang menyusut;
  kejadian itu sendiri dilaporkan sebagai event `LOG_ROTATED`.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ..envelope import Actor, Envelope, Network, build, ensure_utc
from ..taxonomy import CAT_HTTP, CAT_INTEGRITY, CRITICAL, HIGH, INFO, LOW, MEDIUM
from .base import STATUS_DEGRADED, STATUS_DOWN, STATUS_OK, Source

DEFAULT_TZ = "Asia/Jakarta"
DEFAULT_LIMIT = 200
MAX_MESSAGE = 500

LINE_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3})"
    r" \| (?P<level>[A-Z]+)"
    r" \| (?P<logger>[^|]+?)"
    r" \| (?P<msg>.*)$"
)
FIELD_RE = re.compile(r"(?<!\w)(?P<key>[A-Za-z_][\w]*)=(?P<val>[^\s]+)")

# Baris lanjutan dari `logger.exception()`: traceback Python ditulis ke berkas
# yang sama tanpa prefiks timestamp. Baris seperti ini BUKAN peristiwa baru —
# peristiwanya sudah diwakili baris header (mis. "Gagal menyimpan
# SecurityEvent", atau "Internal Server Error"). Menghitungnya sebagai event
# akan menggelembungkan statistik 4% tanpa menambah informasi.
CONTINUATION_PREFIXES = (
    "Traceback (most recent call last):",
    "During handling of the above exception",
    "The above exception was the direct cause",
)

# Status HTTP yang dianggap "server error" oleh rule.
_HTTP_5XX_HINTS = ("internal server error", "server error", "traceback")


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):  # pragma: no cover - tzdata hilang
        return ZoneInfo("UTC")


def _parse_ts(raw: str, tz: ZoneInfo) -> datetime:
    naive = datetime.strptime(raw, "%Y-%m-%d %H:%M:%S,%f")
    return ensure_utc(naive.replace(tzinfo=tz))


def _clip(text: str, limit: int = MAX_MESSAGE) -> str:
    text = " ".join(str(text).split())
    return text[:limit]


class LogParser:
    """Mengubah satu baris teks menjadi `Envelope` (atau `None`)."""

    def __init__(self, tz_name: str = DEFAULT_TZ, source_name: str = "security.log") -> None:
        self.tz = _zone(tz_name)
        self.source_name = source_name
        #: Jumlah baris lanjutan (traceback) yang sengaja tidak dijadikan event.
        self.continuation_lines = 0

    @staticmethod
    def _is_continuation(line: str) -> bool:
        """True untuk baris lanjutan traceback / indentasi."""
        if not line.strip():
            return False
        if line.startswith(CONTINUATION_PREFIXES):
            return True
        # Frame traceback Python selalu menjorok (spasi) dan biasanya diikuti
        # 'File "' atau 'raise'. Baris indentasi lain juga dianggap lanjutan
        # karena format TrailGear tidak pernah menulis log dengan indentasi.
        return line[:1] in (" ", "\t")

    # ------------------------------------------------------------------ API
    def parse(self, line: str) -> Envelope | None:
        stripped = line.rstrip("\n")
        if self._is_continuation(stripped):
            self.continuation_lines += 1
            return None

        match = LINE_RE.match(stripped)
        if not match:
            # Baris rusak / format asing: tetap dicatat agar tidak hilang diam-diam.
            if stripped.strip():
                return self._unparsed(None, stripped)
            return None

        try:
            ts = _parse_ts(match.group("ts"), self.tz)
        except ValueError:
            return self._unparsed(None, line)

        logger_name = match.group("logger").strip()
        msg = match.group("msg").strip()
        level = match.group("level")

        if logger_name == "trailgear.security":
            return self._application_event(ts, msg, line)
        if logger_name == "django.security.csrf":
            return self._http_event(ts, line, event_type="CSRF_FAILED",
                                    severity=HIGH, status="BLOCKED", msg=msg)
        if logger_name == "django.request":
            return self._request_event(ts, msg, line, level)
        return self._unparsed(ts, line)

    # -------------------------------------------------------------- internal
    def _uid(self, ts: datetime | None, line: str) -> str:
        stamp = ensure_utc(ts).isoformat() if ts else "na"
        digest = hashlib.sha256(line.encode("utf-8", "replace")).hexdigest()[:10]
        return f"log:{self.source_name}:{stamp}:{digest}"

    def _unparsed(self, ts: datetime | None, line: str) -> Envelope:
        return build(
            uid=self._uid(ts, line),
            kind="log",
            ts=ts or datetime.now(timezone.utc),
            event_type="UNPARSED",
            status="",
            severity=INFO,
            category="other",
            message=_clip(line),
            raw=line,
        )

    def _application_event(self, ts: datetime, msg: str, line: str) -> Envelope:
        # Kegagalan menulis audit trail wajib terlihat, bukan tenggelam.
        if "gagal menyimpan securityevent" in msg.lower():
            return build(
                uid=self._uid(ts, line),
                kind="log",
                ts=ts,
                event_type="LOG_WRITE_FAILED",
                status="FAILURE",
                severity=CRITICAL,
                category=CAT_INTEGRITY,
                message=_clip(msg),
                raw=line,
            )

        head, _, desc = msg.partition(" desc=")
        if desc.startswith('"') and desc.endswith('"'):
            try:
                decoded = json.loads(desc)
                if isinstance(decoded, str):
                    desc = decoded
            except ValueError:
                pass
        fields = {k.lower(): v for k, v in FIELD_RE.findall(head)}
        attrs = {k.lower(): v for k, v in FIELD_RE.findall(desc)} if desc else {}

        event_type = fields.get("event", "").upper() or "UNPARSED"
        raw_user = fields.get("user_id")
        try:
            user_id = int(raw_user) if raw_user and raw_user.isdigit() else None
        except (TypeError, ValueError):  # pragma: no cover - defensif
            user_id = None

        target = {}
        if "path" in attrs:
            target["path"] = attrs.pop("path")
        if "order" in attrs:
            target["order"] = attrs.pop("order")

        raw_ip = fields.get("ip")
        ip = None if raw_ip in (None, "", "None", "null", "-") else raw_ip
        return build(
            uid=self._uid(ts, line),
            kind="log",
            ts=ts,
            event_type=event_type,
            status=(fields.get("status") or "").upper(),
            actor=Actor(user_id=user_id, role=attrs.get("role", "")),
            network=Network(ip=ip),
            target=target,
            attrs=attrs,
            message=_clip(desc or msg),
            raw=line,
        )

    def _request_event(self, ts: datetime, msg: str, line: str, level: str) -> Envelope:
        lowered = msg.lower()
        is_5xx = level in {"ERROR", "CRITICAL"} or any(h in lowered for h in _HTTP_5XX_HINTS)
        return self._http_event(
            ts,
            line,
            event_type="HTTP_5XX" if is_5xx else "HTTP_4XX",
            severity=MEDIUM if is_5xx else LOW,
            status="500" if is_5xx else "4XX",
            msg=msg,
        )

    def _http_event(self, ts: datetime, line: str, *, event_type: str,
                    severity: str, status: str, msg: str) -> Envelope:
        path = ""
        if ":" in msg:
            candidate = msg.split(":", 1)[1].strip()
            if candidate.startswith("/"):
                path = candidate.split()[0]
        return build(
            uid=self._uid(ts, line),
            kind="log",
            ts=ts,
            event_type=event_type,
            status=status,
            severity=severity,
            category=CAT_HTTP,
            target={"path": path} if path else {},
            message=_clip(msg),
            raw=line,
        )


def _iter_lines_reverse(path: Path, block_size: int = 65536) -> Iterator[str]:
    """Baris berkas dari terakhir ke pertama, tanpa memuat seluruh berkas."""
    with open(path, "rb") as handle:
        handle.seek(0, os.SEEK_END)
        position = handle.tell()
        tail = b""
        while position > 0:
            step = min(block_size, position)
            position -= step
            handle.seek(position)
            chunk = handle.read(step) + tail
            lines = chunk.split(b"\n")
            tail = lines[0]
            for raw in reversed(lines[1:]):
                if raw.strip():
                    yield raw.decode("utf-8", "replace")
        if tail.strip():
            yield tail.decode("utf-8", "replace")


class LogTailSource(Source):
    """Sumber berbasis berkas log, dibaca mundur dan diparse."""

    kind = "log"
    required = False

    def __init__(
        self,
        path: str | Path,
        *,
        tz_name: str = DEFAULT_TZ,
        name: str | None = None,
    ) -> None:
        self.path = Path(path)
        self.name = name or self.path.name
        self.parser = LogParser(tz_name=tz_name, source_name=self.name)
        self._last_state: tuple[int, int] | None = None

    # ------------------------------------------------------------------ API
    def fetch(
        self,
        *,
        since: datetime | None = None,
        until: datetime | None = None,
        limit: int = DEFAULT_LIMIT,
    ) -> Iterator[Envelope]:
        rotation = self._detect_rotation()
        if rotation is not None:
            yield rotation

        if not self.path.exists():
            return

        seen = 0
        for line in _iter_lines_reverse(self.path):
            envelope = self.parser.parse(line)
            if envelope is None:
                continue
            if since is not None and envelope.ts < ensure_utc(since):
                break  # berkas terurut naik; mundur berarti sisanya lebih tua
            if until is not None and envelope.ts > ensure_utc(until):
                continue
            yield envelope
            seen += 1
            if seen >= limit:
                break

    def _detect_rotation(self) -> Envelope | None:
        """Bandingkan inode+ukuran dengan pembacaan sebelumnya."""
        try:
            stat = self.path.stat()
        except OSError:
            return None
        current = (stat.st_ino, stat.st_size)
        previous, self._last_state = self._last_state, current
        if previous is None:
            return None
        rotated = previous[0] != current[0] or current[1] < previous[1]
        if not rotated:
            return None
        return build(
            uid=f"log:{self.name}:rotated:{current[1]}",
            kind="log",
            ts=datetime.now(timezone.utc),
            event_type="LOG_ROTATED",
            status="INFO",
            severity=INFO,
            category=CAT_INTEGRITY,
            attrs={"previous_size": previous[1], "current_size": current[1]},
            message="berkas log berputar; kemungkinan ada baris yang tidak terbaca",
        )

    def health(self) -> dict:
        try:
            stat = self.path.stat()
        except OSError as exc:
            return {
                "source": self.name,
                "kind": self.kind,
                "status": STATUS_DOWN,
                "error": str(exc),
            }
        age = max(0.0, datetime.now(timezone.utc).timestamp() - stat.st_mtime)
        status = STATUS_OK if age < 3600 else STATUS_DEGRADED
        return {
            "source": self.name,
            "kind": self.kind,
            "status": status,
            "path": str(self.path),
            "size_bytes": stat.st_size,
            "modified_s_ago": round(age, 1),
        }
