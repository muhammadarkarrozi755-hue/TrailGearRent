"""Middleware telemetri HTTP (L2).

Tugasnya satu: mencatat **fakta** sebuah request (metode, path, status,
durasi, aktor, IP) tanpa pernah mengganggu request itu sendiri.

Empat prinsip yang tidak boleh dilanggar:

1. **Tidak pernah menggagalkan request.** Seluruh penulisan ada di `try/except`
   dan hanya dicatat ke log aplikasi bila gagal.
2. **Tidak membaca berkas unggahan.** Body hanya dibaca bila ukurannya kecil
   dan bukan `multipart/form-data` — memaksa `request.body` pada unggahan
   5 MB berarti menyalin berkas ke memori dua kali.
3. **Default tanpa payload.** `SECOPS_CAPTURE_PAYLOAD=0` (default) menyimpan
   digest + nama parameter saja. Payload mentah hanya bila diaktifkan sadar.
4. **Bisa dimatikan, dan otomatis mati saat tes.** `assertNumQueries` pada test
   suite yang sudah ada tidak boleh tiba-tiba bertambah karena satu INSERT.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import random
import re
import sys
import threading
import time
import unicodedata
from urllib.parse import unquote_plus

from django.conf import settings

# Sengaja BUKAN "trailgear.security": logger itu menulis ke logs/security.log
# (audit trail). Traceback dari kegagalan telemetri di sana akan menjadi baris
# tak terbaca (`UNPARSED`) dan mengotori audit serta hitungan integritas.
logger = logging.getLogger("trailgear.secops")

# `/api/secops/*` dikecualikan: console memanggil API-nya sendiri setiap 5 detik.
# Tanpa pengecualian ini, umpan dan statistik dipenuhi lalu lintas si pemantau
# sendiri — persis jenis "data palsu" yang membuat console tidak bisa dipercaya.
# Halaman console-nya sendiri TETAP dicatat, dan jejaknya lewat event audit
# SECURITY_CONSOLE_VIEWED, bukan lewat telemetri HTTP.
SKIP_PREFIXES = ("/static/", "/media/", "/favicon.ico")
SKIP_METHODS = frozenset({"OPTIONS"})

#: Body lebih besar dari ini tidak dibaca isinya (hanya panjangnya dicatat).
MAX_BODY_BYTES = 2048

SENSITIVE_ROUTE_PREFIXES = (
    "/login/",
    "/register/",
    "/password/",
    "/password-",
    "/dashboard/admin/users/",
)

NIK_RE = re.compile(r"\b(\d{4})[\s-]?\d{4}[\s-]?\d{4}[\s-]?(\d{4})\b")
PHONE_RE = re.compile(r"(?<!\d)(\+?628\d{2}|08\d{2})[\s-]?\d{3,6}[\s-]?(\d{3,4})\b")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_SENSITIVE_KEYS = (
    r"password\w*|old_password|new_password|current_password|password_confirmation|"
    r"csrfmiddlewaretoken|api_key|access_token|refresh_token|token|secret|"
    r"authorization|id_card_number|phone_number|email|sessionid"
)
_SENSITIVE_JSON_RE = re.compile(rf'(?i)"({_SENSITIVE_KEYS})"\s*:\s*"[^"]*"')
_SENSITIVE_KV_RE = re.compile(rf"(?i)\b({_SENSITIVE_KEYS})=([^&\s]+)")
SPACE_RE = re.compile(r"\s+")

_local = threading.local()


# --------------------------------------------------------------------- util
def _sha(text: str, length: int = 64) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:length]


def _should_skip_path(path: str) -> bool:
    from config.url_prefixes import get_secops_api_prefix

    p = path or "/"
    if p.startswith(SKIP_PREFIXES):
        return True
    api_prefix = "/" + get_secops_api_prefix()
    return p.startswith(api_prefix)


def _is_sensitive_route(path: str) -> bool:
    from config.url_prefixes import get_staff_portal_prefix

    p = path or "/"
    norm = p.rstrip("/") or "/"
    if norm in ("/login", "/register") or p.startswith(SENSITIVE_ROUTE_PREFIXES):
        return True
    staff_prefix = "/" + get_staff_portal_prefix()
    return p.startswith(f"{staff_prefix}admin/users/")


def mask_pii(text: str) -> str:
    """Samarkan NIK (16 digit), nomor telepon, email, dan field sensitif.

    Dilakukan **sebelum** apa pun disimpan, termasuk saat CAPTURE_PAYLOAD
    aktif — supaya tabel telemetri tidak pernah menjadi salinan PII/kredensial.
    """
    if not text:
        return ""
    text = _SENSITIVE_JSON_RE.sub(r'"\1": "[REDACTED]"', text)
    text = _SENSITIVE_KV_RE.sub(r"\1=[REDACTED]", text)
    text = EMAIL_RE.sub("[EMAIL]", text)
    text = NIK_RE.sub(r"\1********\2", text)
    text = PHONE_RE.sub(r"\1****\2", text)
    return text


def normalize(text: str) -> str:
    """Normalisasi untuk perbandingan/pencocokan pola.

    Urutan penting: decode dua kali (bypass double-encoding), NFKC (huruf
    fullwidth), lalu rapatkan spasi. Huruf **tidak** di-lowercase di sini agar
    payload asli tetap bisa dibaca manusia; pencocokan pola yang melakukan
    case-folding sendiri.
    """
    if not text:
        return ""
    value = unquote_plus(text)
    value = unquote_plus(value)
    value = unicodedata.normalize("NFKC", value).replace("\x00", "")
    return SPACE_RE.sub(" ", value).strip()


def _under_test() -> bool:
    """Deteksi kasar test runner: nama perintah mengandung 'test'."""
    if "pytest" in sys.modules:
        return True
    argv = " ".join(sys.argv[:3]).lower()
    return "test" in argv


class RequestTelemetryMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        cfg = getattr(settings, "SECOPS", {}) or {}

        self.enabled = bool(cfg.get("TELEMETRY_ENABLED", True))
        self.capture_payload = bool(cfg.get("CAPTURE_PAYLOAD", False))
        self.sample_get = float(cfg.get("SAMPLE_GET", 1.0))
        self.max_body = int(cfg.get("MAX_BODY_BYTES", MAX_BODY_BYTES))

        env = os.environ.get("SECOPS_TELEMETRY")
        if env is not None:
            self.enabled = env.strip() not in {"0", "false", "off", "no"}

        # Test suite: jangan menambah query/INSERT diam-diam.
        if _under_test() and not cfg.get("TELEMETRY_IN_TESTS", False):
            self.enabled = False

    # ------------------------------------------------------------------ API
    def __call__(self, request):
        if not self.enabled:
            return self.get_response(request)

        started = time.perf_counter()
        response = self.get_response(request)
        try:
            self._record(request, response, started)
        except Exception:  # pragma: no cover - telemetri tak boleh mematahkan request
            logger.exception("secops: gagal mencatat RequestEvent")
        return response

    # ------------------------------------------------------------- internal
    def _record(self, request, response, started: float) -> None:
        if getattr(_local, "busy", False):
            return
        if request.method in SKIP_METHODS:
            return
        path = request.path or "/"
        if _should_skip_path(path):
            return
        if request.method == "GET" and self.sample_get < 1.0 and random.random() > self.sample_get:
            return

        _local.busy = True
        try:
            from .models import RequestEvent

            raw_body_text = self._safe_body_text(request)
            sensitive_route = _is_sensitive_route(path)
            payload = self._payload(request, body_text=raw_body_text)
            digest = _sha(payload) if (payload and not sensitive_route) else ""
            body_digest = (
                _sha(raw_body_text) if (raw_body_text and not sensitive_route) else ""
            )
            snip = (
                mask_pii(normalize(payload))[:240]
                if (self.capture_payload and payload and not sensitive_route)
                else ""
            )

            # Matcher dijalankan DI SINI, pada payload yang sedang lewat —
            # bukan dari data tersimpan. Dengan begitu deteksi injeksi tetap
            # bekerja walau CAPTURE_PAYLOAD dimatikan: yang disimpan hanya
            # nama sinyalnya, bukan payload-nya.
            body_keys = self._body_keys(request, body_text=raw_body_text)
            # `None` = belum diperiksa (tidak ada payload / matcher gagal),
            # `[]` = sudah dipindai dan bersih. Dua hal ini berbeda dan tidak
            # boleh disamakan dengan daftar kosong (lihat secops/models.py).
            signals: list[str] | None = None
            if payload:
                try:
                    from .engine.matchers import scan

                    signals = scan(payload, list(request.GET.keys()) + body_keys)
                except Exception:  # pragma: no cover - matcher tak boleh memutus request
                    # Gagal memindai BUKAN berarti bersih: biarkan None.
                    logger.exception("secops: matcher gagal")
                    signals = None

            RequestEvent.objects.create(
                method=request.method[:8],
                path=path[:300],
                route=self._route(request),
                status=getattr(response, "status_code", 0),
                duration_ms=int((time.perf_counter() - started) * 1000),
                resp_bytes=len(getattr(response, "content", b"") or b"")
                if getattr(response, "streaming", False) is False else 0,
                content_length=self._content_length(request),
                query_keys=list(request.GET.keys())[:20],
                body_keys=body_keys[:20],
                payload_digest=digest,
                body_digest=body_digest,
                payload_snip=snip,
                signals=signals,
                user_id=getattr(getattr(request, "user", None), "pk", None),
                role=self._role(request),
                ip=self._client_ip(request),
                session_hash=_sha(self._session_key(request), 32),
                ua_hash=_sha(request.META.get("HTTP_USER_AGENT", ""), 32),
            )
        finally:
            _local.busy = False

    # --------------------------------------------------------------- detail
    @staticmethod
    def _route(request) -> str:
        match = getattr(request, "resolver_match", None)
        if not match:
            return ""
        name = match.view_name or ""
        return name[:200]

    @staticmethod
    def _content_length(request) -> int:
        try:
            return int(request.META.get("CONTENT_LENGTH") or 0)
        except (TypeError, ValueError):
            return 0

    def _body_available(self, request) -> bool:
        length = self._content_length(request)
        if length <= 0 or length > self.max_body:
            return False
        ctype = (request.META.get("CONTENT_TYPE") or "").lower()
        if "multipart/form-data" in ctype:
            return False
        return True

    def _safe_body_text(self, request) -> str:
        if not self._body_available(request):
            return ""
        try:
            return request.body.decode("utf-8", "replace")
        except Exception:  # pragma: no cover - stream sudah terbaca / body rusak
            return ""

    def _payload(self, request, *, body_text: str | None = None) -> str:
        parts = [request.META.get("QUERY_STRING", "")]
        if body_text is None:
            body_text = self._safe_body_text(request)
        if body_text:
            parts.append(body_text)
        return "&".join(part for part in parts if part)[:4 * 1024]

    def _body_keys(self, request, *, body_text: str | None = None) -> list[str]:
        if not self._body_available(request):
            return []
        ctype = (request.META.get("CONTENT_TYPE") or "").lower()
        try:
            if "json" in ctype:
                text = self._safe_body_text(request) if body_text is None else body_text
                if not text:
                    return []
                data = json.loads(text)
                return list(data.keys()) if isinstance(data, dict) else []
            return list(request.POST.keys())
        except Exception:  # pragma: no cover - body bukan JSON valid / stream tertutup
            return []

    @staticmethod
    def _client_ip(request):
        try:
            from accounts.ratelimit import client_ip

            return client_ip(request) or None
        except Exception:  # pragma: no cover
            return request.META.get("REMOTE_ADDR") or None

    @staticmethod
    def _session_key(request) -> str:
        session = getattr(request, "session", None)
        return getattr(session, "session_key", "") or ""

    @staticmethod
    def _role(request) -> str:
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return ""
        cached = getattr(user, "_secops_role", None)
        if cached is not None:
            return cached
        try:
            from accounts.roles import primary_role

            value = primary_role(user) or ""
        except Exception:  # pragma: no cover
            value = ""
        try:
            user._secops_role = value
        except Exception:  # pragma: no cover - user read-only
            pass
        return value
