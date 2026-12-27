"""
Django settings untuk proyek TrailGear (config).

Django 6.1.3 + PostgreSQL + session authentication (TANPA JWT).

Semua nilai sensitif dibaca dari backend/.env:
  DJANGO_SECRET_KEY, DB_PASSWORD, dst. Tidak ada secret di file ini.
"""

import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.utils.csp import CSP
from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Muat variabel dari .env (kredensial DB, SECRET_KEY, dll) kecuali dimatikan eksplisit.
if os.environ.get("DJANGO_SKIP_DOTENV", "").strip().lower() not in {"1", "true", "yes", "on"}:
    load_dotenv(BASE_DIR / ".env")


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")

if not SECRET_KEY:
    raise RuntimeError(
        "DJANGO_SECRET_KEY belum diset. Pastikan file backend/.env ada dan berisi DJANGO_SECRET_KEY."
    )

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env_bool("DJANGO_DEBUG", False)
TESTING = "test" in sys.argv
ALLOW_LEGACY_PLAINTEXT_PII = env_bool("ALLOW_LEGACY_PLAINTEXT_PII", False)

# H-01 — Jangan tampilkan halaman error teknis DEBUG kepada pengunjung.
TECH_ERRORS = env_bool("DJANGO_TECH_ERRORS", False)
if not DEBUG and TECH_ERRORS:
    raise ImproperlyConfigured(
        "DJANGO_TECH_ERRORS=True tidak diizinkan di produksi (DEBUG=False) "
        "karena halaman error teknis membocorkan konfigurasi."
    )
DEBUG_PROPAGATE_EXCEPTIONS = env_bool("DJANGO_DEBUG_PROPAGATE_EXCEPTIONS", False)
SAFE_ERRORS_TESTING = env_bool("SAFE_ERRORS_TESTING", False)

# H-02 — Backpressure per-worker & retry hint (HTTP 503).
MAX_CONCURRENT_REQUESTS = env_int("MAX_CONCURRENT_REQUESTS", 16)
MAX_CONCURRENT_REQUESTS_WAIT = float(
    os.environ.get("MAX_CONCURRENT_REQUESTS_WAIT", "2.0")
)
RETRY_AFTER_SECONDS = env_int("RETRY_AFTER_SECONDS", 15)
DB_RETRY_AFTER_SECONDS = env_int("DB_RETRY_AFTER_SECONDS", 30)

# Enkripsi PII level aplikasi (AES-256-GCM + HMAC-SHA256 blind index).
FIELD_ENCRYPTION_KEYS = os.environ.get("FIELD_ENCRYPTION_KEYS", "").strip()
FIELD_HASH_PEPPER = os.environ.get("FIELD_HASH_PEPPER", "").strip()

if not FIELD_ENCRYPTION_KEYS and DEBUG:
    import base64 as _b64
    import hashlib as _hashlib

    _dev_key = _b64.urlsafe_b64encode(
        _hashlib.sha256(f"trailgear:dev-enc:{SECRET_KEY}".encode("utf-8")).digest()
    ).decode("ascii")
    FIELD_ENCRYPTION_KEYS = f"kdev:{_dev_key}"

if not FIELD_HASH_PEPPER and DEBUG:
    import hashlib as _hashlib

    FIELD_HASH_PEPPER = _hashlib.sha256(
        f"trailgear:dev-pepper:{SECRET_KEY}".encode("utf-8")
    ).hexdigest()

from config.crypto import load_field_hash_pepper, parse_field_encryption_keys  # noqa: E402

parse_field_encryption_keys(
    FIELD_ENCRYPTION_KEYS, debug=DEBUG, secret_key=SECRET_KEY
)
load_field_hash_pepper(FIELD_HASH_PEPPER, debug=DEBUG, secret_key=SECRET_KEY)

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
    if h.strip()
]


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
    # App lokal: Security Console & telemetri HTTP
    'secops',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.middleware.csp.ContentSecurityPolicyMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'config.middleware.SafeErrorMiddleware',
    'config.middleware.ConcurrencyGuardMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'config.middleware.StealthCommonMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    # Password expired -> paksa ganti password (adaptasi MySQL PASSWORD EXPIRE)
    'accounts.middleware.PasswordExpiryMiddleware',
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

DB_OPTIONS = {
    "connect_timeout": env_int("DB_CONNECT_TIMEOUT", 5),
}
_db_server_options = os.environ.get(
    "DB_SERVER_OPTIONS",
    "-c statement_timeout=15000 -c lock_timeout=5000 "
    "-c idle_in_transaction_session_timeout=30000",
).strip()
if _db_server_options:
    DB_OPTIONS["options"] = _db_server_options
_db_sslmode = os.environ.get("DB_SSLMODE", "" if DEBUG else "require").strip()
if _db_sslmode:
    # Di produksi 2-tier (VM Web -> VM DB): gunakan require / verify-ca / verify-full
    DB_OPTIONS["sslmode"] = _db_sslmode
_db_sslrootcert = os.environ.get("DB_SSLROOTCERT", "").strip()
if _db_sslrootcert:
    DB_OPTIONS["sslrootcert"] = _db_sslrootcert

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("DB_NAME", "TrailGear_auth"),
        "USER": os.environ.get("DB_USER", "tg_user"),
        "PASSWORD": os.environ.get("DB_PASSWORD", ""),
        "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
        "PORT": os.environ.get("DB_PORT", "5432"),
        "CONN_MAX_AGE": env_int("DB_CONN_MAX_AGE", 60),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": DB_OPTIONS,
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Authentication

AUTH_USER_MODEL = "accounts.User"

# Login boleh memakai username ATAU email. EmailOrUsernameBackend sudah mewarisi
# ModelBackend (permission & group tetap bekerja tanpa hashing ganda saat gagal).
AUTHENTICATION_BACKENDS = [
    "accounts.backends.EmailOrUsernameBackend",
]

LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/login/"


# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators
#
# Kebijakan STRICT:
#   min 8, max 128, wajib huruf kecil + huruf besar + angka + simbol,
#   password umum ditolak, password mirip identitas user ditolak.
#
# Hashing tetap 100% Django (Argon2id utama + PBKDF2-SHA256 fallback, bergaram).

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

# Password hashers: Argon2id utama, PBKDF2 tetap aktif untuk kompatibilitas & rehash otomatis.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]


# Session & cookie security
# https://docs.djangoproject.com/en/6.1/topics/http/sessions/

SESSION_ENGINE = "django.contrib.sessions.backends.db"
# Nama cookie mengikuti konvensi API (XSRF-TOKEN / <app>_session)
SESSION_COOKIE_NAME = os.environ.get("DJANGO_SESSION_COOKIE_NAME", "trailgear_session")
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = env_int("DJANGO_SESSION_COOKIE_AGE", 60 * 60 * 12)  # 12 jam
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
SESSION_SAVE_EVERY_REQUEST = False
# Secure=True aktif otomatis saat DEBUG=False (HTTPS); set False di .env dev bila HTTP localhost.
SESSION_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", not DEBUG)

CSRF_COOKIE_NAME = os.environ.get("DJANGO_CSRF_COOKIE_NAME", "XSRF-TOKEN")
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", not DEBUG)
CSRF_FAILURE_VIEW = "config.views.safe_csrf_failure"
CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if o.strip()
]

# Header keamanan umum
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF],
    "style-src": [CSP.SELF, CSP.UNSAFE_INLINE],
    "img-src": [CSP.SELF, "data:"],
    "font-src": [CSP.SELF],
    "connect-src": [CSP.SELF],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.SELF],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
}
# Fail-closed HTTPS/HSTS saat DEBUG=False; di dev localhost DEBUG=True tetap 0/False.
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", not DEBUG)
SECURE_HSTS_SECONDS = env_int("DJANGO_SECURE_HSTS_SECONDS", 31536000 if not DEBUG else 0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
SECURE_HSTS_PRELOAD = env_bool("DJANGO_SECURE_HSTS_PRELOAD", False)

# Reverse Proxy / Load Balancer (Nginx -> Gunicorn -> Django)
# Aktifkan DJANGO_BEHIND_PROXY=True hanya jika di belakang proxy tepercaya
# agar request.is_secure() mengenali terminasi HTTPS & mencegah redirect loop.
if env_bool("DJANGO_BEHIND_PROXY", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Daftar IP proxy/LB tepercaya yang boleh meneruskan X-Real-IP / X-Forwarded-For.
# Kosong secara default (dev langsung); di produksi isi mis. "127.0.0.1,::1"
# atau tambahkan IP privat VM Load Balancer.
TRUSTED_PROXY_IPS = {
    ip.strip()
    for ip in os.environ.get("DJANGO_TRUSTED_PROXY_IPS", "").split(",")
    if ip.strip()
}

# Kontrol eksposur Django Admin bawaan (/admin/).
# Di produksi (DEBUG=False) otomatis mati agar tidak terekspos ke scanner publik.
ENABLE_DJANGO_ADMIN = env_bool("DJANGO_ENABLE_ADMIN", DEBUG)
DJANGO_ADMIN_URL = (
    os.environ.get("DJANGO_ADMIN_URL", "console/").strip("/") + "/"
)

# Prefiks portal staf/admin & API SecOps (sembunyikan dari wordlist scanner).
# Default dev/test tetap "dashboard/" dan "api/secops/"; di produksi (.env vm-web)
# diset ke slug acak rahasia agar /dashboard/admin/... & /api/secops/... tidak eksis.
from config.url_prefixes import (  # noqa: E402
    DEFAULT_SECOPS_API_PREFIX,
    DEFAULT_STAFF_PORTAL_PREFIX,
    normalize_url_prefix,
)

STAFF_PORTAL_PREFIX = normalize_url_prefix(
    os.environ.get("DJANGO_STAFF_PORTAL_PREFIX", DEFAULT_STAFF_PORTAL_PREFIX),
    DEFAULT_STAFF_PORTAL_PREFIX,
)
SECOPS_API_PREFIX = normalize_url_prefix(
    os.environ.get("DJANGO_SECOPS_API_PREFIX", DEFAULT_SECOPS_API_PREFIX),
    DEFAULT_SECOPS_API_PREFIX,
)


# Cache (dipakai rate limiting).
# Default lokal: FileBasedCache agar counter bertahan melewati restart runserver.
# Produksi multi-worker / multi-VM (Load Balancer): set DJANGO_CACHE_BACKEND=db
# lalu jalankan `python manage.py createcachetable` (100% built-in Django, tanpa Redis).

CACHE_DIR = BASE_DIR / ".cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
_cache_backend = os.environ.get("DJANGO_CACHE_BACKEND", "file").strip().lower()
if _cache_backend == "db":
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.db.DatabaseCache",
            "LOCATION": os.environ.get("DJANGO_CACHE_TABLE", "trailgear_rate_limit_cache"),
            "TIMEOUT": 300,
            "OPTIONS": {"MAX_ENTRIES": 10000},
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
            "LOCATION": str(CACHE_DIR),
            "TIMEOUT": 300,
            "OPTIONS": {"MAX_ENTRIES": 5000},
        }
    }

# Rate limiting (sementara per IP, bukan permanent ban)
RATE_LIMIT_REGISTER_ATTEMPTS = env_int("RATE_LIMIT_REGISTER_ATTEMPTS", 3)
RATE_LIMIT_REGISTER_WINDOW = env_int("RATE_LIMIT_REGISTER_WINDOW", 600)  # detik
RATE_LIMIT_LOGIN_ATTEMPTS = env_int("RATE_LIMIT_LOGIN_ATTEMPTS", 5)
RATE_LIMIT_LOGIN_USER_ATTEMPTS = env_int("RATE_LIMIT_LOGIN_USER_ATTEMPTS", 10)
RATE_LIMIT_LOGIN_WINDOW = env_int("RATE_LIMIT_LOGIN_WINDOW", 600)  # detik
RATE_LIMIT_UPLOAD_ATTEMPTS = env_int("RATE_LIMIT_UPLOAD_ATTEMPTS", 10)
RATE_LIMIT_UPLOAD_WINDOW = env_int("RATE_LIMIT_UPLOAD_WINDOW", 600)  # detik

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
_use_watched_log = env_bool("DJANGO_LOG_USE_WATCHED", False)

def _make_log_handler(filename):
    # WatchedFileHandler aman untuk multi-worker Gunicorn di Ubuntu Server bersama logrotate native.
    if _use_watched_log:
        return {
            "class": "logging.handlers.WatchedFileHandler",
            "filename": str(LOG_DIR / filename),
            "encoding": "utf-8",
            "formatter": "security",
        }
    return {
        "class": "logging.handlers.RotatingFileHandler",
        "filename": str(LOG_DIR / filename),
        "maxBytes": 5 * 1024 * 1024,
        "backupCount": 3,
        "encoding": "utf-8",
        "formatter": "security",
    }


_security_file_handler = _make_log_handler("security.log")
_honeypot_file_handler = _make_log_handler("honeypot.log")
_secops_file_handler = _make_log_handler("secops.log")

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
        "security_file": _security_file_handler,
        "honeypot_file": _honeypot_file_handler,
        "secops_file": _secops_file_handler,
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "loggers": {
        "trailgear.security": {
            "handlers": ["security_file", "console"],
            "level": "INFO",
            "propagate": False,
        },
        "trailgear.honeypot": {
            "handlers": ["honeypot_file"],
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

# Security Console (secops) — telemetri HTTP & retensi terpisah dari audit
SECOPS = {
    "LOG_ENABLED": env_bool("SECOPS_LOG_ENABLED", True),
    "HTTP_ENABLED": env_bool("SECOPS_HTTP_ENABLED", True),
    "TELEMETRY_ENABLED": env_bool("SECOPS_TELEMETRY", True),
    "CAPTURE_PAYLOAD": env_bool("SECOPS_CAPTURE_PAYLOAD", False),
    "SAMPLE_GET": float(os.environ.get("SECOPS_SAMPLE_GET", "1.0")),
    "TELEMETRY_IN_TESTS": env_bool("SECOPS_TELEMETRY_IN_TESTS", False),
    "HTTP_RETENTION_DAYS": env_int("SECOPS_HTTP_RETENTION_DAYS", 30),
    "PURGE_BATCH": env_int("SECOPS_PURGE_BATCH", 5000),
}


# Internationalization
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = 'id'

TIME_ZONE = 'Asia/Jakarta'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/
#
# Seluruh aset statis (CSS, JS, gambar) terpusat di direktori static/.

STATIC_URL = '/static/'
STATICFILES_DIRS = [
    BASE_DIR / "static",
]
STATIC_ROOT = BASE_DIR / "staticfiles"
# Naikkan versi (atau override DJANGO_STATIC_VERSION) setiap rilis JS/CSS statis
# karena Nginx produksi melayani /static/ dengan Cache-Control: public, immutable.
STATIC_ASSET_VERSION = os.environ.get("DJANGO_STATIC_VERSION", "20261224").strip() or "20261224"

# Media (bukti pembayaran). TIDAK dilayani publik: akses lewat view ber-otorisasi
# (rentals.views.payment_proof_file), bukan lewat static()/MEDIA_URL langsung.
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Batas unggahan (anti-DoS). Validasi bisnis 5 MB ada di rentals.validators;
# nilai Django dibuat sedikit di atasnya agar berkas 5 MB tidak ditolak lebih dulu.
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024


# Email (belum dipakai: registrasi tanpa verifikasi email).
# Di produksi (DEBUG=False) gunakan smtp.EmailBackend bawaan Django agar
# `manage.py check --deploy` bersih (0 errors, tanpa mail.E001); tidak membuka
# koneksi jaringan selama send_mail() tidak dipanggil.

_default_email_backend = (
    "django.core.mail.backends.console.EmailBackend"
    if DEBUG
    else "django.core.mail.backends.smtp.EmailBackend"
)

MAILERS = {
    "default": {
        "BACKEND": os.environ.get("DJANGO_EMAIL_BACKEND", _default_email_backend),
    },
}

# Samakan header "Server:" dengan front-end (Apache) saat runserver
try:  # pragma: no cover
    from django.core.servers.basehttp import WSGIRequestHandler as _WSGIRH

    _WSGIRH.server_version = "Apache/2.4.68 (Debian)"
    _WSGIRH.sys_version = ""

    from wsgiref.simple_server import ServerHandler as _WGSIHandler

    _WGSIHandler.server_software = "Apache/2.4.68 (Debian)"
except Exception:  # pragma: no cover
    pass
