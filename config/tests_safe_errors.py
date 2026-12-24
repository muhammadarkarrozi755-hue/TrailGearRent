"""Test patch H-01 & H-02 (halaman error aman & backpressure koneksi DB).

H-01: exception apa pun -> halaman error aman; tidak ada bocoran settings,
      env, path absolut, atau traceback di body respons.
H-02: DB tak tersedia -> 503 + Retry-After (bukan 500); kelebihan beban
      serentak -> 503 + Retry-After (backpressure).
"""

import threading

from django.db.utils import InterfaceError, OperationalError
from django.http import Http404, HttpResponse
from django.test import Client, RequestFactory, SimpleTestCase, override_settings
from django.urls import path

from config.middleware import (
    ConcurrencyGuardMiddleware,
    SafeErrorMiddleware,
    _dev_close_connections,
)

SECRET_DB_DETAIL = (
    'connection to server at "127.0.0.1", port 5432 failed: '
    'FATAL: too many connections for role "tg_user"'
)


def _boom(request):
    raise RuntimeError("internal-secret-cannot-leak")


def _db_down(request):
    raise OperationalError(SECRET_DB_DETAIL)


def _db_interface_error(request):
    raise InterfaceError("connection already closed")


def _not_found(request):
    raise Http404("nope")


from config.urls import handler404, handler500, urlpatterns as _real_urlpatterns  # noqa: E402,F401

urlpatterns = [
    path("__boom__/", _boom),
    path("__dbdown__/", _db_down),
    path("__notfound__/", _not_found),
    *_real_urlpatterns,
]


class SafeErrorMiddlewareTests(SimpleTestCase):
    """SimpleTestCase: tidak butuh DB (memang menguji kondisi DB mati)."""

    def setUp(self):
        self.factory = RequestFactory()

    def test_unhandled_exception_returns_generic_500(self):
        with override_settings(SAFE_ERRORS_TESTING=True):
            mw = SafeErrorMiddleware(lambda req: _boom(req))
            resp = mw(self.factory.get("/apa-saja/"))
        body = resp.content.decode()
        self.assertEqual(resp.status_code, 500)
        self.assertIn("Terjadi gangguan pada server", body)
        for leak in (
            "Traceback",
            "RuntimeError",
            "internal-secret-cannot-leak",
            "tg_vm",
            "DB_PASSWORD",
            "/home/",
        ):
            self.assertNotIn(leak, body)
        self.assertEqual(resp["Cache-Control"], "no-store")
        self.assertTrue(resp.get("X-Error-Reference"))

    def test_db_operational_error_returns_503_with_retry_after(self):
        with override_settings(SAFE_ERRORS_TESTING=True):
            mw = SafeErrorMiddleware(lambda req: _db_down(req))
            resp = mw(self.factory.get("/login/"))
        body = resp.content.decode()
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp["Retry-After"], "30")
        self.assertIn("503", body)
        for leak in ("tg_user", "too many connections", "5432", "127.0.0.1"):
            self.assertNotIn(leak, body)

    def test_db_interface_error_returns_503_with_no_store(self):
        with override_settings(SAFE_ERRORS_TESTING=True):
            mw = SafeErrorMiddleware(lambda req: _db_interface_error(req))
            resp = mw(self.factory.get("/products/"))
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp["Retry-After"], "30")
        self.assertEqual(resp["Cache-Control"], "no-store")
        self.assertTrue(resp.get("X-Error-Reference"))
        self.assertNotIn(b"connection already closed", resp.content)

    def test_404_renders_safe_template(self):
        with override_settings(SAFE_ERRORS_TESTING=True):
            mw = SafeErrorMiddleware(lambda req: _not_found(req))
            resp = mw(self.factory.get("/tidak-ada/"))
        body = resp.content.decode()
        self.assertEqual(resp.status_code, 404)
        self.assertIn("404", body)
        for leak in ("Using the URLconf", "URLconf", "settings"):
            self.assertNotIn(leak, body)

    def test_tech_errors_flag_reraises_exception(self):
        with override_settings(SAFE_ERRORS_TESTING=False, TECH_ERRORS=True):
            mw = SafeErrorMiddleware(lambda req: _boom(req))
            with self.assertRaises(RuntimeError):
                mw(self.factory.get("/boom/"))

    def test_testing_flag_skips_dev_connection_close(self):
        with override_settings(TESTING=True, DEBUG=True):
            # Harus no-op tanpa error saat test suite berjalan.
            _dev_close_connections()


class SafeErrorIntegrationTests(SimpleTestCase):
    """Integrasi lewat URLconf nyata: middleware terpasang di rantai."""

    def test_middleware_active_for_real_view(self):
        client = Client(raise_request_exception=False)
        with override_settings(
            ROOT_URLCONF=__name__,
            SAFE_ERRORS_TESTING=True,
            DEBUG_PROPAGATE_EXCEPTIONS=True,
        ):
            resp = client.get("/__boom__/")
        self.assertEqual(resp.status_code, 500)
        self.assertNotIn(b"Traceback", resp.content)
        self.assertNotIn(b"tg_vm", resp.content)
        self.assertIn(b"Terjadi gangguan pada server", resp.content)

    def test_testing_exception_does_not_poison_next_client_request(self):
        client = Client()
        with override_settings(ROOT_URLCONF=__name__):
            with self.assertRaises(RuntimeError):
                client.get("/__boom__/")
            resp_next = client.get("/tidak-ada-sama-sekali/")
        self.assertEqual(resp_next.status_code, 404)

    def test_error_and_503_responses_include_security_and_csp_headers(self):
        client = Client(raise_request_exception=False)
        with override_settings(ROOT_URLCONF=__name__, ALLOWED_HOSTS=["testserver"], DEBUG=False):
            r500 = client.get("/__boom__/")
            r503 = client.get("/__dbdown__/")
        with override_settings(ROOT_URLCONF=__name__, ALLOWED_HOSTS=["testserver"], DEBUG=True):
            r404 = client.get("/tidak-ada-sama-sekali/")

        for resp in (r500, r503, r404):
            self.assertIn("Content-Security-Policy", resp.headers)
            self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
            self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(resp.headers.get("Referrer-Policy"), "same-origin")
            self.assertEqual(resp.headers.get("Cache-Control"), "no-store")
            self.assertTrue(resp.headers.get("X-Error-Reference"))
        self.assertEqual(r500.status_code, 500)
        self.assertEqual(r503.status_code, 503)
        self.assertEqual(r503.headers.get("Retry-After"), "30")
        self.assertEqual(r404.status_code, 404)

    def test_route_missing_returns_safe_404_not_debug(self):
        with override_settings(SAFE_ERRORS_TESTING=True):
            resp = self.client.get("/tidak-ada-sama-sekali/")
        self.assertEqual(resp.status_code, 404)
        self.assertNotIn(b"Using the URLconf", resp.content)

    def test_debug_404_page_replaced_by_safe_template(self):
        """Halaman teknis 404 versi DEBUG harus diganti template aman walau DEBUG=True."""
        client = Client(raise_request_exception=False)
        with override_settings(DEBUG=True, ROOT_URLCONF=__name__):
            resp = client.get("/tidak-ada-sama-sekali/")
        self.assertEqual(resp.status_code, 404)
        self.assertNotIn(b"NONE,NOARCHIVE", resp.content)
        self.assertNotIn(b"Using the URLconf", resp.content)


class ConcurrencyGuardTests(SimpleTestCase):
    """H-02: backpressure 503 + Retry-After saat slot habis."""

    def setUp(self):
        self.factory = RequestFactory()

    @override_settings(MAX_CONCURRENT_REQUESTS=1, MAX_CONCURRENT_REQUESTS_WAIT=0)
    def test_503_when_concurrent_overflow(self):
        gate = threading.Event()
        started = threading.Event()

        def blocking(req):
            started.set()
            gate.wait(timeout=2)
            return HttpResponse("ok")

        mw = ConcurrencyGuardMiddleware(blocking)

        def first():
            mw(self.factory.get("/lambat/"))

        t = threading.Thread(target=first)
        t.start()
        started.wait(timeout=2)
        resp = mw(self.factory.get("/kedua/"))
        gate.set()
        t.join(timeout=3)
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp["Retry-After"], "15")
        self.assertIn(b"503", resp.content)

    @override_settings(MAX_CONCURRENT_REQUESTS=1, MAX_CONCURRENT_REQUESTS_WAIT=0)
    def test_static_assets_bypass_guard(self):
        mw = ConcurrencyGuardMiddleware(lambda req: HttpResponse("static-ok"))
        for p in ("/static/css/a.css", "/media/x.jpg"):
            self.assertEqual(mw(self.factory.get(p)).status_code, 200)

    def test_slots_released_after_response(self):
        mw = ConcurrencyGuardMiddleware(lambda req: HttpResponse("ok"))
        for _ in range(30):
            self.assertEqual(mw(self.factory.get("/x/")).status_code, 200)

    @override_settings(MAX_CONCURRENT_REQUESTS=1, MAX_CONCURRENT_REQUESTS_WAIT=0)
    def test_slot_released_even_on_exception(self):
        def failing(req):
            raise RuntimeError("x")

        mw = ConcurrencyGuardMiddleware(failing)
        for _ in range(5):
            with self.assertRaises(RuntimeError):
                mw(self.factory.get("/err/"))
        mw2 = ConcurrencyGuardMiddleware(lambda req: HttpResponse("ok"))
        self.assertEqual(mw2(self.factory.get("/x/")).status_code, 200)
