"""Uji label pelaku pada temuan + label aksi pada umpan event.

Dua keluhan nyata yang dijaga di sini:
1. temuan menampilkan `user#299` (angka primer DB) — bukan username;
2. umpan event hanya berisi kode mesin tanpa kalimat aksi.
"""

from __future__ import annotations

import json
import unittest

try:
    from django.conf import settings

    HAS_DJANGO = bool(settings.configured)
except Exception:  # pragma: no cover
    HAS_DJANGO = False

if HAS_DJANGO:  # pragma: no branch
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group
    from django.test import RequestFactory, TestCase
    from accounts.roles import ensure_roles, ROLE_ADMIN
    from secops import api
    from secops.envelope import build
    from secops.registry import SourceRegistry
    from secops.sources.base import Source
else:  # pragma: no cover
    TestCase = object  # type: ignore[assignment,misc]


@unittest.skipUnless(HAS_DJANGO, "butuh Django")
class DetectionLabelTests(TestCase):
    def test_key_user_diresolusi_ke_username(self):
        U = get_user_model()
        u = U.objects.create_user(
            username="kasir_uji", email="kasir_uji@example.com", password="x" * 12
        )

        dets = api._annotate_detections([{"key": f"user#{u.pk}", "evidence": ["a", "b"]}])

        self.assertEqual(dets[0]["key_label"], "kasir_uji")
        self.assertEqual(dets[0]["key_kind"], "user")
        self.assertEqual(dets[0]["evidence_count"], 2)

    def test_key_ip_tampil_apa_adanya(self):
        dets = api._annotate_detections([{"key": "ip:198.51.100.77", "evidence": []}])
        self.assertEqual(dets[0]["key_label"], "198.51.100.77")
        self.assertEqual(dets[0]["key_kind"], "ip")
        self.assertEqual(dets[0]["evidence_count"], 0)

    def test_key_user_tak_dikenal_tetap_jujur(self):
        """User sudah dihapus -> kunci mentah + tanda "tak dikenal".

        Jangan menampilkan nama kosong (ambigu) dan jangan menebak.
        """
        dets = api._annotate_detections([{"key": "user#999999999"}])
        self.assertEqual(dets[0]["key_label"], "user#999999999 (tak dikenal)")

    def test_ip_telanjang_dikenali(self):
        """Rule ber-key "ip" menyimpan IP tanpa prefiks — dulu dianggap 'other'."""
        dets = api._annotate_detections([{"key": "198.51.100.77"}])
        self.assertEqual(dets[0]["key_kind"], "ip")
        self.assertEqual(dets[0]["key_label"], "198.51.100.77")

    def test_kunci_identifier_gabungan(self):
        dets = api._annotate_detections([{"key": "198.51.100.77|budi"}])
        self.assertEqual(dets[0]["key_kind"], "other")
        self.assertEqual(dets[0]["key_label"], "198.51.100.77|budi")

    def test_kunci_id_dikenali(self):
        dets = api._annotate_detections([{"key": "id:budi@example.com"}])
        self.assertEqual(dets[0]["key_kind"], "identifier")
        self.assertEqual(dets[0]["key_label"], "budi@example.com")

    def test_key_lain_dibiarkan(self):
        dets = api._annotate_detections([{"key": "LOGIN_FAILED"}])
        self.assertEqual(dets[0]["key_label"], "LOGIN_FAILED")
        self.assertEqual(dets[0]["key_kind"], "other")

    def test_daftar_kosong_aman(self):
        self.assertEqual(api._annotate_detections([]), [])


@unittest.skipUnless(HAS_DJANGO, "butuh Django")
class EventFeedLabelTests(TestCase):
    class _FakeSource(Source):
        kind = "audit"
        name = "fake"

        def fetch(self, *, since=None, until=None, limit=200):
            yield build(
                uid="db:1",
                kind="audit",
                ts=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
                event_type="LOGIN_FAILED",
                status="FAILURE",
            )

        def health(self):
            return {"source": "fake", "kind": "audit", "status": "ok"}

    def test_events_api_menyertakan_label_aksi(self):
        U = get_user_model()
        ensure_roles()
        admin = U.objects.create_user(
            username="uji_admin_label",
            email="uji_admin_label@example.com",
            password="x" * 12,
            is_staff=True,
        )
        admin.groups.add(Group.objects.get(name=ROLE_ADMIN))

        request = RequestFactory().get("/api/secops/events?kind=audit&limit=5")
        request.user = admin

        from unittest import mock

        with mock.patch.object(api, "build_registry", return_value=SourceRegistry([self._FakeSource()])):
            payload = json.loads(api.events(request).content)

        self.assertEqual(payload["count"], 1)
        event = payload["events"][0]
        self.assertEqual(event["label"], "Gagal login (kredensial salah)")
        # kode mentah tetap ada untuk filter/mesin
        self.assertEqual(event["event_type"], "LOGIN_FAILED")

    def test_non_admin_api_access_denied_logged(self):
        from accounts.models import SecurityEvent
        from accounts.roles import ROLE_CUSTOMER, assign_role

        U = get_user_model()
        ensure_roles()
        cust = U.objects.create_user(
            username="cust_api_denied",
            email="cust_api_denied@example.com",
            password="Cust!Pass2026_9a",
        )
        assign_role(cust, ROLE_CUSTOMER)
        self.client.force_login(cust)

        resp = self.client.get("/api/secops/summary")
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=cust,
                event_type=SecurityEvent.ACCESS_DENIED,
                status=SecurityEvent.STATUS_BLOCKED,
            ).exists()
        )

    def test_api_rejects_post_with_405(self):
        from accounts.roles import assign_role

        U = get_user_model()
        ensure_roles()
        admin = U.objects.create_user(
            username="admin_post_405",
            email="admin_post_405@example.com",
            password="Admin!Pass2026_9a",
        )
        assign_role(admin, ROLE_ADMIN)
        self.client.force_login(admin)

        for path in ("/api/secops/health", "/api/secops/events", "/api/secops/detections", "/api/secops/summary"):
            self.assertEqual(self.client.post(path).status_code, 405)

    def test_events_api_clamps_negative_and_zero_limit(self):
        from accounts.roles import assign_role

        U = get_user_model()
        ensure_roles()
        admin = U.objects.create_user(
            username="admin_limit_clamp",
            email="admin_limit_clamp@example.com",
            password="Admin!Pass2026_9a",
        )
        assign_role(admin, ROLE_ADMIN)
        self.client.force_login(admin)

        for q in ("?limit=-5", "?limit=0", "?limit=99999"):
            resp = self.client.get(f"/api/secops/events{q}")
            self.assertEqual(resp.status_code, 200)
