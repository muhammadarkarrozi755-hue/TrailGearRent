"""Uji telemetri HTTP (F3): middleware, masking, dan sumber data.

Butuh Django (ORM). Jalankan lewat:
    .venv/bin/python manage.py test secops.tests.test_request_events
"""

from __future__ import annotations

import unittest
import uuid

def _django_ready() -> bool:
    """True hanya bila Django terpasang DAN settings sudah dikonfigurasi.

    Tanpa pemeriksaan `settings.configured`, menjalankan tes ini lewat
    `python -m unittest` (tanpa DJANGO_SETTINGS_MODULE) akan gagal di
    `setUpClass`, bukan dilewati dengan rapi.
    """
    try:
        from django.conf import settings

        return bool(settings.configured)
    except Exception:
        return False


HAS_DJANGO = _django_ready()

if HAS_DJANGO:  # pragma: no branch
    from django.http import HttpResponse
    from django.test import RequestFactory, TestCase
else:  # pragma: no cover - jalur tanpa Django
    TestCase = object  # type: ignore[assignment,misc]
    RequestFactory = None  # type: ignore[assignment]
    HttpResponse = None  # type: ignore[assignment]


def _middleware():
    """Middleware dengan telemetri dipaksa aktif (di test ia dimatikan)."""
    from secops.middleware import RequestTelemetryMiddleware

    mw = RequestTelemetryMiddleware(lambda request: HttpResponse("ok", status=200))
    mw.enabled = True
    return mw


@unittest.skipUnless(HAS_DJANGO, "butuh Django")
class MaskingTests(TestCase):
    def test_nik_disamarkan(self):
        from secops.middleware import mask_pii

        self.assertEqual(mask_pii("nik=3301123456789012"), "nik=3301********9012")

    def test_telepon_disamarkan(self):
        from secops.middleware import mask_pii

        masked = mask_pii("phone=081234567890")
        self.assertNotIn("081234567890", masked)
        self.assertTrue(masked.startswith("phone=0812"))

    def test_normalisasi_decode_ganda(self):
        from secops.middleware import normalize

        self.assertEqual(normalize("%253Cscript%253E"), "<script>")

    def test_normalisasi_nfkc_dan_spasi(self):
        from secops.middleware import normalize

        self.assertEqual(normalize("ＳＥＬＥＣＴ   1"), "SELECT 1")


@unittest.skipUnless(HAS_DJANGO, "butuh Django")
class MiddlewareTests(TestCase):
    def setUp(self):
        from secops.models import RequestEvent

        self.model = RequestEvent
        self.model.objects.all().delete()

    def _request(self, path="/orders/1/", data=None, method="get", **extra):
        factory = RequestFactory()
        request = getattr(factory, method)(path, data=data or {}, **extra)
        request.user = None
        request.session = type("S", (), {"session_key": "abc123"})()

        class _Match:
            view_name = "rentals:order_detail"

        request.resolver_match = _Match()
        return request

    def test_request_tercatat(self):
        response = _middleware()(self._request("/orders/1/?q=abc"))
        self.assertEqual(response.status_code, 200)
        row = self.model.objects.get()
        self.assertEqual(row.method, "GET")
        self.assertEqual(row.path, "/orders/1/")
        self.assertEqual(row.status, 200)
        self.assertEqual(row.query_keys, ["q"])
        self.assertEqual(row.route, "rentals:order_detail")
        self.assertTrue(row.payload_digest)

    def test_payload_tidak_disimpan_secara_default(self):
        _middleware()(self._request("/orders/1/?nik=3301123456789012"))
        row = self.model.objects.get()
        self.assertEqual(row.payload_snip, "")

    def test_payload_disimpan_bila_diaktifkan_dan_tetap_disanitasi(self):
        mw = _middleware()
        mw.capture_payload = True
        mw(self._request("/orders/1/?nik=3301123456789012"))
        row = self.model.objects.get()
        self.assertIn("3301********9012", row.payload_snip)
        self.assertNotIn("3301123456789012", row.payload_snip)

    def test_capture_payload_redacts_secrets_emails_plus62_and_spaced_nik_and_skips_auth_routes(self):
        mw = _middleware()
        mw.capture_payload = True
        mw(
            self._request(
                "/orders/1/?password=SuperSecret123&email=user@example.com&phone=%2B6281234567890&nik=3301%201234%205678%209012"
            )
        )
        row = self.model.objects.order_by("-id").first()
        for sensitive in ("SuperSecret123", "user@example.com", "6281234567890", "1234 5678"):
            self.assertNotIn(sensitive, row.payload_snip)

        mw(self._request("/login/", method="post", data={"username": "u1", "password": "MyLoginPass!9"}))
        auth_row = self.model.objects.order_by("-id").first()
        self.assertEqual(auth_row.payload_snip, "")

    def test_body_available_rejects_negative_len_case_insensitive_multipart_and_survives_raw_post_error(self):
        from django.http.request import RawPostDataException
        from unittest import mock

        mw = _middleware()
        req_neg = self._request("/orders/1/", method="post")
        req_neg.META["CONTENT_LENGTH"] = "-1"
        self.assertFalse(mw._body_available(req_neg))

        req_mp = self._request("/orders/1/", method="post")
        req_mp.META["CONTENT_LENGTH"] = "50"
        req_mp.META["CONTENT_TYPE"] = "Multipart/Form-Data; boundary=abc"
        self.assertFalse(mw._body_available(req_mp))

        req_raw_err = self._request("/orders/1/", method="post")
        req_raw_err.META["CONTENT_LENGTH"] = "20"
        req_raw_err.META["CONTENT_TYPE"] = "application/json"
        with mock.patch.object(type(req_raw_err), "body", new_callable=mock.PropertyMock, side_effect=RawPostDataException("consumed")):
            resp = mw(req_raw_err)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.model.objects.filter(path="/orders/1/").count(), 1)

    def test_static_dilewati(self):
        _middleware()(self._request("/static/css/x.css"))
        self.assertEqual(self.model.objects.count(), 0)

    def test_options_dilewati(self):
        _middleware()(self._request("/orders/1/", method="options"))
        self.assertEqual(self.model.objects.count(), 0)

    def test_body_besar_tidak_dibaca(self):
        request = self._request("/upload/", method="post", data={"x": "a" * 5000})
        request.META["CONTENT_LENGTH"] = "5000"
        _middleware()(request)
        row = self.model.objects.get()
        self.assertEqual(row.body_keys, [])
        self.assertEqual(row.body_digest, "")

    def test_request_tanpa_payload_ditandai_belum_diperiksa(self):
        """Tanpa payload -> signals None (belum diperiksa), bukan [] (bersih)."""
        _middleware()(self._request("/orders/1/"))
        row = self.model.objects.get()
        self.assertIsNone(row.signals)

    def test_payload_bersih_ditandai_diperiksa(self):
        _middleware()(self._request("/orders/1/?q=abc"))
        row = self.model.objects.get()
        self.assertEqual(row.signals, [])

    def test_payload_mencurigakan_mengisi_signals(self):
        _middleware()(self._request("/orders/1/?q=1%20UNION%20SELECT%20null"))
        row = self.model.objects.get()
        self.assertTrue(row.signals)
        self.assertIn("sqli_strong", row.signals)

    def test_pola_lemah_sendiri_bukan_temuan(self):
        """`' OR 1=1--` hanya pola lemah: butuh sinyal kedua (lihat matchers).

        Penting agar console tidak menuduh pencarian biasa seperti
        "black or white" sebagai SQL injection.
        """
        _middleware()(self._request("/orders/1/?q=%27%20OR%201%3D1--"))
        row = self.model.objects.get()
        self.assertEqual(row.signals, [])

    def test_kegagalan_sumber_tidak_mematahkan_request(self):
        from unittest import mock

        with mock.patch("secops.models.RequestEvent.objects.create", side_effect=RuntimeError("db down")):
            response = _middleware()(self._request("/orders/2/"))
        self.assertEqual(response.status_code, 200)


@unittest.skipUnless(HAS_DJANGO, "butuh Django")
class HttpSourceTests(TestCase):
    def test_pemetaan_status_ke_tipe_event(self):
        from secops.models import RequestEvent
        from secops.sources.http_events import HttpEventsSource

        RequestEvent.objects.create(
            method="GET", path="/x/", status=403, duration_ms=5,
            request_id=uuid.uuid4(),
        )
        source = HttpEventsSource()
        events = list(source.fetch(limit=10))
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].event_type, "HTTP_4XX")
        self.assertEqual(events[0].kind, "http")
        self.assertEqual(events[0].target["path"], "/x/")

    def test_signals_null_berarti_belum_diperiksa(self):
        """Baris tanpa hasil pindai harus tetap `None`, BUKAN `[]`.

        `[]` berarti "sudah dipindai dan bersih"; menyamakan keduanya membuat
        request yang tak pernah diperiksa tampak aman di console.
        """
        from secops.models import RequestEvent
        from secops.sources.http_events import HttpEventsSource

        RequestEvent.objects.create(method="POST", path="/y/", status=200, request_id=uuid.uuid4())
        event = list(HttpEventsSource().fetch(limit=1))[0]
        self.assertIsNone(event.attrs["signals"])

    def test_signals_kosong_berarti_sudah_diperiksa_dan_bersih(self):
        from secops.models import RequestEvent
        from secops.sources.http_events import HttpEventsSource

        RequestEvent.objects.create(
            method="POST", path="/y/", status=200, request_id=uuid.uuid4(), signals=[]
        )
        event = list(HttpEventsSource().fetch(limit=1))[0]
        self.assertEqual(event.attrs["signals"], [])

    def test_signals_terisi_diteruskan(self):
        from secops.models import RequestEvent
        from secops.sources.http_events import HttpEventsSource

        RequestEvent.objects.create(
            method="POST", path="/y/", status=200, request_id=uuid.uuid4(),
            signals=["sqli_strong"],
        )
        event = list(HttpEventsSource().fetch(limit=1))[0]
        self.assertEqual(event.attrs["signals"], ["sqli_strong"])

    def test_health_melaporkan_jumlah_baris(self):
        from secops.models import RequestEvent
        from secops.sources.http_events import HttpEventsSource

        RequestEvent.objects.create(method="GET", path="/z/", status=200, request_id=uuid.uuid4())
        health = HttpEventsSource().health()
        self.assertEqual(health["status"], "ok")
        self.assertGreaterEqual(health["rows_total"], 1)
