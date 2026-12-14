"""Test Paket Minggu 1 — K1/K2/K6 (profil runtime) & T3/T4 (IP klien).

Berbeda dari test lain, berkas ini sengaja memakai ``SimpleTestCase`` dan
subprocess: yang diuji adalah perilaku settings saat start, bukan isi database.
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


@override_settings(TRUSTED_PROXY_IPS=_nets("127.0.0.1/32"))
class ClientIpFromTrustedProxyTests(SimpleTestCase):
    """Di belakang proxy tepercaya, XFF dipakai — tapi hanya hop terkanan."""

    def setUp(self):
        self.rf = RequestFactory()

    def _get(self, remote="127.0.0.1", xff=None, real=None):
        extra = {"REMOTE_ADDR": remote}
        if xff is not None:
            extra["HTTP_X_FORWARDED_FOR"] = xff
        if real is not None:
            extra["HTTP_X_REAL_IP"] = real
        return client_ip(self.rf.get("/login/", **extra))

    def test_single_hop(self):
        self.assertEqual(self._get(xff="203.0.113.9"), "203.0.113.9")

    def test_ignores_spoofed_left_entry(self):
        """Klien mengirim '1.1.1.1', proxy menambahkan IP asli di kanan.

        Nilai kanan yang benar: 203.0.113.9 — bukan 1.1.1.1 yang dipalsukan.
        """
        self.assertEqual(self._get(xff="1.1.1.1, 203.0.113.9"), "203.0.113.9")

    def test_skips_internal_proxy_hops(self):
        """Rantai dengan LB internal: ambil klien asli, bukan IP proxy.

        Proxy tepercaya = loopback + jaringan internal 10.0.0.0/8 (LB).
        """
        with override_settings(TRUSTED_PROXY_IPS=_nets("127.0.0.1/32", "10.0.0.0/8")):
            self.assertEqual(
                self._get(xff="198.51.100.4, 10.0.0.5, 127.0.0.1"),
                "198.51.100.4",
            )

    def test_rightmost_untrusted_hop_wins(self):
        """Hop kanan yang tidak ada di allowlist = IP yang dipakai.

        Klien bisa menulis apa saja di kiri; proxy menambahkan entri kanan.
        """
        self.assertEqual(self._get(xff="198.51.100.4, 10.0.0.5"), "10.0.0.5")

    def test_all_hops_trusted_uses_real_ip(self):
        self.assertEqual(self._get(xff="127.0.0.1", real="203.0.113.20"), "203.0.113.20")

    def test_all_hops_trusted_without_real_ip_uses_remote(self):
        self.assertEqual(self._get(xff="127.0.0.1"), "127.0.0.1")

    def test_no_header_uses_remote(self):
        self.assertEqual(self._get(), "127.0.0.1")

    def test_garbage_in_chain_falls_back(self):
        """Entri rusak tidak boleh membuat 500 — jatuh ke REMOTE_ADDR."""
        self.assertEqual(self._get(xff="203.0.113.9, bukan-ip"), "127.0.0.1")

    def test_untrusted_remote_cannot_spoof(self):
        """Proxy tepercaya hanya 127.0.0.1; koneksi langsung tetap REMOTE_ADDR."""
        self.assertEqual(self._get(remote="203.0.113.99", xff="1.1.1.1"), "203.0.113.99")

    def test_ipv6(self):
        self.assertEqual(self._get(xff="2001:db8::1"), "2001:db8::1")

    def test_ipv6_trusted_proxy(self):
        with override_settings(TRUSTED_PROXY_IPS=_nets("::1/128")):
            self.assertEqual(
                self._get(remote="::1", xff="2001:db8::2"),
                "2001:db8::2",
            )

    def test_strips_whitespace_and_empty_entries(self):
        self.assertEqual(self._get(xff=" 203.0.113.9 ,, "), "203.0.113.9")


# ---------------------------------------------------------------------------
# K1 / K2 / K6 — profil runtime dievaluasi saat import settings
# ---------------------------------------------------------------------------
class SettingsProfileSubprocessTests(unittest.TestCase):
    """Jalankan settings di subprocess dengan env terkendali.

    Settings hanya dievaluasi sekali per proses, jadi satu-satunya cara
    menguji profil "production" adalah proses baru.
    """

    PRODUCTION_GOOD = {
        "DJANGO_ENV": "production",
        "DJANGO_DEBUG": "False",
        "DJANGO_SECRET_KEY": "Aa1!Bb2@Cc3#Dd4$Ee5%Ff6^Gg7&Hh8*Ii9(Jj0)Kk1_Ll2+Mm3",
        "DJANGO_ALLOWED_HOSTS": "trailgear.example.com",
        "DJANGO_CSRF_TRUSTED_ORIGINS": "https://trailgear.example.com",
        "DJANGO_BEHIND_PROXY": "True",
        "DJANGO_TRUSTED_PROXY_IPS": "127.0.0.1,::1",
        "DJANGO_EMAIL_BACKEND": "smtp",
        "DJANGO_EMAIL_HOST": "smtp.example.com",
        "DB_SSLMODE": "require",
        # .env proyek mengisi variabel yang tidak diset di sini (load_dotenv
        # tidak menimpa env yang sudah ada, tetapi mengisi yang kosong), jadi
        # nilai admin harus dinyatakan eksplisit.
        "DJANGO_ENABLE_DJANGO_ADMIN": "False",
        "DJANGO_ADMIN_URL": "panel-7f3a91/",
    }

    def _run(self, **env_overrides):
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith("DJANGO_") and not k.startswith("DB_")
        }
        env.update(self.PRODUCTION_GOOD)
        env.update(env_overrides)
        env["DJANGO_SETTINGS_MODULE"] = "config.settings"
        script = (
            "import django\n"
            "from django.conf import settings\n"
            "print('LOADED')\n"
            "print('DEBUG=%s' % settings.DEBUG)\n"
            "print('COOKIE_SECURE=%s' % settings.SESSION_COOKIE_SECURE)\n"
            "print('CSRF_SECURE=%s' % settings.CSRF_COOKIE_SECURE)\n"
            "print('SSL_REDIRECT=%s' % settings.SECURE_SSL_REDIRECT)\n"
            "print('HSTS=%s' % settings.SECURE_HSTS_SECONDS)\n"
            "print('ENABLE_ADMIN=%s' % settings.ENABLE_DJANGO_ADMIN)\n"
        )
        return subprocess.run(
            [sys.executable, "-c", script],
            cwd=str(BASE_DIR),
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def test_production_forces_all_transport_controls(self):
        result = self._run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("LOADED", result.stdout)
        self.assertIn("DEBUG=False", result.stdout)
        self.assertIn("COOKIE_SECURE=True", result.stdout)
        self.assertIn("CSRF_SECURE=True", result.stdout)
        self.assertIn("SSL_REDIRECT=True", result.stdout)
        self.assertIn("HSTS=31536000", result.stdout)
        self.assertIn("ENABLE_ADMIN=False", result.stdout)

    def test_production_ignores_debug_true_in_env(self):
        """K1: DEBUG=True di .env tidak boleh menang di profil produksi."""
        result = self._run(DJANGO_DEBUG="True")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("DEBUG=False", result.stdout)

    def test_production_rejects_insecure_configuration(self):
        """K6: konfigurasi longgar harus GAGAL START, bukan jalan diam-diam."""
        result = self._run(
            DJANGO_SECURE_COOKIES="False",
            DJANGO_SECURE_SSL_REDIRECT="False",
            DJANGO_BEHIND_PROXY="False",
            DJANGO_CSRF_TRUSTED_ORIGINS="http://trailgear.example.com",
            DB_SSLMODE="disable",
            DJANGO_SECRET_KEY="pendek",
            DJANGO_TRUSTED_PROXY_IPS="",
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Konfigurasi produksi belum aman", result.stderr)
        for expected in (
            "DJANGO_SECRET_KEY",
            "https://",
            "DB_SSLMODE",
            "DJANGO_BEHIND_PROXY",
        ):
            self.assertIn(expected, result.stderr)

    def test_production_rejects_default_admin_path(self):
        """K2: admin boleh hidup, tapi bukan di path 'admin/'."""
        result = self._run(
            DJANGO_ENABLE_DJANGO_ADMIN="True",
            DJANGO_ADMIN_URL="admin/",
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("admin/", result.stderr)

    def test_production_accepts_random_admin_path(self):
        result = self._run(
            DJANGO_ENABLE_DJANGO_ADMIN="True",
            DJANGO_ADMIN_URL="panel-7f3a91/",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ENABLE_ADMIN=True", result.stdout)

    def test_debug_true_with_public_host_is_refused(self):
        """K1: DEBUG=True tidak boleh dipakai untuk host non-loopback."""
        result = self._run(
            DJANGO_ENV="development",
            DJANGO_DEBUG="True",
            DJANGO_ALLOWED_HOSTS="trailgear.example.com",
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DEBUG=True", result.stderr)

    def test_debug_true_on_loopback_is_allowed(self):
        result = self._run(
            DJANGO_ENV="development",
            DJANGO_DEBUG="True",
            DJANGO_ALLOWED_HOSTS="127.0.0.1,localhost",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("DEBUG=True", result.stdout)

    def test_invalid_trusted_proxy_entry_is_refused(self):
        """T4: allowlist proxy yang salah ketik harus gagal, bukan diabaikan."""
        result = self._run(DJANGO_TRUSTED_PROXY_IPS="127.0.0.1,bukan-cidr")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_TRUSTED_PROXY_IPS", result.stderr)
