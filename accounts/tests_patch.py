"""Deep-verification patch keamanan (batch 27 Nov 2026).

Menguji SETIAP patch yang diterapkan ke working tree:
  P1  Registrasi anti-enumeration (pesan duplicate diseragamkan)
  P2  Pesan lockout diseragamkan ke klien (views + /admin/login/)
  P3  _terminate_other_sessions — ganti password / admin reset matikan sesi lain
  P4  DEBUG default False (settings + .env.example)
  P5  Open redirect admin_user_toggle tertutup (_safe_redirect_target)
  P6  add_to_cart @require_POST (GET -> 405)
  P7  reset_ip tanpa memuat seluruh tabel user
  P8  reset_all generasi-namespace — cache non-rate-limit TIDAK ikut terbabat
  P9  rentals/admin.py role-permission mixin
  P10 UAR cache 300 detik (prod) — membuktikan cache benar-benar dipakai
  P11 identifier_hash — PII tak masuk SecurityEvent.description
  P12 _validated_show_param — allowlist anti-SQLi untuk SHOW

Jalankan:  python manage.py test accounts.tests_patch -v 2
"""

import re
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache, caches
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from catalog.models import Category, Product

from .models import SecurityEvent
from .roles import ROLE_ADMIN, ROLE_CASHIER, ROLE_CUSTOMER, assign_role

User = get_user_model()

GOOD_PASSWORD = "Kuat!Sekali2026"
NEW_PASSWORD = "Baru!LebihKuat2026"
LOCMEM = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "trailgear-patch-tests",
    }
}
TOMORROW = date.today() + timedelta(days=1)


def auth_msg(response):
    """Ekstrak teks #authMsg dari halaman login/register."""
    html = response.content.decode()
    m = re.search(r'id="authMsg"[^>]*>([^<]*)<', html)
    return m.group(1).strip() if m else None


@override_settings(CACHES=LOCMEM)
class PatchVerificationBase(TestCase):
    def setUp(self):
        cache.clear()

    def make_user(self, username="patchuser", email=None, password=GOOD_PASSWORD, **extra):
        return User.objects.create_user(
            username=username,
            email=email or f"{username}@example.com",
            password=password,
            **extra,
        )


# ---------------------------------------------------------------- P1
class P1RegistrationEnumTests(PatchVerificationBase):
    """Duplicate username & duplicate email -> pesan IDENTIK."""

    def _register(self, **overrides):
        data = {
            "first_name": "Budi",
            "last_name": "Santoso",
            "username": "budisan",
            "email": "budi@example.com",
            "phone_number": "081234543210",
            "password": GOOD_PASSWORD,
            "password_confirmation": GOOD_PASSWORD,
        }
        data.update(overrides)
        return self.client.post(reverse("accounts:register"), data)

    def test_duplicate_username_and_email_produce_identical_message(self):
        # Kasus A: username duplikat
        self.make_user(username="budisan", email="lain@example.com")
        resp_a = self._register(username="budisan", email="baru@example.com")

        # Kasus B: email duplikat (username unik)
        User.objects.all().delete()
        self.make_user(username="lain", email="budi@example.com")
        resp_b = self._register(username="unik_budi", email="budi@example.com")

        msg_a = auth_msg(resp_a)
        msg_b = auth_msg(resp_b)
        self.assertIsNotNone(msg_a, "respons duplicate username tidak punya #authMsg")
        self.assertIsNotNone(msg_b, "respons duplicate email tidak punya #authMsg")
        # Seragam: penyerang tak bisa membedakan field mana yang terisi
        self.assertEqual(msg_a, msg_b)
        self.assertEqual(msg_a, "Data registrasi tidak dapat digunakan.")
        # Frasa lama yang membocorkan eksistensi harus hilang
        for bodi in (resp_a.content.decode(), resp_b.content.decode()):
            self.assertNotIn("sudah terdaftar", bodi)
            self.assertNotIn("sudah digunakan", bodi)

    def test_duplicate_does_not_create_account(self):
        self.make_user(username="budisan", email="budi@example.com")
        self._register()
        self.assertEqual(User.objects.count(), 1)


# ---------------------------------------------------------------- P2
class P2LockoutMessageUniformTests(PatchVerificationBase):
    """Akun terkunci vs akun tidak ada -> respons klien IDENTIK."""

    def _attempt(self, identifier, password):
        cache.clear()  # pisahkan dari rate-limit IP
        return self.client.post(
            reverse("accounts:login"),
            {"username": identifier, "password": password},
        )

    def test_locked_vs_unknown_identical_response(self):
        locked = self.make_user(username="lockuser", email="lock@contoh.co.id")
        from django.utils import timezone

        locked.locked_until = timezone.now() + timedelta(minutes=15)
        locked.save(update_fields=["locked_until"])

        resp_locked = self._attempt("lockuser", GOOD_PASSWORD)
        resp_unknown = self._attempt("tidak_ada_user_zz", "Salah#Banget1")

        msg_locked = auth_msg(resp_locked)
        msg_unknown = auth_msg(resp_unknown)
        self.assertEqual(msg_locked, msg_unknown)
        self.assertEqual(msg_locked, "Username/email atau password tidak valid.")

    def test_locked_login_still_rejected_no_session(self):
        from django.utils import timezone

        u = self.make_user(username="lockuser2", email="l2@contoh.co.id")
        u.locked_until = timezone.now() + timedelta(minutes=15)
        u.save(update_fields=["locked_until"])
        cache.clear()
        resp = self.client.post(
            reverse("accounts:login"),
            {"username": "lockuser2", "password": GOOD_PASSWORD},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_server_side_difference_kept_in_security_event(self):
        """Perbedaan tetap tercatat untuk admin (bukan hilang, hanya tak tampil)."""
        from django.utils import timezone

        u = self.make_user(username="lockuser3", email="l3@contoh.co.id")
        u.locked_until = timezone.now() + timedelta(minutes=15)
        u.save(update_fields=["locked_until"])
        cache.clear()
        self.client.post(
            reverse("accounts:login"),
            {"username": "lockuser3", "password": GOOD_PASSWORD},
        )
        ev = SecurityEvent.objects.filter(
            event_type=SecurityEvent.LOGIN_FAILED, user=u
        ).first()
        self.assertIsNotNone(ev, "login terkunci harus tetap tercatat")
        self.assertIn("terkunci", ev.description)

    def test_admin_login_locked_uses_generic_message(self):
        from django.utils import timezone

        u = self.make_user(username="admlock", email="al@contoh.co.id")
        u.locked_until = timezone.now() + timedelta(minutes=15)
        u.save(update_fields=["locked_until"])
        cache.clear()
        resp = self.client.post(
            "/admin/login/",
            {"username": "admlock", "password": GOOD_PASSWORD, "next": "/admin/"},
        )
        bodi = resp.content.decode()
        self.assertIn("Username/email atau password tidak valid.", bodi)
        self.assertNotIn("Akun sementara tidak dapat digunakan", bodi)


# ---------------------------------------------------------------- P3
class P3SessionTerminationTests(PatchVerificationBase):
    """Ganti password / admin reset -> sesi lain ikut mati."""

    def test_password_change_kills_other_session(self):
        u = self.make_user(username="ganti", email="ganti@example.com")

        client_a = Client()
        client_b = Client()
        self.assertTrue(
            client_a.login(username="ganti", password=GOOD_PASSWORD)
        )
        self.assertTrue(
            client_b.login(username="ganti", password=GOOD_PASSWORD)
        )
        key_b = client_b.session.session_key

        # Sesi B sebelum patch: masih hidup
        self.assertEqual(client_b.get(reverse("accounts:dashboard")).status_code, 200)

        resp = client_a.post(
            reverse("accounts:password_change"),
            {
                "current_password": GOOD_PASSWORD,
                "new_password": NEW_PASSWORD,
                "new_password_confirmation": NEW_PASSWORD,
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("berhasil", resp.content.decode().lower())

        # Sesi B: MATI (dihapus dari tabel Session)
        from django.contrib.sessions.models import Session

        self.assertFalse(
            Session.objects.filter(session_key=key_b).exists(),
            "sesi lain harus dihapus dari DB, bukan sekadar logout",
        )
        self.assertEqual(
            client_b.get(reverse("accounts:dashboard")).status_code,
            302,
            "sesi B harus redirect ke login",
        )
        # Sesi A (pelaku): tetap hidup
        self.assertEqual(client_a.get(reverse("accounts:dashboard")).status_code, 200)

    def test_settings_password_change_kills_other_session(self):
        u = self.make_user(username="ganti2", email="ganti2@example.com")
        client_a, client_b = Client(), Client()
        client_a.login(username="ganti2", password=GOOD_PASSWORD)
        client_b.login(username="ganti2", password=GOOD_PASSWORD)

        resp = client_a.post(
            reverse("accounts:settings"),
            {
                "form_type": "password",
                "current_password": GOOD_PASSWORD,
                "new_password": NEW_PASSWORD,
                "new_password_confirmation": NEW_PASSWORD,
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            client_b.get(reverse("accounts:dashboard")).status_code,
            302,
            "jalur settings_view juga harus mematikan sesi lain",
        )
        self.assertEqual(client_a.get(reverse("accounts:dashboard")).status_code, 200)

    def test_admin_reset_password_kills_all_target_sessions(self):
        admin = self.make_user(username="admreset", email="adm@example.com")
        assign_role(admin, ROLE_ADMIN)
        target = self.make_user(username="korbansesi", email="korb@example.com")

        client_t = Client()
        client_t.login(username="korbansesi", password=GOOD_PASSWORD)
        key_t = client_t.session.session_key
        self.assertEqual(client_t.get(reverse("accounts:dashboard")).status_code, 200)

        client_admin = Client()
        client_admin.login(username="admreset", password=GOOD_PASSWORD)
        resp = client_admin.post(
            reverse("accounts:admin_user_manage", args=[target.pk]),
            {
                "action": "reset_password",
                "new_password": NEW_PASSWORD,
                "new_password_confirmation": NEW_PASSWORD,
            },
        )
        self.assertEqual(resp.status_code, 302)

        from django.contrib.sessions.models import Session

        self.assertFalse(
            Session.objects.filter(session_key=key_t).exists(),
            "reset password oleh admin harus mematikan SEMUA sesi target",
        )
        self.assertEqual(client_t.get(reverse("accounts:dashboard")).status_code, 302)


# ---------------------------------------------------------------- P4
class P4DebugDefaultTests(PatchVerificationBase):
    """DEBUG default aman (False) di settings & .env.example."""

    def test_settings_source_default_is_false(self):
        import pathlib

        src = pathlib.Path(settings.BASE_DIR, "config", "settings.py").read_text()
        self.assertIn('env_bool("DJANGO_DEBUG", False)', src)
        self.assertNotIn('env_bool("DJANGO_DEBUG", True)', src)

    def test_env_example_default_is_false(self):
        import pathlib

        src = pathlib.Path(settings.BASE_DIR, ".env.example").read_text()
        for baris in src.splitlines():
            if baris.startswith("DJANGO_DEBUG="):
                self.assertEqual(baris, "DJANGO_DEBUG=False")
                break
        else:
            self.fail(".env.example tidak punya DJANGO_DEBUG")


# ---------------------------------------------------------------- P5
class P5OpenRedirectTests(PatchVerificationBase):
    """admin_user_toggle: next eksternal ditolak, next internal dihormati."""

    def setUp(self):
        super().setUp()
        self.admin = self.make_user(username="admredir", email="adr@example.com")
        assign_role(self.admin, ROLE_ADMIN)
        self.victim = self.make_user(username="korban", email="kbn@example.com")
        self.client.login(username="admredir", password=GOOD_PASSWORD)

    def test_external_next_rejected(self):
        resp = self.client.post(
            reverse("accounts:admin_user_toggle", args=[self.victim.pk]),
            {"next": "https://evil.example/phish"},
        )
        self.assertEqual(resp.status_code, 302)
        loc = resp["Location"]
        self.assertNotIn("evil.example", loc)
        self.assertEqual(loc, reverse("accounts:admin_users"))

    def test_internal_next_honored(self):
        internal = reverse("accounts:admin_security")
        resp = self.client.post(
            reverse("accounts:admin_user_toggle", args=[self.victim.pk]),
            {"next": internal},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp["Location"], internal)

    def test_protocol_relative_next_rejected(self):
        resp = self.client.post(
            reverse("accounts:admin_user_toggle", args=[self.victim.pk]),
            {"next": "//evil.example/phish"},
        )
        self.assertNotIn("evil.example", resp["Location"])


# ---------------------------------------------------------------- P6
class P6AddToCartPostOnlyTests(PatchVerificationBase):
    """GET /cart/add/ -> 405; POST tetap berfungsi."""

    def setUp(self):
        super().setUp()
        cat = Category.objects.create(name="Tenda", slug="tenda", order=1)
        self.product = Product.objects.create(
            category=cat,
            name="Tenda Dome",
            slug="tenda-dome",
            price_per_day=25000,
            total_stock=3,
            available_stock=3,
            is_active=True,
        )

    def test_get_rejected_405(self):
        url = reverse("rentals:add_to_cart", args=[self.product.slug])
        resp = self.client.get(url, {"tgl": TOMORROW.isoformat(), "qty": 1})
        self.assertEqual(resp.status_code, 405, "GET mutasi state harus ditolak")

    def test_get_csrf_free_attack_blocked(self):
        # Simulasi <img src="/cart/add/.../?qty=99"> lintas-site
        url = reverse("rentals:add_to_cart", args=[self.product.slug])
        resp = self.client.get(
            url,
            {"tgl": TOMORROW.isoformat(), "durasi": 7, "qty": 99},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(resp.status_code, 405)

    def test_post_still_works_json(self):
        url = reverse("rentals:add_to_cart", args=[self.product.slug])
        resp = self.client.post(
            url,
            {"tgl": TOMORROW.isoformat(), "durasi": 2, "qty": 2},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["ok"])

    def test_post_still_works_redirect(self):
        url = reverse("rentals:add_to_cart", args=[self.product.slug])
        resp = self.client.post(
            url, {"tgl": TOMORROW.isoformat(), "durasi": 1, "qty": 1}
        )
        self.assertEqual(resp.status_code, 302)


# ---------------------------------------------------------------- P7
class P7ResetIpNoFullTableScanTests(PatchVerificationBase):
    """reset_ip cukup dengan 1 argumen — view tak lagi memuat seluruh User."""

    def test_reset_ip_single_argument_semantics(self):
        from . import ratelimit

        ip = "10.9.8.7"
        for _ in range(settings.RATE_LIMIT_REGISTER_ATTEMPTS):
            ratelimit.register_bump(ip)
        ratelimit.login_bump(ip, "sasaran@example.com")
        self.assertTrue(ratelimit.register_blocked(ip))

        # Tanda tangan baru: identifiers TIDAK wajib
        ratelimit.reset_ip(ip)
        status = ratelimit.ip_status(ip)
        self.assertEqual(status["register_count"], 0)
        self.assertEqual(status["login_count"], 0)
        self.assertFalse(status["register_blocked"])

    def test_view_reset_by_ip_no_user_table_scan(self):
        """View admin: reset by IP tidak menyentuh values_list seluruh tabel."""
        import pathlib

        src = pathlib.Path(settings.BASE_DIR, "accounts", "views.py").read_text()
        self.assertNotIn(
            'User.objects.values_list("username", flat=True)) + list',
            src,
            "blok pemuatan seluruh tabel user harus sudah dihapus",
        )

    def test_admin_view_reset_by_ip_works(self):
        admin = self.make_user(username="admrl", email="admrl@example.com")
        assign_role(admin, ROLE_ADMIN)
        from . import ratelimit

        ratelimit.register_bump("11.22.33.44")
        self.client.login(username="admrl", password=GOOD_PASSWORD)
        resp = self.client.post(
            reverse("accounts:admin_reset_ratelimit"),
            {"ip": "11.22.33.44"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(ratelimit.ip_status("11.22.33.44")["register_count"], 0)


# ---------------------------------------------------------------- P8
class P8ResetAllNamespaceTests(PatchVerificationBase):
    """reset_all() menaikkan generasi — cache non-rate-limit selamat."""

    def test_unrelated_cache_survives_reset_all(self):
        from . import ratelimit

        cache.set("page:home:fragment", "<b>konten</b>", 300)
        ratelimit.register_bump("1.2.3.4")
        gen_before = ratelimit.generation()

        ratelimit.reset_all()

        # Cache non-rate-limit TIDAK terbabat (temuan: cache.clear global)
        self.assertEqual(
            cache.get("page:home:fragment"),
            "<b>konten</b>",
            "reset_all tidak boleh menghapus cache lain",
        )
        # Counter rate-limit ter-reset lewat lonjakan generasi
        self.assertEqual(ratelimit.generation(), gen_before + 1)
        self.assertEqual(ratelimit.ip_status("1.2.3.4")["register_count"], 0)
        self.assertFalse(ratelimit.register_blocked("1.2.3.4"))

    def test_all_rate_limit_keys_use_generation_namespace(self):
        import pathlib

        src = pathlib.Path(settings.BASE_DIR, "accounts", "ratelimit.py").read_text()
        self.assertNotIn('f"rl:register:{ip}"', src)
        self.assertNotIn('f"rl:login:ip:{ip}"', src)
        self.assertIn("rl:g{generation()}", src)
        # Tidak ada PANGGILAN cache.clear() sebagai kode setelah def reset_all
        # (docstring boleh menyebutnya sebagai temuan yang dihindari).
        code_after = [
            baris.strip()
            for baris in src.split("def reset_all")[1].splitlines()
            if baris.strip() and not baris.strip().startswith(("#", '"""', "'"))
        ]
        call_lines = [
            b for b in code_after if b.startswith("cache.clear(")
        ]
        self.assertEqual(call_lines, [], f"masih ada panggilan cache.clear(): {call_lines}")

    def test_generation_keys_bump_counter(self):
        from . import ratelimit

        ratelimit.login_bump("5.5.5.5", "x@example.com")
        # key per-identifier pakai generasi yang sama dengan pembaca
        keys = ratelimit.login_keys("5.5.5.5", "x@example.com")
        self.assertEqual(len(keys), 2)
        self.assertTrue(all(k.startswith(f"rl:g{ratelimit.generation()}:") for k in keys))


# ---------------------------------------------------------------- P9
class P9RentalsAdminMixinTests(PatchVerificationBase):
    """CartAdmin/RentalOrderAdmin punya role-permission mixin."""

    def _admin_for(self, user):
        from django.contrib import admin as django_admin

        from rentals.admin import RentalOrderAdmin
        from rentals.models import RentalOrder

        ma = RentalOrderAdmin(RentalOrder, django_admin.site)
        rf = RequestFactory()
        req = rf.get("/admin/rentals/rentalorder/")
        req.user = user
        return ma

    def test_customer_denied(self):
        cust = self.make_user(username="cust", email="cust@example.com")
        assign_role(cust, ROLE_CUSTOMER)
        ma = self._admin_for(cust)
        req = RequestFactory().get("/")
        req.user = cust
        self.assertFalse(ma._is_trailgear_admin(req))
        self.assertFalse(ma.has_view_permission(req))

    def test_admin_role_allowed(self):
        adm = self.make_user(username="admrent", email="admrent@example.com")
        assign_role(adm, ROLE_ADMIN)
        req = RequestFactory().get("/")
        req.user = adm
        ma = self._admin_for(adm)
        self.assertTrue(ma._is_trailgear_admin(req))
        self.assertTrue(ma.has_view_permission(req))

    def test_superuser_allowed(self):
        sup = self.make_user(username="sup", email="sup@example.com")
        sup.is_superuser = True
        sup.save(update_fields=["is_superuser"])
        req = RequestFactory().get("/")
        req.user = sup
        ma = self._admin_for(sup)
        self.assertTrue(ma.has_view_permission(req))

    def test_anonymous_denied(self):
        req = RequestFactory().get("/")
        from django.contrib.auth.models import AnonymousUser

        req.user = AnonymousUser()
        ma = self._admin_for(self.make_user(username="dummyx", email="dx@example.com"))
        self.assertFalse(ma._is_trailgear_admin(req))


# ---------------------------------------------------------------- P10
class P10UARCacheTests(PatchVerificationBase):
    """UAR di-cache 300 detik di produksi (DEBUG=False) — membuktikan cache hidup."""

    def setUp(self):
        super().setUp()
        self.admin = self.make_user(username="admuar", email="admuar@example.com")
        assign_role(self.admin, ROLE_ADMIN)
        self.client.login(username="admuar", password=GOOD_PASSWORD)

    def test_first_request_builds_cache(self):
        cache.clear()
        resp = self.client.get(reverse("accounts:admin_security"))
        self.assertEqual(resp.status_code, 200)
        self.assertIsNotNone(
            cache.get("uar:review"),
            "request pertama harus mengisi cache UAR",
        )

    def test_second_request_serves_stale_cache(self):
        cache.clear()
        self.client.get(reverse("accounts:admin_security"))
        # Data BARU masuk DB setelah cache terisi
        new_user = self.make_user(username="baru_masuk", email="baru@example.com")
        assign_role(new_user, ROLE_CUSTOMER)
        resp2 = self.client.get(reverse("accounts:admin_security"))
        bodi2 = resp2.content.decode()
        self.assertNotIn(
            "baru_masuk",
            bodi2,
            "request kedua harus menyajikan cache STALE (bukti cache aktif)",
        )
        # Setelah invalidasi -> data segar muncul
        cache.clear()
        resp3 = self.client.get(reverse("accounts:admin_security"))
        self.assertIn("baru_masuk", resp3.content.decode())

    def test_debug_true_skips_cache(self):
        with override_settings(DEBUG=True):
            cache.clear()
            resp = self.client.get(reverse("accounts:admin_security"))
            self.assertEqual(resp.status_code, 200)
            new_user = self.make_user(username="debug_user", email="dbg@example.com")
            assign_role(new_user, ROLE_CUSTOMER)
            resp2 = self.client.get(reverse("accounts:admin_security"))
            self.assertIn(
                "debug_user",
                resp2.content.decode(),
                "DEBUG=True harus melewati cache (data segar tiap request)",
            )


# ---------------------------------------------------------------- P11
class P11IdentifierHashLogTests(PatchVerificationBase):
    """Login gagal: identifier mentah TIDAK masuk SecurityEvent.description."""

    def test_failed_login_logs_hash_not_raw_identifier(self):
        raw_email = "korban_sensitif@contoh.co.id"
        cache.clear()
        self.client.post(
            reverse("accounts:login"),
            {"username": raw_email, "password": "Salah#Banget1"},
        )
        ev = SecurityEvent.objects.filter(
            event_type=SecurityEvent.LOGIN_FAILED
        ).order_by("-timestamp").first()
        self.assertIsNotNone(ev)
        self.assertIn("identifier_hash=", ev.description)
        self.assertNotIn(raw_email, ev.description)
        self.assertNotIn("korban_sensitif", ev.description)

    def test_hash_still_correlatable(self):
        """Hash deterministik — investigasi tetap bisa mengelompokkan identifier sama."""
        from . import ratelimit

        h = ratelimit.identity_hash("Korban@Contoh.CO.ID")
        cache.clear()
        self.client.post(
            reverse("accounts:login"),
            {"username": "Korban@Contoh.CO.ID", "password": "Salah#Banget1"},
        )
        ev = SecurityEvent.objects.filter(
            event_type=SecurityEvent.LOGIN_FAILED
        ).order_by("-timestamp").first()
        self.assertIn(h, ev.description)

    def test_admin_login_failure_logs_hash(self):
        cache.clear()
        self.client.post(
            "/admin/login/",
            {"username": "tg_admin_sensitif", "password": "Salah#Banget1"},
        )
        raw = "tg_admin_sensitif"
        for ev in SecurityEvent.objects.filter(
            event_type=SecurityEvent.LOGIN_FAILED
        ):
            self.assertNotIn(raw, ev.description or "")


# ---------------------------------------------------------------- P12
class P12ShowParamAllowlistTests(PatchVerificationBase):
    """_validated_show_param: allowlist ketat sebelum f-string -> execute()."""

    def test_valid_params_pass(self):
        from .views import _validated_show_param

        for p in (
            "log_statement",
            "log_connections",
            "log_disconnections",
            "logging_collector",
            "log_duration",
            "log_min_duration_statement",
        ):
            self.assertEqual(_validated_show_param(p), p)

    def test_injection_rejected(self):
        from .views import _validated_show_param

        for evil in (
            "pg_stat_activity; DROP TABLE users--",
            "all",
            "",
            "log_statement, (SELECT password FROM accounts_user)",
            "1=1",
        ):
            with self.assertRaises(ValueError, msg=f"{evil!r} harus ditolak"):
                _validated_show_param(evil)

    def test_build_review_runs_without_error(self):
        from .views import _build_user_access_review

        app_rows, db_rows, audit_cfg = _build_user_access_review()
        self.assertIsInstance(app_rows, list)
        self.assertIsInstance(db_rows, list)
        self.assertIsInstance(audit_cfg, dict)

# ---------------------------------------------------------------- P13
class P13PiiAuditOnDetailTests(PatchVerificationBase):
    """Akses NIK/telepon UTUH lewat halaman detail & pemeriksaan pengembalian
    harus tercatat sebagai PII_REVEALED (sebelumnya hanya staff_order_lookup)."""

    def setUp(self):
        super().setUp()
        from catalog.models import Category, Product
        from rentals import services
        from rentals.models import Cart, RentalOrder

        self.category = Category.objects.create(
            name="Tenda", slug="tenda-p13", order=1, is_active=True
        )
        self.product = Product.objects.create(
            category=self.category,
            name="Tenda P13",
            slug="tenda-p13",
            price_per_day=25000,
            total_stock=5,
            available_stock=5,
            is_active=True,
        )
        self.customer = self.make_user(username="penyewa", email="penyewa@example.com")
        assign_role(self.customer, ROLE_CUSTOMER)
        self.cashier = self.make_user(username="kasir", email="kasir@example.com")
        assign_role(self.cashier, ROLE_CASHIER)

        cart, _ = Cart.objects.get_or_create(user=self.customer)
        services.add_item_to_cart(
            cart,
            self.product,
            start_date=TOMORROW,
            duration_days=2,
            quantity=1,
        )
        self.order = services.create_order_from_cart(
            cart,
            self.customer,
            {
                "full_name": "Budi Santoso",
                "phone_number": "081234567890",
                "id_card_number": "3301234567890001",
                "id_card_type": RentalOrder.IdCardType.KTP,
                "pickup_plan_date": TOMORROW,
                "return_plan_date": TOMORROW + timedelta(days=3),
                "notes": "",
            },
        )

    def test_staff_viewing_order_detail_logs_pii_revealed(self):
        self.client.force_login(self.cashier)
        response = self.client.get(
            reverse("rentals:order_detail", args=[self.order.order_code])
        )
        self.assertEqual(response.status_code, 200)
        event = SecurityEvent.objects.filter(
            event_type=SecurityEvent.PII_REVEALED, user=self.cashier
        ).first()
        self.assertIsNotNone(event, "akses NIK lewat order_detail harus tercatat")
        self.assertIn("jalur=order_detail", event.description)
        # NIK & telepon WAJIB termasking di log
        self.assertNotIn("3301234567890001", event.description)
        self.assertNotIn("081234567890", event.description)
        self.assertIn("3301", event.description)

    def test_owner_viewing_own_order_does_not_log_pii(self):
        self.client.force_login(self.customer)
        self.client.get(reverse("rentals:order_detail", args=[self.order.order_code]))
        self.assertFalse(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.PII_REVEALED, user=self.customer
            ).exists(),
            "pemilik pesanan melihat NIK-nya sendiri bukan pengungkapan PII",
        )

    def test_return_inspection_logs_pii_revealed(self):
        from rentals import services

        services.set_order_status(self.order, "DIKONFIRMASI", actor=self.cashier)
        services.set_order_status(self.order, "DIAMBIL", actor=self.cashier)

        self.client.force_login(self.cashier)
        response = self.client.get(
            reverse("rentals:return_inspection", args=[self.order.order_code])
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.PII_REVEALED,
                user=self.cashier,
                description__contains="jalur=return_inspection",
            ).exists(),
            "halaman pemeriksaan pengembalian juga menampilkan NIK utuh",
        )


# ---------------------------------------------------------------- P14
class P14SessionRevokedOnPrivilegeChangeTests(PatchVerificationBase):
    """Mencabut hak user harus ikut mematikan sesi aktifnya."""

    def _active_session_count(self, user, keep=None):
        from django.contrib.sessions.models import Session

        keys = []
        for session in Session.objects.all():
            data = session.get_decoded()
            if data.get("_auth_user_id") == str(user.pk) and session.session_key != keep:
                keys.append(session.session_key)
        return keys

    def test_deactivate_kills_live_session(self):
        admin = self.make_user(username="adm", email="adm@example.com", is_staff=True)
        assign_role(admin, ROLE_ADMIN)
        victim = self.make_user(username="korban", email="korban@example.com")
        assign_role(victim, ROLE_CUSTOMER)

        victim_client = Client()
        self.assertTrue(victim_client.login(username="korban", password=GOOD_PASSWORD))
        self.assertEqual(
            victim_client.get(reverse("accounts:dashboard")).status_code, 200
        )

        self.client.force_login(admin)
        self.client.post(reverse("accounts:admin_user_toggle", args=[victim.pk]))

        victim.refresh_from_db()
        self.assertFalse(victim.is_active)
        self.assertEqual(
            self._active_session_count(victim), [],
            "sesi user yang dinonaktifkan harus dihapus dari tabel Session",
        )
        self.assertEqual(
            victim_client.get(reverse("accounts:dashboard")).status_code, 302
        )

    def test_role_downgrade_kills_live_session(self):
        admin = self.make_user(username="adm2", email="adm2@example.com", is_staff=True)
        assign_role(admin, ROLE_ADMIN)
        staff = self.make_user(username="staf", email="staf@example.com")
        assign_role(staff, ROLE_CASHIER)

        staff_client = Client()
        self.assertTrue(staff_client.login(username="staf", password=GOOD_PASSWORD))
        self.assertEqual(
            staff_client.get(reverse("accounts:cashier_dashboard")).status_code, 200
        )

        self.client.force_login(admin)
        self.client.post(
            reverse("accounts:admin_user_manage", args=[staff.pk]),
            {
                "action": "profile_role",
                "username": "staf",
                "email": "staf@example.com",
                "first_name": "",
                "last_name": "",
                "phone_number": "",
                "address": "",
                "role": ROLE_CUSTOMER,
                "is_active": "1",
            },
        )
        self.assertEqual(
            self._active_session_count(staff), [],
            "penurunan role harus memutus sesi lama",
        )


# ---------------------------------------------------------------- P15
class P15SecurityHeadersTests(PatchVerificationBase):
    """Header keamanan baru: CSP Report-Only + Permissions-Policy."""

    def test_csp_report_only_header_present(self):
        response = self.client.get(reverse("accounts:login"))
        header = response.get("Content-Security-Policy-Report-Only", "")
        self.assertTrue(header, "CSP Report-Only harus terkirim")
        self.assertIn("default-src 'self'", header)
        self.assertIn("object-src 'none'", header)
        self.assertIn("frame-ancestors 'none'", header)
        # 'unsafe-eval' tidak boleh diizinkan
        self.assertNotIn("unsafe-eval", header)

    def test_permissions_policy_header_present(self):
        response = self.client.get(reverse("accounts:login"))
        header = response.get("Permissions-Policy", "")
        self.assertTrue(header, "Permissions-Policy harus terkirim")
        self.assertIn("camera=()", header)
        self.assertIn("geolocation=()", header)

    def test_product_media_keeps_its_own_strict_csp(self):
        """CSP global tidak boleh menimpa CSP ketat milik respons gambar."""
        from pathlib import Path

        from django.conf import settings as dj_settings

        target = Path(dj_settings.MEDIA_ROOT) / "products" / ("a" * 32 + ".jpg")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 32)
        try:
            response = self.client.get(
                reverse("catalog:product_media", args=[target.name])
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                response["Content-Security-Policy"],
                "default-src 'none'; style-src 'unsafe-inline'",
            )
        finally:
            target.unlink(missing_ok=True)


# ---------------------------------------------------------------- P16
class P16ProxySslHeaderTests(PatchVerificationBase):
    """SECURE_PROXY_SSL_HEADER hanya aktif bila DJANGO_BEHIND_PROXY=True."""

    def test_proxy_header_absent_by_default(self):
        from django.conf import settings as dj_settings

        self.assertFalse(
            hasattr(dj_settings, "SECURE_PROXY_SSL_HEADER")
            and dj_settings.SECURE_PROXY_SSL_HEADER,
            "tanpa opt-in, klien tidak boleh bisa memaksa skema HTTPS",
        )


# ---------------------------------------------------------------- P17
class P17PaymentProofReuseTests(PatchVerificationBase):
    """Bukti transfer yang sama tidak boleh dipakai untuk dua pesanan."""

    def setUp(self):
        super().setUp()
        import shutil
        import tempfile

        from django.test import override_settings

        self._media = tempfile.mkdtemp()
        self._override = override_settings(MEDIA_ROOT=self._media)
        self._override.enable()
        self.addCleanup(self._override.disable)
        self.addCleanup(shutil.rmtree, self._media, True)

        from catalog.models import Category, Product
        from rentals import services
        from rentals.models import Cart, RentalOrder

        cat = Category.objects.create(
            name="Tenda", slug="tenda-p17", order=1, is_active=True
        )
        self.product = Product.objects.create(
            category=cat,
            name="Tenda P17",
            slug="tenda-p17",
            price_per_day=20000,
            total_stock=10,
            available_stock=10,
            is_active=True,
        )
        self.customer = self.make_user(username="p17", email="p17@example.com")
        assign_role(self.customer, ROLE_CUSTOMER)

        self.orders = []
        for _ in range(2):
            cart, _ = Cart.objects.get_or_create(user=self.customer)
            cart.items.all().delete()
            services.add_item_to_cart(
                cart, self.product, start_date=TOMORROW, duration_days=1, quantity=1
            )
            self.orders.append(
                services.create_order_from_cart(
                    cart,
                    self.customer,
                    {
                        "full_name": "Budi",
                        "phone_number": "081234567890",
                        "id_card_number": "3301234567890001",
                        "id_card_type": RentalOrder.IdCardType.KTP,
                        "pickup_plan_date": TOMORROW,
                        "return_plan_date": TOMORROW + timedelta(days=2),
                        "notes": "",
                    },
                )
            )

    @staticmethod
    def _proof(payload=b"\xff\xd8\xff\xe0tenda"):
        from django.core.files.uploadedfile import SimpleUploadedFile

        return SimpleUploadedFile(
            "struk.jpg", payload, content_type="image/jpeg"
        )

    def test_same_proof_rejected_on_second_order(self):
        from django.urls import reverse as rev

        self.client.force_login(self.customer)
        first = self.client.post(
            rev("rentals:upload_payment_proof", args=[self.orders[0].order_code]),
            {"payment_method": "TRANSFER_BCA", "payment_proof": self._proof()},
        )
        self.assertEqual(first.status_code, 302)
        self.orders[0].refresh_from_db()
        self.assertTrue(self.orders[0].payment_proof_sha256)

        second = self.client.post(
            rev("rentals:upload_payment_proof", args=[self.orders[1].order_code]),
            {"payment_method": "TRANSFER_BCA", "payment_proof": self._proof()},
        )
        self.assertEqual(second.status_code, 400, "unggah ulang struk sama harus ditolak")
        self.orders[1].refresh_from_db()
        self.assertFalse(self.orders[1].payment_proof)

    def test_different_proof_accepted(self):
        from django.urls import reverse as rev

        self.client.force_login(self.customer)
        self.client.post(
            rev("rentals:upload_payment_proof", args=[self.orders[0].order_code]),
            {"payment_method": "TRANSFER_BCA", "payment_proof": self._proof(b"\xff\xd8\xff\xe0aaa")},
        )
        second = self.client.post(
            rev("rentals:upload_payment_proof", args=[self.orders[1].order_code]),
            {"payment_method": "TRANSFER_BCA", "payment_proof": self._proof(b"\xff\xd8\xff\xe0bbb")},
        )
        self.assertEqual(second.status_code, 302)
        self.orders[1].refresh_from_db()
        self.assertTrue(self.orders[1].payment_proof)


# ---------------------------------------------------------------- P18
class P18RateLimitAtomicityTests(PatchVerificationBase):
    """bump() harus atomik: N panggilan paralel = N kenaikan, tidak kurang."""

    def test_concurrent_bumps_do_not_lose_updates(self):
        import threading

        from django.db import connections

        from accounts import ratelimit

        key = "rl:test:concurrent"
        cache.delete(key)
        threads = []
        errors = []

        def worker():
            try:
                for _ in range(20):
                    ratelimit.bump(key, 60)
            except Exception as exc:  # pragma: no cover
                errors.append(exc)
            finally:
                # Advisory lock memakai koneksi DB. Setiap thread membuka
                # koneksi sendiri; tutup di sini supaya tidak tertinggal sebagai
                # sesi "idle in transaction" yang membuat test DB tidak bisa
                # di-drop pada teardown.
                for conn in connections.all():
                    conn.close()

        for _ in range(8):
            thread = threading.Thread(target=worker)
            threads.append(thread)
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(errors, [])
        self.assertEqual(
            ratelimit.attempt_count(key),
            8 * 20,
            "advisory lock harus mencegah lost update pada counter rate limit",
        )

    def test_cache_backend_shares_state_across_processes(self):
        """R1: counter harus dibagi lintas proses, bukan lokal-per-proses.

        FileBasedCache membuat batas rate limit efektif menjadi N x lipat saat
        dipakai N worker. DatabaseCache menyimpan counter di tabel bersama.

        Catatan: Django mengganti CACHES menjadi LocMemCache selama test
        berjalan, jadi konfigurasi dibaca dari berkas settings sumbernya —
        bukan dari django.conf.settings yang sudah di-override test runner.
        """
        import inspect

        import config.settings as proj_settings

        src = inspect.getsource(proj_settings)
        self.assertIn("django.core.cache.backends.db.DatabaseCache", src)
        self.assertNotIn(
            "django.core.cache.backends.filebased.FileBasedCache",
            src,
            "FileBasedCache lokal-per-proses membuat rate limit N x lipat",
        )

    def test_advisory_lock_is_process_global(self):
        """R1: lock memakai pg_advisory_xact_lock, bukan file lock per-proses."""
        from accounts import ratelimit

        self.assertTrue(
            hasattr(ratelimit, "_KeyLock"),
            "kelas kunci harus tetap ada sebagai antarmuka",
        )
        import inspect

        src = inspect.getsource(ratelimit._KeyLock)
        self.assertIn("pg_advisory_xact_lock", src)
        self.assertNotIn("locks.lock", src, "file lock tidak lintas proses")

    def test_bump_still_works_sequentially(self):
        from accounts import ratelimit

        key = "rl:test:sequential"
        cache.delete(key)
        self.assertEqual(ratelimit.bump(key, 60), 1)
        self.assertEqual(ratelimit.bump(key, 60), 2)
        self.assertEqual(ratelimit.bump(key, 60), 3)


# ---------------------------------------------------------------- P19
class P19DatabaseTlsTests(PatchVerificationBase):
    """Koneksi aplikasi ke PostgreSQL wajib memakai TLS."""

    def test_sslmode_require_configured(self):
        from django.conf import settings as dj_settings

        options = dj_settings.DATABASES["default"]["OPTIONS"]
        self.assertIn("sslmode", options)
        self.assertIn(
            options["sslmode"],
            {"require", "verify-ca", "verify-full"},
            "sslmode minimal 'require' agar kredensial DB tidak lewat plaintext",
        )


# ---------------------------------------------------------------- R2
class R2UploadAndCartLimitsTests(PatchVerificationBase):
    """Batas jumlah (bukan hanya ukuran) untuk multipart dan keranjang."""

    def test_upload_count_limits_configured(self):
        from django.conf import settings as dj_settings

        self.assertLessEqual(
            dj_settings.DATA_UPLOAD_MAX_NUMBER_FILES, 10,
            "batas jumlah berkas per request harus ketat",
        )
        self.assertLessEqual(
            dj_settings.DATA_UPLOAD_MAX_NUMBER_FIELDS, 500,
            "batas jumlah field per request harus ketat",
        )

    def test_cart_item_count_limit(self):
        from rentals import services
        from rentals.constants import MAX_CART_ITEMS
        from rentals.models import Cart
        from rentals.services import CartError

        self.category = Category.objects.create(
            name="R2 Kategori", slug="r2-kategori", order=1, is_active=True
        )
        customer = self.make_user(username="r2user", email="r2@example.com")
        cart, _ = Cart.objects.get_or_create(user=customer)
        for i in range(MAX_CART_ITEMS):
            product = Product.objects.create(
                category=self.category,
                name=f"R2 Item {i}",
                slug=f"r2-item-{i}",
                price_per_day=10000,
                total_stock=10,
                available_stock=10,
                is_active=True,
            )
            services.add_item_to_cart(
                cart, product, start_date=TOMORROW, duration_days=1, quantity=1
            )
        extra = Product.objects.create(
            category=self.category,
            name="R2 Item over",
            slug="r2-item-over",
            price_per_day=10000,
            total_stock=10,
            available_stock=10,
            is_active=True,
        )
        with self.assertRaises(CartError):
            services.add_item_to_cart(
                cart, extra, start_date=TOMORROW, duration_days=1, quantity=1
            )


# ---------------------------------------------------------------- R3
class R3DatabaseConstraintTests(PatchVerificationBase):
    """Invarian stok & status ditegakkan database, bukan hanya services.py."""

    def setUp(self):
        super().setUp()
        from accounts.roles import ROLE_CUSTOMER, assign_role

        self.category = Category.objects.create(
            name="R3 Kategori", slug="r3-kategori", order=1, is_active=True
        )
        self.product = Product.objects.create(
            category=self.category,
            name="R3 Produk",
            slug="r3-produk",
            price_per_day=25000,
            total_stock=5,
            available_stock=5,
            is_active=True,
        )
        self.customer = self.make_user(username="r3user", email="r3@example.com")
        assign_role(self.customer, ROLE_CUSTOMER)

    def test_product_stock_constraints_exist(self):
        from django.db import connection

        with connection.cursor() as cur:
            cur.execute(
                "select conname from pg_constraint where conname like 'ck_product_%'"
            )
            names = {row[0] for row in cur.fetchall()}
        for expected in (
            "ck_product_stock_nonneg",
            "ck_product_stock_le_total",
            "ck_product_price_nonneg",
            "ck_product_total_stock_nonneg",
        ):
            self.assertIn(expected, names)

    def test_order_constraints_exist(self):
        from django.db import connection

        with connection.cursor() as cur:
            cur.execute(
                "select conname from pg_constraint where conname like 'ck_order_%'"
            )
            names = {row[0] for row in cur.fetchall()}
        for expected in (
            "ck_order_return_after_pickup",
            "ck_order_total_fine_nonneg",
            "ck_order_grand_total_nonneg",
        ):
            self.assertIn(expected, names)

    def test_negative_stock_rejected_by_database(self):
        from django.db import IntegrityError, transaction
        from django.db.models import F

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Product.objects.filter(pk=self.product.pk).update(
                    available_stock=-1
                )
                # paksa constraint dievaluasi
                list(Product.objects.filter(pk=self.product.pk))
        self.product.refresh_from_db()
        self.assertGreaterEqual(self.product.available_stock, 0)

    def test_stock_over_total_rejected_by_database(self):
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Product.objects.filter(pk=self.product.pk).update(
                    available_stock=self.product.total_stock + 5
                )
                list(Product.objects.filter(pk=self.product.pk))


# ---------------------------------------------------------------- R2-2
class R2LockoutViaAuthenticateTests(PatchVerificationBase):
    """Lockout harus berlaku di SETIAP backend, bukan hanya di view.

    Temuan: ``AUTHENTICATION_BACKENDS`` berisi ``ModelBackend`` bawaan yang
    tidak mengenal ``locked_until``. Django mencoba backend berurutan dan
    berhenti di yang pertama mengembalikan user, sehingga akun terkunci tetap
    menerima password benar lewat backend tersebut. Efek gandanya: penyerang
    bisa mengunci akun orang lain (DoS) karena korban tidak bisa masuk.
    """

    def setUp(self):
        super().setUp()
        from accounts.roles import ROLE_CUSTOMER, assign_role

        self.user = self.make_user(
            username="terkunci", email="terkunci@example.com", password="Benar1!Baik"
        )
        assign_role(self.user, ROLE_CUSTOMER)

    def _lock(self):
        from django.conf import settings as dj_settings

        for _ in range(dj_settings.ACCOUNT_LOCKOUT_THRESHOLD):
            self.user.register_failed_login()
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_locked, "prasyarat: akun harus terkunci")

    def test_no_backend_accepts_locked_account(self):
        """Setiap backend pada AUTHENTICATION_BACKENDS harus menolak."""
        from django.conf import settings as dj_settings
        from django.utils.module_loading import import_string

        self._lock()
        for path in dj_settings.AUTHENTICATION_BACKENDS:
            backend = import_string(path)()
            result = backend.authenticate(
                None, username=self.user.username, password="Benar1!Baik"
            )
            self.assertIsNone(
                result,
                f"{path} menerima password benar untuk akun terkunci",
            )

    def test_authenticate_rejects_locked_account(self):
        """Jalur authenticate() langsung (tanpa view) juga harus ditolak."""
        from django.contrib.auth import authenticate

        self._lock()
        self.assertIsNone(
            authenticate(username=self.user.username, password="Benar1!Baik")
        )
        self.assertIsNone(
            authenticate(username=self.user.email, password="Benar1!Baik"),
            "lockout juga harus berlaku saat login memakai email",
        )

    def test_unlocked_account_still_works(self):
        """Kontrol: setelah lock dilepas, login normal kembali berhasil."""
        from django.contrib.auth import authenticate

        self._lock()
        self.user.reset_login_lock()
        self.user.refresh_from_db()
        self.assertIsNotNone(
            authenticate(username=self.user.username, password="Benar1!Baik")
        )
        self.assertIsNone(authenticate(username=self.user.username, password="Salah1!Xx"))

    def test_locking_backend_is_subclass_of_model_backend(self):
        """Pastikan pengganti tetap punya seluruh perilaku ModelBackend."""
        from django.contrib.auth.backends import ModelBackend

        from accounts.backends import LockingModelBackend

        self.assertTrue(issubclass(LockingModelBackend, ModelBackend))
        self.assertTrue(hasattr(LockingModelBackend, "get_user"))
        self.assertTrue(hasattr(LockingModelBackend, "has_perm"))


# ---------------------------------------------------------------- R4
class R4SlidingWindowTests(PatchVerificationBase):
    """Rate limit harus sliding window, bukan fixed window.

    Fixed window (counter + TTL) membolehkan burst 2x: habiskan jatah di ujung
    jendela, lalu jatah penuh tersedia lagi begitu TTL habis. Sliding window
    menyimpan timestamp tiap percobaan sehingga jatah bergerak mengikuti waktu.
    """

    WINDOW = 3
    LIMIT = 5

    def setUp(self):
        super().setUp()
        self.key = "rl:test:sliding"

    def test_count_within_window_only(self):
        from accounts import ratelimit

        cache.delete(self.key)
        for _ in range(self.LIMIT):
            ratelimit.hit(self.key, self.WINDOW)
        self.assertEqual(ratelimit.attempt_count(self.key, self.WINDOW), self.LIMIT)

    def test_blocked_immediately_after_limit(self):
        from accounts import ratelimit

        cache.delete(self.key)
        for _ in range(self.LIMIT):
            ratelimit.hit(self.key, self.WINDOW)
        self.assertTrue(ratelimit.is_blocked(self.key, self.LIMIT, self.WINDOW))

    def test_no_burst_at_window_boundary(self):
        """Inti perbaikan: lewat sedikit dari batas fixed window tetap diblokir.

        Dengan fixed window, tidur 1 detik dari window 3 detik cukup membuat
        counter reset dan LIMIT percobaan baru langsung lolos.
        """
        import time

        from accounts import ratelimit

        cache.delete(self.key)
        for _ in range(self.LIMIT):
            ratelimit.hit(self.key, self.WINDOW)
        self.assertTrue(ratelimit.is_blocked(self.key, self.LIMIT, self.WINDOW))

        time.sleep(1.0)  # fixed window: sudah akan reset; sliding: belum
        self.assertTrue(
            ratelimit.is_blocked(self.key, self.LIMIT, self.WINDOW),
            "sliding window tidak boleh reset sebelum timestamp keluar jendela",
        )

    def test_expires_after_full_window(self):
        """Timestamp benar-benar hilang setelah jendela lewat."""
        import time

        from accounts import ratelimit

        cache.delete(self.key)
        for _ in range(self.LIMIT):
            ratelimit.hit(self.key, self.WINDOW)
        time.sleep(self.WINDOW + 0.4)
        self.assertEqual(ratelimit.attempt_count(self.key, self.WINDOW), 0)
        self.assertFalse(ratelimit.is_blocked(self.key, self.LIMIT, self.WINDOW))


# ---------------------------------------------------------------- R5
class R5CachePruningTests(PatchVerificationBase):
    """Tabel DatabaseCache tidak boleh menumpuk entri kedaluwarsa.

    Django hanya membuang entri kedaluwarsa secara probabilistik (_cull saat
    penulisan). Kunci yang tidak pernah diakses lagi tertinggal selamanya,
    sehingga tabel membengkak. ``manage.py prune_cache`` menutup itu.

    Test runner Django mengganti CACHES menjadi LocMemCache; karena perintah
    ini memang khusus DatabaseCache, tiap test memaksa backend DatabaseCache
    lewat override_settings.
    """

    DB_CACHE = {
        "default": {
            "BACKEND": "django.core.cache.backends.db.DatabaseCache",
            "LOCATION": "trailgear_cache_table",
        }
    }

    def test_prune_removes_only_expired(self):
        import time

        from django.core.cache import cache
        from django.core.management import call_command
        from django.db import connection

        with override_settings(CACHES=self.DB_CACHE):
            caches["default"].clear()
            for i in range(4):
                cache.set(f"prune:expired:{i}", "x", 1)
            cache.set("prune:aktif", "y", 3600)
            cache.set("prune:permanen", "p", None)
            time.sleep(2)

            call_command("prune_cache", verbosity=0)

            self.assertIsNone(cache.get("prune:expired:0"))
            self.assertEqual(cache.get("prune:aktif"), "y")
            self.assertEqual(cache.get("prune:permanen"), "p")

            # Tidak ada baris kedaluwarsa yang tertinggal di tabel.
            with connection.cursor() as cur:
                cur.execute(
                    f"SELECT COUNT(*) FROM {caches['default']._table} WHERE expires < %s",
                    [timezone.now()],
                )
                self.assertEqual(cur.fetchone()[0], 0)

    def test_dry_run_deletes_nothing(self):
        import time

        from django.core.cache import cache
        from django.core.management import call_command

        with override_settings(CACHES=self.DB_CACHE):
            caches["default"].clear()
            cache.set("prune:dry", "x", 1)
            time.sleep(2)
            call_command("prune_cache", "--dry-run", verbosity=0)
            # Masih ada di tabel walau sudah kedaluwarsa (dry-run tidak menghapus).
            from django.db import connection

            with connection.cursor() as cur:
                cur.execute(
                    f"SELECT COUNT(*) FROM {caches['default']._table}",
                )
                self.assertGreaterEqual(cur.fetchone()[0], 1)

    def test_command_rejects_non_database_cache(self):
        """Perintah harus menolak (bukan diam-diam salah) pada backend lain."""
        from django.core.management.base import CommandError
        from django.test import override_settings

        from django.core.management import call_command

        with override_settings(
            CACHES={
                "default": {
                    "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                }
            }
        ):
            from django.core.cache import caches as _caches

            _caches["default"]  # pastikan backend baru dimuat
            with self.assertRaises(CommandError):
                call_command("prune_cache", verbosity=0)
