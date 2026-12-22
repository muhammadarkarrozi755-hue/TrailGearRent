"""Middleware ketahanan layanan (patch H-01 & H-02 pentest 2026-12-22).

Dua middleware di file ini menutup dua temuan laporan pentest:

H-01 — SafeErrorMiddleware
    Halaman error teknis Django (technical 500/404) membocorakan settings
    lengkap, env, path absolut, dan cuplikan kode sumber. Middleware ini
    menangkap exception DI TENGAH rantai respons sehingga halaman teknis
    tidak pernah dirender — pengunjung hanya melihat template aman
    (404.html / 500.html / 503.html) + kode referensi untuk insiden.
    Traceback lengkap tetap tersedia bagi developer lewat logger
    ``django.request`` (console + logs/security.log).

    CATATAN PENTING: Django mengubah exception menjadi halaman teknis DEBUG
    sebelum exception sampai ke middleware (technical_500_response). Karena
    itu settings.py juga menyetel DEBUG_PROPAGATE_EXCEPTIONS=True supaya
    exception benar-benar mencapai middleware ini.

H-02 — ConcurrencyGuardMiddleware
    Beban burst (mis. scan otomatis) membuat jumlah koneksi PostgreSQL
    melebihi batas peran (`too many connections for role "tg_user"`)
    sehingga SELURUH halaman ikut 500. Guard ini membatasi jumlah request
    non-aset yang berjalan serentak dalam satu worker. Kelebihannya ditolak
    dengan 503 + Retry-After — backpressure yang jujur, bukan 500 liar.

Keduanya sengaja TIDAK memakai mekanisme exception-reporting Django agar
tidak bisa dilewati oleh konfigurasi DEBUG yang keliru.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid

from django.conf import settings
from django.core.exceptions import PermissionDenied, SuspiciousOperation
from django.db.utils import InterfaceError, OperationalError
from django.http import Http404, HttpResponse
from django.template import loader

logger = logging.getLogger("django.request")

#: Ukuran potongan pesan error DB yang boleh masuk log (tanpa parameter).
_DB_ERR_LOG_MAX = 400


def _error_ref() -> str:
    return uuid.uuid4().hex[:8].upper()


class SafeErrorMiddleware:
    """Ubah setiap exception menjadi halaman error generik yang aman.

    Aturan:
    * ``Http404``  -> template ``404.html``, status 404.
    * ``OperationalError``/``InterfaceError`` (DB tidak tersedia, pool
      habis) -> template ``503.html`` + ``Retry-After`` (layanan sibuk,
      coba lagi) — bukan 500 yang menyesatkan.
    * Exception lain -> template ``500.html`` dengan kode referensi.
    * Traceback penuh SELALU masuk log dengan kode referensi yang sama.
    * ``settings.TECH_ERRORS=True`` mengembalikan perilaku lama
      (exception diteruskan ke handler Django -> halaman teknis).
      Penyimpangan ini hanya untuk sesi debugging lokal.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.retry_after = getattr(settings, "DB_RETRY_AFTER_SECONDS", 30)

    def _should_reraise(self):
        """Dibaca saat exception terjadi, bukan saat __init__.

        Saat test suite berjalan exception HARUS tetap terlempar supaya
        kegagalan test tidak tertelan diam-diam; test middleware halaman
        error meng-override SAFE_ERRORS_TESTING=True. Membaca settings di
        __init__ membuat override tidak berpengaruh karena middleware chain
        dibangun sekali di awal.
        """
        if getattr(settings, "TECH_ERRORS", False):
            return True
        return getattr(settings, "TESTING", False) and not getattr(
            settings, "SAFE_ERRORS_TESTING", False
        )

    def __call__(self, request):
        try:
            response = self.get_response(request)
        except Http404:
            return self._page(request, "404.html", status=404)
        except PermissionDenied:
            return self._page(request, "403.html", status=403)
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
            # CATATAN: jangan set "Connection: close" — header hop-by-hop
            # dilarang WSGI (wsgiref assertion / gunicorn menolak), dan
            # respons 503 akan berubah jadi 500 karenanya.
            return response
        except Exception:
            ref = _error_ref()
            # logger.exception menuliskan traceback penuh — untuk developer,
            # bukan untuk pengunjung.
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

    #: Penanda khas halaman teknis Django (tidak ada di template proyek).
    _DEBUG_MARKERS = (b'NONE,NOARCHIVE', b"You're seeing this error because you have <code>DEBUG = True</code>")

    def _sanitize(self, request, response):
        """Ganti halaman teknis DEBUG yang dibuat Django SEBELUM middleware.

        Django menangani Http404/SuspiciousOperation di
        ``response_for_exception`` dan, saat DEBUG=True, langsung merender
        halaman teknis (technical_404/technical_500) sebagai *respons* —
        bukan exception. Jadi middleware ini tidak pernah melihatnya.
        Halaman itu memuat semua pola URL, settings, dan path absolut
        (persis temuan H-01), karena itu respons tersebut diganti di sini.

        Biaya nol untuk produksi: seluruh blok hanya jalan saat DEBUG=True
        dan hanya untuk status 4xx/5xx.
        """
        if not getattr(settings, "DEBUG", False):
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
        """Pesan DB dipotong dan parameter dibuang — pesan psycopg bisa
        memuat SQL/parameter yang tidak boleh masuk log operasional."""
        text = f"{type(exc).__name__}: {exc}"
        return text[:_DB_ERR_LOG_MAX]

    def _page(self, request, template, *, status, ref=None):
        """Render template error dengan Context biasa — BUKAN RequestContext.

        Alasannya: context processor (cart_summary, nav_categories) ikut
        memakai DB. Saat DB down, RequestContext membuat halaman error ikut
        meledak — persis kondisi yang harus tetap aman. Template error
        (404/500/503) memang berdiri sendiri tanpa extends base.html.
        """
        try:
            html = loader.render_to_string(template, {"error_ref": ref})
        except Exception:
            # Template error tidak boleh jadi sumber error baru.
            return HttpResponse(
                "Service unavailable", status=status, content_type="text/plain"
            )
        response = HttpResponse(html, status=status)
        # Halaman gangguan tidak boleh menempel di cache bersama.
        response["Cache-Control"] = "no-store"
        if ref:
            response["X-Error-Reference"] = ref
        return response


class ConcurrencyGuardMiddleware:
    """Batasi request serentak per worker (backpressure, bukan collapse).

    Setiap slot yang menunggu lebih dari ``MAX_CONCURRENT_REQUESTS_WAIT``
    detik ditolak dengan 503 + Retry-After. Batas ini juga membatasi
    jumlah koneksi DB per worker (1 koneksi aktif per request), sehingga
    burst besar tidak lagi menghabiskan batas koneksi PostgreSQL.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.limit = max(1, getattr(settings, "MAX_CONCURRENT_REQUESTS", 16))
        self.wait_seconds = float(
            getattr(settings, "MAX_CONCURRENT_REQUESTS_WAIT", 2.0)
        )
        self.retry_after = getattr(settings, "RETRY_AFTER_SECONDS", 15)
        # BoundedSemaphore dipilih agar bug release() ganda langsung meledak
        # di pengujian, bukan diam-diam melewati batas.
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
            response = self._reject(request)
            return response

        started = time.monotonic()
        try:
            return self.get_response(request)
        finally:
            self._slots.release()
            # Durasi ekstrem dicatat: sinyal dini query lambat / jam pasir.
            elapsed = time.monotonic() - started
            if elapsed > 10:
                logger.warning(
                    "SLOW_REQUEST path=%s duration=%.1fs", request.path, elapsed
                )

    def _reject(self, request):
        try:
            html = loader.render_to_string("503.html", {})
            return HttpResponse(
                html,
                status=503,
                content_type="text/html; charset=utf-8",
                headers={"Retry-After": str(self.retry_after), "Cache-Control": "no-store"},
            )
        except Exception:
            return HttpResponse(
                "Service temporarily unavailable",
                status=503,
                content_type="text/plain",
                headers={"Retry-After": str(self.retry_after)},
            )


# ---------------------------------------------------------------------------
# PATCH H-01/H-02 (lanjutan) — cleanup koneksi DB tidak boleh meledak
# ---------------------------------------------------------------------------
# Django memanggil close_old_connections() lewat sinyal request_started /
# request_finished, DI LUAR rantai middleware. Saat DB mati, ping health-check
# di dalamnya melempar OperationalError yang tidak bisa ditangkap middleware:
# di runserver exception itu mematikan proses, di Gunicorn jadi 500 tanpa
# halaman aman. Karena itu receiver-nya diganti versi yang menelan error DB.
#
# Dipasang saat import karena handler sinyal harus siap sebelum request
# pertama (config bukan installed app, jadi tidak ada AppConfig.ready()).

from django.core.signals import request_finished, request_started  # noqa: E402
from django.db import close_old_connections as _django_close_old_connections  # noqa: E402
from django.db import connections as _connections  # noqa: E402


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


if getattr(settings, "DB_CLEANUP_GUARD", True) and not getattr(settings, "TESTING", False):
    # Ganti receiver bawaan Django (django/db/__init__.py) dengan versi yang
    # tidak meledak ketika pembersihan koneksi gagal — mis. PostgreSQL menolak
    # koneksi baru ("too many connections", H-02) atau koneksi sudah mati.
    #
    # Blok ini SENGAJA dilewati saat test suite berjalan (settings.TESTING):
    # django.test.client mematikan receiver bawaan Django dengan REFERENSI
    # FUNGSI (client.py baris 124-136, 175-177, 206-208) sebelum memancarkan
    # request_started/request_finished palsu, sehingga koneksi di dalam
    # transaksi TestCase tidak ditutup. Receiver pengganti kita terdaftar
    # dengan dispatch_uid, jadi disconnect(referensi) itu tidak menyentuhnya;
    # akibatnya close_if_unusable_or_obsolete() melihat autocommit=False di
    # dalam blok atomic dan menutup koneksi -> seluruh test berikutnya gagal
    # "the connection is closed".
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
    """Development: tutup koneksi DB di akhir setiap request.

    runserver melayani tiap koneksi di thread baru; dengan CONN_MAX_AGE=60
    koneksi PostgreSQL menumpuk selama 60 detik dan burst ringan sudah
    memenuhi batas per role ("too many connections for role tg_user" —
    sumber H-02). Menutup di akhir request menghilangkan tumpukan itu.

    Dilewati saat test suite berjalan: TestCase membungkus test dalam blok
    transaksi, dan menutup koneksi di tengahnya membuat seluruh test
    berikutnya gagal "the connection is closed".
    """
    if getattr(settings, "TESTING", False):
        return
    if getattr(settings, "DJANGO_ENV", "development") == "production":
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
