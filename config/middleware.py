"""Middleware ketahanan layanan (patch H-01 & H-02).

Dua middleware di file ini menutup dua celah ketahanan operasional:

H-01 — SafeErrorMiddleware
    Halaman error teknis Django (technical 500/404) membocorkan settings
    lengkap, env, path absolut, dan cuplikan kode sumber. Middleware ini
    menangkap exception di rantai paling luar sehingga halaman teknis tidak
    pernah dirender — pengunjung hanya melihat template aman
    (400.html / 403.html / 404.html / 500.html / 503.html) + kode referensi.
    Traceback lengkap tetap dicatat melalui logger ``django.request``.

H-02 — ConcurrencyGuardMiddleware
    Beban burst membuat jumlah koneksi PostgreSQL melebihi batas peran
    (``too many connections``) sehingga seluruh halaman ikut 500. Guard ini
    membatasi jumlah request non-aset yang berjalan serentak per worker dan
    mengembalikan 503 + Retry-After sebagai backpressure.
"""

from __future__ import annotations

import logging
import sys
import threading
import time
import uuid

from django.conf import settings
from django.core.exceptions import PermissionDenied, SuspiciousOperation
from django.middleware.common import CommonMiddleware
from django.core.signals import (
    got_request_exception,
    request_finished,
    request_started,
)
from django.db import close_old_connections as _django_close_old_connections
from django.db import connections as _connections
from django.db.utils import InterfaceError, OperationalError
from django.http import Http404, HttpResponse
from django.template import loader

logger = logging.getLogger("django.request")

#: Ukuran potongan pesan error DB yang boleh masuk log (tanpa parameter).
_DB_ERR_LOG_MAX = 400


def _error_ref() -> str:
    return uuid.uuid4().hex[:8].upper()


def _record_last_exception(sender, request=None, **kwargs):
    if request is not None:
        exc = sys.exc_info()[1]
        if exc is not None:
            request._tg_last_exc = exc


got_request_exception.connect(
    _record_last_exception,
    dispatch_uid="config.middleware.record_last_exception",
)


class SafeErrorMiddleware:
    """Ubah setiap exception menjadi halaman error generik yang aman."""

    _DEBUG_MARKERS = (
        b"NONE,NOARCHIVE",
        b"You're seeing this error because you have <code>DEBUG = True</code>",
    )

    def __init__(self, get_response):
        self.get_response = get_response
        self.retry_after = getattr(settings, "DB_RETRY_AFTER_SECONDS", 30)

    def _should_reraise(self):
        """Dibaca saat exception terjadi agar override_settings di test bekerja."""
        if getattr(settings, "TECH_ERRORS", False):
            return True
        return getattr(settings, "TESTING", False) and not getattr(
            settings, "SAFE_ERRORS_TESTING", False
        )

    def __call__(self, request):
        try:
            response = self.get_response(request)
        except Http404:
            return self._page(request, "404.html", status=404, ref=_error_ref())
        except PermissionDenied:
            return self._page(request, "403.html", status=403, ref=_error_ref())
        except SuspiciousOperation as exc:
            ref = _error_ref()
            logger.warning(
                "SUSPICIOUS ref=%s path=%s %s",
                ref,
                request.path,
                type(exc).__name__,
            )
            return self._page(request, "400.html", status=400, ref=ref)
        except (OperationalError, InterfaceError) as exc:
            ref = _error_ref()
            logger.error(
                "DB_UNAVAILABLE ref=%s path=%s %s",
                ref,
                request.path,
                self._db_message(exc),
            )
            response = self._page(request, "503.html", status=503, ref=ref)
            response["Retry-After"] = str(self.retry_after)
            return response
        except Exception:
            ref = _error_ref()
            logger.error(
                "UNHANDLED ref=%s path=%s method=%s",
                ref,
                request.path,
                request.method,
                exc_info=True,
            )
            if self._should_reraise():
                raise
            return self._page(request, "500.html", status=500, ref=ref)

        return self._sanitize(request, response)

    def _sanitize(self, request, response):
        """Ganti halaman teknis DEBUG yang dirender Django sebelum middleware."""
        if not getattr(settings, "DEBUG", False) or getattr(
            settings, "TECH_ERRORS", False
        ):
            return response
        if response.status_code not in (400, 403, 404, 500):
            return response
        try:
            body = response.content
        except Exception:
            return response
        if not any(marker in body for marker in self._DEBUG_MARKERS):
            return response

        ref = _error_ref()
        exc = getattr(request, "_tg_last_exc", None)
        if response.status_code == 500 and isinstance(
            exc, (OperationalError, InterfaceError)
        ):
            logger.error(
                "DB_UNAVAILABLE ref=%s path=%s %s",
                ref,
                request.path,
                self._db_message(exc),
            )
            sanitized = self._page(request, "503.html", status=503, ref=ref)
            sanitized["Retry-After"] = str(self.retry_after)
            return sanitized

        logger.warning(
            "DEBUG_PAGE_BLOCKED ref=%s status=%s path=%s",
            ref,
            response.status_code,
            request.path,
        )
        template = {
            400: "400.html",
            403: "403.html",
            404: "404.html",
        }.get(response.status_code, "500.html")
        return self._page(request, template, status=response.status_code, ref=ref)

    @staticmethod
    def _db_message(exc: Exception) -> str:
        text = f"{type(exc).__name__}: {exc}"
        return text[:_DB_ERR_LOG_MAX]

    def _page(self, request, template, *, status, ref=None):
        """Render template error dengan context statis (tanpa query DB)."""
        try:
            html = loader.render_to_string(template, {"error_ref": ref})
        except Exception:
            return HttpResponse(
                "Service unavailable", status=status, content_type="text/plain"
            )
        response = HttpResponse(html, status=status)
        response["Cache-Control"] = "no-store"
        if ref:
            response["X-Error-Reference"] = ref
        return response


class ConcurrencyGuardMiddleware:
    """Batasi request non-aset serentak per worker (backpressure 503)."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.limit = max(1, getattr(settings, "MAX_CONCURRENT_REQUESTS", 16))
        self.wait_seconds = float(
            getattr(settings, "MAX_CONCURRENT_REQUESTS_WAIT", 2.0)
        )
        self.retry_after = getattr(settings, "RETRY_AFTER_SECONDS", 15)
        self._slots = threading.BoundedSemaphore(self.limit)
        self._rejects = 0
        self._lock = threading.Lock()

    def __call__(self, request):
        if request.method in ("GET", "HEAD") and request.path.startswith(
            ("/static/", "/media/", "/favicon.ico")
        ):
            return self.get_response(request)

        if not self._slots.acquire(timeout=self.wait_seconds):
            with self._lock:
                self._rejects += 1
            logger.warning(
                "CONCURRENCY_LIMIT path=%s rejects=%d limit=%d",
                request.path,
                self._rejects,
                self.limit,
            )
            return self._reject()

        started = time.monotonic()
        try:
            return self.get_response(request)
        finally:
            self._slots.release()
            elapsed = time.monotonic() - started
            if elapsed > 10:
                logger.warning(
                    "SLOW_REQUEST path=%s duration=%.1fs", request.path, elapsed
                )

    def _reject(self):
        try:
            html = loader.render_to_string("503.html", {})
            return HttpResponse(
                html,
                status=503,
                content_type="text/html; charset=utf-8",
                headers={
                    "Retry-After": str(self.retry_after),
                    "Cache-Control": "no-store",
                },
            )
        except Exception:
            return HttpResponse(
                "Service temporarily unavailable",
                status=503,
                content_type="text/plain",
                headers={"Retry-After": str(self.retry_after)},
            )


def _guarded_close_old_connections(**kwargs):
    """Tutup koneksi usang; error DB dicatat, bukan dilempar ke request."""
    try:
        _django_close_old_connections(**kwargs)
    except (OperationalError, InterfaceError) as exc:
        logger.warning("DB_CLEANUP_FAILED %s", type(exc).__name__)
        for conn in _connections.all(initialized_only=True):
            try:
                conn.close()
            except Exception:  # pragma: no cover - best effort
                pass


if getattr(settings, "DB_CLEANUP_GUARD", True) and not getattr(
    settings, "TESTING", False
):
    request_started.disconnect(_django_close_old_connections)
    request_finished.disconnect(_django_close_old_connections)
    request_started.connect(
        _guarded_close_old_connections,
        dispatch_uid="config.middleware.guarded_close_old_connections",
    )
    request_finished.connect(
        _guarded_close_old_connections,
        dispatch_uid="config.middleware.guarded_close_old_connections",
    )


def _dev_close_connections(**kwargs):
    """Development: tutup koneksi DB di akhir setiap request."""
    if getattr(settings, "TESTING", False):
        return
    if not getattr(settings, "DEBUG", False):
        return
    for conn in _connections.all(initialized_only=True):
        try:
            if not conn.in_atomic_block:
                conn.close()
        except Exception:  # pragma: no cover - best effort
            pass


if getattr(settings, "DB_DEV_EAGER_CLOSE", True):
    request_finished.connect(
        _dev_close_connections,
        dispatch_uid="config.middleware.dev_close_connections",
    )


class StealthCommonMiddleware(CommonMiddleware):
    """Cegah APPEND_SLASH membalas 301/500 pada probe path staf/SecOps tanpa slash."""

    def should_redirect_with_slash(self, request):
        from config.url_prefixes import (
            is_legacy_staff_or_secops_path,
            is_staff_or_secops_path,
        )

        path = getattr(request, "path_info", "") or getattr(request, "path", "")
        if is_staff_or_secops_path(path) or is_legacy_staff_or_secops_path(path):
            return False
        return super().should_redirect_with_slash(request)
