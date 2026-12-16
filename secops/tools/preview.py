"""Pratinjau hasil parsing log tanpa Django, database, atau server.

Contoh:
    .venv/bin/python -m secops.tools.preview
    .venv/bin/python -m secops.tools.preview --limit 15 --since-hours 24
    .venv/bin/python -m secops.tools.preview --json

Tujuan: membuktikan bahwa kontrak `Envelope` benar-benar memakan data asli
sebelum satu baris pun kode UI atau migrasi dibuat.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from secops.envelope import Envelope
from secops.sources.log_tail import DEFAULT_TZ, LogParser, LogTailSource

DEFAULT_LOG = Path(__file__).resolve().parents[2] / "logs" / "security.log"


def _iter_forward(path: Path, parser: LogParser) -> list[Envelope]:
    events: list[Envelope] = []
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            envelope = parser.parse(line)
            if envelope is not None:
                events.append(envelope)
    return events


def _bar(width: int = 22) -> str:
    return "-" * width


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Pratinjau parsing audit trail TrailGear")
    ap.add_argument("--log", default=str(DEFAULT_LOG), help="path security.log")
    ap.add_argument("--tz", default=DEFAULT_TZ, help="zona waktu timestamp di berkas")
    ap.add_argument("--limit", type=int, default=10, help="jumlah event terakhir ditampilkan")
    ap.add_argument("--since-hours", type=float, default=None, help="hanya N jam terakhir")
    ap.add_argument("--json", action="store_true", help="keluarkan JSON, bukan tabel")
    args = ap.parse_args(argv)

    path = Path(args.log)
    if not path.exists():
        print(f"[!] berkas tidak ditemukan: {path}", file=sys.stderr)
        return 2

    parser = LogParser(tz_name=args.tz, source_name=path.name)
    events = _iter_forward(path, parser)

    since = None
    if args.since_hours is not None:
        since = datetime.now(timezone.utc) - timedelta(hours=args.since_hours)
        events = [e for e in events if e.ts >= since]

    total = len(events)
    parsed = [e for e in events if e.event_type != "UNPARSED"]
    rate = (len(parsed) / total * 100) if total else 0.0

    if args.json:
        print(json.dumps([e.to_dict() for e in events[-args.limit:]], ensure_ascii=False, indent=2))
        return 0

    by_type = Counter(e.event_type for e in events)
    by_sev = Counter(e.severity for e in events)
    by_cat = Counter(e.category for e in events)
    by_ip = Counter(e.network.ip for e in events if e.network.ip)
    by_user = Counter(e.actor.user_id for e in events if e.actor.user_id)

    health = LogTailSource(path, tz_name=args.tz).health()

    print(f"\nSECOPS — pratinjau audit trail  ({path.name})")
    print(_bar(58))
    print(f"  ukuran          : {health.get('size_bytes', 0):,} byte")
    print(f"  zona waktu log  : {args.tz}")
    print(f"  rentang         : {events[0].ts:%Y-%m-%d %H:%M} .. {events[-1].ts:%Y-%m-%d %H:%M} UTC"
          if events else "  rentang         : (kosong)")
    print(f"  total baris     : {total:,}")
    print(f"  terparse        : {len(parsed):,} ({rate:.1f}%)")
    print(f"  tak terparse    : {total - len(parsed):,}")
    print(f"  baris lanjutan  : {parser.continuation_lines:,} (traceback, bukan event)")

    def dump(title: str, counter: Counter, top: int = 6) -> None:
        print(f"\n  {title}")
        for key, count in counter.most_common(top):
            label = key if key is not None else "(tanpa)"
            print(f"    {str(label)[:34]:34s} {count:>7,}")

    dump("per jenis event", by_type)
    dump("per severity", by_sev)
    dump("per kategori", by_cat)
    dump("IP teratas", by_ip, top=4)
    dump("user teratas", by_user, top=4)

    print(f"\n  {args.limit} event terakhir")
    print(f"  {'waktu (UTC)':21s} {'jenis':22s} {'status':8s} {'sev':9s} sumber")
    for env in list(reversed(events[-args.limit:])):
        print(
            f"  {env.ts:%Y-%m-%d %H:%M:%S}  {env.event_type[:22]:22s} "
            f"{env.status[:8]:8s} {env.severity[:9]:9s} {env.kind}"
        )

    print(f"\n  catatan: waktu di atas sudah UTC (dikonversi dari {args.tz})\n")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
