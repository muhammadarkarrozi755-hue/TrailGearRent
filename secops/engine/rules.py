"""Katalog rule — **data**, bukan logika.

Memisahkan spesifikasi dari algoritma punya dua keuntungan praktis:

1. Ambang bisa dikalibrasi tanpa menyentuh kode mesin (dan tanpa risiko
   merusak penghitungan).
2. Setiap rule wajib menyatakan jendela waktu. Rule yang tidak punya jendela
   bukan deteksi — ia hanya opini, dan console tidak boleh menampilkannya
   sebagai temuan.

`confidence` bukan hiasan: ia menurunkan skor untuk rule yang secara desain
mudah salah (mis. brute force di lingkungan loopback, atau `PII-02` yang bisa
bentrok dengan alur kerja inspeksi pengembalian).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..taxonomy import CRITICAL, HIGH, LOW, MEDIUM


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    kind: str                 # burst | burst_distinct | post_success | log_gap
    severity: str
    category: str
    window_s: int
    threshold: int
    confidence: float
    description: str
    event_types: tuple[str, ...] = ()
    key: str = "actor"        # actor | ip | ip_identifier | identifier
    distinct_field: str = ""  # untuk burst_distinct: ip | path | order
    path_prefixes: tuple[str, ...] = ()
    roles: tuple[str, ...] = ()
    exclude_attrs: dict[str, str] = field(default_factory=dict)
    ignore_loopback: bool = False
    #: Untuk kind="signal": nama sinyal dari `engine/matchers.py`.
    signals: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "severity": self.severity,
            "category": self.category,
            "window_s": self.window_s,
            "threshold": self.threshold,
            "confidence": self.confidence,
            "description": self.description,
        }


RULES: tuple[Rule, ...] = (
    # ---------------------------------------------------------------- AUTH
    Rule(
        id="AUTH-01",
        title="Brute force per IP",
        kind="burst",
        severity=HIGH,
        category="auth",
        window_s=600,
        threshold=5,
        confidence=0.72,
        description="≥5 login gagal dari IP yang sama dalam 10 menit.",
        event_types=("LOGIN_FAILED",),
        key="ip",
        ignore_loopback=True,
    ),
    Rule(
        id="AUTH-01L",
        title="Brute force per IP+akun (loopback)",
        kind="burst",
        severity=MEDIUM,
        category="auth",
        window_s=600,
        threshold=5,
        confidence=0.45,
        description=(
            "Varian AUTH-01 untuk lingkungan dev: semua trafik berasal dari "
            "127.0.0.1, sehingga IP tidak membedakan apa pun. Kuncinya "
            "IP+identifier agar percobaan terhadap satu akun tetap terlihat."
        ),
        event_types=("LOGIN_FAILED",),
        key="ip_identifier",
    ),
    Rule(
        id="AUTH-02",
        title="Login gagal tersebar (beberapa IP, satu akun)",
        kind="burst_distinct",
        severity=HIGH,
        category="auth",
        window_s=1800,
        threshold=3,
        confidence=0.60,
        description="Satu akun gagal login dari ≥3 IP berbeda dalam 30 menit.",
        event_types=("LOGIN_FAILED",),
        key="identifier",
        distinct_field="ip",
    ),
    Rule(
        id="AUTH-03",
        title="Lockout beruntun",
        kind="burst",
        severity=MEDIUM,
        category="auth",
        window_s=600,
        threshold=3,
        confidence=0.70,
        description="≥3 akun terkunci dalam 10 menit (indikasi DoS terkunci).",
        event_types=("ACCOUNT_LOCKED",),
        key="ip",
        ignore_loopback=False,
    ),
    Rule(
        id="AUTH-04",
        title="Sukses setelah berkali-kali gagal",
        kind="post_success",
        severity=CRITICAL,
        category="auth",
        window_s=900,
        threshold=3,
        confidence=0.65,
        description=(
            "≥3 login gagal lalu berhasil untuk aktor/akun yang sama dalam "
            "15 menit. Bisa berarti kredensial akhirnya benar — atau berhasil "
            "ditebak."
        ),
        event_types=("LOGIN_FAILED", "LOGIN_SUCCESS"),
        # Kunci = aktor (user_id) bila ada, else identifier. Login sukses di
        # berkas log hanya menyimpan user_id tanpa username, sedangkan login
        # gagal sering hanya menyimpan identifier — memakai identifier saja
        # membuat keduanya tidak pernah bertemu.
        key="actor",
    ),
    # ----------------------------------------------------------------- PII
    Rule(
        id="PII-01",
        title="Pembukaan data pribadi beruntun",
        kind="burst",
        severity=HIGH,
        category="pii",
        window_s=300,
        threshold=10,
        confidence=0.68,
        description="≥10 PII_REVEALED oleh staf yang sama dalam 5 menit.",
        event_types=("PII_REVEALED",),
        key="actor",
    ),
    Rule(
        id="PII-02",
        title="Pembukaan lintas pesanan < 1 detik",
        kind="burst_distinct",
        severity=CRITICAL,
        category="pii",
        window_s=1,
        threshold=3,
        confidence=0.55,
        description=(
            "≥3 pesanan berbeda dibuka dalam 1 detik oleh staf yang sama. "
            "Alur inspeksi pengembalian (return_inspection) dikecualikan: "
            "di data nyata 240 dari 294 kejadian berasal dari alur itu, "
            "sehingga tanpa pengecualian rule ini menuduh pekerjaan normal."
        ),
        event_types=("PII_REVEALED",),
        key="actor",
        distinct_field="order",
        exclude_attrs={"jalur": "return_inspection"},
    ),
    # ----------------------------------------------------------------- ACC
    Rule(
        id="ACC-01",
        title="Penjajakan hak akses (path berbeda)",
        kind="burst_distinct",
        severity=HIGH,
        category="rbac",
        window_s=300,
        threshold=4,
        confidence=0.66,
        description="≥4 path berbeda ditolak untuk user yang sama dalam 5 menit.",
        event_types=("ACCESS_DENIED",),
        key="actor",
        distinct_field="path",
    ),
    Rule(
        id="ACC-03",
        title="Pelanggan menyentuh area kasir/admin",
        kind="burst",
        severity=HIGH,
        category="rbac",
        window_s=600,
        threshold=3,
        confidence=0.75,
        description="Role Customer ditolak ≥3 kali pada path dashboard admin/kasir.",
        event_types=("ACCESS_DENIED",),
        key="actor",
        path_prefixes=("/dashboard/admin", "/dashboard/cashier"),
        roles=("Customer",),
    ),
    Rule(
        id="ACC-13",
        title="Pelanggaran maker-checker",
        kind="burst",
        severity=CRITICAL,
        category="rbac",
        window_s=86400,
        threshold=2,
        confidence=0.82,
        description="≥2 MAKER_CHECKER_VIOLATION oleh user yang sama dalam 24 jam.",
        event_types=("MAKER_CHECKER_VIOLATION",),
        key="actor",
    ),
    # ------------------------------------------------------- MATCHER/PAYLOAD
    # Rule di bawah ini HANYA bisa berjalan bila telemetri HTTP aktif (F3),
    # karena sinyalnya dihitung dari query+body saat request lewat.
    Rule(
        id="INJ-01",
        title="Percobaan SQL injection",
        kind="signal",
        severity=CRITICAL,
        category="injection",
        window_s=60,
        threshold=1,
        confidence=0.85,
        description=(
            "Payload memuat pola SQLi kuat (UNION SELECT, pg_sleep, "
            "information_schema, stacked query). Di aplikasi Django, jalur "
            "yang benar-benar berisiko adalah `raw()`, `extra()`, dan "
            "`cursor.execute()` dengan string yang disisipkan."
        ),
        signals=("sqli_strong", "sqli_weak"),
        key="ip",
    ),
    Rule(
        id="XSS-01",
        title="Percobaan cross-site scripting",
        kind="signal",
        severity=HIGH,
        category="injection",
        window_s=60,
        threshold=1,
        confidence=0.80,
        description="Payload memuat tag script/handler event/pseudo-protokol javascript.",
        signals=("xss_strong", "xss_weak"),
        key="ip",
    ),
    Rule(
        id="TRAV-01",
        title="Percobaan path traversal / LFI",
        kind="signal",
        severity=HIGH,
        category="injection",
        window_s=60,
        threshold=1,
        confidence=0.80,
        description="Payload memuat `../`, berkas sistem, atau parameter berkas mencurigakan.",
        signals=("trav_strong", "trav_filename"),
        key="ip",
    ),
    Rule(
        id="RCE-01",
        title="Percobaan eksekusi perintah / deserialisasi",
        kind="signal",
        severity=CRITICAL,
        category="injection",
        window_s=60,
        threshold=1,
        confidence=0.90,
        description="Payload memuat pemisah perintah shell, substitusi perintah, objek pickle, atau JNDI.",
        signals=("rce_strong", "rce_deserialize", "rce_jndi"),
        key="ip",
    ),
    Rule(
        id="SSRF-01",
        title="Percobaan SSRF / open redirect",
        kind="signal",
        severity=HIGH,
        category="injection",
        window_s=60,
        threshold=1,
        confidence=0.70,
        description="Parameter URL memuat alamat internal, skema berbahaya, atau IP terenkode.",
        signals=("ssrf_strong",),
        key="ip",
    ),
    # ----------------------------------------------------------------- INT
    Rule(
        id="INT-02",
        title="Audit trail gagal ditulis",
        kind="burst",
        severity=CRITICAL,
        category="integrity",
        window_s=86400,
        threshold=1,
        confidence=0.95,
        description=(
            "Ada baris 'Gagal menyimpan SecurityEvent' di berkas log. Saat ini "
            "terjadi, audit trail sedang buta: peristiwa hanya tersisa di file."
        ),
        event_types=("LOG_WRITE_FAILED",),
        key="event_type",
    ),
    Rule(
        id="INT-01",
        title="Selisih jumlah DB vs berkas log",
        kind="log_gap",
        severity=HIGH,
        category="integrity",
        window_s=3600,
        threshold=1,
        confidence=0.55,
        description=(
            "Jumlah baris log melebihi jumlah baris DB yang bisa dipasangkan. "
            "Menandakan ada peristiwa yang tercatat di berkas tetapi tidak "
            "sampai ke tabel audit."
        ),
    ),
)


def by_id(rule_id: str) -> Rule | None:
    for rule in RULES:
        if rule.id == rule_id:
            return rule
    return None
