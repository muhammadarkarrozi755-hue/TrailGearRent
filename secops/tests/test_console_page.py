"""Uji halaman console: kejujuran status telemetri HTTP (F3).

Latar belakang: panel "Sumber Data" lama menulis `belum aktif (F3)` secara
hardcode — jadi saat telemetri justru hidup, console berbohong. Status kini
dihitung dari `/api/secops/health` (`availability.http`) oleh `console.js`;
template hanya menyediakan wadah `#http-status`. Test di sini menjaga agar
label basi tidak pernah kembali.
"""

from __future__ import annotations

import unittest
from pathlib import Path

try:
    from django.conf import settings

    HAS_DJANGO = bool(settings.configured)
except Exception:  # pragma: no cover
    HAS_DJANGO = False

if HAS_DJANGO:  # pragma: no branch
    from django.contrib.auth import get_user_model
    from django.test import TestCase

    from accounts.roles import ROLE_ADMIN, ROLE_CUSTOMER, assign_role, ensure_roles
else:  # pragma: no cover
    TestCase = object  # type: ignore[assignment,misc]

TEMPLATE = (
    Path(__file__).resolve().parent.parent / "templates" / "secops" / "console.html"
)
CONSOLE_JS = (
    Path(__file__).resolve().parent.parent / "static" / "secops" / "console.js"
)


@unittest.skipUnless(HAS_DJANGO, "butuh Django")
class ConsoleTemplateTests(unittest.TestCase):
    def test_tidak_ada_label_basi_hardcode(self):
        """Panel telemetri tidak boleh menampilkan status hardcode lama."""
        html = TEMPLATE.read_text(encoding="utf-8")
        self.assertNotIn("belum aktif (F3)", html)

    def test_ada_wadah_status_yang_diisi_javascript(self):
        """Template harus punya `#http-status` untuk diisi renderHealth()."""
        html = TEMPLATE.read_text(encoding="utf-8")
        self.assertIn('id="http-status"', html)


    def test_tidak_ada_inline_script_eksekusi(self):
        html = TEMPLATE.read_text(encoding="utf-8")
        # Hanya tag <script> dengan src= atau type="application/json" (json_script) yang diizinkan CSP strict.
        import re

        for attrs, body in re.findall(r"<script\b([^>]*)>(.*?)</script>", html, flags=re.S | re.I):
            self.assertTrue(
                "src=" in attrs or 'type="application/json"' in attrs,
                msg=f"Inline executable <script> ditemukan: {attrs!r}",
            )

    def test_console_js_escapes_untrusted_html(self):
        js = CONSOLE_JS.read_text(encoding="utf-8")
        self.assertIn("function escapeHtml", js)
        for token in (
            "escapeHtml(String(event.message)",
            "escapeHtml(det.detail",
            "escapeHtml(who)",
            "escapeHtml(actorLabel(event))",
        ):
            self.assertIn(token, js)


@unittest.skipUnless(HAS_DJANGO, "butuh Django")
class ConsolePageTests(TestCase):
    def setUp(self):
        ensure_roles()
        self.user = get_user_model().objects.create_user(
            username="admin_console",
            email="admin_console@example.com",
            password="x" * 12,
        )
        assign_role(self.user, ROLE_ADMIN)

    def test_admin_melihat_wadah_status_http(self):
        self.client.force_login(self.user)
        resp = self.client.get("/dashboard/admin/security-console/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'id="http-status"')

    def test_anonim_ditolak(self):
        resp = self.client.get("/dashboard/admin/security-console/")
        self.assertEqual(resp.status_code, 404)
        self.assertNotIn("Location", resp)
