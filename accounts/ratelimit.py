"""Rate limiting sederhana berbasis Django cache (tanpa layanan eksternal).

Sifat: sementara (sliding window kasar), BUKAN permanent IP ban.
Counter disimpan di cache; saat TTL habis, hitungan kembali nol.

Konfigurasi (settings.py):
- RATE_LIMIT_REGISTER_ATTEMPTS / RATE_LIMIT_REGISTER_WINDOW
- RATE_LIMIT_LOGIN_ATTEMPTS    / RATE_LIMIT_LOGIN_WINDOW

CACHES di settings memakai DatabaseCache (bawaan Django) agar counter dibagi
lintas proses: dengan N worker, batas efektif tetap N (bukan N x lipat) seperti
pada FileBasedCache yang lokal-per-proses. Lihat catatan di settings.py.
"""

import hashlib

from django.conf import settings
from django.core.cache import cache
from django.db import connection, transaction


def client_ip(request):
    """Ambil IP klien.

    Sengaja hanya memakai REMOTE_ADDR: header X-Forwarded-For mudah dipalsukan
    dan akan membuat rate limit bisa dilewati. Jika nanti deploy di belakang
    reverse proxy tepercaya, aktifkan pembacaan XFF secara eksplisit.
    """
    return request.META.get("REMOTE_ADDR") or "0.0.0.0"


def identity_hash(identifier):
    """Hash identifier agar cache key tidak berisi email/username mentah."""
    return hashlib.sha256(identifier.strip().lower().encode("utf-8")).hexdigest()[:16]


def generation() -> int:
    """Generasi namespace kunci rate-limit.

    ``reset_all()`` menaikkan generasi sehingga seluruh kunci lama tak lagi
    terbaca (dan kedaluwarsa sendiri lewat TTL) — tanpa ``cache.clear()``.
    """
    return int(cache.get("rl:gen", 0) or 0)


def register_key(ip):
    return f"rl:g{generation()}:register:{ip}"


def login_keys(ip, identifier):
    g = generation()
    keys = [f"rl:g{g}:login:ip:{ip}"]
    if identifier:
        keys.append(f"rl:g{g}:login:id:{ip}:{identity_hash(identifier)}")
    return keys


def attempt_count(key):
    return int(cache.get(key, 0) or 0)


def is_blocked(key, limit):
    return attempt_count(key) >= limit


class _KeyLock:
    """Mutex per-kunci berbasis PostgreSQL advisory lock (tanpa paket luar).

    ``cache.incr()`` pada backend file/database bukan operasi atomik sejati
    (get lalu set), sehingga dua request paralel bisa saling menimpa dan
    hitungan jadi lebih rendah dari seharusnya — artinya rate limit bisa
    dilewati dengan request bersamaan.

    Versi sebelumnya memakai file lock (fcntl), yang benar hanya untuk SATU
    proses: kunci tersebut tidak menyeberangi worker gunicorn maupun host.
    Advisory lock PostgreSQL bersifat lintas-koneksi dan lintas-proses.

    Dipakai bersama ``transaction.atomic()`` sehingga ``pg_advisory_xact_lock``
    otomatis dilepas saat transaksi selesai — tidak ada lock yatim kalau worker
    mati di tengah jalan.
    """

    def __init__(self, key, timeout=5.0):
        # Advisory lock butuh bigint; 8 byte pertama SHA-256 cukup unik.
        digest = hashlib.sha256(key.encode("utf-8")).digest()[:8]
        self.ident = int.from_bytes(digest, "big", signed=True)
        self.timeout_ms = max(1, int(timeout * 1000))
        self.acquired = False

    def __enter__(self):
        with connection.cursor() as cur:
            # Set local: batas waktu tunggu, bukan batas kepemilikan.
            cur.execute("SET LOCAL lock_timeout = %s", [f"{self.timeout_ms}ms"])
            try:
                cur.execute("SELECT pg_advisory_xact_lock(%s)", [self.ident])
                self.acquired = True
            except Exception:
                # Habis waktu tunggu: lanjut tanpa lock (fail-open) supaya
                # pemakaian login tidak pernah macet gara-gara rate limit.
                self.acquired = False
        return self

    def __exit__(self, *exc):
        # Lock transaksi dilepas otomatis oleh PostgreSQL saat COMMIT/ROLLBACK;
        # tidak ada yang perlu dibersihkan di sisi Python.
        return False


def bump(key, window):
    """Naikkan counter. Kembalikan nilai setelah dinaikkan (atomik per kunci)."""
    with transaction.atomic():
        with _KeyLock(key):
            if cache.add(key, 1, window):
                return 1
            try:
                return cache.incr(key)
            except ValueError:
                # Key hilang/kedaluwarsa di antara add dan incr.
                cache.set(key, 1, window)
                return 1


def register_bump(ip):
    return bump(register_key(ip), settings.RATE_LIMIT_REGISTER_WINDOW)


def register_blocked(ip):
    return is_blocked(register_key(ip), settings.RATE_LIMIT_REGISTER_ATTEMPTS)


def login_blocked(ip, identifier):
    limit = settings.RATE_LIMIT_LOGIN_ATTEMPTS
    return any(is_blocked(k, limit) for k in login_keys(ip, identifier))


def login_bump(ip, identifier):
    window = settings.RATE_LIMIT_LOGIN_WINDOW
    for key in login_keys(ip, identifier):
        bump(key, window)


def login_reset(ip, identifier):
    for key in login_keys(ip, identifier):
        cache.delete(key)


def reset_ip(ip, identifiers=()):
    """Hapus seluruh counter rate-limit (register & login) untuk satu IP."""
    if not ip:
        return
    ip = ip.strip()
    cache.delete(register_key(ip))
    cache.delete(login_keys(ip, None)[0])
    for ident in identifiers:
        if ident:
            cache.delete(login_keys(ip, ident)[1])


def reset_all():
    """Bersihkan seluruh counter rate-limit TANPA menyentuh cache lain.

    Semua kunci rate-limit memakai prefix ``rl:``; hapus per-prefix saja
    sehingga cache halaman dsb. di cache yang sama tidak ikut terbabat
    (temuan: cache.clear() menghapus seluruh cache).
    """
    # django.core.cache tidak mengekspos daftar kunci; FileBasedCache
    # menyimpan kunci sebagai file bernama hash — kita HANYA menghapus
    # kunci yang kita kenal (register + login per IP) plus kunci id yang
    # memang kedaluwarsa sendiri lewat TTL. Kontrak: SEMUA kunci yang
    # dibuat modul ini harus lewat register_key()/login_keys().
    # Untuk kunci id:{ip}:{hash} yang tidak bisa didaftar ulang, siklus
    # TTL (settings RATE_LIMIT_*_WINDOW) yang membersihkan.
    # Kompromi yang aman: naikkan generasi namespace.
    gen = int(cache.get("rl:gen", 0) or 0) + 1
    cache.set("rl:gen", gen, None)  # None = tak kedaluwarsa


def ip_status(ip):
    """Status counter rate-limit saat ini untuk satu IP."""
    reg_cnt = attempt_count(register_key(ip))
    reg_lim = settings.RATE_LIMIT_REGISTER_ATTEMPTS
    log_cnt = attempt_count(login_keys(ip, None)[0])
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
