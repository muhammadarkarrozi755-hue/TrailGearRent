"""Klasifikasi peristiwa: dari `event_type` mentah menjadi (kategori, severity).

Sengaja berupa **data**, bukan logika bercabang, supaya:

- ambang/severity bisa dikalibrasi tanpa menyentuh mesin;
- event baru dari aplikasi tidak membuat dashboard crash (fallback ke OTHER);
- pemetaan ini bisa dipakai bersama oleh sumber DB, log, dan HTTP.

Catatan: `accounts.SecurityEvent.EVENT_CHOICES` adalah sumber kebenaran untuk
daftar event *aplikasi*. Tabel di bawah menambahkan beberapa tipe sintetis yang
hanya muncul dari berkas log (CSRF, HTTP error) atau dari console sendiri
(LOG_ROTATED) — semuanya berawalan jelas agar tidak bentrok.
"""

from __future__ import annotations

# --- Kategori ---------------------------------------------------------------
CAT_AUTH = "auth"          # login, register, sandi, lockout
CAT_RBAC = "rbac"          # akses ditolak, maker-checker, eskalasi peran
CAT_PII = "pii"            # lihat/ekspor data pribadi
CAT_ADMIN = "admin"        # tindakan administratif
CAT_PAYMENT = "payment"    # bukti bayar
CAT_BUSINESS = "business"  # order, denda, pembatalan
CAT_HTTP = "http"          # error HTTP, CSRF
CAT_INJECTION = "injection"
CAT_SESSION = "session"
CAT_INTEGRITY = "integrity"  # kesehatan audit trail itu sendiri
CAT_OTHER = "other"

# --- Severity ---------------------------------------------------------------
CRITICAL = "critical"
HIGH = "high"
MEDIUM = "medium"
LOW = "low"
INFO = "info"

SEVERITY_ORDER = {CRITICAL: 0, HIGH: 1, MEDIUM: 2, LOW: 3, INFO: 4}
SEVERITY_WEIGHT = {CRITICAL: 10.0, HIGH: 5.0, MEDIUM: 2.0, LOW: 1.0, INFO: 0.2}

# event_type -> (kategori, severity)
EVENT_TAXONOMY: dict[str, tuple[str, str]] = {
    # Auth
    "LOGIN_SUCCESS": (CAT_AUTH, INFO),
    "LOGIN_FAILED": (CAT_AUTH, LOW),
    "LOGOUT": (CAT_AUTH, INFO),
    "REGISTER_SUCCESS": (CAT_AUTH, INFO),
    "REGISTER_FAILED": (CAT_AUTH, LOW),
    "PASSWORD_CHANGED": (CAT_AUTH, INFO),
    "RATE_LIMIT_LOGIN": (CAT_AUTH, MEDIUM),
    "RATE_LIMIT_REGISTER": (CAT_AUTH, MEDIUM),
    "ACCOUNT_DISABLED": (CAT_AUTH, MEDIUM),
    "ACCOUNT_LOCKED": (CAT_AUTH, HIGH),
    # RBAC
    "ACCESS_DENIED": (CAT_RBAC, MEDIUM),
    "MAKER_CHECKER_VIOLATION": (CAT_RBAC, CRITICAL),
    # PII
    "PII_REVEALED": (CAT_PII, HIGH),
    "PII_EXPORTED": (CAT_PII, CRITICAL),
    "PII_RATE_LIMITED": (CAT_PII, MEDIUM),
    "PAYMENT_PROOF_VIEWED": (CAT_PII, INFO),
    # Payment
    "PAYMENT_PROOF_UPLOADED": (CAT_PAYMENT, INFO),
    "PAYMENT_PROOF_REJECTED": (CAT_PAYMENT, HIGH),
    # Business
    "ORDER_APPROVED": (CAT_BUSINESS, INFO),
    "ORDER_CANCELLED": (CAT_BUSINESS, LOW),
    "RETURN_COMPLETED": (CAT_BUSINESS, INFO),
    "FINE_PAID": (CAT_BUSINESS, INFO),
    # Admin
    "ADMIN_USER_UPDATED": (CAT_ADMIN, HIGH),
    "ADMIN_SECURITY_OVERRIDE": (CAT_ADMIN, CRITICAL),
    "ADMIN_CATALOG_UPDATED": (CAT_ADMIN, INFO),
    "SECURITY_CONSOLE_VIEWED": (CAT_ADMIN, INFO),
    # Dari telemetri HTTP (secops_requestevent): netral, bukan tuduhan
    "HTTP_2XX": (CAT_HTTP, INFO),
    "HTTP_3XX": (CAT_HTTP, INFO),
    "HTTP_OTHER": (CAT_HTTP, INFO),
    # Hanya dari berkas log (tidak ada di EVENT_CHOICES)
    "CSRF_FAILED": (CAT_HTTP, HIGH),
    "HTTP_4XX": (CAT_HTTP, LOW),
    "HTTP_5XX": (CAT_HTTP, MEDIUM),
    "LOG_WRITE_FAILED": (CAT_INTEGRITY, CRITICAL),
    "LOG_ROTATED": (CAT_INTEGRITY, INFO),
    "UNPARSED": (CAT_OTHER, INFO),
}

# Label manusiawi untuk umpan console.
#
# Kenapa ada di sini dan bukan di JS: `event_type` mentah (`LOGIN_FAILED`,
# `HTTP_4XX`) adalah kode mesin — analis yang membaca console butuh kalimat
# aksi. Label ini juga dipakai API (`/api/secops/events` -> `label`) supaya
# hanya ada SATU daftar; kalau ditulis ulang di JS, cepat atau lambat keduanya
# berbeda dan console menampilkan dua nama untuk hal yang sama.
#
# Gaya penulisan: predikat aksi, bukan kata benda. "Membuka NIK/telepon
# pelanggan" lebih jelas daripada "PII revealed".
LABELS: dict[str, str] = {
    # Auth
    "LOGIN_SUCCESS": "Login berhasil",
    "LOGIN_FAILED": "Gagal login (kredensial salah)",
    "LOGOUT": "Logout",
    "REGISTER_SUCCESS": "Pendaftaran berhasil",
    "REGISTER_FAILED": "Pendaftaran gagal",
    "PASSWORD_CHANGED": "Mengubah kata sandi",
    "RATE_LIMIT_LOGIN": "Dibatasi: percobaan login terlalu sering",
    "RATE_LIMIT_REGISTER": "Dibatasi: percobaan daftar terlalu sering",
    "ACCOUNT_DISABLED": "Akun dinonaktifkan",
    "ACCOUNT_LOCKED": "Akun terkunci sementara (lockout)",
    # RBAC
    "ACCESS_DENIED": "Ditolak: mengakses area tanpa hak",
    "MAKER_CHECKER_VIOLATION": "Melanggar pemisahan maker-checker",
    # PII
    "PII_REVEALED": "Membuka NIK/telepon pelanggan",
    "PII_EXPORTED": "Mengekspor massal data pelanggan (CSV)",
    "PII_RATE_LIMITED": "Dibatasi: akses data pribadi berulang",
    "PAYMENT_PROOF_VIEWED": "Membuka berkas bukti pembayaran",
    # Payment
    "PAYMENT_PROOF_UPLOADED": "Mengunggah bukti pembayaran",
    "PAYMENT_PROOF_REJECTED": "Bukti pembayaran ditolak",
    # Business
    "ORDER_APPROVED": "Memverifikasi pesanan",
    "ORDER_CANCELLED": "Membatalkan pesanan",
    "RETURN_COMPLETED": "Memproses pengembalian alat",
    "FINE_PAID": "Melunasi denda keterlambatan",
    # Admin
    "ADMIN_USER_UPDATED": "Mengubah role/status akun",
    "ADMIN_SECURITY_OVERRIDE": "Membuka blokir / reset keamanan",
    "ADMIN_CATALOG_UPDATED": "Mengelola barang/kategori/stok",
    "SECURITY_CONSOLE_VIEWED": "Membuka Security Console",
    # Telemetri HTTP
    "HTTP_2XX": "Request sukses (2xx)",
    "HTTP_3XX": "Redirect (3xx)",
    "HTTP_4XX": "Request ditolak (4xx)",
    "HTTP_5XX": "Error server (5xx)",
    "HTTP_OTHER": "Request HTTP (status tak dikenal)",
    # Dari berkas log
    "CSRF_FAILED": "Token CSRF tidak sah ditolak",
    "LOG_WRITE_FAILED": "Audit trail gagal ditulis",
    "LOG_ROTATED": "Berkas log dirotasi",
    "UNPARSED": "Baris log tidak terbaca",
}


def label_of(event_type: str | None) -> str:
    """Label manusiawi; jatuh kembali ke kode mentah bila belum dipetakan."""
    if not event_type:
        return "Tanpa tipe"
    key = str(event_type)
    return LABELS.get(key, key)


# Tipe yang hanya bisa berasal dari berkas log; dipakai untuk memastikan
# sumber DB tidak "mengarang" event yang tidak dikenal modelnya.
LOG_ONLY_TYPES = frozenset(
    {"CSRF_FAILED", "HTTP_4XX", "HTTP_5XX", "LOG_WRITE_FAILED", "LOG_ROTATED", "UNPARSED"}
)


def classify(event_type: str | None) -> tuple[str, str]:
    """Kembalikan (kategori, severity). Tidak pernah melempar."""
    if not event_type:
        return CAT_OTHER, INFO
    return EVENT_TAXONOMY.get(str(event_type), (CAT_OTHER, INFO))


def severity_of(event_type: str | None) -> str:
    return classify(event_type)[1]


def weight_of(severity: str) -> float:
    return SEVERITY_WEIGHT.get(severity, 0.0)


def is_known(event_type: str) -> bool:
    return str(event_type) in EVENT_TAXONOMY
