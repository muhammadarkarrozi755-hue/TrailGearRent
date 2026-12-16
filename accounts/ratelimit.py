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
import ipaddress
import time

from django.conf import settings
from django.core.cache import cache
from django.db import connection, transaction


def _parse_ip(value):
    """``ip_address`` yang tidak pernah melempar — None bila tidak valid."""
    if not value:
        return None
    try:
        return ipaddress.ip_address(str(value).strip())
    except ValueError:
        return None


def _trusted_networks():
    """Jaringan proxy tepercaya dari settings (sudah divalidasi saat startup)."""
    return getattr(settings, "TRUSTED_PROXY_IPS", ()) or ()


def _in_networks(ip_obj, networks):
    for net in networks:
        if ip_obj.version != net.version:
            continue
        if ip_obj in net:
            return True
    return False


def client_ip(request):
    """Ambil IP klien, dengan allowlist proxy tepercaya (temuan T3 & T4).

    Masalah sebelumnya: hanya ``REMOTE_ADDR`` dipakai. Di belakang nginx/LB
    SEMUA request datang dari 127.0.0.1, sehingga rate limit per-IP menjadi
    rate limit global — satu penyerang bisa menghabiskan jatah 5 percobaan
    login untuk seluruh pengguna (DoS terkunci), dan jejak IP di SecurityEvent
    tidak berguna.

    Sekarang ``X-Forwarded-For`` HANYA dibaca bila koneksi datang dari
    jaringan di ``settings.TRUSTED_PROXY_IPS``. Dari header itu diambil hop
    paling KANAN yang bukan proxy: entri di kiri mudah dipalsukan klien,
    sedangkan proxy kita menambahkan IP asli di kanan.

    Tanpa proxy tepercaya (default), perilakunya sama seperti dulu:
    ``REMOTE_ADDR`` apa adanya.
    """
    remote = _parse_ip(request.META.get("REMOTE_ADDR"))
    if remote is None:
        # Nilai pengganti untuk klien tanpa REMOTE_ADDR valid, bukan alamat bind.
        return "0.0.0.0"  # nosec B104

    networks = _trusted_networks()
    if not networks or not _in_networks(remote, networks):
        return str(remote)

    chain = [
        hop.strip()
        for hop in (request.META.get("HTTP_X_FORWARDED_FOR") or "").split(",")
        if hop.strip()
    ]
    for hop in reversed(chain):
        parsed = _parse_ip(hop)
        if parsed is None:
            # Entri rusak: jangan menebak, jangan percaya sisa rantai.
            break
        if _in_networks(parsed, networks):
            continue
        return str(parsed)

    # X-Forwarded-For kosong atau seluruh hop adalah proxy kita sendiri.
    real_ip = _parse_ip(request.META.get("HTTP_X_REAL_IP"))
    if real_ip is not None:
        return str(real_ip)

    return str(remote)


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


def _prune(stamps, window, now):
    """Buang timestamp yang sudah keluar dari jendela."""
    batas = now - window
    return [t for t in stamps if t > batas]


def attempt_count(key, window=None):
    """Jumlah percobaan pada kunci ini.

    Dengan ``window`` diisi, hanya timestamp di dalam jendela yang dihitung
    (sliding window). Tanpa ``window``, seluruh timestamp dihitung — dipakai
    untuk laporan status, bukan untuk keputusan blokir.
    """
    raw = cache.get(key)
    if not raw:
        return 0
    if isinstance(raw, int):
        # kompatibilitas nilai lama (fixed window)
        return raw
    stamps = [float(t) for t in raw]
    if window is None:
        return len(stamps)
    return len(_prune(stamps, window, time.time()))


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
    """Naikkan counter. Kembalikan nilai setelah dinaikkan (atomik per kunci).

    .. deprecated::
       Ini fixed window: counter dimulai dari nol saat kunci dibuat dan
       kedaluwarsa sekaligus setelah ``window`` detik. Kekurangannya, penyerang
       bisa memakai habis jatah di ujung jendela lalu langsung memakai jatah
       baru di jendela berikutnya (burst 2x). Gunakan :func:`hit` untuk sliding
       window yang benar.
    """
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


def hit(key, window):
    """Catat satu percobaan dengan **sliding window**. Kembalikan jumlah
    percobaan yang masih berada di dalam jendela (termasuk yang ini).

    Fixed window (``cache.incr`` + TTL) punya celah di batas jendela: penyerang
    bisa menghabiskan jatah di detik ke-599 lalu langsung mendapat jatah penuh
    di detik ke-601 — 2x batas dalam hitungan detik. Sliding window menyimpan
    timestamp tiap percobaan, sehingga jatah benar-benar "bergerak" mengikuti
    waktu dan burst semacam itu tidak mungkin.

    Nilai disimpan di cache bersama (DatabaseCache) dan dimodifikasi di dalam
    advisory lock, jadi tetap benar untuk banyak worker sekaligus.
    """
    now = time.time()
    with transaction.atomic():
        with _KeyLock(key):
            raw = cache.get(key)
            stamps = [float(t) for t in raw] if raw else []
            stamps = _prune(stamps, window, now)
            stamps.append(now)
            # TTL = window + margin, supaya entri yang tak pernah diakses lagi
            # tetap dibersihkan oleh cache (bukan menumpuk selamanya).
            cache.set(key, stamps, window + 60)
            return len(stamps)


def count(key, window):
    """Jumlah percobaan yang masih di dalam jendela, tanpa menambah."""
    raw = cache.get(key)
    if not raw:
        return 0
    return len(_prune([float(t) for t in raw], window, time.time()))


def is_blocked(key, limit, window=None):
    """True bila percobaan dalam jendela sudah mencapai ``limit``."""
    if window is None:
        return count(key, 10**9) >= limit
    return count(key, window) >= limit


def register_bump(ip):
    return hit(register_key(ip), settings.RATE_LIMIT_REGISTER_WINDOW)


def register_blocked(ip):
    return is_blocked(
        register_key(ip),
        settings.RATE_LIMIT_REGISTER_ATTEMPTS,
        settings.RATE_LIMIT_REGISTER_WINDOW,
    )


def login_blocked(ip, identifier):
    limit = settings.RATE_LIMIT_LOGIN_ATTEMPTS
    window = settings.RATE_LIMIT_LOGIN_WINDOW
    return any(is_blocked(k, limit, window) for k in login_keys(ip, identifier))


def login_bump(ip, identifier):
    window = settings.RATE_LIMIT_LOGIN_WINDOW
    for key in login_keys(ip, identifier):
        hit(key, window)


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


def pii_hit(user_id, bucket, limit, window):
    """Catat satu akses ke endpoint yang memuat PII. True bila masih diizinkan.

    Dipakai untuk endpoint yang menampilkan / mengeluarkan NIK, telepon, atau
    bukti transfer dari BANYAK pelanggan (lookup kasir, detail pesanan, berkas
    bukti bayar, pemeriksaan pengembalian). Tanpa pembatas, satu akun staf
    yang bocor bisa mengenumerasi NIK 16 digit — ruang tebaknya kecil karena
    NIK memuat kode wilayah dan tanggal lahir.

    Pembatas dikunci per USER, bukan per IP: staf berbagi satu kantor/NAT,
    sehingga batas per-IP menghukum rekan kerja yang sah sementara penyerang
    cukup berpindah IP untuk melenggang.
    """
    if not user_id:
        # Anonim tidak punya kuota PII; otorisasi view yang menanganinya.
        return True
    key = f"rl:g{generation()}:pii:{bucket}:u{user_id}"
    return hit(key, window) <= limit


def pii_status(user_id, bucket, limit, window):
    """Sisa kuota akses PII untuk satu user (dipakai laporan/dashboard)."""
    if not user_id:
        return {"used": 0, "limit": limit, "remaining": limit}
    key = f"rl:g{generation()}:pii:{bucket}:u{user_id}"
    used = count(key, window)
    return {"used": used, "limit": limit, "remaining": max(0, limit - used)}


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
    reg_win = settings.RATE_LIMIT_REGISTER_WINDOW
    log_win = settings.RATE_LIMIT_LOGIN_WINDOW
    reg_cnt = attempt_count(register_key(ip), reg_win)
    reg_lim = settings.RATE_LIMIT_REGISTER_ATTEMPTS
    log_cnt = attempt_count(login_keys(ip, None)[0], log_win)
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
