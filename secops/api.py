"""Endpoint JSON console keamanan.

Prinsip yang dipegang (lihat dokumentasi desain):

1. **Read-only.** Tidak ada POST, tidak ada tulis ke tabel audit.
2. **Kejujuran angka.** `events` (bahan mentah) dan `detections` (hasil rule)
   adalah dua hal berbeda dan tidak boleh saling menggantikan. Sebelum engine
   rule ada, field `detections` dikirim `null` (bukan 0) supaya "belum
   diperiksa" tidak tampak seperti "diperiksa dan bersih".
3. **Selalu ada `as_of`.** Angka tanpa cap waktu tidak bisa dipercaya.
4. **Sumber yang mati tidak boleh tampak "aman".** `health` melaporkan status
   per sumber; frontend wajib menampilkan, bukan menyembunyikan.
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from accounts.models import SecurityEvent
from accounts.security import log_event

from .envelope import iso_z
from .registry import SourceRegistry
from .taxonomy import label_of

# v2: payload summary kini memuat `label` per tipe dan `key_label` per temuan.
# Naikkan versi agar cache lama (tanpa label) tidak disajikan setelah deploy.
SUMMARY_CACHE_KEY = "secops:summary:v2"
SUMMARY_TTL = 30  # detik; angka tidak perlu lebih segar dari ini untuk agregat


# --------------------------------------------------------------------- utils
def log_path():
    """Lokasi berkas log audit, dari settings bila ada."""
    cfg = getattr(settings, "SECOPS", {}) or {}
    if cfg.get("LOG_PATH"):
        return cfg["LOG_PATH"]
    return getattr(settings, "LOG_DIR", None) and settings.LOG_DIR / "security.log"


def log_tz() -> str:
    cfg = getattr(settings, "SECOPS", {}) or {}
    return cfg.get("LOG_TZ") or getattr(settings, "TIME_ZONE", "Asia/Jakarta")


def build_registry() -> SourceRegistry:
    """Registry default sesuai settings.

    Komposisi sumber TIDAK ditulis di sini — itu milik
    `registry.default_registry()` supaya hanya ada satu definisi. Fungsi ini
    hanya menerjemahkan `settings.SECOPS` menjadi argumennya.
    """
    from .registry import default_registry

    return default_registry(
        log_path(),
        tz_name=log_tz(),
        log_enabled=cfg_enabled("LOG_ENABLED", True),
        http_enabled=cfg_enabled("HTTP_ENABLED", True),
    )


def cfg_enabled(key: str, default: bool) -> bool:
    cfg = getattr(settings, "SECOPS", {}) or {}
    return bool(cfg.get(key, default))


def admin_required(view):
    """Admin-only, dengan balasan JSON (bukan HTML 403) untuk endpoint API."""
    from functools import wraps

    from accounts.roles import has_role
    from accounts.roles import ROLE_ADMIN

    @wraps(view)
    def _wrapped(request, *args, **kwargs):
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return JsonResponse(
                {"ok": False, "error": "butuh login", "code": "unauthenticated"},
                status=401,
            )
        if not has_role(user, ROLE_ADMIN):
            log_event(
                request,
                SecurityEvent.ACCESS_DENIED,
                SecurityEvent.STATUS_BLOCKED,
                user=user,
                description=f"path={request.path} butuh=Admin",
            )
            return JsonResponse(
                {"ok": False, "error": "butuh role Admin", "code": "forbidden"},
                status=403,
            )
        return view(request, *args, **kwargs)

    return _wrapped


# -------------------------------------------------------------------- health
@require_GET
@admin_required
def health(request):
    registry = build_registry()
    started = time.perf_counter()
    sources = registry.health()
    return JsonResponse(
        {
            "ok": True,
            "as_of": iso_z(datetime.now(timezone.utc)),
            "took_ms": round((time.perf_counter() - started) * 1000, 1),
            "sources": sources,
            "availability": registry.availability(),
            "detections_ready": True,
            "note": "rule engine aktif; telemetri HTTP ikut dinilai bila sumbernya hidup",
        }
    )


# -------------------------------------------------------------------- events
@require_GET
@admin_required
def events(request):
    """Umpan peristiwa gabungan (audit + log), terbaru lebih dulu."""
    try:
        limit = min(max(int(request.GET.get("limit", 100)), 1), 500)
    except (TypeError, ValueError):
        limit = 100

    kind = request.GET.get("kind", "all")
    if kind not in {"all", "audit", "log", "http"}:
        kind = "all"

    since = None
    raw_since = request.GET.get("since")
    if raw_since:
        try:
            since = datetime.fromisoformat(raw_since.replace("Z", "+00:00"))
            if since.tzinfo is None:
                since = since.replace(tzinfo=timezone.utc)
        except ValueError:
            since = None

    registry = build_registry()
    started = time.perf_counter()
    items = registry.merged(kind=kind, since=since, limit=limit)

    return JsonResponse(
        {
            "ok": True,
            "as_of": iso_z(datetime.now(timezone.utc)),
            "took_ms": round((time.perf_counter() - started) * 1000, 1),
            "kind": kind,
            "count": len(items),
            # `label` = kalimat aksi manusiawi; `event_type` tetap dikirim
            # apa adanya untuk filter/mesin. Frontend memakai `label`.
            "events": [
                {**event.to_dict(), "label": label_of(event.event_type)}
                for event in items
            ],
        }
    )


# ---------------------------------------------------------------- detections
@require_GET
@admin_required
def detections(request):
    """Daftar temuan rule engine (tanpa agregat event)."""
    try:
        hours = min(max(int(request.GET.get("hours", 24)), 1), 720)
    except (TypeError, ValueError):
        hours = 24

    payload = _summary_cached(hours)
    report = payload.get("detections") or {}
    return JsonResponse(
        {
            "ok": True,
            "as_of": payload.get("as_of"),
            "window_hours": hours,
            "score": report.get("score", 0.0),
            "by_severity": report.get("by_severity", {}),
            "by_category": report.get("by_category", {}),
            "by_rule": report.get("by_rule", {}),
            "rules_evaluated": report.get("rules_evaluated", []),
            "rules_skipped": report.get("rules_skipped", []),
            "detections": report.get("detections", []),
        }
    )


# ------------------------------------------------------------------- summary
@require_GET
@admin_required
def summary(request):
    """Agregat 24 jam terakhir (bisa diubah lewat `?hours=`)."""
    try:
        hours = min(max(int(request.GET.get("hours", 24)), 1), 720)
    except (TypeError, ValueError):
        hours = 24

    payload = _summary_cached(hours)
    return JsonResponse(payload)


def _annotate_detections(detections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Lengkapi temuan dengan label pelaku yang bisa dibaca manusia.

    Mesin menyimpan kunci mentah (`user#299`, `ip:198.51.100.77`) karena itu
    yang stabil untuk agregasi. Tetapi `user#299` tidak berarti apa pun bagi
    analis: tanpa langkah ini console menampilkan angka primer dan penyidik
    harus menebak siapa orangnya. Jadi:

    - `key_label` : username untuk `user#`, alamat IP untuk `ip:` **dan** untuk
      alamat IP telanjang (rule ber-`key="ip"` menyimpan IP tanpa prefiks),
      apa adanya untuk kunci lain (mis. `1.2.3.4|budi` pada rule
      `ip_identifier`, atau tipe event pada rule integritas);
    - `key_kind`  : "user" | "ip" | "other" — supaya UI bisa memberi ikon;
    - `evidence_count` : jumlah bukti (daftar `evidence` panjangnya bisa
      puluhan; UI hanya perlu tahu berapa banyak dan menampilkan sebagian).

    Kalau lookup user gagal (DB down), label jatuh kembali ke kunci mentah —
    console tetap jujur, tidak menampilkan nama yang salah.
    """
    if not detections:
        return detections

    ids: set[int] = set()
    for det in detections:
        key = str(det.get("key") or "")
        if key.startswith("user#"):
            try:
                ids.add(int(key[5:]))
            except ValueError:
                continue

    names: dict[str, str] = {}
    if ids:
        try:
            from django.contrib.auth import get_user_model

            names = {
                str(pk): username
                for pk, username in get_user_model()
                .objects.filter(pk__in=ids)
                .values_list("pk", "username")
            }
        except Exception:  # pragma: no cover - DB down
            names = {}

    for det in detections:
        key = str(det.get("key") or "")
        if key.startswith("user#"):
            det["key_kind"] = "user"
            det["key_label"] = names.get(key[5:], f"{key} (tak dikenal)")
        elif key.startswith("ip:"):
            det["key_kind"] = "ip"
            det["key_label"] = key[3:]
        elif key.startswith("id:"):
            det["key_kind"] = "identifier"
            det["key_label"] = key[3:]
        elif _looks_like_ip(key):
            # Rule ber-key "ip" menyimpan alamat telanjang (tanpa prefiks).
            det["key_kind"] = "ip"
            det["key_label"] = key
        else:
            det["key_kind"] = "other"
            det["key_label"] = key
        det["evidence_count"] = len(det.get("evidence") or [])
    return detections


def _looks_like_ip(value: str) -> bool:
    """True bila `value` alamat IPv4/IPv6 yang sah (tanpa prefiks)."""
    import ipaddress

    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


def _with_usernames(counts: dict[str, int], top: int = 5) -> list[dict[str, Any]]:
    """Ubah {user_id: jumlah} menjadi daftar berisi username (maks 5).

    Nama diambil dari DB, bukan ditebak dari log: log hanya menyimpan
    `user_id`, sehingga tanpa langkah ini console hanya bisa menampilkan
    "user#314" dan penyidik harus menebak siapa orangnya.
    """
    ordered = sorted(counts.items(), key=lambda kv: -kv[1])[:top]
    if not ordered:
        return []
    names: dict[str, str] = {}
    try:
        from django.contrib.auth import get_user_model

        ids = []
        for key, _ in ordered:
            try:
                ids.append(int(key))
            except (TypeError, ValueError):
                continue
        for user_id, username in get_user_model().objects.filter(pk__in=ids).values_list("pk", "username"):
            names[str(user_id)] = username
    except Exception:  # pragma: no cover - DB down
        names = {}
    return [
        {"user_id": int(key), "username": names.get(key, ""), "count": count}
        for key, count in ordered
        if key.lstrip("-").isdigit()
    ]


def _trim_facets(facets: dict, top: int = 3) -> dict:
    """Rapikan facet per kategori agar payload tetap kecil."""
    result = {}
    for category, bucket in facets.items():
        result[category] = {
            key: dict(sorted(values.items(), key=lambda kv: -kv[1])[:top])
            for key, values in bucket.items()
        }
    return result


def _summary_cached(hours: int) -> dict[str, Any]:
    key = f"{SUMMARY_CACHE_KEY}:{hours}"
    cached = cache.get(key)
    if cached is not None:
        return cached

    started = time.perf_counter()
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    registry = build_registry()

    # Batas atas menjaga agar endpoint tetap responsif saat riwayat membesar.
    cap = 20000
    raw = registry.merged(kind="all", since=since, limit=cap)
    events = registry.deduplicated(raw)

    # Deteksi dihitung dari event yang sudah di-dedupe; `raw` tetap diberikan
    # agar INT-01 bisa membandingkan jumlah baris log vs DB.
    from .engine import run as run_rules

    report = run_rules(raw, events)
    detection_report = report.to_dict()
    _annotate_detections(detection_report.get("detections") or [])

    by_type: dict[str, int] = {}
    type_map: dict[str, dict[str, str]] = {}
    by_category: dict[str, int] = {}
    by_severity: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    by_ip: dict[str, int] = {}
    top_actors: dict[str, int] = {}
    # Facet per kategori: dipakai kartu detail graf untuk menjawab
    # "siapa" dan "dari mana", bukan hanya "berapa banyak".
    facets: dict[str, dict[str, dict[str, int]]] = {}

    for event in events:
        by_type[event.event_type] = by_type.get(event.event_type, 0) + 1
        type_map.setdefault(
            event.event_type,
            {
                "category": event.category,
                "severity": event.severity,
                "label": label_of(event.event_type),
            },
        )
        by_category[event.category] = by_category.get(event.category, 0) + 1
        by_severity[event.severity] = by_severity.get(event.severity, 0) + 1
        by_kind[event.kind] = by_kind.get(event.kind, 0) + 1
        if event.network.ip:
            by_ip[event.network.ip] = by_ip.get(event.network.ip, 0) + 1
        if event.actor.user_id:
            key_actor = str(event.actor.user_id)
            top_actors[key_actor] = top_actors.get(key_actor, 0) + 1

        bucket = facets.setdefault(event.category, {"ips": {}, "actors": {}, "types": {}})
        if event.network.ip:
            bucket["ips"][event.network.ip] = bucket["ips"].get(event.network.ip, 0) + 1
        if event.actor.user_id:
            actor_key = str(event.actor.user_id)
            bucket["actors"][actor_key] = bucket["actors"].get(actor_key, 0) + 1
        bucket["types"][event.event_type] = bucket["types"].get(event.event_type, 0) + 1

    payload = {
        "ok": True,
        "as_of": iso_z(datetime.now(timezone.utc)),
        "window_hours": hours,
        "took_ms": round((time.perf_counter() - started) * 1000, 1),
        "totals": {
            "events": len(events),
            "raw_merged": len(raw),
            "duplicates_removed": len(raw) - len(events),
            "truncated": len(raw) >= cap,
        },
        "by_type": dict(sorted(by_type.items(), key=lambda kv: -kv[1])),
        "type_map": type_map,
        "by_category": by_category,
        "by_severity": by_severity,
        "by_kind": by_kind,
        "top_ips": dict(sorted(by_ip.items(), key=lambda kv: -kv[1])[:5]),
        "top_actors": _with_usernames(top_actors),
        "facets": _trim_facets(facets),
        # Deteksi dan event adalah dua angka berbeda dan tidak boleh saling
        # menggantikan: `totals.events` = bahan mentah, `detections` = temuan.
        "detections": detection_report,
    }
    cache.set(key, payload, SUMMARY_TTL)
    return payload
