"""Rate limiting sederhana berbasis Django cache (tanpa layanan eksternal).

Sifat: sementara (fixed window dengan preservasi sisa TTL), BUKAN permanent IP ban.
Counter disimpan sebagai ``{"c": int, "exp": float}`` di cache sehingga pembaruan
counter selalu mempertahankan sisa TTL window (bukan timeout default 300s Django).
Reset per-IP maupun global memakai epoch key O(1) tanpa ``cache.clear()`` atau
iterasi seluruh tabel user.
"""

import hashlib
import ipaddress
import math
import threading
import time

from django.conf import settings
from django.core.cache import cache

EPOCH_TTL_SECONDS = 86400 * 30
GLOBAL_EPOCH_KEY = "rl:epoch:all"
IP_EPOCH_PREFIX = "rl:epoch:ip:"

_BUMP_LOCK = threading.Lock()


def _valid_ip(raw):
    """Validasi dan normalisasi alamat IPv4/IPv6; kembalikan None jika tidak valid."""
    candidate = (raw or "").strip()
    if not candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def client_ip(request):
    """Ambil IP klien secara aman (mendukung 1 hop Nginx maupun 2 hop Load Balancer).

    Header X-Real-IP / X-Forwarded-For HANYA dipercaya apabila REMOTE_ADDR
    terdaftar di settings.TRUSTED_PROXY_IPS. Selain itu (koneksi langsung atau
    proxy tak tepercaya), header proxy diabaikan total untuk mencegah IP spoofing.
    """
    remote_addr = _valid_ip(request.META.get("REMOTE_ADDR")) or "0.0.0.0"  # nosec B104
    trusted_raw = getattr(settings, "TRUSTED_PROXY_IPS", set()) or set()
    trusted = {ip for ip in (_valid_ip(t) for t in trusted_raw) if ip}

    if trusted and remote_addr in trusted:
        # 1. Jika X-Forwarded-For tersedia, pindai dari kanan ke kiri dan lewati
        #    semua IP trusted proxy (aman untuk multi-hop: Client -> LB -> Web -> Django).
        xff = (request.META.get("HTTP_X_FORWARDED_FOR") or "").strip()
        if xff:
            parts = [ip for ip in (_valid_ip(p) for p in xff.split(",")) if ip]
            for ip in reversed(parts):
                if ip not in trusted:
                    return ip
            if parts:
                return parts[0]

        # 2. Fallback ke X-Real-IP (di-set langsung oleh Nginx dengan $remote_addr).
        real_ip = _valid_ip(request.META.get("HTTP_X_REAL_IP"))
        if real_ip:
            return real_ip

    return remote_addr


def identity_hash(identifier):
    """Hash identifier agar cache key tidak berisi email/username mentah."""
    return hashlib.sha256(identifier.strip().lower().encode("utf-8")).hexdigest()[:16]


def _get_epoch(epoch_key: str) -> int:
    try:
        return int(cache.get(epoch_key) or 0)
    except (TypeError, ValueError):
        return 0


def _global_epoch() -> int:
    return _get_epoch(GLOBAL_EPOCH_KEY)


def _ip_epoch_key(ip: str) -> str:
    return f"{IP_EPOCH_PREFIX}{ip}"


def _ip_epoch(ip: str) -> int:
    return _get_epoch(_ip_epoch_key(ip))


def register_key(ip):
    return f"rl:register:{_global_epoch()}:{_ip_epoch(ip)}:{ip}"


def login_ip_key(ip):
    return f"rl:login:ip:{_global_epoch()}:{_ip_epoch(ip)}:{ip}"


def login_id_key(ip, identifier):
    return f"rl:login:id:{_global_epoch()}:{_ip_epoch(ip)}:{ip}:{identity_hash(identifier)}"


def login_user_key(user_pk):
    return f"rl:login:uid:{_global_epoch()}:{user_pk}"


def password_change_user_key(user_pk):
    return f"rl:pwchange:uid:{_global_epoch()}:{user_pk}"


def password_change_ip_key(ip):
    return f"rl:pwchange:ip:{_global_epoch()}:{_ip_epoch(ip)}:{ip}"


def upload_proof_user_key(user_pk):
    return f"rl:upload:uid:{_global_epoch()}:{user_pk}"


def upload_proof_ip_key(ip):
    return f"rl:upload:ip:{_global_epoch()}:{_ip_epoch(ip)}:{ip}"


def login_keys(ip, identifier):
    keys = [login_ip_key(ip)]
    if identifier:
        keys.append(login_id_key(ip, identifier))
    return keys


def attempt_count(key):
    val = cache.get(key)
    if val is None:
        return 0
    if isinstance(val, dict):
        if float(val.get("exp", 0)) <= time.time():
            return 0
        return int(val.get("c", 0) or 0)
    return int(val or 0)


def is_blocked(key, limit):
    return attempt_count(key) >= limit


def bump(key, window):
    """Naikkan counter dengan mempertahankan sisa TTL window (AUD-M04)."""
    ttl = max(1, int(window))
    now = time.time()
    with _BUMP_LOCK:
        entry = cache.get(key)
        if isinstance(entry, dict) and float(entry.get("exp", 0)) > now:
            new_count = int(entry.get("c", 0) or 0) + 1
            exp = float(entry["exp"])
            remaining = max(1, int(math.ceil(exp - now)))
            cache.set(key, {"c": new_count, "exp": exp}, remaining)
            return new_count
        if isinstance(entry, int) and entry > 0:
            new_count = entry + 1
            cache.set(key, {"c": new_count, "exp": now + ttl}, ttl)
            return new_count

        cache.set(key, {"c": 1, "exp": now + ttl}, ttl)
        return 1


def register_bump(ip):
    return bump(register_key(ip), settings.RATE_LIMIT_REGISTER_WINDOW)


def register_blocked(ip):
    return is_blocked(register_key(ip), settings.RATE_LIMIT_REGISTER_ATTEMPTS)


def login_blocked(ip, identifier, user_pk=None):
    limit = settings.RATE_LIMIT_LOGIN_ATTEMPTS
    if any(is_blocked(k, limit) for k in login_keys(ip, identifier)):
        return True
    if user_pk is not None:
        user_limit = getattr(settings, "RATE_LIMIT_LOGIN_USER_ATTEMPTS", limit * 2)
        if is_blocked(login_user_key(user_pk), user_limit):
            return True
    return False


def login_bump(ip, identifier, user_pk=None):
    window = settings.RATE_LIMIT_LOGIN_WINDOW
    for key in login_keys(ip, identifier):
        bump(key, window)
    if user_pk is not None:
        bump(login_user_key(user_pk), window)


def login_reset(ip, identifier, user_pk=None):
    """Reset counter per-identitas & per-user tanpa menghapus counter IP bersama (AUD-H03)."""
    if identifier and ip:
        cache.delete(login_id_key(ip, identifier))
    if user_pk is not None:
        cache.delete(login_user_key(user_pk))


def password_change_blocked(user_pk, ip):
    limit = getattr(settings, "RATE_LIMIT_LOGIN_ATTEMPTS", 5)
    return is_blocked(password_change_user_key(user_pk), limit) or is_blocked(
        password_change_ip_key(ip), limit * 2
    )


def password_change_bump(user_pk, ip):
    window = getattr(settings, "RATE_LIMIT_LOGIN_WINDOW", 600)
    bump(password_change_user_key(user_pk), window)
    bump(password_change_ip_key(ip), window)


def password_change_reset(user_pk, ip):
    cache.delete(password_change_user_key(user_pk))
    cache.delete(password_change_ip_key(ip))


def upload_proof_blocked(user_pk, ip):
    limit = getattr(settings, "RATE_LIMIT_UPLOAD_ATTEMPTS", 10)
    return is_blocked(upload_proof_user_key(user_pk), limit) or is_blocked(
        upload_proof_ip_key(ip), limit * 2
    )


def upload_proof_bump(user_pk, ip):
    window = getattr(settings, "RATE_LIMIT_UPLOAD_WINDOW", 600)
    bump(upload_proof_user_key(user_pk), window)
    bump(upload_proof_ip_key(ip), window)


def reset_ip(ip, identifiers=(), user_pks=()):
    """Hapus seluruh counter rate-limit (register & login) untuk satu IP secara O(1) (AUD-M18)."""
    if not ip:
        return
    clean_ip = ip.strip()
    cache.set(_ip_epoch_key(clean_ip), _ip_epoch(clean_ip) + 1, EPOCH_TTL_SECONDS)
    for pk in user_pks:
        if pk is not None:
            cache.delete(login_user_key(pk))


def reset_all():
    """Naikkan epoch global rate-limit O(1) tanpa menghapus item cache lain (AUD-M18)."""
    cache.set(GLOBAL_EPOCH_KEY, _global_epoch() + 1, EPOCH_TTL_SECONDS)


def ip_status(ip):
    """Status counter rate-limit saat ini untuk satu IP."""
    reg_cnt = attempt_count(register_key(ip))
    reg_lim = settings.RATE_LIMIT_REGISTER_ATTEMPTS
    log_cnt = attempt_count(login_ip_key(ip))
    log_lim = settings.RATE_LIMIT_LOGIN_ATTEMPTS
    return {
        "ip": ip,
        "register_count": reg_cnt,
        "register_limit": reg_lim,
        "register_blocked": reg_cnt >= reg_lim,
        "login_count": log_cnt,
        "login_limit": log_lim,
        "login_blocked": log_cnt >= log_lim,
        "any_active": reg_cnt > 0 or log_cnt > 0,
        "any_blocked": (reg_cnt >= reg_lim) or (log_cnt >= log_lim),
    }
