"""
Django settings untuk proyek TrailGear (config).

Django 6.1.3 + PostgreSQL + session authentication (TANPA JWT).

Semua nilai sensitif dibaca dari backend/.env:
  DJANGO_SECRET_KEY, DB_PASSWORD, dst. Tidak ada secret di file ini.
"""

import ipaddress
import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Muat variabel dari .env (kredensial DB, SECRET_KEY, dll).
load_dotenv(BASE_DIR / ".env")


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def env_csv(name, default=""):
    """Baca variabel berisi daftar dipisah koma, buang entri kosong."""
    return [x.strip() for x in os.environ.get(name, default).split(",") if x.strip()]


# ---------------------------------------------------------------------------
# Profil runtime (temuan K1 & K6)
# ---------------------------------------------------------------------------
# Satu saklar eksplisit: DJANGO_ENV. Bila bernilai "production", SELURUH
# setelan transport dipaksa aman dan nilai .env yang lebih longgar DITOLAK
# dengan ImproperlyConfigured — bukan diabaikan diam-diam. Dengan begitu
# salah set .env saat deploy tidak bisa lagi menurunkan keamanan tanpa
# terlihat: aplikasi berhenti dengan pesan yang menyebut variabelnya.
DJANGO_ENV = os.environ.get("DJANGO_ENV", "development").strip().lower()
IS_PRODUCTION = DJANGO_ENV in {"production", "prod"}
IS_DEVELOPMENT = not IS_PRODUCTION

# True saat `manage.py test`. Runner Django SELALU memaksa DEBUG=False,
# sehingga tanpa penanda ini /admin/ tidak akan ter-mount di suite test.
TESTING = "test" in sys.argv


# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")

if not SECRET_KEY:
    raise RuntimeError(
        "DJANGO_SECRET_KEY belum diset. Pastikan file backend/.env ada dan berisi DJANGO_SECRET_KEY."
    )

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env_bool("DJANGO_DEBUG", False)  # default aman; dev set DJANGO_DEBUG=True

ALLOWED_HOSTS = env_csv("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")

# Temuan K1: profil produksi TIDAK memberi jalan untuk DEBUG=True. Nilai
# .env diabaikan (bukan sekadar diperingatkan) karena halaman error DEBUG
# membocorkan settings, traceback, dan query SQL.
if IS_PRODUCTION and DEBUG:
    DEBUG = False

# Temuan K1 (lapis kedua): dengan DEBUG=True, Django menyajikan halaman error
# lengkap. Itu hanya boleh untuk loopback. Host lain -> berhenti, kecuali
# operator menyatakan eksplisit bahwa ini memang dev (DJANGO_DEV_ALLOW_DEBUG_HOSTS).
# "0.0.0.0" di sini allowlist host, bukan alamat bind (B104).
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1", "[::1]", "testserver", "0.0.0.0"}  # nosec B104
if DEBUG and not env_bool("DJANGO_DEV_ALLOW_DEBUG_HOSTS", False):
    _public_hosts = [h for h in ALLOWED_HOSTS if h not in _LOOPBACK_HOSTS]
    if _public_hosts:
        raise ImproperlyConfigured(
            "DEBUG=True tidak boleh dipakai dengan DJANGO_ALLOWED_HOSTS non-loopback "
            f"({', '.join(_public_hosts)}). Set DJANGO_DEBUG=False, atau set "
            "DJANGO_ENV=development dan DJANGO_DEV_ALLOW_DEBUG_HOSTS=True bila ini "
            "memang mesin development."
        )

# ---------------------------------------------------------------------------
# PATCH H-01 (pentest 2026-12-22) — halaman error teknis TIDAK boleh tampil
# ---------------------------------------------------------------------------
# Sebelumnya DEBUG=True berarti technical 500/404 Django dirender apa adanya:
# settings lengkap (DB_HOST/DB_NAME/DB_USER/DB_SSLROOTCERT), environment,
# absolute path, dan cuplikan kode sumber. Sekarang semua exception ditangkap
# SafeErrorMiddleware dan diganti template 500.html/503.html/404.html.
# Variabel ini hanya untuk sesi debugging lokal yang sadar risiko.
TECH_ERRORS = env_bool("DJANGO_TECH_ERRORS", False)
if IS_PRODUCTION and TECH_ERRORS:
    raise ImproperlyConfigured(
        "DJANGO_TECH_ERRORS=True tidak diizinkan di produksi — halaman error teknis "
        "membocorkan konfigurasi. Matikan variabel ini."
    )

# Django secara default MENGUBAH exception menjadi halaman teknis DEBUG
# (technical_500_response) sebelum middleware luar melihatnya. Dengan
# propagation aktif, exception sampai ke SafeErrorMiddleware yang merender
# halaman aman dan menulis traceback penuh ke log saja.
DEBUG_PROPAGATE_EXCEPTIONS = env_bool("DJANGO_DEBUG_PROPAGATE_EXCEPTIONS", True)

# Dipakai test suite: bila True, middleware tidak me-re-raise exception
# (default: test suite me-re-raise agar kegagalan test tidak tertelan).
SAFE_ERRORS_TESTING = env_bool("SAFE_ERRORS_TESTING", False)

# ---------------------------------------------------------------------------
# PATCH H-02 (pentest 2026-12-22) — backpressure beban
# ---------------------------------------------------------------------------
# ConcurrencyGuardMiddleware: jumlah request non-aset serentak per worker.
# 16 slot = plafon koneksi DB per worker (<=16 koneksi aktif), jauh di bawah
# batas peran PostgreSQL. Antrean menunggu paling lama WAIT detik; sisanya 503.
MAX_CONCURRENT_REQUESTS = env_int("MAX_CONCURRENT_REQUESTS", 16)
MAX_CONCURRENT_REQUESTS_WAIT = float(
    os.environ.get("MAX_CONCURRENT_REQUESTS_WAIT", "2.0")
)
#: Retry-After untuk 503 karena saturasi (detik).
RETRY_AFTER_SECONDS = env_int("RETRY_AFTER_SECONDS", 15)
#: Retry-After untuk 503 karena DB tidak tersedia (detik).
DB_RETRY_AFTER_SECONDS = env_int("DB_RETRY_AFTER_SECONDS", 30)


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # App lokal: custom user model + security log
    'accounts',
    # App lokal: modul katalog & inventaris alat outdoor
    'catalog',
    # App lokal: keranjang, checkout, dan pemesanan sewa
    'rentals',
    # App lokal: Security Console — analitik audit trail (read-only).
    # Belum punya model pada F2, jadi tidak ada migrasi yang dibutuhkan.
    'secops',
]

MIDDLEWARE = [
    # PATCH H-01/H-02 (pentest 2026-12-22): dua guard ini harus paling luar.
    # SafeErrorMiddleware menelan exception dan menyajikan halaman error aman
    # (tidak ada lagi halaman DEBUG yang membocorkan settings/env/path).
    'config.middleware.SafeErrorMiddleware',
    # Batasi request serentak per worker -> backpressure 503 + Retry-After
    # saat burst, bukan kehabisan koneksi PostgreSQL dan 500 massal.
    'config.middleware.ConcurrencyGuardMiddleware',
    'django.middleware.security.SecurityMiddleware',
    # CSP native Django 6.1 — menghasilkan header Content-Security-Policy
    # (atau Report-Only selama rollout) untuk setiap respons HTML.
    'django.middleware.csp.ContentSecurityPolicyMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    # Password expired -> paksa ganti password (adaptasi MySQL PASSWORD EXPIRE)
    'accounts.middleware.PasswordExpiryMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'accounts.middleware.PermissionsPolicyMiddleware',
    # Telemetri HTTP Security Console (L2). Read-only terhadap request:
    # hanya mencatat fakta request setelah respons selesai. Otomatis nonaktif
    # saat test suite berjalan agar tidak menambah query diam-diam.
    'secops.middleware.RequestTelemetryMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        # Template Django hasil integrasi dari Frontend/*.html
        'DIRS': [BASE_DIR / "templates"],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                # Informasi kontak resmi (alamat, WhatsApp, email, jam buka).
                # Tanpa entri ini seluruh template merender `site_info` kosong:
                # footer tanpa alamat, tautan WhatsApp dengan href="" — dan
                # "Lupa password? Hubungi admin" jadi tautan mati.
                'config.context_processors.site_info',
                'accounts.context_processors.roles',
                'catalog.context_processors.nav_categories',
                'rentals.context_processors.cart_summary',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# Database
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases
#
# Database TrailGear_auth dibuat khusus untuk implementasi custom user model.
# Database lama "TrailGear" (sudah terlanjur memakai auth.User default)
# dibiarkan utuh dan tidak dipakai oleh proyek ini.

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("DB_NAME", "tg_vm"),
        "USER": os.environ.get("DB_USER", "tg_user"),
        "PASSWORD": os.environ.get("DB_PASSWORD", ""),
        "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
        "PORT": os.environ.get("DB_PORT", "5432"),
        # CONN_MAX_AGE: 60 detik untuk semua profil. Penghematan koneksi di
        # server development ditangani terpisah oleh _guarded_close_old_connections
        # (lihat bawah) — CONN_MAX_AGE=0 global memutus koneksi test suite yang
        # sedang berada di dalam blok transaksi TestCase.
        "CONN_MAX_AGE": env_int("DB_CONN_MAX_AGE", 60),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {
            # Timeout koneksi pendek: kalau pool DB penuh, gagal cepat -> 503
            # (bukan menggantung sampai worker habis).
            "connect_timeout": env_int("DB_CONNECT_TIMEOUT", 5),
            # Batas waktu di sisi server: satu query lambat / transaksi
            # menggantung tidak boleh menahan koneksi sampai pool habis.
            # psycopg meneruskan `options` ke libpq.
            "options": os.environ.get(
                "DB_SERVER_OPTIONS",
                "-c statement_timeout=15000 "
                "-c lock_timeout=5000 "
                "-c idle_in_transaction_session_timeout=30000",
            ),
            # Wajib TLS untuk koneksi aplikasi -> database. Tanpa ini kredensial
            # tg_user dan seluruh data (NIK, bukti bayar) lewat plaintext;
            # praktikum_modul7_ssl/03_capture_no_ssl.txt membuktikan trafiknya
            # bisa ditangkap. Nilai bisa dilonggarkan lewat DB_SSLMODE bila
            # memakai socket lokal (/var/run/postgresql) yang tidak butuh TLS.
            #
            # HARDENING (P0): default kini verify-full + CA internal TrailGear,
            # bukan sekadar "require". "require" hanya mengenkripsi TANPA
            # memverifikasi identitas server, sehingga MITM masih bisa menyadap.
            "sslmode": os.environ.get("DB_SSLMODE", "verify-full"),
            "sslrootcert": os.environ.get(
                "DB_SSLROOTCERT", "/etc/ssl/trailgear/ca.crt"
            ),
        },
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Authentication

AUTH_USER_MODEL = "accounts.User"

# Login boleh memakai username ATAU email. ModelBackend tetap terpasang
# sebagai cadangan (pengecekan permission / verifikasi hash).
AUTHENTICATION_BACKENDS = [
    "accounts.backends.EmailOrUsernameBackend",
    # ModelBackend bawaan tidak mengenal locked_until. Subclass ini menutup
    # celah lockout untuk jalur mana pun yang memanggil authenticate() langsung
    # (tanpa lewat view), sehingga akun sah tidak bisa dikunci orang lain
    # sekaligus tetap aman terhadap bypass.
    "accounts.backends.LockingModelBackend",
]

LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/login/"


# Django admin (temuan K2)
# ---------------------------------------------------------------------------
# Sebelumnya: `if getattr(settings, "ENABLE_DJANGO_ADMIN", settings.DEBUG)`
# di config/urls.py — artinya /admin/ otomatis hidup mengikuti DEBUG dan
# selalu di path "admin/" yang bisa ditebak. Sekarang:
#   * default MUNCUL hanya untuk test dan development lokal;
#   * di produksi harus di-opt-in eksplisit;
#   * bila di-opt-in di produksi, path default "admin/" DITOLAK.
ENABLE_DJANGO_ADMIN = env_bool(
    "DJANGO_ENABLE_DJANGO_ADMIN", TESTING or (IS_DEVELOPMENT and DEBUG)
)

_django_admin_url = os.environ.get("DJANGO_ADMIN_URL", "admin/").strip().strip("/")
if not _django_admin_url:
    raise ImproperlyConfigured(
        "DJANGO_ADMIN_URL tidak boleh kosong. Pakai path acak, mis. 'panel-7f3a91/'."
    )
DJANGO_ADMIN_URL = f"{_django_admin_url}/"


# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators
#
# Kebijakan STRICT:
#   min 8, max 128, wajib huruf kecil + huruf besar + angka + simbol,
#   password umum ditolak, password mirip identitas user ditolak.
#
# Hashing tetap 100% Django (PBKDF2-SHA256 default, bergaram).

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
        'OPTIONS': {'max_similarity': 0.7},
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 8},
    },
    {
        'NAME': 'accounts.validators.MaximumLengthValidator',
        'OPTIONS': {'max_length': 128},
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
    {'NAME': 'accounts.validators.UppercaseValidator'},
    {'NAME': 'accounts.validators.LowercaseValidator'},
    {'NAME': 'accounts.validators.DigitValidator'},
    {'NAME': 'accounts.validators.SymbolValidator'},
]

# Password hashers: biarkan default Django. Jangan diganti MD5/SHA manual.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]


# Session & cookie security
# https://docs.djangoproject.com/en/6.1/topics/http/sessions/

SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = env_int("DJANGO_SESSION_COOKIE_AGE", 60 * 60 * 12)  # 12 jam
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
SESSION_SAVE_EVERY_REQUEST = False
# Secure=True hanya saat HTTPS. Di localhost (HTTP) tetap False agar dev jalan.
# Temuan K6: di profil produksi nilai-nilai ini DIPAKSA, bukan dibaca dari
# .env. Cookie tanpa Secure + tanpa redirect membuat pencurian sesi lewat
# jaringan (atau lewat satu request HTTP biasa) tetap mungkin walau sisa
# aplikasi sudah aman.
_SECURE_COOKIES = True if IS_PRODUCTION else env_bool("DJANGO_SECURE_COOKIES", False)
SESSION_COOKIE_SECURE = _SECURE_COOKIES

CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = _SECURE_COOKIES
CSRF_TRUSTED_ORIGINS = env_csv("DJANGO_CSRF_TRUSTED_ORIGINS")

# Header keamanan umum
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
# Redirect HTTP->HTTPS dimatikan untuk development; dipaksa aktif di produksi.
SECURE_SSL_REDIRECT = True if IS_PRODUCTION else env_bool("DJANGO_SECURE_SSL_REDIRECT", False)
# HSTS minimal 1 tahun di produksi (syarat preload list). Nilai lebih kecil
# dari itu di .env tidak dipakai — HSTS pendek hampir tidak berguna karena
# hanya melindungi jendela singkat setelah kunjungan pertama.
SECURE_HSTS_SECONDS = (
    max(env_int("DJANGO_SECURE_HSTS_SECONDS", 0), 31536000)
    if IS_PRODUCTION
    else env_int("DJANGO_SECURE_HSTS_SECONDS", 0)
)
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
SECURE_HSTS_PRELOAD = (
    True if IS_PRODUCTION else env_bool("DJANGO_SECURE_HSTS_PRELOAD", False)
)

# Reverse proxy tepercaya (nginx/Caddy di depan app).
# Tanpa ini request.is_secure() selalu False saat TLS diterminasi proxy,
# sehingga SECURE_SSL_REDIRECT & cookie Secure tidak pernah aktif walau
# variabel env sudah di-set. Header HANYA dibaca bila
# DJANGO_BEHIND_PROXY=True, supaya klien yang mengirim X-Forwarded-Proto
# sendiri (tanpa proxy) tidak bisa memaksa skema HTTPS palsu.
if env_bool("DJANGO_BEHIND_PROXY", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")


def _parse_trusted_proxies(entries):
    """Ubah daftar IP/CIDR menjadi objek ip_network (temuan T4).

    Sengaja GAGAL KERAS bila entri tidak valid: allowlist proxy yang salah
    ketik akan berarti X-Forwarded-For tidak pernah dipercaya (rate limit
    jadi per-IP-proxy) atau — lebih buruk — dipercaya dari sembarang host.
    Lebih baik aplikasi menolak start.
    """
    networks = []
    for entry in entries:
        try:
            networks.append(ipaddress.ip_network(entry, strict=False))
        except ValueError as exc:
            raise ImproperlyConfigured(
                f"DJANGO_TRUSTED_PROXY_IPS berisi entri tidak valid: {entry!r} ({exc})"
            ) from exc
    return tuple(networks)


# Hanya request yang datang dari salah satu jaringan ini yang boleh memakai
# X-Forwarded-For / X-Real-IP untuk menentukan IP klien. Kosong = tidak ada
# proxy tepercaya (perilaku konservatif: pakai REMOTE_ADDR apa adanya).
TRUSTED_PROXY_IPS = _parse_trusted_proxies(env_csv("DJANGO_TRUSTED_PROXY_IPS"))

# Content-Security-Policy (Django 6.1 native).
# Report-Only dulu: melanggar tidak memblokir apa pun, hanya melapor ke
# console browser. Setelah pelanggaran bersih di produksi, pindahkan nilai
# ke SECURE_CSP dan kosongkan REPORT_ONLY.
# 'unsafe-inline' dibutuhkan karena template memakai <script> inline;
# 'unsafe-eval' sengaja TIDAK diizinkan.
_CSP_DIRECTIVES = {
    "default-src": ["'self'"],
    "script-src": ["'self'", "'unsafe-inline'"],
    "style-src": ["'self'", "'unsafe-inline'", "https://fonts.googleapis.com"],
    "font-src": ["'self'", "https://fonts.gstatic.com"],
    "img-src": ["'self'", "data:", "blob:"],
    "connect-src": ["'self'"],
    "form-action": ["'self'"],
    "frame-ancestors": ["'none'"],
    "base-uri": ["'self'"],
    "object-src": ["'none'"],
}
SECURE_CSP_REPORT_ONLY = _CSP_DIRECTIVES

# Browser feature policy: tutup API yang tidak dipakai aplikasi.
# Django belum punya setting bawaan untuk header ini, jadi dipasang lewat
# accounts.middleware.PermissionsPolicyMiddleware.
PERMISSIONS_POLICY = (
    "camera=(), microphone=(), geolocation=(), payment=(), usb=(), serial=()"
)


# Cache (dipakai rate limiting). Bukan LocMem supaya counter bertahan
# melewati restart runserver.
#
# PERINGATAN PRODUKSI: FileBasedCache bersifat lokal-per-proses. Dengan N
# worker gunicorn, tiap worker menghitung sendiri sehingga batas rate limit
# efektif menjadi N x lipat. Untuk produksi set DJANGO_CACHE_URL=redis://...
# (butuh paket "django-redis" atau "redis") agar counter dibagi lintas proses.

CACHE_DIR = BASE_DIR / ".cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Cache backend untuk rate limit.
#
# DatabaseCache (bawaan Django) dipakai, BUKAN FileBasedCache, karena
# FileBasedCache bersifat lokal-per-proses: dengan N worker gunicorn tiap worker
# menghitung sendiri sehingga batas rate limit efektif menjadi N x lipat.
# DatabaseCache menyimpan counter di tabel bersama, jadi seluruh worker berbagi
# angka yang sama. Tidak ada paket tambahan — cukup `manage.py createcachetable`.
#
# Untuk skala lebih besar, set DJANGO_CACHE_URL=redis://... (butuh paket redis,
# di luar batasan "tanpa pihak ketiga" saat ini).
CACHE_TABLE = os.environ.get("DJANGO_CACHE_TABLE", "trailgear_cache_table")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": CACHE_TABLE,
        "TIMEOUT": 300,
        "OPTIONS": {"MAX_ENTRIES": 5000},
    }
}

# Rate limiting (sementara per IP, bukan permanent ban)
RATE_LIMIT_REGISTER_ATTEMPTS = env_int("RATE_LIMIT_REGISTER_ATTEMPTS", 3)
RATE_LIMIT_REGISTER_WINDOW = env_int("RATE_LIMIT_REGISTER_WINDOW", 600)  # detik
RATE_LIMIT_LOGIN_ATTEMPTS = env_int("RATE_LIMIT_LOGIN_ATTEMPTS", 5)
RATE_LIMIT_LOGIN_WINDOW = env_int("RATE_LIMIT_LOGIN_WINDOW", 600)  # detik

# Rate limit per-USER untuk endpoint yang menampilkan/mengeluarkan PII
# (lookup kasir, detail pesanan, berkas bukti bayar, pemeriksaan pengembalian).
# Berbeda dari dua di atas yang per-IP: staf berbagi satu kantor/NAT, jadi
# batas per-IP akan menghukum rekan kerja yang sah sementara penyerang cukup
# berpindah IP. Kuncinya adalah user_id.
RATE_LIMIT_PII_LOOKUP_ATTEMPTS = env_int("RATE_LIMIT_PII_LOOKUP_ATTEMPTS", 60)
RATE_LIMIT_PII_LOOKUP_WINDOW = env_int("RATE_LIMIT_PII_LOOKUP_WINDOW", 600)
RATE_LIMIT_PII_FILE_ATTEMPTS = env_int("RATE_LIMIT_PII_FILE_ATTEMPTS", 240)
RATE_LIMIT_PII_FILE_WINDOW = env_int("RATE_LIMIT_PII_FILE_WINDOW", 600)
RATE_LIMIT_PII_EXPORT_ATTEMPTS = env_int("RATE_LIMIT_PII_EXPORT_ATTEMPTS", 10)
RATE_LIMIT_PII_EXPORT_WINDOW = env_int("RATE_LIMIT_PII_EXPORT_WINDOW", 3600)

# Account lockout (lapisan kedua, berbasis akun & disimpan di database).
# Berbeda dari rate limiting: yang dikunci adalah AKUN-nya, bukan IP.
ACCOUNT_LOCKOUT_THRESHOLD = env_int("ACCOUNT_LOCKOUT_THRESHOLD", 10)  # kegagalan
ACCOUNT_LOCKOUT_DURATION = env_int("ACCOUNT_LOCKOUT_DURATION", 15)   # menit

# Password expiry (adaptasi MySQL PASSWORD EXPIRE INTERVAL 30 DAY).
# Dipakai oleh accounts.User.password_expired dan PasswordExpiryMiddleware.
PASSWORD_MAX_AGE_DAYS = env_int("PASSWORD_MAX_AGE_DAYS", 30)  # hari


# Logging
# Security event ditulis ke tabel SecurityEvent DAN ke logs/security.log.
# Password / session id tidak pernah masuk ke log.

LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "security": {
            "format": "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        },
        "verbose": {
            "format": "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        },
    },
    "handlers": {
        "security_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "security.log"),
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 3,
            "encoding": "utf-8",
            "formatter": "security",
        },
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
        # Telemetri/gangguan secops TIDAK boleh masuk security.log: berkas itu
        # adalah audit trail, dan traceback multi-baris di dalamnya membuat
        # baris tak terbaca (`UNPARSED`) yang mengotori umpan console serta
        # statistik integritas (rule INT-01).
        "secops_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "secops.log"),
            "maxBytes": 2 * 1024 * 1024,
            "backupCount": 2,
            "encoding": "utf-8",
            "formatter": "verbose",
        },
    },
    "loggers": {
        "trailgear.security": {
            "handlers": ["security_file", "console"],
            "level": "INFO",
            "propagate": False,
        },
        "trailgear.secops": {
            "handlers": ["secops_file", "console"],
            "level": "INFO",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["security_file", "console"],
            "level": "ERROR",
            "propagate": False,
        },
        "django.security.csrf": {
            "handlers": ["security_file", "console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}


# Internationalization
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = 'id'

TIME_ZONE = 'Asia/Jakarta'

USE_I18N = True

USE_TZ = True


# ---------------------------------------------------------------------------
# Security Console (secops) — lapisan analitik di atas audit trail
# ---------------------------------------------------------------------------
# Read-only: `accounts_securityevent` hanya dibaca, tidak pernah ditulis.
# `LOG_TZ` penting karena timestamp di berkas log bersifat naif (mengikuti zona
# waktu proses Python, bukan TIME_ZONE Django); tanpa ini korelasi lintas
# sumber akan meleset beberapa jam.
SECOPS = {
    "LOG_PATH": LOG_DIR / "security.log",
    "LOG_TZ": TIME_ZONE,
    "LOG_ENABLED": env_bool("SECOPS_LOG_ENABLED", True),
    # Telemetri HTTP (tabel secops_requestevent).
    "HTTP_ENABLED": env_bool("SECOPS_HTTP_ENABLED", True),
    "TELEMETRY_ENABLED": env_bool("SECOPS_TELEMETRY", True),
    # Payload mentah TIDAK disimpan kecuali diminta sadar (risiko PII).
    "CAPTURE_PAYLOAD": env_bool("SECOPS_CAPTURE_PAYLOAD", False),
    # Sampling GET; POST/PUT/DELETE selalu dicatat.
    "SAMPLE_GET": float(os.environ.get("SECOPS_SAMPLE_GET", "1.0")),
    "TELEMETRY_IN_TESTS": env_bool("SECOPS_TELEMETRY_IN_TESTS", False),
    # Retensi telemetri HTTP (hari). Audit `accounts_securityevent` TIDAK
    # dipangkas oleh nilai ini — ia bukti, bukan log. Dipakai `secops_purge`
    # (jalankan harian lewat cron/systemd timer).
    "HTTP_RETENTION_DAYS": int(os.environ.get("SECOPS_HTTP_RETENTION_DAYS", "30")),
    # Ukuran batch DELETE agar tidak mengunci tabel dalam satu transaksi besar.
    "PURGE_BATCH": int(os.environ.get("SECOPS_PURGE_BATCH", "5000")),
}


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/
#
# Seluruh aset statis (CSS, JS, gambar) terpusat di direktori static/.

STATIC_URL = '/static/'
STATICFILES_DIRS = [
    BASE_DIR / "static",
]
STATIC_ROOT = BASE_DIR / "staticfiles"

# Media (bukti pembayaran). TIDAK dilayani publik: akses lewat view ber-otorisasi
# (rentals.views.payment_proof_file), bukan lewat static()/MEDIA_URL langsung.
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Batas unggahan (anti-DoS). Validasi bisnis 5 MB ada di rentals.validators;
# nilai Django dibuat sedikit di atasnya agar berkas 5 MB tidak ditolak lebih dulu.
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024

# Batas JUMLAH, bukan hanya ukuran. Default Django (1000 field / 100 file)
# terlalu longgar: form multipart berisi banyak berkas tetap bisa menekan memori
# dan disk sebelum validator bisnis sempat berjalan. Aplikasi ini hanya pernah
# memerlukan satu berkas per form (bukti pembayaran).
DATA_UPLOAD_MAX_NUMBER_FILES = env_int("DJANGO_MAX_NUMBER_FILES", 5)
DATA_UPLOAD_MAX_NUMBER_FIELDS = env_int("DJANGO_MAX_NUMBER_FIELDS", 200)


# Email.
# Default: console backend (dev) — email dicetak ke stdout.
# Produksi WAJIB set DJANGO_EMAIL_BACKEND=smtp + kredensial SMTP, kalau tidak
# `manage.py check --deploy` gagal dengan mail.E001 dan email tidak terkirim.
_EMAIL_BACKEND = os.environ.get("DJANGO_EMAIL_BACKEND", "").strip()

if _EMAIL_BACKEND.lower() == "smtp":
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = os.environ.get("DJANGO_EMAIL_HOST", "")
    EMAIL_PORT = env_int("DJANGO_EMAIL_PORT", 587)
    EMAIL_HOST_USER = os.environ.get("DJANGO_EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = os.environ.get("DJANGO_EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_TLS = env_bool("DJANGO_EMAIL_USE_TLS", True)
    EMAIL_USE_SSL = env_bool("DJANGO_EMAIL_USE_SSL", False)
    DEFAULT_FROM_EMAIL = os.environ.get(
        "DJANGO_DEFAULT_FROM_EMAIL", "TrailGear Rent <noreply@trailgear.local>"
    )
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
    DEFAULT_FROM_EMAIL = "noreply@trailgear.local"


# ---------------------------------------------------------------------------
# Validasi profil produksi (temuan K1, K2, K6)
# ---------------------------------------------------------------------------
# Dikumpulkan lalu dilaporkan SEKALIGUS, supaya operator memperbaiki semua
# dalam satu putaran, bukan satu per satu tiap kali aplikasi gagal start.
def _validate_production():
    errors = []

    # 1) SECRET_KEY: panjang + bukan placeholder. Kunci pendek/placeholder
    #    membuat session & CSRF token bisa dihitung ulang penyerang.
    _placeholder_markers = ("ganti", "changeme", "secret-key", "django-insecure", "xxx")
    if len(SECRET_KEY) < 50:
        errors.append(
            f"DJANGO_SECRET_KEY terlalu pendek ({len(SECRET_KEY)} karakter, minimal 50)."
        )
    if any(m in SECRET_KEY.lower() for m in _placeholder_markers):
        errors.append("DJANGO_SECRET_KEY masih berisi nilai contoh/placeholder.")

    # 2) ALLOWED_HOSTS: wajib eksplisit, tanpa wildcard.
    if not ALLOWED_HOSTS:
        errors.append("DJANGO_ALLOWED_HOSTS kosong.")
    if "*" in ALLOWED_HOSTS:
        errors.append("DJANGO_ALLOWED_HOSTS tidak boleh berisi '*'. Sebutkan domainnya.")

    # 3) CSRF origin harus HTTPS; origin http:// membatalkan proteksi CSRF
    #    pada permintaan lintas-origin dari jaringan yang disadap.
    for origin in CSRF_TRUSTED_ORIGINS:
        if not origin.lower().startswith("https://"):
            errors.append(f"DJANGO_CSRF_TRUSTED_ORIGINS wajib https:// (ditemukan {origin!r}).")

    # 4) TLS ke database: "disable/allow/prefer" mengirim kredensial DB dan
    #    PII dalam plaintext (dibuktikan praktikum_modul7_ssl/03_capture_no_ssl.txt).
    if str(DATABASES["default"]["OPTIONS"].get("sslmode", "")).lower() in {
        "disable",
        "allow",
        "prefer",
    }:
        errors.append("DB_SSLMODE minimal 'require' di produksi.")

    # 5) Salah satu dari dua topologi TLS harus dinyatakan eksplisit, kalau
    #    tidak SECURE_SSL_REDIRECT akan berputar tanpa henti (loop) atau
    #    request.is_secure() selalu False sehingga cookie Secure tidak terkirim.
    if not env_bool("DJANGO_BEHIND_PROXY", False) and not env_bool("DJANGO_TLS_DIRECT", False):
        errors.append(
            "Set DJANGO_BEHIND_PROXY=True (TLS diterminasi nginx/LB) atau "
            "DJANGO_TLS_DIRECT=True (gunicorn melayani TLS langsung)."
        )
    if env_bool("DJANGO_BEHIND_PROXY", False) and not globals().get("SECURE_PROXY_SSL_HEADER"):
        errors.append("DJANGO_BEHIND_PROXY=True tetapi SECURE_PROXY_SSL_HEADER tidak terpasang.")

    if env_bool("DJANGO_BEHIND_PROXY", False) and not TRUSTED_PROXY_IPS:
        errors.append(
            "DJANGO_TRUSTED_PROXY_IPS kosong padahal di belakang proxy: semua klien "
            "akan terlihat sebagai IP proxy, sehingga rate limit jadi global."
        )

    # 6) Admin: boleh hidup, tapi tidak di path default.
    if ENABLE_DJANGO_ADMIN and DJANGO_ADMIN_URL == "admin/":
        errors.append(
            "Django admin aktif di path default 'admin/'. Set DJANGO_ADMIN_URL ke path acak."
        )

    # 7) Email: console backend mencetak tautan/token ke stdout (bukan kotak surat).
    if EMAIL_BACKEND.endswith("console.EmailBackend"):
        errors.append(
            "DJANGO_EMAIL_BACKEND belum di-set ke smtp; email (termasuk tautan reset) "
            "hanya dicetak ke stdout."
        )

    if errors:
        raise ImproperlyConfigured(
            "Konfigurasi produksi belum aman — perbaiki sebelum menjalankan:\n  - "
            + "\n  - ".join(errors)
        )


if IS_PRODUCTION:
    _validate_production()
