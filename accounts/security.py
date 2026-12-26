"""Security event logging TrailGear.

Dua lapis:
1. Tabel `accounts_securityevent` (bisa dilihat di Django Admin, dipakai test)
2. File log `logs/security.log` (rotating) lewat logger "trailgear.security"

Yang TIDAK boleh masuk log: password, password_confirmation, session id,
token, SECRET_KEY, kredensial database.
"""

import json
import logging

from .models import SecurityEvent
from .ratelimit import client_ip

logger = logging.getLogger("trailgear.security")

MAX_DESCRIPTION = 500
MAX_USER_AGENT = 300
PII_LOG_SUPPRESS_SECONDS = 5


def _safe_text(value, limit):
    if not value:
        return ""
    # Buang karakter kontrol/newline agar satu event tetap satu baris aman di file log.
    cleaned = "".join(ch if ord(ch) >= 32 and ord(ch) != 127 else " " for ch in str(value))
    return " ".join(cleaned.split())[:limit]


def log_pii_access(request, *, order_code, nik_masked, phone_masked, jalur, user=None):
    """Catat akses PII secara idempoten dalam satu request & jendela 5 detik."""
    from django.core.cache import cache

    user_id = getattr(user, "pk", None)
    already = getattr(request, "_pii_logged", None)
    if already is None:
        already = set()
        try:
            request._pii_logged = already
        except Exception:  # pragma: no cover - request read-only
            already = set()

    fingerprint = (order_code, jalur)
    if fingerprint in already:
        return False
    already.add(fingerprint)

    cache_key = f"pii-log:{user_id}:{jalur}:{order_code}"
    try:
        if not cache.add(cache_key, 1, PII_LOG_SUPPRESS_SECONDS):
            return False
    except Exception:  # pragma: no cover - cache bermasalah: tetap catat
        pass

    log_event(
        request,
        SecurityEvent.PII_REVEALED,
        SecurityEvent.STATUS_SUCCESS,
        user=user,
        description=(
            f"order={order_code} nik={nik_masked} phone={phone_masked} jalur={jalur}"
        ),
    )
    return True


#: Jendela penekanan log PII berulang (detik). Tiga akses ke pesanan yang sama
#: dalam 46 ms adalah satu akses, bukan tiga — tetapi tetap boleh tercatat lagi
#: setelah beberapa detik bila staf benar-benar membuka ulang.
PII_LOG_SUPPRESS_SECONDS = 5


def log_pii_access(request, *, order_code, nik_masked, phone_masked, jalur, user=None):
    """Catat satu akses PII — **idempoten** dalam satu request & 5 detik.

    Latar belakang (temuan nyata dari logs/security.log): satu aksi
    `PII_REVEALED` tercatat tiga kali dalam 46 ms untuk pesanan, staf, dan
    jalur yang sama. Dampaknya bukan sekadar log berisik:

    - statistik akses PII membengkak 1,4×, sehingga laporan praktikum salah;
    - rule PII-01 (≥10 reveal / 5 menit) menyala pada 4 tampilan nyata,
      bukan 10;
    - penelusuran insiden jadi lebih sulit karena satu aksi tampak tiga.

    Dua lapis penjagaan:

    1. per-request: satu request hanya boleh mencatat satu akses per
       (pesanan, jalur) — menutup pemanggilan ganda di dalam satu view;
    2. per-5-detik (cache, lintas worker): menutup pengulangan cepat dari
       klien (retry, fallback submit, atau skrip).

    Nilai PII **wajib** sudah termasking sebelum masuk ke sini.
    """
    from django.core.cache import cache

    user_id = getattr(user, "pk", None)
    already = getattr(request, "_pii_logged", None)
    if already is None:
        already = set()
        try:
            request._pii_logged = already
        except Exception:  # pragma: no cover - request read-only
            already = set()

    fingerprint = (order_code, jalur)
    if fingerprint in already:
        return False
    already.add(fingerprint)

    cache_key = f"pii-log:{user_id}:{jalur}:{order_code}"
    try:
        # `add` atomik: True hanya bila kunci belum ada.
        if not cache.add(cache_key, 1, PII_LOG_SUPPRESS_SECONDS):
            return False
    except Exception:  # pragma: no cover - cache bermasalah: tetap catat
        pass

    log_event(
        request,
        "PII_REVEALED",
        "SUCCESS",
        user=user,
        description=(
            f"order={order_code} nik={nik_masked} phone={phone_masked} jalur={jalur}"
        ),
    )
    return True


def log_event(request, event_type, status, user=None, description=""):
    """Catat SecurityEvent. Gagal mencatat tidak boleh mematahkan request."""
    ip = client_ip(request) if request is not None else None
    user_agent = ""
    if request is not None:
        user_agent = _safe_text(request.META.get("HTTP_USER_AGENT", ""), MAX_USER_AGENT)

    description = _safe_text(description, MAX_DESCRIPTION)
    user_id = getattr(user, "pk", None)

    try:
        SecurityEvent.objects.create(
            user=user if user_id else None,
            event_type=event_type,
            status=status,
            ip_address=ip,
            user_agent=user_agent,
            description=description,
        )
    except Exception:  # pragma: no cover - DB down, dsb.
        logger.exception("Gagal menyimpan SecurityEvent event_type=%s", event_type)

    logger.info(
        "event=%s status=%s ip=%s user_id=%s desc=%s",
        event_type,
        status,
        ip,
        user_id,
        json.dumps(description, ensure_ascii=False),
    )
