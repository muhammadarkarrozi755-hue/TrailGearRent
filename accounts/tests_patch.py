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
from django.core.cache import cache
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse

from catalog.models import Category, Product

from .models import SecurityEvent
from .roles import ROLE_ADMIN, ROLE_CUSTOMER, assign_role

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