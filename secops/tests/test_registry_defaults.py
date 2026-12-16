"""Uji komposisi registry default (regresi: sumber HTTP pernah hilang).

Insiden yang dijaga di sini: `registry.default_registry()` dan
`api.build_registry()` dulu menyusun daftar sumber secara terpisah. Salinan di
`registry.py` tidak pernah ditambah sumber HTTP, sehingga setiap pemanggil
`default_registry()` diam-diam kehilangan seluruh telemetri L2 — tanpa error,
tanpa peringatan.

Butuh Django karena `DbEventsSource`/`HttpEventsSource` mengimpor model.
"""

from __future__ import annotations

import unittest

try:
    from django.conf import settings

    HAS_DJANGO = bool(settings.configured)
except Exception:  # pragma: no cover
    HAS_DJANGO = False

if HAS_DJANGO:  # pragma: no branch
    from django.test import TestCase, override_settings
else:  # pragma: no cover
    TestCase = object  # type: ignore[assignment,misc]
    override_settings = None  # type: ignore[assignment]


@unittest.skipUnless(HAS_DJANGO, "butuh Django")
class DefaultRegistryTests(TestCase):
    def test_tiga_sumber_aktif(self):
        from secops.registry import default_registry

        kinds = sorted(default_registry("/tmp/security.log").kinds())
        self.assertEqual(kinds, ["audit", "http", "log"])

    def test_http_bisa_dimatikan(self):
        from secops.registry import default_registry

        kinds = default_registry("/tmp/security.log", http_enabled=False).kinds()
        self.assertNotIn("http", kinds)

    def test_log_kosong_tidak_mendaftarkan_sumber_log(self):
        from secops.registry import default_registry

        self.assertNotIn("log", default_registry(None).kinds())

    def test_api_dan_registry_memakai_komposisi_sama(self):
        """`api.build_registry()` harus setara dengan `default_registry()`."""
        from secops import api
        from secops.registry import default_registry

        with override_settings(SECOPS={"LOG_ENABLED": True, "HTTP_ENABLED": True}):
            from_api = api.build_registry()
        langsung = default_registry(api.log_path(), tz_name=api.log_tz())
        self.assertEqual(sorted(from_api.kinds()), sorted(langsung.kinds()))
        self.assertIn("http", from_api.kinds())
