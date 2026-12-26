"""Algoritma deteksi untuk katalog `rules.py`.

Empat pola yang dipakai — semuanya dihitung dari `Envelope`, tanpa ORM:

- `burst`          : N event sejenis untuk kunci yang sama dalam jendela.
- `burst_distinct` : N **nilai berbeda** (path/IP/pesanan) dalam jendela.
- `post_success`   : kegagalan beruntun lalu sukses untuk aktor yang sama.
- `log_gap`        : selisih jumlah baris log vs baris DB yang berpasangan.

Semua hasil membawa `evidence` (uid event) agar bisa diperiksa ulang, dan
semua melaporkan jendela + ambang yang dipakai — tanpa itu, sebuah "temuan"
hanya opini.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from ..envelope import Envelope, ensure_utc
from ..taxonomy import SEVERITY_ORDER, SEVERITY_WEIGHT, weight_of
from .rules import RULES, Rule

MAX_DETECTIONS_PER_RULE = 25
MAX_EVIDENCE = 10
HALF_LIFE_HOURS = 12.0


@dataclass
class Detection:
    rule_id: str
    title: str
    severity: str
    category: str
    confidence: float
    key: str
    count: int
    window_s: int
    first_ts: datetime
    last_ts: datetime
    evidence: list[str] = field(default_factory=list)
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "title": self.title,
            "severity": self.severity,
            "category": self.category,
            "confidence": round(self.confidence, 2),
            "key": self.key,
            "count": self.count,
            "window_s": self.window_s,
            "first_ts": self.first_ts.isoformat().replace("+00:00", "Z"),
            "last_ts": self.last_ts.isoformat().replace("+00:00", "Z"),
            "evidence": self.evidence,
            "detail": self.detail,
        }


@dataclass
class RuleReport:
    detections: list[Detection]
    by_severity: dict[str, int]
    by_category: dict[str, int]
    by_rule: dict[str, int]
    score: float
    evaluated_events: int
    rules_evaluated: list[str]
    rules_skipped: list[dict[str, str]]
    duplicates_collapsed: int = 0

    def to_dict(self) -> dict:
        return {
            "count": len(self.detections),
            "by_severity": self.by_severity,
            "by_category": self.by_category,
            "by_rule": self.by_rule,
            "score": self.score,
            "evaluated_events": self.evaluated_events,
            "rules_evaluated": self.rules_evaluated,
            "rules_skipped": self.rules_skipped,
            "duplicates_collapsed": self.duplicates_collapsed,
            "detections": [d.to_dict() for d in self.detections],
        }


# ---------------------------------------------------------------- ekstraksi
def _identifier(event: Envelope) -> str:
    attrs = event.attrs or {}
    value = attrs.get("identifier") or attrs.get("identifier_hash") or attrs.get("id_hash")
    if value:
        return str(value).strip("'\"")
    if event.actor.username:
        return event.actor.username
    return ""


def _actor(event: Envelope) -> str:
    if event.actor.user_id:
        return f"user#{event.actor.user_id}"
    ident = _identifier(event)
    if ident:
        return f"id:{ident}"
    if event.network.ip:
        return f"ip:{event.network.ip}"
    return ""


def _key(event: Envelope, rule: Rule) -> str:
    if rule.key == "ip":
        return event.network.ip or ""
    if rule.key == "event_type":
        return event.event_type or "system"
    if rule.key == "ip_identifier":
        ip = event.network.ip or "-"
        ident = _identifier(event) or "-"
        return f"{ip}|{ident}"
    if rule.key == "identifier":
        return _identifier(event) or _actor(event)
    return _actor(event)


def _field(event: Envelope, name: str) -> str:
    if name == "ip":
        return event.network.ip or ""
    if name == "path":
        return str((event.target or {}).get("path") or "")
    if name == "order":
        return str((event.target or {}).get("order") or "")
    return str((event.attrs or {}).get(name) or "")


def _is_loopback(ip: str | None) -> bool:
    if not ip:
        return False
    return ip.startswith("127.") or ip in {"::1", "0.0.0.0"}  # nosec B104


def _effective_path_prefixes(rule: Rule) -> tuple[str, ...]:
    prefixes = rule.path_prefixes
    if rule.id == "ACC-03":
        try:
            from django.conf import settings as dj_settings

            if dj_settings.configured:
                from config.url_prefixes import get_staff_portal_prefix

                staff_prefix = "/" + get_staff_portal_prefix()
                return tuple(
                    dict.fromkeys(
                        (*prefixes, f"{staff_prefix}admin", f"{staff_prefix}cashier")
                    )
                )
        except Exception:  # pragma: no cover - unit test tanpa Django
            pass
    return prefixes


def _eligible(event: Envelope, rule: Rule) -> bool:
    if rule.event_types and event.event_type not in rule.event_types:
        return False
    if rule.ignore_loopback and _is_loopback(event.network.ip):
        return False
    if rule.roles and (event.actor.role or "") not in rule.roles:
        return False
    prefixes = _effective_path_prefixes(rule)
    if prefixes:
        path = _field(event, "path")
        if not any(path.startswith(prefix) for prefix in prefixes):
            return False
    target = event.target or {}
    for key, value in (rule.exclude_attrs or {}).items():
        if str((event.attrs or {}).get(key) or target.get(key) or "") == value:
            return False
    return True


# ------------------------------------------------------- kolaps duplikat
def collapse_duplicates(
    events: list[Envelope], window_s: float = 0.25
) -> tuple[list[Envelope], int]:
    """Rapatkan baris log yang identik dalam jendela sangat pendek.

    Ditemukan pada data nyata: satu aksi `PII_REVEALED` tercatat **tiga kali
    dalam 46 ms** untuk order, staf, dan jalur yang sama (view memanggil
    `log_event` beberapa kali per render). Tanpa langkah ini:

    - `PII-01` (≥10 reveal / 5 menit) menyala pada 4 tampilan nyata;
    - `PII-02` (≥3 pesanan / detik) menghitung pengulangan sebagai pesanan
      berbeda sehingga tampak seperti enumerasi.

    yang dirapatkan hanya baris dengan **jenis, aktor, IP, sasaran, dan jalur
    yang sama** dalam ≤0,25 detik — aksi berbeda tetap terpisah. Jendela
    dipilih rapat karena duplikat nyata muncul 23–46 ms, sedangkan dua aksi
    manusia yang berbeda hampir selalu berjarak lebih dari 250 ms.
    """
    seen: dict[tuple, datetime] = {}
    kept: list[Envelope] = []
    collapsed = 0

    for event in sorted(events, key=lambda e: e.ts):
        target = event.target or {}
        key = (
            event.event_type,
            event.status,
            event.actor.user_id,
            event.network.ip,
            target.get("order") or target.get("path") or "",
            (event.attrs or {}).get("jalur") or target.get("jalur") or "",
            # Sinyal ikut jadi kunci: lima serangan berbeda ke path yang sama
            # dalam satu detik BUKAN duplikat. Tanpa ini, SQLi dan XSS yang
            # datang beruntun saling meniadakan dan hanya satu yang tersisa.
            tuple(sorted((event.attrs or {}).get("signals") or [])),
        )
        previous = seen.get(key)
        if previous is not None and (event.ts - previous).total_seconds() <= window_s:
            collapsed += 1
            continue
        seen[key] = event.ts
        kept.append(event)

    return kept, collapsed


# ---------------------------------------------------------------- algoritma
def _clusters(events: list[Envelope], window_s: int) -> list[list[Envelope]]:
    """Pecah deret terurut menjadi gugus yang jaraknya tidak melebihi jendela."""
    clusters: list[list[Envelope]] = []
    current: list[Envelope] = []
    for event in events:
        if current and (event.ts - current[-1].ts).total_seconds() > window_s:
            clusters.append(current)
            current = []
        current.append(event)
    if current:
        clusters.append(current)
    return clusters


def _burst(seq: list[Envelope], window_s: int, threshold: int) -> list[tuple[int, list[Envelope]]]:
    """Cari jendela bergulir terpadat; kembalikan (jumlah, event di jendela)."""
    best: list[tuple[int, list[Envelope]]] = []
    for cluster in _clusters(seq, window_s):
        left = 0
        best_count = 0
        best_window: list[Envelope] = []
        for right in range(len(cluster)):
            while (cluster[right].ts - cluster[left].ts).total_seconds() > window_s:
                left += 1
            size = right - left + 1
            if size > best_count:
                best_count = size
                best_window = cluster[left:right + 1]
        if best_count >= threshold:
            best.append((best_count, best_window))
    return best


def _burst_distinct(
    seq: list[Envelope], window_s: int, threshold: int, field_name: str
) -> list[tuple[int, dict[str, int], list[Envelope]]]:
    """Cari jendela dengan jumlah nilai berbeda terbanyak."""
    results = []
    for cluster in _clusters(seq, window_s):
        left = 0
        counts: dict[str, int] = defaultdict(int)
        best_values: dict[str, int] = {}
        best_count = 0
        best_window: list[Envelope] = []
        for right in range(len(cluster)):
            value = _field(cluster[right], field_name)
            if value:
                counts[value] += 1
            while (cluster[right].ts - cluster[left].ts).total_seconds() > window_s:
                old = _field(cluster[left], field_name)
                if old:
                    counts[old] -= 1
                    if counts[old] <= 0:
                        counts.pop(old, None)
                left += 1
            if len(counts) > best_count:
                best_count = len(counts)
                best_values = dict(counts)
                best_window = cluster[left:right + 1]
        if best_count >= threshold:
            results.append((best_count, best_values, best_window))
    return results


def _post_success(
    seq: list[Envelope], window_s: int, threshold: int
) -> list[tuple[int, list[Envelope]]]:
    """Kegagalan beruntun lalu sukses dalam jendela yang sama."""
    results = []
    fails: list[Envelope] = []
    for event in seq:
        # Saring ulang untuk SETIAP event, bukan hanya saat gagal: kalau tidak,
        # kegagalan lama tetap dihitung ketika sukses baru datang berjam-jam
        # kemudian (bug yang tertangkap uji AUTH-04).
        fails = [f for f in fails if (event.ts - f.ts).total_seconds() <= window_s]
        if event.event_type == "LOGIN_FAILED":
            fails.append(event)
            continue
        if event.event_type == "LOGIN_SUCCESS" and len(fails) >= threshold:
            results.append((len(fails), fails[-threshold:] + [event]))
            fails = []
    return results


def _log_gap(raw: list[Envelope]) -> list[Detection]:
    """Selisih baris log vs baris audit yang tidak punya pasangan.

    Hanya tipe yang **memang** ditulis ke dua tempat yang dihitung (mis.
    LOGIN_FAILED); tipe khas log seperti HTTP_4XX/CSRF tidak pernah masuk DB,
    jadi memasukkannya akan melaporkan "gap" yang sebenarnya normal.
    """
    log_counts: dict[str, int] = defaultdict(int)
    audit_counts: dict[str, int] = defaultdict(int)
    samples: dict[str, list[str]] = defaultdict(list)

    for event in raw:
        if event.kind == "log":
            log_counts[event.event_type] += 1
            if len(samples[event.event_type]) < MAX_EVIDENCE:
                samples[event.event_type].append(event.uid)
        elif event.kind == "audit":
            audit_counts[event.event_type] += 1

    detections = []
    for event_type, log_count in log_counts.items():
        audit_count = audit_counts.get(event_type, 0)
        if audit_count == 0:
            continue  # tipe khas log — bukan gap
        gap = log_count - audit_count
        if gap <= 0:
            continue
        stamps = [e.ts for e in raw if e.kind == "log" and e.event_type == event_type]
        detections.append(
            Detection(
                rule_id="INT-01",
                title="Selisih jumlah DB vs berkas log",
                severity="high",
                category="integrity",
                confidence=0.55,
                key=event_type,
                count=gap,
                window_s=3600,
                first_ts=min(stamps),
                last_ts=max(stamps),
                evidence=samples[event_type],
                detail=f"{gap} baris {event_type} ada di log tanpa pasangan di DB",
            )
        )
    return detections


# --------------------------------------------------------------------- skor
def _score(detections: list[Detection], now: datetime) -> float:
    total = 0.0
    for detection in detections:
        age_h = max(0.0, (now - ensure_utc(detection.last_ts)).total_seconds() / 3600.0)
        decay = 0.5 ** (age_h / HALF_LIFE_HOURS)
        total += weight_of(detection.severity) * detection.confidence * decay
    return round(total, 1)


# --------------------------------------------------------------------- main
def run(
    raw_events: list[Envelope],
    events: list[Envelope] | None = None,
    *,
    now: datetime | None = None,
) -> RuleReport:
    """Jalankan seluruh rule P0/P1 pada jendela yang diberikan.

    `raw_events` = gabungan apa adanya (dipakai INT-01 untuk membandingkan
    sumber). `events` = hasil dedupe (dipakai rule lain agar tidak menghitung
    satu peristiwa dua kali).
    """
    now = ensure_utc(now or datetime.now(timezone.utc))
    events = sorted(events if events is not None else raw_events, key=lambda e: e.ts)

    # Baris log berulang (satu aksi tercatat 3×) bukan tiga aksi.
    events, collapsed = collapse_duplicates(events)

    detections: list[Detection] = []
    evaluated: list[str] = []
    skipped: list[dict[str, str]] = []

    present_types = {e.event_type for e in events}

    for rule in RULES:
        if rule.kind == "log_gap":
            gap_detections = _log_gap(raw_events)
            if gap_detections:
                detections.extend(gap_detections[:MAX_DETECTIONS_PER_RULE])
                evaluated.append(rule.id)
            else:
                skipped.append({"id": rule.id, "reason": "tidak ada selisih"})
            continue

        if rule.event_types and not (set(rule.event_types) & present_types):
            skipped.append({"id": rule.id, "reason": "tidak ada event terkait di jendela ini"})
            continue

        # Rule berbasis matcher: hanya bisa berjalan pada telemetri HTTP,
        # karena sinyalnya berasal dari payload request, bukan dari tabel audit.
        if rule.kind == "signal":
            wanted = set(rule.signals)
            hits = [
                event for event in events
                if wanted & set((event.attrs or {}).get("signals") or [])
            ]
            if not hits:
                skipped.append({
                    "id": rule.id,
                    "reason": "tidak ada sinyal cocok (telemetri HTTP kosong?)",
                })
                continue

            grouped: dict[str, list[Envelope]] = defaultdict(list)
            for event in hits:
                grouped[_key(event, rule) or "?"].append(event)

            found = 0
            for key, seq in grouped.items():
                for cluster in _clusters(seq, rule.window_s):
                    tally: dict[str, int] = defaultdict(int)
                    for event in cluster:
                        for signal in (event.attrs or {}).get("signals") or []:
                            if signal in wanted:
                                tally[signal] += 1
                    detections.append(
                        Detection(
                            rule_id=rule.id,
                            title=rule.title,
                            severity=rule.severity,
                            category=rule.category,
                            confidence=rule.confidence,
                            key=key,
                            count=len(cluster),
                            window_s=rule.window_s,
                            first_ts=cluster[0].ts,
                            last_ts=cluster[-1].ts,
                            evidence=[e.uid for e in cluster[:MAX_EVIDENCE]],
                            detail=", ".join(f"{s}×{c}" for s, c in sorted(tally.items())),
                        )
                    )
                    found += 1
                    if found >= MAX_DETECTIONS_PER_RULE:
                        break
            if found:
                evaluated.append(rule.id)
            continue

        groups: dict[str, list[Envelope]] = defaultdict(list)
        for event in events:
            if not _eligible(event, rule):
                continue
            key = _key(event, rule)
            if key:
                groups[key].append(event)

        found = 0
        for key, seq in groups.items():
            if rule.kind == "burst":
                for count, window in _burst(seq, rule.window_s, rule.threshold):
                    detections.append(
                        Detection(
                            rule_id=rule.id,
                            title=rule.title,
                            severity=rule.severity,
                            category=rule.category,
                            confidence=rule.confidence,
                            key=key,
                            count=count,
                            window_s=rule.window_s,
                            first_ts=window[0].ts,
                            last_ts=window[-1].ts,
                            evidence=[e.uid for e in window[:MAX_EVIDENCE]],
                            detail=rule.description,
                        )
                    )
                    found += 1
                    if found >= MAX_DETECTIONS_PER_RULE:
                        break

            elif rule.kind == "burst_distinct":
                for count, values, window in _burst_distinct(
                    seq, rule.window_s, rule.threshold, rule.distinct_field
                ):
                    top = sorted(values.items(), key=lambda kv: -kv[1])[:3]
                    detections.append(
                        Detection(
                            rule_id=rule.id,
                            title=rule.title,
                            severity=rule.severity,
                            category=rule.category,
                            confidence=rule.confidence,
                            key=key,
                            count=count,
                            window_s=rule.window_s,
                            first_ts=window[0].ts,
                            last_ts=window[-1].ts,
                            evidence=[e.uid for e in window[:MAX_EVIDENCE]],
                            detail=", ".join(f"{v}×{c}" for v, c in top),
                        )
                    )
                    found += 1
                    if found >= MAX_DETECTIONS_PER_RULE:
                        break

            elif rule.kind == "post_success":
                for count, window in _post_success(seq, rule.window_s, rule.threshold):
                    detections.append(
                        Detection(
                            rule_id=rule.id,
                            title=rule.title,
                            severity=rule.severity,
                            category=rule.category,
                            confidence=rule.confidence,
                            key=key,
                            count=count,
                            window_s=rule.window_s,
                            first_ts=window[0].ts,
                            last_ts=window[-1].ts,
                            evidence=[e.uid for e in window],
                            detail=rule.description,
                        )
                    )
                    found += 1
                    if found >= MAX_DETECTIONS_PER_RULE:
                        break

        if found:
            evaluated.append(rule.id)

    # Urutkan: severity lebih dulu, lalu yang TERBARU. Analis mencari insiden
    # yang baru terjadi, bukan yang jumlahnya paling banyak kemarin.
    detections.sort(key=lambda d: (SEVERITY_ORDER.get(d.severity, 9), -d.last_ts.timestamp()))

    by_severity: dict[str, int] = defaultdict(int)
    by_category: dict[str, int] = defaultdict(int)
    by_rule: dict[str, int] = defaultdict(int)
    for detection in detections:
        by_severity[detection.severity] += 1
        by_category[detection.category] += 1
        by_rule[detection.rule_id] += 1

    return RuleReport(
        detections=detections,
        by_severity=dict(by_severity),
        by_category=dict(by_category),
        by_rule=dict(sorted(by_rule.items(), key=lambda kv: -kv[1])),
        score=_score(detections, now),
        evaluated_events=len(events),
        rules_evaluated=evaluated,
        rules_skipped=skipped,
        duplicates_collapsed=collapsed,
    )
