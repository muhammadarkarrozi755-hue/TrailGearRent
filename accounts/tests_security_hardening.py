"""Test Paket Minggu 1 — K1/K2/K6 (profil runtime) & T3/T4 (IP klien).

Berbeda dari test lain, berkas ini sengaja memakai ``SimpleTestCase`` dan
subprocess: yang diuji adalah perilaku settings saat start, bukan isi database.

CATATAN PASCA-MERGE UPSTREAM (Des 2026): sebagian kelas test di berkas ini
dihapus karena menguji implementasi lokal yang digantikan versi upstream
yang sudah direview (ratelimit O(1) epoch, CSP middleware Django 6.1,
audit PII upstream). Implementasi lama tetap tersedia di history git
(cabang pra-merge) bila perlu dibandingkan.
"""

import ipaddress
import os
import subprocess
import sys
import unittest

from django.conf import settings
from django.test import RequestFactory, SimpleTestCase, override_settings

from accounts.ratelimit import client_ip

BASE_DIR = settings.BASE_DIR


def _nets(*entries):
    return tuple(ipaddress.ip_network(e, strict=False) for e in entries)


# ---------------------------------------------------------------------------
# T3 / T4 — client_ip: X-Forwarded-For hanya dari proxy tepercaya
# ---------------------------------------------------------------------------
@override_settings(TRUSTED_PROXY_IPS=())
class ClientIpWithoutTrustedProxyTests(SimpleTestCase):
    """Tanpa allowlist proxy, header apa pun harus DIABAIKAN."""

    def setUp(self):
        self.rf = RequestFactory()

    def _get(self, **extra):
        return client_ip(self.rf.get("/login/", **extra))

    def test_uses_remote_addr_only(self):
        self.assertEqual(self._get(REMOTE_ADDR="203.0.113.7"), "203.0.113.7")

    def test_forwarded_for_ignored(self):
        """Penyerang mengirim XFF sendiri — tidak boleh dihormati."""
        ip = self._get(REMOTE_ADDR="203.0.113.7", HTTP_X_FORWARDED_FOR="1.2.3.4")
        self.assertEqual(ip, "203.0.113.7")

    def test_real_ip_ignored(self):
        ip = self._get(REMOTE_ADDR="203.0.113.7", HTTP_X_REAL_IP="1.2.3.4")
        self.assertEqual(ip, "203.0.113.7")

    def test_missing_remote_addr_falls_back(self):
        request = self.rf.get("/login/")
        request.META.pop("REMOTE_ADDR", None)
        self.assertEqual(client_ip(request), "0.0.0.0")

    def test_invalid_remote_addr_falls_back(self):
        self.assertEqual(self._get(REMOTE_ADDR="bukan-ip"), "0.0.0.0")




# ---------------------------------------------------------------------------
# K1 / K2 / K6 — profil runtime dievaluasi saat import settings
# ---------------------------------------------------------------------------
