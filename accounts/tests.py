"""Test suite authentication TrailGear.

Fokus: kebijakan password, registrasi, login/logout, rate limiting, CSRF,
SQL injection, XSS, authorization, dan session handling.

Jalankan:  python manage.py test accounts -v 2
"""

import importlib.util
import re
import unittest
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import SecurityEvent

User = get_user_model()

GOOD_PASSWORD = "Kuat!Sekali2026"
LOCMEM = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "trailgear-tests",
    }
}


@override_settings(CACHES=LOCMEM)
class BaseAuthTest(TestCase):
    def setUp(self):
        cache.clear()

    def make_user(self, username="pendaki", email=None, password=GOOD_PASSWORD, **extra):
        return User.objects.create_user(
            username=username,
            email=email or f"{username}@example.com",
            password=password,
            **extra,
        )

    def register_payload(self, **overrides):
        data = {
            "first_name": "Budi",
            "last_name": "Santoso",
            "username": "budisan",
            "email": "budi@example.com",
            "phone_number": "081234567890",
            "password": GOOD_PASSWORD,
            "password_confirmation": GOOD_PASSWORD,
        }
        data.update(overrides)
        return data


class RegistrationTests(BaseAuthTest):
    def test_register_success_creates_user_and_logs_in(self):
        response = self.client.post(reverse("accounts:register"), self.register_payload())

        self.assertRedirects(response, reverse("home"))
        user = User.objects.get(username="budisan")
        self.assertEqual(user.email, "budi@example.com")
        self.assertEqual(user.phone_number, "081234567890")
        self.assertEqual(user.first_name, "Budi")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        # Password di-hash Django (Argon2id), bukan plaintext.
        self.assertNotEqual(user.password, GOOD_PASSWORD)
        self.assertTrue(user.password.startswith("argon2$"))
        self.assertTrue(user.check_password(GOOD_PASSWORD))
        # Langsung terautentikasi
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
        # Security event tercatat
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.REGISTER_SUCCESS, user=user
            ).exists()
        )

    def test_registration_does_not_store_password_in_security_log(self):
        self.client.post(reverse("accounts:register"), self.register_payload())
        dumped = " ".join(SecurityEvent.objects.values_list("description", flat=True))
        self.assertNotIn(GOOD_PASSWORD, dumped)

    def test_password_and_confirmation_not_saved_to_model(self):
        self.client.post(reverse("accounts:register"), self.register_payload())
        user = User.objects.get(username="budisan")
        self.assertFalse(hasattr(user, "password_confirmation"))
        self.assertNotIn(GOOD_PASSWORD, user.__dict__.values())

    def test_duplicate_username_rejected(self):
        self.make_user(username="budisan", email="lain@example.com")
        response = self.client.post(reverse("accounts:register"), self.register_payload())

        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.filter(username__iexact="budisan").count(), 1)
        self.assertNotContains(response, "sudah digunakan")
        self.assertContains(response, "Registrasi gagal. Periksa kembali data yang Anda masukkan.")

    def test_duplicate_username_case_insensitive(self):
        self.make_user(username="BudiSan", email="lain@example.com")
        response = self.client.post(
            reverse("accounts:register"), self.register_payload(username="budisan")
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 1)

    def test_duplicate_email_rejected(self):
        self.make_user(username="lain", email="budi@example.com")
        response = self.client.post(reverse("accounts:register"), self.register_payload())

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "sudah terdaftar")
        self.assertContains(response, "Registrasi gagal. Periksa kembali data yang Anda masukkan.")
        self.assertEqual(User.objects.count(), 1)

    def test_invalid_email_rejected(self):
        response = self.client.post(
            reverse("accounts:register"), self.register_payload(email="bukan-email")
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.exists())

    def test_non_gmail_email_accepted(self):
        response = self.client.post(
            reverse("accounts:register"),
            self.register_payload(email="budi@contoh.co.id"),
        )
        self.assertRedirects(response, reverse("home"))

    def test_phone_number_optional(self):
        response = self.client.post(
            reverse("accounts:register"), self.register_payload(phone_number="")
        )
        self.assertRedirects(response, reverse("home"))
        self.assertEqual(User.objects.get(username="budisan").phone_number, "")

    def test_invalid_phone_number_rejected(self):
        response = self.client.post(
            reverse("accounts:register"), self.register_payload(phone_number="abc")
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.exists())

    def _assert_password_rejected(self, password, confirmation=None):
        response = self.client.post(
            reverse("accounts:register"),
            self.register_payload(
                password=password,
                password_confirmation=password if confirmation is None else confirmation,
            ),
        )
        self.assertEqual(
            response.status_code, 200, f"password {password!r} seharusnya ditolak"
        )
        self.assertFalse(User.objects.exists(), f"password {password!r} lolos validasi")

    def test_password_too_short(self):
        self._assert_password_rejected("Aa1!")

    def test_password_without_uppercase(self):
        self._assert_password_rejected("trail1!gear")

    def test_password_without_lowercase(self):
        self._assert_password_rejected("TRAIL1!GEAR")

    def test_password_without_digit(self):
        self._assert_password_rejected("TrailGear!!")

    def test_password_without_symbol(self):
        self._assert_password_rejected("TrailGear12")

    def test_common_password_rejected(self):
        from django.contrib.auth import password_validation
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError) as ctx:
            password_validation.validate_password("password123", None)
        self.assertIn("password_too_common", [e.code for e in ctx.exception.error_list])
        self.assertIn(
            "django.contrib.auth.password_validation.CommonPasswordValidator",
            [v["NAME"] for v in settings.AUTH_PASSWORD_VALIDATORS],
        )

    def test_numeric_only_password_rejected(self):
        self._assert_password_rejected("1234567890!")

    def test_password_too_long_rejected(self):
        self._assert_password_rejected("Aa1!" + "x" * 130)

    def test_password_similar_to_username_rejected(self):
        self._assert_password_rejected("Budisan123!")

    def test_confirmation_mismatch_rejected(self):
        self._assert_password_rejected(GOOD_PASSWORD, confirmation="Trail!Gear2027")

    def test_registration_rate_limited_after_three_attempts(self):
        for _ in range(3):
            self.client.post(
                reverse("accounts:register"), self.register_payload(username="x!")
            )
        response = self.client.post(
            reverse("accounts:register"), self.register_payload(username="x!")
        )
        self.assertEqual(response.status_code, 429)
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.RATE_LIMIT_REGISTER
            ).exists()
        )
        self.assertFalse(User.objects.exists())


class LoginTests(BaseAuthTest):
    def setUp(self):
        super().setUp()
        self.user = self.make_user()

    def test_login_with_username(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "pendaki", "password": GOOD_PASSWORD},
        )
        self.assertRedirects(response, reverse("home"))
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.LOGIN_SUCCESS, user=self.user
            ).exists()
        )

    def test_login_with_email(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "pendaki@example.com", "password": GOOD_PASSWORD},
        )
        self.assertRedirects(response, reverse("home"))

    def test_login_with_email_case_insensitive(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "PENDAKI@Example.com", "password": GOOD_PASSWORD},
        )
        self.assertRedirects(response, reverse("home"))

    def test_wrong_password_generic_message(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "pendaki", "password": "Salah!Banget1"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "tidak valid")
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_unknown_user_gives_same_message(self):
        wrong_pw = self.client.post(
            reverse("accounts:login"),
            {"username": "pendaki", "password": "Salah!Banget1"},
        )
        unknown = self.client.post(
            reverse("accounts:login"),
            {"username": "tidakada", "password": "Salah!Banget1"},
        )
        content_a = wrong_pw.content.decode()
        content_b = unknown.content.decode()
        # Pesan sama -> tidak ada user enumeration lewat pesan.
        self.assertIn("Username/email atau password tidak valid.", content_a)
        self.assertIn("Username/email atau password tidak valid.", content_b)
        self.assertNotIn("tidak ditemukan", content_b.lower())

    def test_inactive_user_cannot_login_and_event_logged(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.client.post(
            reverse("accounts:login"),
            {"username": "pendaki", "password": GOOD_PASSWORD},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.ACCOUNT_DISABLED, user=self.user
            ).exists()
        )

    def test_login_rate_limited_after_five_failures(self):
        for _ in range(5):
            self.client.post(
                reverse("accounts:login"),
                {"username": "pendaki", "password": "Salah!Banget1"},
            )
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "pendaki", "password": GOOD_PASSWORD},
        )
        self.assertEqual(response.status_code, 429)
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.RATE_LIMIT_LOGIN
            ).exists()
        )

    def test_login_failed_event_logged(self):
        self.client.post(
            reverse("accounts:login"),
            {"username": "pendaki", "password": "Salah!Banget1"},
        )
        event = SecurityEvent.objects.filter(event_type=SecurityEvent.LOGIN_FAILED).first()
        self.assertIsNotNone(event)
        self.assertNotIn("Salah!Banget1", event.description)

    def test_open_redirect_blocked(self):
        response = self.client.post(
            reverse("accounts:login") + "?next=https://evil.example.com/",
            {"username": "pendaki", "password": GOOD_PASSWORD},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("home"))

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)

    def test_logout_then_dashboard_requires_login(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("accounts:login"))
        dashboard = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(dashboard.status_code, 302)
        self.assertIn("/login/", dashboard["Location"])

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/login/"))


class SessionAndCookieTests(BaseAuthTest):
    def setUp(self):
        super().setUp()
        self.user = self.make_user()

    def test_session_cookie_flags(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "pendaki", "password": GOOD_PASSWORD},
        )
        cookie = response.cookies[settings.SESSION_COOKIE_NAME]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        # Secure tidak dipaksa saat dev HTTP
        self.assertFalse(bool(cookie["secure"]))

    def test_session_key_rotates_on_login(self):
        self.client.get(reverse("accounts:login"))
        before = self.client.session.session_key
        self.client.post(
            reverse("accounts:login"),
            {"username": "pendaki", "password": GOOD_PASSWORD},
        )
        after = self.client.session.session_key
        self.assertNotEqual(before, after)

    def test_no_auth_data_in_local_storage(self):
        """Frontend tidak boleh menyimpan kredensial di localStorage."""
        from pathlib import Path

        templates = Path(settings.BASE_DIR) / "templates"
        for path in templates.rglob("*.html"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(
                "localStorage.setItem", text, f"{path.name} memakai localStorage"
            )
            self.assertNotIn(
                "sessionStorage.setItem", text, f"{path.name} memakai sessionStorage"
            )


class SecurityTests(BaseAuthTest):
    def setUp(self):
        super().setUp()
        self.user = self.make_user()

    def test_csrf_protection_enforced(self):
        csrf_client = Client(enforce_csrf_checks=True)
        response = csrf_client.post(
            reverse("accounts:login"),
            {"username": "pendaki", "password": GOOD_PASSWORD},
        )
        self.assertEqual(response.status_code, 403)

    def test_csrf_token_present_in_forms(self):
        for url in (reverse("accounts:login"), reverse("accounts:register")):
            response = self.client.get(url)
            self.assertContains(response, "csrfmiddlewaretoken")

    def test_csrf_middleware_active(self):
        self.assertIn("django.middleware.csrf.CsrfViewMiddleware", settings.MIDDLEWARE)

    def test_sql_injection_in_login_fails(self):
        payloads = [
            "' OR 1=1 --",
            "admin'--",
            "' OR '1'='1",
            "pendaki' OR '1'='1",
        ]
        for payload in payloads:
            response = self.client.post(
                reverse("accounts:login"),
                {"username": payload, "password": payload},
            )
            self.assertEqual(response.status_code, 200)
            self.assertFalse(
                response.wsgi_request.user.is_authenticated,
                f"SQL injection berhasil dengan payload {payload!r}",
            )

    def test_sql_injection_in_registration_does_not_break_orm(self):
        response = self.client.post(
            reverse("accounts:register"),
            self.register_payload(username="Robert'); DROP TABLE accounts_user;--"),
        )
        self.assertEqual(response.status_code, 200)
        # Tabel masih ada dan bisa di-query.
        self.assertEqual(User.objects.count(), 1)

    def test_xss_in_name_is_escaped(self):
        self.client.post(
            reverse("accounts:register"),
            self.register_payload(
                username="xsstest",
                email="xss@example.com",
                first_name="<script>alert('xss')</script>",
            ),
        )
        response = self.client.get(reverse("accounts:dashboard"))
        html = response.content.decode()
        self.assertNotIn("<script>alert('xss')</script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_xss_in_username_error_page_escaped(self):
        response = self.client.post(
            reverse("accounts:register"),
            self.register_payload(username='"><img src=x onerror=alert(1)>'),
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("<img src=x onerror=alert(1)>", response.content.decode())

    def test_authorization_dashboard_only_shows_own_data(self):
        other = self.make_user(username="oranglain", email="lain@example.com")
        SecurityEvent.objects.create(
            user=other,
            event_type=SecurityEvent.LOGIN_SUCCESS,
            status=SecurityEvent.STATUS_SUCCESS,
            ip_address="10.0.0.9",
        )
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertNotContains(response, "oranglain@example.com")
        self.assertNotContains(response, "10.0.0.9")

    def test_regular_user_cannot_open_admin(self):
        self.client.force_login(self.user)
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 302)  # diarahkan ke login admin

    def test_staff_can_open_admin(self):
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        self.client.force_login(self.user)
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 200)

    def test_password_stored_hashed_and_salted(self):
        a = self.make_user(username="salt1", email="salt1@example.com")
        b = self.make_user(username="salt2", email="salt2@example.com")
        self.assertNotEqual(a.password, b.password)  # salt berbeda
        self.assertTrue(a.password.startswith("argon2$"))

    def test_no_jwt_dependency(self):
        self.assertNotIn("rest_framework", settings.INSTALLED_APPS)
        self.assertEqual(settings.SESSION_ENGINE, "django.contrib.sessions.backends.db")
        self.assertEqual(settings.AUTH_USER_MODEL, "accounts.User")


class PasswordChangeTests(BaseAuthTest):
    def setUp(self):
        super().setUp()
        self.user = self.make_user()
        self.client.force_login(self.user)

    def test_password_change_success(self):
        response = self.client.post(
            reverse("accounts:password_change"),
            {
                "current_password": GOOD_PASSWORD,
                "new_password": "Baru!Sekali2027",
                "new_password_confirmation": "Baru!Sekali2027",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Baru!Sekali2027"))
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.PASSWORD_CHANGED, user=self.user
            ).exists()
        )

    def test_wrong_current_password_rejected(self):
        response = self.client.post(
            reverse("accounts:password_change"),
            {
                "current_password": "Salah!Banget1",
                "new_password": "Baru!Sekali2027",
                "new_password_confirmation": "Baru!Sekali2027",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(GOOD_PASSWORD))

    def test_weak_new_password_rejected(self):
        response = self.client.post(
            reverse("accounts:password_change"),
            {
                "current_password": GOOD_PASSWORD,
                "new_password": "lemah",
                "new_password_confirmation": "lemah",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(GOOD_PASSWORD))


class MemberAreaTests(BaseAuthTest):
    """Area member: homepage setelah login, dropdown akun, Pengaturan, Transaksi."""

    def setUp(self):
        super().setUp()
        self.user = self.make_user(
            first_name="Budi", last_name="Santoso", phone_number="081200001111"
        )

    def test_login_redirects_to_homepage(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "pendaki", "password": GOOD_PASSWORD},
        )
        self.assertRedirects(response, reverse("home"))
        homepage = self.client.get(reverse("home"))
        self.assertEqual(homepage.status_code, 200)
        # Header menampilkan nama user + menu akun, bukan tombol "Masuk"
        self.assertContains(homepage, 'id="accountItem"')
        self.assertContains(homepage, "pendaki")
        self.assertContains(homepage, "Transaksi")
        self.assertContains(homepage, "Pengaturan")
        self.assertContains(homepage, "Logout")

    def test_homepage_for_guest_shows_login_link_only(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'id="accountItem"')
        self.assertContains(response, "Masuk")

    def test_settings_requires_login(self):
        response = self.client.get(reverse("accounts:settings"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_settings_page_loads_with_current_values(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:settings"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "pendaki@example.com")
        self.assertContains(response, "081200001111")

    def test_settings_update_profile(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("accounts:settings"),
            {
                "first_name": "Budi",
                "last_name": "Pratama",
                "email": "budi.baru@contoh.co.id",
                "phone_number": "081299998888",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.last_name, "Pratama")
        self.assertEqual(self.user.email, "budi.baru@contoh.co.id")
        self.assertEqual(self.user.phone_number, "081299998888")

    def test_settings_rejects_duplicate_email(self):
        self.make_user(username="lain", email="dipakai@contoh.co.id")
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("accounts:settings"),
            {
                "first_name": "Budi",
                "last_name": "Santoso",
                "email": "dipakai@contoh.co.id",
                "phone_number": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "pendaki@example.com")

    def test_settings_rejects_invalid_phone(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("accounts:settings"),
            {
                "first_name": "Budi",
                "last_name": "Santoso",
                "email": "pendaki@example.com",
                "phone_number": "bukan-nomor",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.phone_number, "081200001111")

    def test_settings_escapes_xss(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("accounts:settings"),
            {
                "first_name": "<script>alert('x')</script>",
                "last_name": "Santoso",
                "email": "pendaki@example.com",
                "phone_number": "",
            },
        )
        self.assertNotIn("<script>alert('x')</script>", response.content.decode())
        self.assertIn("&lt;script&gt;", response.content.decode())

    def test_transaction_requires_login(self):
        response = self.client.get(reverse("accounts:transaction_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_transaction_page_shows_empty_state(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:transaction_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Belum ada transaksi")

    def test_logout_from_header_menu_works(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("accounts:login"))


class RoleSystemTests(BaseAuthTest):
    """Role berbasis Django Groups + proteksi dashboard."""

    def setUp(self):
        super().setUp()
        from accounts.roles import ensure_roles

        ensure_roles()
        self.customer = self.make_user(username="cust", email="cust@contoh.co.id")
        self.cashier = self.make_user(username="kasir", email="kasir@contoh.co.id")
        self.admin = self.make_user(username="adm", email="adm@contoh.co.id")
        self.client_user = self.make_user(username="plain", email="plain@contoh.co.id")
        from accounts.roles import ROLE_ADMIN, ROLE_CASHIER, ROLE_CUSTOMER, assign_role

        assign_role(self.customer, ROLE_CUSTOMER)
        assign_role(self.cashier, ROLE_CASHIER)
        assign_role(self.admin, ROLE_ADMIN)

    def test_three_roles_exist_as_groups(self):
        from django.contrib.auth.models import Group

        names = set(Group.objects.values_list("name", flat=True))
        self.assertTrue({"Customer", "Cashier", "Admin"}.issubset(names))

    def test_no_boolean_role_fields_on_user(self):
        field_names = {f.name for f in User._meta.get_fields()}
        for bad in ("is_customer", "is_cashier", "is_admin"):
            self.assertNotIn(bad, field_names)

    def test_registration_assigns_customer_role(self):
        self.client.post(
            reverse("accounts:register"),
            self.register_payload(username="baru", email="baru@contoh.co.id"),
        )
        from accounts.roles import primary_role

        user = User.objects.get(username="baru")
        self.assertEqual(primary_role(user), "Customer")

    def test_customer_blocked_from_admin_dashboard(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse("accounts:admin_dashboard"))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.ACCESS_DENIED, user=self.customer
            ).exists()
        )

    def test_customer_blocked_from_cashier_dashboard(self):
        self.client.force_login(self.customer)
        self.assertEqual(
            self.client.get(reverse("accounts:cashier_dashboard")).status_code, 404
        )

    def test_cashier_can_open_cashier_dashboard_only(self):
        self.client.force_login(self.cashier)
        self.assertEqual(
            self.client.get(reverse("accounts:cashier_dashboard")).status_code, 200
        )
        self.assertEqual(
            self.client.get(reverse("accounts:admin_dashboard")).status_code, 404
        )

    def test_admin_can_open_both_dashboards(self):
        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.get(reverse("accounts:admin_dashboard")).status_code, 200
        )
        self.assertEqual(
            self.client.get(reverse("accounts:cashier_dashboard")).status_code, 200
        )

    def test_user_without_role_blocked_everywhere(self):
        self.client.force_login(self.client_user)
        self.assertEqual(
            self.client.get(reverse("accounts:admin_dashboard")).status_code, 404
        )
        self.assertEqual(
            self.client.get(reverse("accounts:cashier_dashboard")).status_code, 404
        )

    def test_superuser_bypasses_role_check(self):
        su = User.objects.create_superuser(
            username="root", email="root@contoh.co.id", password=GOOD_PASSWORD
        )
        self.client.force_login(su)
        self.assertEqual(
            self.client.get(reverse("accounts:admin_dashboard")).status_code, 200
        )

    def test_anonymous_redirected_to_login(self):
        for name in ("accounts:admin_dashboard", "accounts:cashier_dashboard"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 404)
            self.assertNotIn("Location", response)

    def test_admin_dashboard_shows_real_users_not_demo_data(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("accounts:admin_dashboard"))
        html = response.content.decode()
        self.assertIn("Total User", html)
        self.assertNotIn("Rina Kartika", html)   # data demo dashboard.js
        self.assertNotIn("Bagus Setiawan", html)

        # Daftar user asli ada di halaman menu Users (bukan ditumpuk di dashboard)
        users_html = self.client.get(reverse("accounts:admin_users")).content.decode()
        self.assertIn("kasir", users_html)          # user asli dari DB
        self.assertIn("Customer", users_html)       # badge role

    def test_cashier_dashboard_has_no_demo_data(self):
        self.client.force_login(self.cashier)
        html = self.client.get(reverse("accounts:cashier_dashboard")).content.decode()
        self.assertNotIn("Rina Kartika", html)
        self.assertIn("Belum ada", html)

    def test_setrole_command(self):
        from django.core.management import call_command

        call_command("setrole", "plain", "Cashier")
        from accounts.roles import primary_role

        self.client_user.refresh_from_db()
        self.assertEqual(primary_role(self.client_user), "Cashier")

    def test_assign_role_exclusive_replaces_other_roles(self):
        from accounts.roles import ROLE_CASHIER, ROLE_CUSTOMER, assign_role, primary_role

        assign_role(self.customer, ROLE_CASHIER)
        self.assertEqual(primary_role(self.customer), "Cashier")
        self.assertFalse(self.customer.groups.filter(name=ROLE_CUSTOMER).exists())

    def test_assign_role_add_keeps_other_roles(self):
        from accounts.roles import ROLE_ADMIN, ROLE_CUSTOMER, assign_role, primary_role

        assign_role(self.customer, ROLE_ADMIN, exclusive=False)
        self.assertEqual(primary_role(self.customer), "Admin")
        self.assertTrue(self.customer.groups.filter(name=ROLE_CUSTOMER).exists())

    def test_login_redirects_admin_to_admin_dashboard(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "adm", "password": GOOD_PASSWORD},
        )
        self.assertRedirects(response, reverse("accounts:admin_dashboard"))

    def test_login_redirects_cashier_to_cashier_dashboard(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "kasir", "password": GOOD_PASSWORD},
        )
        self.assertRedirects(response, reverse("accounts:cashier_dashboard"))

    def test_login_redirects_customer_to_home(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "cust", "password": GOOD_PASSWORD},
        )
        self.assertRedirects(response, reverse("home"))

    def test_authenticated_admin_visiting_login_goes_to_dashboard(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("accounts:login"))
        self.assertRedirects(response, reverse("accounts:admin_dashboard"))

    def test_next_parameter_still_wins_over_role_redirect(self):
        response = self.client.post(
            reverse("accounts:login") + "?next=/settings/",
            {"username": "adm", "password": GOOD_PASSWORD},
        )
        self.assertRedirects(response, "/settings/")

    def test_staff_sees_dashboard_link_in_account_menu(self):
        self.client.force_login(self.admin)
        html = self.client.get(reverse("home")).content.decode()
        self.assertIn("Dashboard Admin", html)
        self.assertIn(reverse("accounts:admin_dashboard"), html)

    def test_customer_does_not_see_dashboard_links(self):
        self.client.force_login(self.customer)
        html = self.client.get(reverse("home")).content.decode()
        self.assertNotIn("Dashboard Admin", html)
        self.assertNotIn("Dashboard Kasir", html)

class AccountLockoutTests(BaseAuthTest):
    """Temporary account lockout: lapisan kedua di atas rate limiting."""

    def setUp(self):
        super().setUp()
        self.user = self.make_user(username="lockuser", email="lock@contoh.co.id")

    def attempt(self, password, identifier="lockuser"):
        """Login gagal/berhasil.

        cache.clear() memisahkan pengujian lockout dari rate limiting IP,
        karena rate limit 5/10 menit akan menutup jalur sebelum 10 kegagalan.
        """
        cache.clear()
        return self.client.post(
            reverse("accounts:login"),
            {"username": identifier, "password": password},
        )

    def lock_now(self, minutes=15):
        self.user.locked_until = timezone.now() + timedelta(minutes=minutes)
        self.user.save(update_fields=["locked_until"])

    # --- Test 1: increment ------------------------------------------------
    def test_failed_attempt_increments_counter(self):
        response = self.attempt("Salah#Banget1")
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.failed_login_attempts, 1)

    # --- Test 2: success resets -------------------------------------------
    def test_successful_login_resets_counter(self):
        self.user.failed_login_attempts = 5
        self.user.save(update_fields=["failed_login_attempts"])
        response = self.attempt(GOOD_PASSWORD)
        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual(self.user.failed_login_attempts, 0)
        self.assertIsNone(self.user.locked_until)

    # --- Test 3: threshold ------------------------------------------------
    def test_threshold_locks_account(self):
        for _ in range(10):
            self.attempt("Salah#Banget1")
        self.user.refresh_from_db()
        self.assertEqual(self.user.failed_login_attempts, 10)
        self.assertIsNotNone(self.user.locked_until)
        self.assertTrue(self.user.is_locked)
        sisa = self.user.locked_until - timezone.now()
        self.assertGreater(sisa, timedelta(minutes=14))
        self.assertLessEqual(sisa, timedelta(minutes=15))

    # --- Test 4: correct password while locked ----------------------------
    def test_correct_password_rejected_while_locked(self):
        self.lock_now()
        response = self.attempt(GOOD_PASSWORD)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Username/email atau password tidak valid.")
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        # sesi tidak dibuat
        self.assertNotIn("_auth_user_id", self.client.session)

    # --- Test 5: wrong password while locked (tidak memperpanjang) --------
    def test_wrong_password_while_locked_is_rejected_without_extending(self):
        self.lock_now(minutes=10)
        self.user.refresh_from_db()
        locked_before = self.user.locked_until

        response = self.attempt("Salah#Banget1")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Username/email atau password tidak valid.")

        self.user.refresh_from_db()
        self.assertEqual(self.user.locked_until, locked_before)
        self.assertEqual(self.user.failed_login_attempts, 0)

    # --- Test 6: lock expiration -----------------------------------------
    def test_lock_expires_allows_login(self):
        self.user.locked_until = timezone.now() - timedelta(seconds=5)
        self.user.failed_login_attempts = 10
        self.user.save(update_fields=["locked_until", "failed_login_attempts"])

        response = self.attempt(GOOD_PASSWORD)
        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.locked_until)
        self.assertEqual(self.user.failed_login_attempts, 0)

    # --- Test 7: rate limiting tetap berjalan -----------------------------
    def test_rate_limiting_still_blocks_sixth_attempt(self):
        for _ in range(5):
            self.client.post(
                reverse("accounts:login"),
                {"username": "lockuser", "password": "Salah#Banget1"},
            )
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "lockuser", "password": "Salah#Banget1"},
        )
        self.assertEqual(response.status_code, 429)
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.RATE_LIMIT_LOGIN
            ).exists()
        )

    # --- Test 8: pesan generik, tanpa kebocoran ---------------------------
    def test_error_messages_do_not_leak_internal_details(self):
        known = self.attempt("Salah#Banget1", identifier="lockuser")
        unknown = self.attempt("Salah#Banget1", identifier="tidak_ada_user_zz")

        msg_known = known.content.decode()
        msg_unknown = unknown.content.decode()
        self.assertIn("Username/email atau password tidak valid.", msg_known)
        self.assertIn("Username/email atau password tidak valid.", msg_unknown)
        for bodi in (msg_known, msg_unknown):
            self.assertNotIn("failed_login_attempts", bodi)
            self.assertNotIn("locked_until", bodi)
            self.assertNotIn("threshold", bodi)

    def test_locked_message_is_safe(self):
        self.lock_now()
        response = self.attempt(GOOD_PASSWORD)
        html = response.content.decode()
        pesan = re.search(r'id="authMsg"[^>]*>([^<]*)<', html).group(1).strip()

        self.assertEqual(
            pesan, "Username/email atau password tidak valid."
        )
        # Pesan tidak memuat angka (counter/timestamp) maupun istilah internal.
        self.assertFalse(any(ch.isdigit() for ch in pesan))
        self.assertNotIn("locked", pesan.lower())
        self.assertNotIn("attempt", pesan.lower())

    # --- Test 9: security logging ----------------------------------------
    def test_account_locked_event_logged_without_sensitive_data(self):
        for _ in range(10):
            self.attempt("Salah#Banget1")

        event = SecurityEvent.objects.filter(
            event_type=SecurityEvent.ACCOUNT_LOCKED
        ).first()
        self.assertIsNotNone(event)
        self.assertEqual(event.user, self.user)
        self.assertEqual(event.status, SecurityEvent.STATUS_BLOCKED)
        self.assertEqual(event.ip_address, "127.0.0.1")
        self.assertNotIn("Salah#Banget1", event.description or "")
        self.assertNotIn("password", (event.description or "").lower())

    def test_existing_users_still_login_normally(self):
        fresh = self.make_user(username="userbaru", email="userbaru@contoh.co.id")
        cache.clear()
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "userbaru", "password": GOOD_PASSWORD},
        )
        self.assertEqual(response.status_code, 302)
        fresh.refresh_from_db()
        self.assertEqual(fresh.failed_login_attempts, 0)
        self.assertIsNone(fresh.locked_until)

class PasswordExpiryTests(BaseAuthTest):
    """Password expiry (adaptasi MySQL PASSWORD EXPIRE INTERVAL 30 DAY)."""

    def setUp(self):
        super().setUp()
        self.user = self.make_user(username="expuser", email="exp@contoh.co.id")

    # --- helper -----------------------------------------------------------
    def set_age(self, days):
        User.objects.filter(pk=self.user.pk).update(
            password_changed_at=timezone.now() - timedelta(days=days)
        )
        self.user.refresh_from_db()

    def login(self, username="expuser", password=GOOD_PASSWORD):
        cache.clear()
        return self.client.post(
            reverse("accounts:login"), {"username": username, "password": password}
        )

    # --- 1. user baru punya password_changed_at ---------------------------
    def test_new_user_has_password_changed_at(self):
        self.assertIsNotNone(self.user.password_changed_at)

        cache.clear()
        response = self.client.post(
            reverse("accounts:register"),
            self.register_payload(username="pwreg", email="pwreg@contoh.co.id"),
        )
        self.assertEqual(response.status_code, 302)
        baru = User.objects.get(username="pwreg")
        self.assertIsNotNone(baru.password_changed_at)
        self.assertFalse(baru.password_expired)

    # --- 2. belum expired -> login normal ---------------------------------
    def test_not_expired_can_login_normally(self):
        self.set_age(1)
        self.assertFalse(self.user.password_expired)

        response = self.login()
        self.assertEqual(response.status_code, 302)
        dashboard = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(dashboard.status_code, 200)

    # --- 3. tepat/lebih dari 30 hari -> expired ---------------------------
    def test_exactly_thirty_days_is_expired(self):
        self.set_age(30)
        self.assertTrue(self.user.password_expired)

    def test_more_than_thirty_days_is_expired(self):
        self.set_age(31)
        self.assertTrue(self.user.password_expired)

    def test_twenty_nine_days_still_valid(self):
        self.set_age(29)
        self.assertFalse(self.user.password_expired)

    def test_config_is_used_not_hardcoded(self):
        from django.test import override_settings

        self.set_age(10)
        self.assertFalse(self.user.password_expired)
        with override_settings(PASSWORD_MAX_AGE_DAYS=7):
            self.assertTrue(self.user.password_expired)

    # --- 4. user expired diarahkan ke change-password ---------------------
    def test_expired_user_redirected_to_change_password(self):
        self.set_age(31)
        self.login()

        response = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:password_change"), response["Location"])
        # State "expired" tidak lagi dibawa lewat query string (bisa dipalsukan klien).
        self.assertNotIn("expired=1", response["Location"])
        self.assertEqual(response["Location"], reverse("accounts:password_change"))

    # --- 4b. ?expired=1 tidak bisa dipakai untuk memalsukan banner --------
    def test_forged_expired_query_param_does_not_show_expired_notice(self):
        """User yang password-nya masih berlaku tidak boleh melihat banner kedaluwarsa."""
        self.set_age(1)
        self.assertFalse(self.user.password_expired)
        self.login()

        response = self.client.get(reverse("accounts:password_change") + "?expired=1")
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "kedaluwarsa")
        self.assertFalse(response.context["expired"])

    # --- 5. tidak bisa bypass dengan membuka URL lain ---------------------
    def test_expired_user_cannot_bypass_protected_pages(self):
        self.set_age(31)
        self.login()

        for url in (
            reverse("accounts:dashboard"),
            reverse("accounts:admin_dashboard"),
            reverse("accounts:cashier_dashboard"),
            reverse("accounts:settings"),
            reverse("accounts:transaction_list"),
            "/",
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302, f"{url} tidak dialihkan")
                self.assertIn(reverse("accounts:password_change"), response["Location"])

    def test_change_password_page_is_allowed_when_expired(self):
        self.set_age(31)
        self.login()
        response = self.client.get(reverse("accounts:password_change"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "kedaluwarsa")

    # --- 6. ganti password -> timestamp diperbarui ------------------------
    def test_password_change_updates_timestamp(self):
        self.set_age(31)
        self.login()
        lama = self.user.password_changed_at

        response = self.client.post(
            reverse("accounts:password_change"),
            {
                "current_password": GOOD_PASSWORD,
                "new_password": "Baru!Sekali2027",
                "new_password_confirmation": "Baru!Sekali2027",
            },
        )
        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Baru!Sekali2027"))
        self.assertGreater(self.user.password_changed_at, lama)
        self.assertFalse(self.user.password_expired)

    # --- 7. setelah ganti password, dashboard bisa diakses ----------------
    def test_dashboard_accessible_after_password_change(self):
        self.set_age(31)
        self.login()
        self.client.post(
            reverse("accounts:password_change"),
            {
                "current_password": GOOD_PASSWORD,
                "new_password": "Baru!Sekali2027",
                "new_password_confirmation": "Baru!Sekali2027",
            },
        )
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(response.status_code, 200)

    def test_settings_blocked_when_expired(self):
        """Halaman pengaturan juga diblokir selama password expired."""
        self.set_age(31)
        self.login()
        response = self.client.get(reverse("accounts:settings"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:password_change"), response["Location"])

    # --- 8. account lockout Phase 1 tetap bekerja -------------------------
    def test_account_lockout_still_works(self):
        self.set_age(1)  # password masih valid
        User.objects.filter(pk=self.user.pk).update(
            failed_login_attempts=10,
            locked_until=timezone.now() + timedelta(minutes=15),
        )
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Username/email atau password tidak valid.")

    def test_expired_user_can_still_logout(self):
        self.set_age(31)
        self.login()
        response = self.client.post(reverse("accounts:logout"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(reverse("accounts:dashboard")).status_code, 302)

    def test_expiry_not_logged_as_password_leak(self):
        self.set_age(31)
        self.login()
        self.client.get(reverse("accounts:dashboard"))
        dump = " ".join(SecurityEvent.objects.values_list("description", flat=True))
        self.assertNotIn(GOOD_PASSWORD, dump)
        self.assertNotIn("password_changed_at=", dump)


class AdminAreaPagesTest(TestCase):
    """Layout admin baru: satu halaman per menu sidebar."""

    ADMIN_PAGES = [
        "accounts:admin_dashboard",
        "accounts:admin_users",
        "accounts:admin_staff",
        "accounts:admin_products",
        "accounts:admin_rentals",
        "accounts:admin_payments",
        "accounts:admin_security",
        "accounts:admin_reports",
    ]

    @classmethod
    def setUpTestData(cls):
        from accounts.roles import ROLE_ADMIN, ROLE_CUSTOMER, assign_role
        from catalog.models import Category, Product

        cls.admin = User.objects.create_user(
            username="admin_area", email="admin_area@example.com", password=GOOD_PASSWORD
        )
        assign_role(cls.admin, ROLE_ADMIN)

        cls.customer = User.objects.create_user(
            username="cust_area", email="cust_area@example.com", password=GOOD_PASSWORD
        )
        assign_role(cls.customer, ROLE_CUSTOMER)

        cls.category = Category.objects.create(name="Kategori QA", slug="kategori-qa")
        cls.product = Product.objects.create(
            category=cls.category,
            name="Tenda QA",
            slug="tenda-qa",
            price_per_day=10000,
        )

    def test_admin_pages_render_with_sidebar(self):
        self.client.force_login(self.admin)
        for name in self.ADMIN_PAGES:
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "admin-nav-label")

    def test_each_page_marks_its_own_menu_active(self):
        from accounts.views import admin_staff  # noqa: F401  (import sanity)

        self.client.force_login(self.admin)
        response = self.client.get(reverse("accounts:admin_products"))
        self.assertContains(response, 'href="/dashboard/admin/products/" class="active"')
        response = self.client.get(reverse("accounts:admin_users"))
        self.assertContains(response, 'href="/dashboard/admin/users/" class="active"')

    def test_non_admin_cannot_open_admin_pages(self):
        self.client.force_login(self.customer)
        for name in self.ADMIN_PAGES:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 404)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(reverse("accounts:admin_users"))
        self.assertEqual(response.status_code, 404)
        self.assertNotIn("Location", response)

    def test_user_toggle_deactivates_and_cannot_toggle_self(self):
        from accounts.roles import ROLE_CUSTOMER, assign_role

        victim = User.objects.create_user(
            username="victim_area", email="victim_area@example.com", password=GOOD_PASSWORD
        )
        assign_role(victim, ROLE_CUSTOMER)
        self.client.force_login(self.admin)

        self.client.post(reverse("accounts:admin_user_toggle", args=[victim.pk]))
        victim.refresh_from_db()
        self.assertFalse(victim.is_active)

        self.client.post(reverse("accounts:admin_user_toggle", args=[self.admin.pk]))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_users_page_filters_by_role(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("accounts:admin_users"), {"role": "Customer"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-search="cust_area')
        # admin_area tetap muncul di header (akun login), tapi tidak di tabel
        self.assertNotContains(response, 'data-search="admin_area')

    def test_products_page_lists_items(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("accounts:admin_products"))
        self.assertContains(response, "Tenda QA")


class CashierCustomersPageTests(TestCase):
    """Halaman Pelanggan pada sidebar kasir."""

    @classmethod
    def setUpTestData(cls):
        from accounts.roles import ROLE_ADMIN, ROLE_CASHIER, ROLE_CUSTOMER, assign_role

        cls.cashier = User.objects.create_user(
            username="kasir_pel", email="kasir_pel@example.com", password=GOOD_PASSWORD
        )
        assign_role(cls.cashier, ROLE_CASHIER)

        cls.admin = User.objects.create_user(
            username="admin_pel", email="admin_pel@example.com", password=GOOD_PASSWORD
        )
        assign_role(cls.admin, ROLE_ADMIN)

        cls.customer = User.objects.create_user(
            username="pelanggan_a",
            email="pelanggan_a@example.com",
            password=GOOD_PASSWORD,
            first_name="Siti",
            last_name="Rahma",
        )
        assign_role(cls.customer, ROLE_CUSTOMER)

        cls.customer2 = User.objects.create_user(
            username="pelanggan_b", email="pelanggan_b@example.com", password=GOOD_PASSWORD
        )
        assign_role(cls.customer2, ROLE_CUSTOMER)

        from datetime import date, timedelta

        from rentals.models import RentalOrder

        today = date.today()
        cls.active_order = RentalOrder.objects.create(
            user=cls.customer,
            full_name="Siti Rahma",
            phone_number="081200000001",
            id_card_number="3301234567890001",
            pickup_plan_date=today - timedelta(days=2),
            return_plan_date=today,
            status=RentalOrder.Status.DIAMBIL,
        )
        cls.late_order = RentalOrder.objects.create(
            user=cls.customer2,
            full_name="Budi Late",
            phone_number="081200000002",
            id_card_number="3301234567890002",
            pickup_plan_date=today - timedelta(days=10),
            return_plan_date=today - timedelta(days=4),
            actual_return_date=today - timedelta(days=2),
            overdue_days=2,
            overdue_fine=50000,
            total_fine=50000,
            fine_payment_status=RentalOrder.FinePaymentStatus.MENUNGGU_PEMBAYARAN,
            status=RentalOrder.Status.KEMBALI,
        )

    def test_cashier_sees_customer_list(self):
        self.client.force_login(self.cashier)
        response = self.client.get(reverse("accounts:cashier_customers"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "pelanggan_a")
        self.assertContains(response, "3301********0001")
        self.assertNotContains(response, "3301234567890001")
        self.assertContains(response, "081200000001")
        self.assertContains(response, "Selalu Tepat Waktu")
        self.assertContains(response, "Pernah Terlambat")

    def test_admin_can_access_customers_page(self):
        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.get(reverse("accounts:cashier_customers")).status_code, 200
        )

    def test_search_by_nik_and_phone(self):
        self.client.force_login(self.cashier)
        response = self.client.post(
            reverse("accounts:cashier_customers"), {"q": "3301234567890002"}
        )
        self.assertContains(response, "pelanggan_b")
        self.assertNotContains(response, "pelanggan_a")

        response = self.client.post(
            reverse("accounts:cashier_customers"), {"q": "081200000001"}
        )
        self.assertContains(response, "pelanggan_a")
        self.assertNotContains(response, "pelanggan_b")

        resp_last4 = self.client.post(
            reverse("accounts:cashier_customers"), {"q": "0002"}
        )
        self.assertContains(resp_last4, "pelanggan_b")
        resp_62 = self.client.post(
            reverse("accounts:cashier_customers"), {"q": "+6281200000001"}
        )
        self.assertContains(resp_62, "pelanggan_a")

    def test_tab_active_and_overdue_filters(self):
        self.client.force_login(self.cashier)
        active = self.client.get(
            reverse("accounts:cashier_customers"), {"tab": "active"}
        )
        self.assertContains(active, "pelanggan_a")
        self.assertNotContains(active, "pelanggan_b")

        overdue = self.client.get(
            reverse("accounts:cashier_customers"), {"tab": "overdue"}
        )
        self.assertContains(overdue, "pelanggan_b")
        self.assertNotContains(overdue, "pelanggan_a")

    def test_customer_forbidden(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse("accounts:cashier_customers"))
        self.assertEqual(response.status_code, 404)

    def test_anonymous_redirected(self):
        response = self.client.get(reverse("accounts:cashier_customers"))
        self.assertEqual(response.status_code, 404)
        self.assertNotIn("Location", response)

    def test_sidebar_link_points_to_customers_page(self):
        self.client.force_login(self.cashier)
        html = self.client.get(reverse("accounts:cashier_dashboard")).content.decode()
        self.assertIn(reverse("accounts:cashier_customers"), html)


class PasswordVisibilityToggleTests(TestCase):
    """Seluruh form input password memiliki tombol lihat/sembunyikan password."""

    def setUp(self):
        from accounts.roles import ROLE_CUSTOMER, assign_role

        self.user = User.objects.create_user(
            username="toggle_user",
            email="toggle@example.com",
            password=GOOD_PASSWORD,
        )
        assign_role(self.user, ROLE_CUSTOMER)

    def test_login_page_has_password_toggle(self):
        response = self.client.get(reverse("accounts:login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="pass-toggle" data-pass-toggle', count=1)

    def test_register_page_has_password_toggles(self):
        response = self.client.get(reverse("accounts:register"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="pass-toggle" data-pass-toggle', count=2)

    def test_password_change_page_has_password_toggles(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:password_change"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="pass-toggle" data-pass-toggle', count=3)

    def test_settings_page_has_password_toggles(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:settings"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="pass-toggle" data-pass-toggle', count=3)


class UserAccessReviewTests(TestCase):
    """Pengujian laporan User Access Review (UAR) pada halaman Keamanan Admin."""

    def setUp(self):
        from accounts.roles import ROLE_ADMIN, ROLE_CASHIER, ROLE_CUSTOMER, assign_role

        self.admin = User.objects.create_user(
            username="uar_admin",
            email="uar_admin@example.com",
            password=GOOD_PASSWORD,
            is_staff=True,
        )
        assign_role(self.admin, ROLE_ADMIN)

        self.cashier = User.objects.create_user(
            username="uar_cashier",
            email="uar_cashier@example.com",
            password=GOOD_PASSWORD,
            is_staff=False,
        )
        assign_role(self.cashier, ROLE_CASHIER)

        # Simulasi akun Customer dengan privilege berlebih (is_staff=True akibat drift)
        self.overprivileged = User.objects.create_user(
            username="uar_excess",
            email="uar_excess@example.com",
            password=GOOD_PASSWORD,
        )
        assign_role(self.overprivileged, ROLE_CUSTOMER)
        User.objects.filter(pk=self.overprivileged.pk).update(is_staff=True)
        self.overprivileged.refresh_from_db()

    def test_admin_security_renders_uar_and_detects_excess_privilege(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("accounts:admin_security"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, "Laporan User Access Review (UAR) — Akun Aplikasi"
        )
        self.assertContains(
            response, "Laporan User Access Review (UAR) — Role DBMS PostgreSQL"
        )
        self.assertContains(response, "MAINTAIN (Pertahankan Akses)")
        self.assertContains(response, "DOWNGRADE PRIVILEGE (Cabut is_staff)")


class AdminUserManageAndRateLimitResetTests(TestCase):
    """Pengujian fitur Tambah Staff/User, Kelola Akun, & Reset Rate Limit IP di Dashboard Admin."""

    def setUp(self):
        from accounts.roles import ROLE_ADMIN, ROLE_CUSTOMER, assign_role

        self.admin = User.objects.create_user(
            username="adm_mgr",
            email="adm_mgr@example.com",
            password=GOOD_PASSWORD,
        )
        assign_role(self.admin, ROLE_ADMIN)

        self.customer = User.objects.create_user(
            username="cust_mgr",
            email="cust_mgr@example.com",
            password=GOOD_PASSWORD,
        )
        assign_role(self.customer, ROLE_CUSTOMER)

    def test_admin_can_add_staff_via_dashboard(self):
        from accounts.roles import primary_role

        self.client.force_login(self.admin)
        get_res = self.client.get(reverse("accounts:admin_user_add") + "?role=Cashier")
        self.assertEqual(get_res.status_code, 200)

        post_res = self.client.post(
            reverse("accounts:admin_user_add"),
            {
                "username": "kasir_baru",
                "email": "kasir_baru@example.com",
                "first_name": "Budi",
                "last_name": "Kasir",
                "phone_number": "081234567890",
                "role": "Cashier",
                "password": GOOD_PASSWORD,
                "password_confirmation": GOOD_PASSWORD,
            },
        )
        self.assertRedirects(post_res, reverse("accounts:admin_staff"))
        created = User.objects.get(username="kasir_baru")
        self.assertEqual(primary_role(created), "Cashier")
        self.assertFalse(created.is_staff)

    def test_admin_can_manage_user_role_and_unlock(self):
        from accounts.roles import primary_role

        self.client.force_login(self.admin)
        manage_url = reverse("accounts:admin_user_manage", args=[self.customer.pk])
        self.assertEqual(self.client.get(manage_url).status_code, 200)

        # Ubah role Customer -> Cashier
        post_res = self.client.post(
            manage_url,
            {
                "action": "profile_role",
                "email": self.customer.email,
                "first_name": "Pelanggan",
                "last_name": "Naik",
                "phone_number": "081299998888",
                "address": "Jl. Mawar 1",
                "role": "Cashier",
                "is_active": "1",
            },
        )
        self.assertRedirects(post_res, manage_url)
        self.customer.refresh_from_db()
        self.assertEqual(primary_role(self.customer), "Cashier")

        # Buka kunci akun
        self.customer.failed_login_attempts = 10
        self.customer.save(update_fields=["failed_login_attempts"])
        self.client.post(manage_url, {"action": "unlock"})
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.failed_login_attempts, 0)

    def test_admin_cannot_demote_or_deactivate_self(self):
        from accounts.roles import primary_role

        self.client.force_login(self.admin)
        manage_url = reverse("accounts:admin_user_manage", args=[self.admin.pk])
        self.client.post(
            manage_url,
            {
                "action": "profile_role",
                "email": self.admin.email,
                "role": "Customer",
                "is_active": "0",
            },
        )
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertEqual(primary_role(self.admin), "Admin")

    def test_django_admin_user_pages_no_longer_forbidden_for_admin_role(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/admin/accounts/user/add/").status_code, 200)
        self.assertEqual(
            self.client.get(f"/admin/accounts/user/{self.customer.pk}/change/").status_code,
            200,
        )

    def test_admin_can_reset_ratelimit_ip_from_web(self):
        from accounts import ratelimit

        for _ in range(5):
            ratelimit.register_bump("127.0.0.1")
        self.assertTrue(ratelimit.register_blocked("127.0.0.1"))

        self.client.force_login(self.admin)
        res = self.client.post(
            reverse("accounts:admin_reset_ratelimit"),
            {"ip": "127.0.0.1"},
        )
        self.assertRedirects(res, reverse("accounts:admin_security"))
        self.assertFalse(ratelimit.register_blocked("127.0.0.1"))
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=self.admin,
                event_type=SecurityEvent.ADMIN_SECURITY_OVERRIDE,
                status=SecurityEvent.STATUS_SUCCESS,
                description__contains="reset_ratelimit_ip",
            ).exists()
        )

    def test_admin_user_role_change_and_toggle_are_logged(self):
        self.client.force_login(self.admin)
        manage_url = reverse("accounts:admin_user_manage", args=[self.customer.pk])
        self.client.post(
            manage_url,
            {
                "action": "profile_role",
                "email": self.customer.email,
                "first_name": "Audit",
                "last_name": "Target",
                "phone_number": "081234567890",
                "address": "Jl. Audit 8",
                "role": "Cashier",
                "is_active": "1",
            },
        )
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=self.admin,
                event_type=SecurityEvent.ADMIN_USER_UPDATED,
                status=SecurityEvent.STATUS_SUCCESS,
                description__contains="role=Customer->Cashier",
            ).exists()
        )

        self.client.post(reverse("accounts:admin_user_toggle", args=[self.customer.pk]))
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=self.admin,
                event_type=SecurityEvent.ADMIN_USER_UPDATED,
                status=SecurityEvent.STATUS_SUCCESS,
                description__contains="action=toggle_active",
            ).exists()
        )


class AdminDashboardComprehensiveSecurityTests(TestCase):
    """Pengujian fitur baru & perbaikan bug Dashboard Admin beserta kontrol keamanannya."""

    @classmethod
    def setUpTestData(cls):
        from accounts.roles import ROLE_ADMIN, ROLE_CASHIER, ROLE_CUSTOMER, assign_role
        from catalog.models import Category, Product

        cls.admin = User.objects.create_user(
            username="adm_sec", email="adm_sec@example.com", password=GOOD_PASSWORD
        )
        assign_role(cls.admin, ROLE_ADMIN)

        cls.cashier = User.objects.create_user(
            username="kasir_sec", email="kasir_sec@example.com", password=GOOD_PASSWORD
        )
        assign_role(cls.cashier, ROLE_CASHIER)

        cls.customer = User.objects.create_user(
            username="cust_sec", email="cust_sec@example.com", password=GOOD_PASSWORD
        )
        assign_role(cls.customer, ROLE_CUSTOMER)

        cls.category = Category.objects.create(name="Tenda Uji", slug="tenda-uji")
        cls.product = Product.objects.create(
            category=cls.category,
            name="Tenda Dome 4P",
            slug="tenda-dome-4p",
            price_per_day=45000,
            total_stock=5,
            available_stock=5,
        )

    def test_new_admin_routes_enforce_rbac_for_customer_and_cashier(self):
        protected_urls = [
            reverse("accounts:admin_product_add"),
            reverse("accounts:admin_product_edit", args=[self.product.pk]),
            reverse("accounts:admin_product_stock", args=[self.product.pk]),
            reverse("accounts:admin_categories"),
            reverse("accounts:admin_inventory_logs"),
            reverse("accounts:admin_profile_settings"),
        ]
        for actor in (self.customer, self.cashier):
            self.client.force_login(actor)
            for url in protected_urls:
                res = self.client.get(url)
                self.assertEqual(res.status_code, 404, msg=f"{actor.username} -> {url}")

        self.assertGreaterEqual(
            SecurityEvent.objects.filter(event_type=SecurityEvent.ACCESS_DENIED).count(),
            len(protected_urls) * 2,
        )

    def test_native_product_crud_image_validation_and_stock_audit(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from catalog.models import InventoryLog, Product

        self.client.force_login(self.admin)

        # 1. File palsu (script di-rename .jpg) wajib ditolak oleh validasi magic bytes
        fake_img = SimpleUploadedFile(
            "evil.jpg", b"<?php system($_GET['x']); ?>", content_type="image/jpeg"
        )
        bad_res = self.client.post(
            reverse("accounts:admin_product_add"),
            {
                "category": self.category.pk,
                "name": "Produk Berbahaya",
                "price_per_day": 20000,
                "price_type": "FLAT",
                "total_stock": 2,
                "available_stock": 2,
                "condition": "SANGAT_BAIK",
                "image": fake_img,
                "is_active": "1",
            },
        )
        self.assertEqual(bad_res.status_code, 200)
        self.assertFalse(Product.objects.filter(name="Produk Berbahaya").exists())

        # 2. Path traversal pada image_filename wajib ditolak
        trav_res = self.client.post(
            reverse("accounts:admin_product_add"),
            {
                "category": self.category.pk,
                "name": "Produk Traversal",
                "price_per_day": 20000,
                "price_type": "FLAT",
                "total_stock": 2,
                "available_stock": 2,
                "condition": "SANGAT_BAIK",
                "image_filename": "../secret.jpg",
                "is_active": "1",
            },
        )
        self.assertEqual(trav_res.status_code, 200)
        self.assertFalse(Product.objects.filter(name="Produk Traversal").exists())

        # 3. Tambah barang valid mencatat InventoryLog & ADMIN_CATALOG_UPDATED
        ok_res = self.client.post(
            reverse("accounts:admin_product_add"),
            {
                "category": self.category.pk,
                "name": "Kompor Portable Baru",
                "price_per_day": 15000,
                "price_type": "FLAT",
                "total_stock": 4,
                "available_stock": 4,
                "condition": "SANGAT_BAIK",
                "is_active": "1",
            },
        )
        self.assertRedirects(ok_res, reverse("accounts:admin_products"))
        created = Product.objects.get(name="Kompor Portable Baru")
        self.assertTrue(
            InventoryLog.objects.filter(
                product=created, action=InventoryLog.Action.RESTOCK, quantity_change=4
            ).exists()
        )
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=self.admin,
                event_type=SecurityEvent.ADMIN_CATALOG_UPDATED,
                description__contains=f"product_id={created.pk}",
            ).exists()
        )

        # 4. Penyesuaian stok cepat (DAMAGED) mengurangi stok tersedia & wajib alasan audit
        adj_res = self.client.post(
            reverse("accounts:admin_product_stock", args=[created.pk]),
            {
                "action": InventoryLog.Action.DAMAGED,
                "quantity": 1,
                "notes": "Pemantik kompor rusak masuk servis",
            },
        )
        self.assertRedirects(adj_res, reverse("accounts:admin_products"))
        created.refresh_from_db()
        self.assertEqual(created.available_stock, 3)
        self.assertEqual(created.total_stock, 4)
        self.assertTrue(
            InventoryLog.objects.filter(
                product=created,
                action=InventoryLog.Action.DAMAGED,
                quantity_change=-1,
                stock_before=4,
                stock_after=3,
            ).exists()
        )

    def test_aud_h09_admin_product_edit_cannot_overwrite_stock_while_add_still_sets_initial_stock(self):
        from catalog.models import InventoryLog, Product

        self.client.force_login(self.admin)
        prod = Product.objects.create(
            category=self.category,
            name="Matras Uji Stok",
            slug="matras-uji-stok",
            price_per_day=10000,
            total_stock=5,
            available_stock=3,
        )
        logs_before = InventoryLog.objects.filter(product=prod).count()

        res = self.client.post(
            reverse("accounts:admin_product_edit", args=[prod.pk]),
            {
                "category": self.category.pk,
                "name": "Matras Uji Stok Renamed",
                "price_per_day": 12000,
                "price_type": "FLAT",
                "total_stock": 999,
                "available_stock": 999,
                "condition": "SANGAT_BAIK",
                "is_active": "1",
            },
        )
        self.assertRedirects(res, reverse("accounts:admin_products"))
        prod.refresh_from_db()
        self.assertEqual(prod.name, "Matras Uji Stok Renamed")
        self.assertEqual(prod.price_per_day, 12000)
        self.assertEqual(prod.total_stock, 5)
        self.assertEqual(prod.available_stock, 3)
        self.assertEqual(InventoryLog.objects.filter(product=prod).count(), logs_before)

    def test_reject_payment_proof_and_maker_checker_enforcement(self):
        from datetime import date, timedelta
        from django.core.files.base import ContentFile
        from rentals.models import RentalOrder, RentalOrderItem

        today = date.today()
        # Pesanan milik kasir (untuk uji Maker-Checker self-reject)
        kasir_order = RentalOrder.objects.create(
            user=self.cashier,
            full_name="Kasir Penyewa",
            phone_number="081234567890",
            id_card_number="3201010101010001",
            pickup_plan_date=today + timedelta(days=1),
            return_plan_date=today + timedelta(days=3),
            total_rental_fee=90000,
            grand_total=90000,
        )
        kasir_order.payment_proof.save(
            "valid_test.png",
            ContentFile(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"),
            save=True,
        )

        # Kasir mencoba menolak bukti pesanannya sendiri -> diblokir Maker-Checker
        self.client.force_login(self.cashier)
        self.client.post(
            reverse("rentals:staff_reject_proof", args=[kasir_order.order_code]),
            {"reason": "Coba tolak sendiri"},
        )
        kasir_order.refresh_from_db()
        self.assertTrue(kasir_order.has_payment_proof())
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=self.cashier,
                event_type=SecurityEvent.MAKER_CHECKER_VIOLATION,
                description__contains="action=reject_proof",
            ).exists()
        )

        # Admin menolak bukti pesanan kasir -> sukses & tercatat PAYMENT_PROOF_REJECTED
        self.client.force_login(self.admin)
        self.client.post(
            reverse("rentals:staff_reject_proof", args=[kasir_order.order_code]),
            {"reason": "Nominal buram"},
        )
        kasir_order.refresh_from_db()
        self.assertFalse(kasir_order.has_payment_proof())
        self.assertEqual(kasir_order.status, RentalOrder.Status.MENUNGGU_PEMBAYARAN)
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=self.admin,
                event_type=SecurityEvent.PAYMENT_PROOF_REJECTED,
                status=SecurityEvent.STATUS_SUCCESS,
            ).exists()
        )

        # Verifikasi kolom Harga / Hari pada Nota Booking tampil (tidak kosong)
        RentalOrderItem.objects.create(
            order=kasir_order,
            product=self.product,
            unit_price=45000,
            quantity=1,
            duration_days=2,
        )
        detail_res = self.client.get(
            reverse("rentals:order_detail", args=[kasir_order.order_code])
        )
        self.assertContains(detail_res, "Rp 45.000")

    def test_open_redirect_invalid_ip_and_csv_formula_injection_protection(self):
        from datetime import date, timedelta
        from rentals.models import RentalOrder

        self.client.force_login(self.admin)

        # 1. Open redirect pada admin_user_toggle diblokir
        redir_res = self.client.post(
            reverse("accounts:admin_user_toggle", args=[self.customer.pk]),
            {"next": "https://evil.example/phish"},
        )
        self.assertEqual(redir_res.status_code, 302)
        self.assertNotIn("evil.example", redir_res.url)

        # 2. Input IP tidak valid pada admin_reset_ratelimit ditolak tanpa menulis log palsu
        before_cnt = SecurityEvent.objects.filter(
            event_type=SecurityEvent.ADMIN_SECURITY_OVERRIDE
        ).count()
        self.client.post(
            reverse("accounts:admin_reset_ratelimit"),
            {"ip": "bukan-ip; DROP TABLE"},
        )
        after_cnt = SecurityEvent.objects.filter(
            event_type=SecurityEvent.ADMIN_SECURITY_OVERRIDE
        ).count()
        self.assertEqual(before_cnt, after_cnt)

        # 3. Ekspor CSV Laporan menetralkan formula Excel (=CMD|...)
        today = date.today()
        RentalOrder.objects.create(
            user=self.customer,
            full_name="=CMD|' /C calc'!A0",
            phone_number="081234567890",
            id_card_number="3201010101010002",
            pickup_plan_date=today + timedelta(days=1),
            return_plan_date=today + timedelta(days=2),
            status=RentalOrder.Status.DIKONFIRMASI,
            total_rental_fee=45000,
            grand_total=45000,
        )
        csv_res = self.client.get(reverse("accounts:admin_reports") + "?export=csv")
        self.assertEqual(csv_res.status_code, 200)
        csv_body = csv_res.content.decode("utf-8-sig")
        self.assertIn("'=CMD|", csv_body)


class DeploymentReadinessTests(TestCase):
    """Verifikasi kesiapan deploy produksi multi-VM (reverse proxy/LB, error pages, font lokal)."""

    def _make_request(self, remote_addr="127.0.0.1", xff=None, real_ip=None):
        from django.test import RequestFactory

        meta = {"REMOTE_ADDR": remote_addr}
        if xff is not None:
            meta["HTTP_X_FORWARDED_FOR"] = xff
        if real_ip is not None:
            meta["HTTP_X_REAL_IP"] = real_ip
        return RequestFactory().get("/login/", **meta)

    @override_settings(TRUSTED_PROXY_IPS=set())
    def test_client_ip_ignores_proxy_headers_when_no_trusted_proxy(self):
        from . import ratelimit

        req = self._make_request(
            remote_addr="203.0.113.50",
            xff="198.51.100.1",
            real_ip="198.51.100.2",
        )
        self.assertEqual(ratelimit.client_ip(req), "203.0.113.50")

    @override_settings(TRUSTED_PROXY_IPS={"127.0.0.1"})
    def test_client_ip_ignores_spoof_from_untrusted_remote_addr(self):
        from . import ratelimit

        req = self._make_request(
            remote_addr="198.51.100.99",
            xff="1.2.3.4",
            real_ip="5.6.7.8",
        )
        self.assertEqual(ratelimit.client_ip(req), "198.51.100.99")

    @override_settings(TRUSTED_PROXY_IPS={"127.0.0.1"})
    def test_client_ip_single_hop_nginx_anti_spoofing(self):
        from . import ratelimit

        # Penyerang menyisipkan 1.2.3.4 di sisi kiri; Nginx menambahkan IP asli di sisi kanan.
        req = self._make_request(
            remote_addr="127.0.0.1",
            xff="1.2.3.4, 203.0.113.77",
        )
        self.assertEqual(ratelimit.client_ip(req), "203.0.113.77")

        # Fallback X-Real-IP jika XFF tidak ada.
        req_real = self._make_request(
            remote_addr="127.0.0.1",
            real_ip="203.0.113.88",
        )
        self.assertEqual(ratelimit.client_ip(req_real), "203.0.113.88")

    @override_settings(TRUSTED_PROXY_IPS={"127.0.0.1", "10.10.0.5"})
    def test_client_ip_two_hop_load_balancer_to_nginx(self):
        from . import ratelimit

        # Alur: Client (203.0.113.42) -> VM LB (10.10.0.5) -> VM Web Nginx (127.0.0.1) -> Django
        req = self._make_request(
            remote_addr="127.0.0.1",
            xff="9.9.9.9, 203.0.113.42, 10.10.0.5",
        )
        self.assertEqual(ratelimit.client_ip(req), "203.0.113.42")

    @override_settings(TRUSTED_PROXY_IPS={"127.0.0.1"})
    def test_client_ip_rejects_malformed_header_values(self):
        from . import ratelimit

        req = self._make_request(
            remote_addr="127.0.0.1",
            xff="not-an-ip; DROP TABLE",
            real_ip="invalid_ip_value",
        )
        self.assertEqual(ratelimit.client_ip(req), "127.0.0.1")

    def test_minimal_error_templates_hide_internal_info_and_external_fonts(self):
        from django.template.loader import render_to_string

        for tpl in ("400.html", "403.html", "404.html", "500.html", "accounts/403.html"):
            rendered = render_to_string(tpl).lower()
            self.assertNotIn("dashboard", rendered, f"{tpl} tidak boleh menyebut dashboard")
            self.assertNotIn("admin", rendered, f"{tpl} tidak boleh menyebut admin")
            self.assertNotIn("kasir", rendered, f"{tpl} tidak boleh menyebut kasir")
            self.assertNotIn("fonts.googleapis.com", rendered)
            self.assertNotIn("fonts.gstatic.com", rendered)

    def test_no_external_google_fonts_and_local_urbanist_assets_exist(self):
        from pathlib import Path
        from django.conf import settings as dj_settings

        templates_root = Path(dj_settings.BASE_DIR) / "templates"
        for html_file in templates_root.rglob("*.html"):
            content = html_file.read_text(encoding="utf-8")
            self.assertNotIn("fonts.googleapis.com", content, f"Masih ada Google Fonts di {html_file}")
            self.assertNotIn("fonts.gstatic.com", content, f"Masih ada fonts.gstatic.com di {html_file}")

        fonts_css = Path(dj_settings.BASE_DIR) / "static" / "css" / "fonts.css"
        latin_woff2 = Path(dj_settings.BASE_DIR) / "static" / "assets" / "fonts" / "urbanist-latin.woff2"
        latin_ext_woff2 = Path(dj_settings.BASE_DIR) / "static" / "assets" / "fonts" / "urbanist-latin-ext.woff2"
        self.assertTrue(fonts_css.is_file())
        self.assertTrue(latin_woff2.is_file())
        self.assertTrue(latin_ext_woff2.is_file())
        self.assertEqual(latin_woff2.read_bytes()[:4], b"wOF2")
        self.assertEqual(latin_ext_woff2.read_bytes()[:4], b"wOF2")

    def test_admin_security_template_does_not_hardcode_loopback_input(self):
        from pathlib import Path
        from django.conf import settings as dj_settings

        sec_tpl = (
            Path(dj_settings.BASE_DIR)
            / "templates"
            / "accounts"
            / "admin"
            / "security.html"
        ).read_text(encoding="utf-8")
        self.assertNotIn('value="127.0.0.1"', sec_tpl)


@unittest.skipUnless(
    importlib.util.find_spec("accounts.honeypot") is not None,
    "Modul accounts.honeypot tidak tersedia (di-ignore dari repo).",
)
class HoneypotTrapTests(TestCase):
    """Pengujian HTTP Honey-Paths (/phpmyadmin/, /wp-login.php, /backup.sql)."""

    def setUp(self):
        cache.clear()

    def test_phpmyadmin_get_and_post_logs_event_without_password(self):
        with self.assertLogs("trailgear.honeypot", level="INFO") as cm:
            resp_get = self.client.get("/phpmyadmin/")
            self.assertEqual(resp_get.status_code, 200)
            self.assertContains(resp_get, "php")
            self.assertEqual(resp_get["X-Robots-Tag"], "noindex, nofollow")

            resp_post = self.client.post(
                "/phpmyadmin/",
                {"pma_username": "root_hacker", "pma_password": "RahasiaScanner999!"},
            )
            self.assertEqual(resp_post.status_code, 401)
            self.assertContains(resp_post, "Access denied", status_code=401)

        self.assertEqual(len(cm.output), 2)
        joined = " | ".join(cm.output)
        self.assertIn("[HONEYPOT]", joined)
        self.assertIn("attempted_user='root_hacker'", joined)
        self.assertNotIn("RahasiaScanner999!", joined)
        self.assertEqual(SecurityEvent.objects.count(), 0)

    def test_wp_login_and_probe_traps_logged(self):
        with self.assertLogs("trailgear.honeypot", level="INFO") as cm:
            resp_wp = self.client.post(
                "/wp-login.php",
                {"log": "wp_admin_bot", "pwd": "SecretBotPass123!"},
            )
            self.assertEqual(resp_wp.status_code, 401)
            self.assertContains(resp_wp, "Remember Me", status_code=401)
            self.assertContains(resp_wp, "wp_admin_bot", status_code=401)
            resp_lost = self.client.get("/wp-login.php?action=lostpassword")
            self.assertEqual(resp_lost.status_code, 200)
            self.assertContains(resp_lost, "Get New Password")
            resp_sql = self.client.get("/backup.sql")
            self.assertEqual(resp_sql.status_code, 403)
            resp_xml = self.client.get("/xmlrpc.php")
            self.assertEqual(resp_xml.status_code, 405)

        self.assertEqual(len(cm.output), 4)
        joined = " | ".join(cm.output)
        self.assertIn("trap=wp-login", joined)
        self.assertIn("attempted_user='wp_admin_bot'", joined)
        self.assertIn("trap=sql-backup", joined)
        self.assertIn("trap=xmlrpc", joined)
        self.assertNotIn("SecretBotPass123!", joined)
        self.assertEqual(SecurityEvent.objects.count(), 0)

    def test_honeypot_anti_flood_returns_429_after_quota_and_never_sleeps(self):
        from unittest.mock import patch
        from django.http import HttpRequest
        from accounts import honeypot as hp

        self.assertFalse(hasattr(hp, "time"))
        with self.assertLogs("trailgear.honeypot", level="INFO") as cm:
            with patch("time.sleep", side_effect=AssertionError("WSGI worker must not sleep")):
                for _ in range(8):
                    r = self.client.get("/pma/")
                    self.assertEqual(r.status_code, 200)
                with patch.object(
                    HttpRequest,
                    "_load_post_and_files",
                    side_effect=AssertionError("POST body must not be parsed when quota exceeded"),
                ):
                    r9 = self.client.post("/phpmyadmin/", {"pma_username": "flood"})
                    self.assertEqual(r9.status_code, 429)
        self.assertEqual(len(cm.output), 8)
        self.assertEqual(SecurityEvent.objects.count(), 0)

    def test_canary_lures_and_agent_tagging_json(self):
        import base64
        import json as _json
        from accounts import honeypot as hp

        alg_none_header = (
            base64.urlsafe_b64encode(b'{"alg":"none","typ":"JWT"}')
            .decode("ascii")
            .rstrip("=")
        )
        alg_none_payload = (
            base64.urlsafe_b64encode(b'{"sub":"artex"}')
            .decode("ascii")
            .rstrip("=")
        )
        fake_jwt = f"{alg_none_header}.{alg_none_payload}."

        with self.assertLogs("trailgear.honeypot", level="INFO") as cm:
            r_robots = self.client.get("/robots.txt")
            self.assertEqual(r_robots.status_code, 200)
            self.assertContains(r_robots, "/internal_api_docs.md")

            r_docs = self.client.get("/internal_api_docs.md")
            self.assertEqual(r_docs.status_code, 200)
            self.assertContains(r_docs, hp.CANARY_TOKEN)

            r_unauth = self.client.get("/api/v1/internal/orders")
            self.assertEqual(r_unauth.status_code, 401)

            r_canary = self.client.get(
                "/api/v1/internal/orders",
                HTTP_X_TRAILGEAR_INTERNAL_KEY=hp.CANARY_TOKEN,
            )
            self.assertEqual(r_canary.status_code, 200)
            self.assertEqual(r_canary.json()["count"], 0)

            r_jwt = self.client.get(
                "/api/v1/internal/export",
                HTTP_AUTHORIZATION=f"Bearer {fake_jwt}",
                HTTP_USER_AGENT="ARTEX/1.0",
            )
            self.assertEqual(r_jwt.status_code, 401)

        joined = " | ".join(cm.output)
        self.assertIn("event=robots", joined)
        self.assertIn("event=lure_docs", joined)
        self.assertIn("event=internal_api_probe", joined)
        self.assertIn("event=canary_reuse", joined)
        self.assertIn("severity=critical", joined)
        parsed_last = _json.loads(cm.output[-1].split("json=", 1)[1])
        self.assertIn("jwt_alg_none", parsed_last["tags"])
        self.assertIn("artex_user_agent", parsed_last["tags"])
        self.assertEqual(SecurityEvent.objects.count(), 0)


class Argon2AndAccountPiiEncryptionTests(BaseAuthTest):
    """Verifikasi enkripsi phone/address User, backfill 0014, blind index admin, & Argon2id."""

    def test_user_phone_and_address_encrypted_in_raw_sql(self):
        from django.db import connection

        user = self.make_user(
            username="pii_user",
            email="pii_user@example.com",
            phone_number="+62812-3456-7890",
            address="Jl. Merbabu No. 42, Sleman",
        )
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT phone_number, address, phone_hash, phone_last4 FROM accounts_user WHERE id = %s",
                [user.pk],
            )
            raw_phone, raw_addr, phone_hash, phone_last4 = cursor.fetchone()

        self.assertTrue(raw_phone.startswith("enc:v2:"))
        self.assertNotIn("0812", raw_phone)
        self.assertNotIn("7890", raw_phone)
        self.assertTrue(raw_addr.startswith("enc:v2:"))
        self.assertNotIn("Merbabu", raw_addr)
        self.assertEqual(len(phone_hash), 64)
        self.assertEqual(phone_last4, "7890")

        user.refresh_from_db()
        self.assertEqual(user.phone_number, "+62812-3456-7890")
        self.assertEqual(user.address, "Jl. Merbabu No. 42, Sleman")

    def test_user_backfill_migration_idempotent_on_legacy_plaintext(self):
        import importlib
        from django.apps import apps
        from django.db import connection

        user = self.make_user(
            username="legacy_pii_u",
            email="legacy_pii_u@example.com",
            phone_number="081200001234",
            address="Jl. Lawu No. 9",
        )
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE accounts_user SET phone_number = %s, address = %s, phone_hash = '', phone_last4 = '' WHERE id = %s",
                ["+6281355554444", "Jl. Lawu Lama No. 1", user.pk],
            )

        mod_user = importlib.import_module("accounts.migrations.0014_backfill_encrypted_user_pii")
        with override_settings(ALLOW_LEGACY_PLAINTEXT_PII=True):
            mod_user.backfill_user_pii(apps, None)
            mod_user.backfill_user_pii(apps, None)

        user.refresh_from_db()
        self.assertEqual(user.phone_number, "+6281355554444")
        self.assertEqual(user.address, "Jl. Lawu Lama No. 1")
        self.assertEqual(user.phone_last4, "4444")
        self.assertEqual(len(user.phone_hash), 64)
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT phone_number, address FROM accounts_user WHERE id = %s",
                [user.pk],
            )
            rp, ra = cursor.fetchone()
        self.assertTrue(rp.startswith("enc:v2:"))
        self.assertTrue(ra.startswith("enc:v2:"))

    def test_legacy_pbkdf2_user_auto_rehashed_to_argon2_on_login(self):
        from django.contrib.auth.hashers import make_password

        legacy = User.objects.create(
            username="legacy_pbkdf2",
            email="legacy_pbkdf2@example.com",
            password=make_password(GOOD_PASSWORD, hasher="pbkdf2_sha256"),
        )
        self.assertTrue(legacy.password.startswith("pbkdf2_sha256$"))

        resp = self.client.post(
            reverse("accounts:login"),
            {"username": "legacy_pbkdf2", "password": GOOD_PASSWORD},
        )
        self.assertEqual(resp.status_code, 302)
        legacy.refresh_from_db()
        self.assertTrue(legacy.password.startswith("argon2$"))
        self.assertTrue(legacy.check_password(GOOD_PASSWORD))

    def test_admin_rentals_and_payments_search_by_phone_and_last4(self):
        from datetime import date, timedelta
        from django.contrib.admin.sites import AdminSite
        from django.test import RequestFactory
        from accounts.admin import UserAdmin
        from accounts.roles import ROLE_ADMIN, ROLE_CUSTOMER, assign_role
        from rentals.models import RentalOrder

        admin = self.make_user(username="adm_pii", email="adm_pii@example.com", is_staff=True)
        assign_role(admin, ROLE_ADMIN)
        cust = self.make_user(username="cust_pii", email="cust_pii@example.com")
        assign_role(cust, ROLE_CUSTOMER)
        today = date.today()
        order = RentalOrder.objects.create(
            user=cust,
            full_name="Dewi Lestari",
            phone_number="085711223344",
            id_card_number="3301999988887766",
            pickup_plan_date=today + timedelta(days=1),
            return_plan_date=today + timedelta(days=3),
            status=RentalOrder.Status.MENUNGGU_PEMBAYARAN,
            total_rental_fee=50000,
            grand_total=50000,
        )

        self.client.force_login(admin)
        for q in ("085711223344", "3344", "+6285711223344"):
            res_r = self.client.get(reverse("accounts:admin_rentals"), {"q": q})
            self.assertContains(res_r, order.order_code)
            res_p = self.client.get(reverse("accounts:admin_payments"), {"q": q})
            self.assertContains(res_p, order.order_code)

        u = self.make_user(
            username="find_admin_u",
            email="find_admin_u@example.com",
            phone_number="089988776655",
        )
        ua = UserAdmin(User, AdminSite())
        req = RequestFactory().get("/admin/accounts/user/")
        req.user = admin
        qs, _ = ua.get_search_results(req, User.objects.all(), "089988776655")
        self.assertIn(u, qs)


class P0SecurityHardeningTests(BaseAuthTest):
    """Regresi negatif P0 untuk AUD-C01, AUD-C02, dan AUD-H01 (migrasi 0015)."""

    def setUp(self):
        super().setUp()
        from accounts.roles import ROLE_ADMIN, ROLE_CASHIER, ROLE_CUSTOMER, assign_role

        self.superuser = User.objects.create_superuser(
            username="root_su",
            email="root_su@example.com",
            password=GOOD_PASSWORD,
            failed_login_attempts=4,
        )
        self.superuser2 = User.objects.create_superuser(
            username="root_su2",
            email="root_su2@example.com",
            password=GOOD_PASSWORD,
        )
        self.admin = self.make_user(username="adm_p0", is_staff=True)
        assign_role(self.admin, ROLE_ADMIN)
        self.cashier = self.make_user(username="kasir_p0")
        assign_role(self.cashier, ROLE_CASHIER)
        self.customer = self.make_user(username="cust_p0")
        assign_role(self.customer, ROLE_CUSTOMER)

    def test_aud_c01_non_superuser_admin_cannot_manage_toggle_or_unlock_superuser(self):
        from accounts.roles import primary_role

        self.client.force_login(self.admin)
        manage_url = reverse("accounts:admin_user_manage", args=[self.superuser.pk])
        toggle_url = reverse("accounts:admin_user_toggle", args=[self.superuser.pk])
        unlock_url = reverse("accounts:admin_reset_ratelimit")

        r_get = self.client.get(manage_url)
        r_rst = self.client.post(
            manage_url,
            {
                "action": "reset_password",
                "new_password": "Hacked!Password999",
                "new_password_confirmation": "Hacked!Password999",
            },
        )
        r_role = self.client.post(
            manage_url,
            {
                "action": "profile_role",
                "email": "pwned@example.com",
                "role": "Customer",
                "is_active": "0",
            },
        )
        r_unl = self.client.post(manage_url, {"action": "unlock"})
        r_tog = self.client.post(toggle_url)
        r_rl_unl = self.client.post(unlock_url, {"unlock_user_id": str(self.superuser.pk)})

        for resp in (r_get, r_rst, r_role, r_unl, r_tog, r_rl_unl):
            self.assertEqual(resp.status_code, 403)

        self.superuser.refresh_from_db()
        self.assertTrue(self.superuser.check_password(GOOD_PASSWORD))
        self.assertTrue(self.superuser.is_superuser)
        self.assertTrue(self.superuser.is_active)
        self.assertEqual(self.superuser.email, "root_su@example.com")
        self.assertEqual(self.superuser.failed_login_attempts, 4)
        self.assertEqual(
            SecurityEvent.objects.filter(
                user=self.admin,
                event_type=SecurityEvent.ACCESS_DENIED,
                status=SecurityEvent.STATUS_BLOCKED,
                description__contains=f"target_superuser={self.superuser.pk}",
            ).count(),
            6,
        )

        # Self-reset password di admin_user_manage ditolak (harus pakai halaman profil)
        self_manage = reverse("accounts:admin_user_manage", args=[self.admin.pk])
        self.client.post(
            self_manage,
            {
                "action": "reset_password",
                "new_password": "SelfReset!Bypass99",
                "new_password_confirmation": "SelfReset!Bypass99",
            },
        )
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password(GOOD_PASSWORD))

        # UI users & staff menyembunyikan tombol Kelola/Nonaktifkan untuk superuser
        res_users = self.client.get(reverse("accounts:admin_users"))
        self.assertContains(res_users, "Terlindung (Superuser)")
        self.assertNotContains(res_users, manage_url)
        self.assertNotContains(res_users, toggle_url)

        # Superuser tetap dapat mengelola superuser lain & Admin tetap dapat mengelola Customer
        self.assertEqual(
            self.client.get(reverse("accounts:admin_user_manage", args=[self.customer.pk])).status_code,
            200,
        )
        self.client.force_login(self.superuser2)
        self.assertEqual(self.client.get(manage_url).status_code, 200)
        self.assertEqual(primary_role(self.customer), "Customer")

    def test_aud_c02_django_admin_escalation_delete_and_audit_delete_blocked(self):
        from django.contrib.admin.sites import AdminSite
        from django.contrib.auth.models import Group
        from django.test import RequestFactory
        from accounts.admin import SecurityEventAdmin, UserAdmin
        from accounts.roles import ADMIN_ALLOWED_PERMISSIONS, ROLE_ADMIN, ensure_roles

        ensure_roles()
        self.client.force_login(self.admin)

        # Self-escalation lewat POST /admin/accounts/user/<own_id>/change/ gagal
        own_change = f"/admin/accounts/user/{self.admin.pk}/change/"
        res_self = self.client.post(
            own_change,
            {
                "username": self.admin.username,
                "email": self.admin.email,
                "first_name": "Updated",
                "last_name": "Admin",
                "is_active": "on",
                "is_superuser": "on",
                "is_staff": "on",
                "date_joined_0": self.admin.date_joined.strftime("%Y-%m-%d"),
                "date_joined_1": self.admin.date_joined.strftime("%H:%M:%S"),
            },
        )
        self.assertIn(res_self.status_code, (200, 302))
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_superuser)

        # Server-side guard langsung pada save_model & get_readonly_fields
        ua = UserAdmin(User, AdminSite())
        req_adm = RequestFactory().post("/admin/accounts/user/")
        req_adm.user = self.admin
        ro = ua.get_readonly_fields(req_adm, self.customer)
        for priv_field in ("is_superuser", "is_staff", "groups", "user_permissions"):
            self.assertIn(priv_field, ro)

        tampered = User.objects.get(pk=self.customer.pk)
        tampered.is_superuser = True
        tampered.is_staff = True
        ua.save_model(req_adm, tampered, None, True)
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_superuser)
        self.assertFalse(self.customer.is_staff)

        # Akses change / password / delete terhadap superuser dan delete customer ditolak (403)
        for url in (
            f"/admin/accounts/user/{self.superuser.pk}/change/",
            f"/admin/accounts/user/{self.superuser.pk}/password/",
            f"/admin/accounts/user/{self.superuser.pk}/delete/",
            f"/admin/accounts/user/{self.customer.pk}/delete/",
        ):
            self.assertEqual(self.client.get(url).status_code, 403, f"Harus 403: GET {url}")
            self.assertEqual(self.client.post(url, {}).status_code, 403, f"Harus 403: POST {url}")

        self.assertNotIn("delete_selected", ua.get_actions(req_adm))

        # SecurityEventAdmin selalu menolak delete bahkan untuk Superuser
        sa = SecurityEventAdmin(SecurityEvent, AdminSite())
        req_su = RequestFactory().post("/admin/accounts/securityevent/")
        req_su.user = self.superuser
        self.assertFalse(sa.has_delete_permission(req_su))
        self.assertFalse(sa.has_add_permission(req_su))
        self.assertFalse(sa.has_change_permission(req_su))

        # Group Admin hanya memegang whitelist least-privilege
        admin_group = Group.objects.get(name=ROLE_ADMIN)
        actual_pairs = set(
            admin_group.permissions.values_list("content_type__app_label", "codename")
        )
        self.assertEqual(actual_pairs, set(ADMIN_ALLOWED_PERMISSIONS))

    def test_aud_h01_user_migration_0015_reencrypts_v1_to_v2_and_prunes_admin_perms(self):
        import base64
        import importlib
        import os
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from django.apps import apps
        from django.contrib.auth.models import Group, Permission
        from django.db import connection
        from django.conf import settings as dj_settings
        from config.crypto import LEGACY_V1_AAD, parse_field_encryption_keys
        from accounts.roles import ADMIN_ALLOWED_PERMISSIONS, ROLE_ADMIN, ensure_roles

        ensure_roles()
        admin_group = Group.objects.get(name=ROLE_ADMIN)
        dangerous = Permission.objects.filter(
            codename__in=["delete_securityevent", "change_permission", "delete_user"]
        )
        admin_group.permissions.add(*dangerous)

        entries = parse_field_encryption_keys(
            dj_settings.FIELD_ENCRYPTION_KEYS,
            debug=dj_settings.DEBUG,
            secret_key=dj_settings.SECRET_KEY,
        )
        kid, key_bytes = entries[0]
        cipher = AESGCM(key_bytes)

        def make_v1(text):
            nonce = os.urandom(12)
            ct = cipher.encrypt(nonce, text.encode("utf-8"), LEGACY_V1_AAD)
            return f"enc:v1:{kid}:" + base64.urlsafe_b64encode(nonce + ct).decode("ascii")

        v1_phone = make_v1("+6281277776666")
        v1_addr = make_v1("Jl. Merapi Lama No. 7")
        with connection.cursor() as cur:
            cur.execute(
                "UPDATE accounts_user SET phone_number = %s, address = %s WHERE id = %s",
                [v1_phone, v1_addr, self.customer.pk],
            )

        # Kompatibilitas baca v1 tetap berjalan
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.phone_number, "+6281277776666")
        self.assertEqual(self.customer.address, "Jl. Merapi Lama No. 7")

        mod_0015 = importlib.import_module("accounts.migrations.0015_reencrypt_user_pii_v2_and_sync_roles")
        mod_0015.reencrypt_user_pii_and_sync_roles(apps, None)
        mod_0015.reencrypt_user_pii_and_sync_roles(apps, None)

        self.customer.refresh_from_db()
        self.assertEqual(self.customer.phone_number, "+6281277776666")
        self.assertEqual(self.customer.address, "Jl. Merapi Lama No. 7")

        with connection.cursor() as cur:
            cur.execute(
                "SELECT phone_number, address FROM accounts_user WHERE id = %s",
                [self.customer.pk],
            )
            rp, ra = cur.fetchone()
        self.assertTrue(rp.startswith("enc:v2:"))
        self.assertTrue(ra.startswith("enc:v2:"))

        admin_group.refresh_from_db()
        actual_pairs = set(
            admin_group.permissions.values_list("content_type__app_label", "codename")
        )
        self.assertEqual(actual_pairs, set(ADMIN_ALLOWED_PERMISSIONS))


class P1AuthRateLimitTests(BaseAuthTest):
    """Regresi P1 AUD-H03: isolasi counter IP vs identitas & rate limit per-user."""

    def test_aud_h03_attacker_valid_login_cannot_reset_shared_ip_counter(self):
        victim1 = self.make_user(username="rl_victim1", email="rl_victim1@example.com")
        victim2 = self.make_user(username="rl_victim2", email="rl_victim2@example.com")
        attacker = self.make_user(username="rl_attacker", email="rl_attacker@example.com")

        for _ in range(4):
            r = self.client.post(
                reverse("accounts:login"),
                {"username": victim1.username, "password": "Wrong!Pass1"},
            )
            self.assertEqual(r.status_code, 200)

        # Attacker logs into own valid account from same IP and logs out (must NOT reset shared IP counter)
        ok = self.client.post(
            reverse("accounts:login"),
            {"username": attacker.username, "password": GOOD_PASSWORD},
        )
        self.assertEqual(ok.status_code, 302)
        self.client.post(reverse("accounts:logout"))

        # 5th total failure from same IP (different target) reaches IP limit -> 6th MUST be 429
        r5 = self.client.post(
            reverse("accounts:login"),
            {"username": victim2.username, "password": "Wrong!Pass2"},
        )
        r6 = self.client.post(
            reverse("accounts:login"),
            {"username": victim2.username, "password": "Wrong!Pass3"},
        )
        self.assertEqual(r5.status_code, 200)
        self.assertEqual(r6.status_code, 429)

    def test_aud_h03_per_user_rate_limit_blocks_distributed_ip_spraying(self):
        victim = self.make_user(username="spray_victim", email="spray_victim@example.com")
        limit = settings.RATE_LIMIT_LOGIN_USER_ATTEMPTS
        with override_settings(ACCOUNT_LOCKOUT_THRESHOLD=99):
            for idx in range(limit):
                res = self.client.post(
                    reverse("accounts:login"),
                    {"username": victim.username, "password": "Wrong!Pass1"},
                    REMOTE_ADDR=f"203.0.113.{idx + 1}",
                )
                self.assertEqual(res.status_code, 200)
            blocked = self.client.post(
                reverse("accounts:login"),
                {"username": victim.username, "password": "Wrong!Pass1"},
                REMOTE_ADDR="203.0.113.200",
            )
            self.assertEqual(blocked.status_code, 429)


class P1LockoutAndArgonDosTests(BaseAuthTest):
    """Regresi P1 AUD-H04 (post-expiry lockout DoS) & AUD-H05 (128-char cap & single backend)."""

    def test_aud_h04_expired_lockout_resets_counter_instead_of_relocking_on_single_fail(self):
        user = self.make_user(username="exp_lock", email="exp_lock@example.com")
        user.failed_login_attempts = settings.ACCOUNT_LOCKOUT_THRESHOLD
        user.locked_until = timezone.now() - timedelta(minutes=1)
        user.save(update_fields=["failed_login_attempts", "locked_until"])

        res = self.client.post(
            reverse("accounts:login"),
            {"username": user.username, "password": "Wrong!Pass1"},
        )
        self.assertEqual(res.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.failed_login_attempts, 1)
        self.assertFalse(user.is_locked)
        self.assertIsNone(user.locked_until)

    def test_aud_h04_empty_password_does_not_increment_lockout_but_bumps_ip_ratelimit(self):
        user = self.make_user(username="empty_pw_u", email="empty_pw@example.com")
        for _ in range(settings.RATE_LIMIT_LOGIN_ATTEMPTS):
            res = self.client.post(
                reverse("accounts:login"),
                {"username": user.username, "password": ""},
            )
            self.assertEqual(res.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.failed_login_attempts, 0)
        self.assertFalse(user.is_locked)
        throttled = self.client.post(
            reverse("accounts:login"),
            {"username": user.username, "password": ""},
        )
        self.assertEqual(throttled.status_code, 429)

    def test_aud_h05_overlong_password_rejected_before_argon2_and_single_backend_only(self):
        from unittest.mock import patch

        self.assertEqual(
            settings.AUTHENTICATION_BACKENDS,
            ["accounts.backends.EmailOrUsernameBackend"],
        )
        user = self.make_user(username="bigpw_u", email="bigpw@example.com")
        huge_pw = "A" * 10000
        with patch.object(
            User, "check_password", side_effect=AssertionError("Argon2 must not run")
        ) as mock_chk:
            res = self.client.post(
                reverse("accounts:login"),
                {"username": user.username, "password": huge_pw},
            )
            self.assertEqual(res.status_code, 200)
            mock_chk.assert_not_called()
        user.refresh_from_db()
        self.assertEqual(user.failed_login_attempts, 0)


class P1UnifiedAdminLoginTests(BaseAuthTest):
    """Regresi P1 AUD-H07: /admin/login/ lewat /login/ terkeras & backend tolak akun terkunci."""

    def test_aud_h07_locked_staff_cannot_authenticate_directly_or_via_admin_login(self):
        from django.contrib.auth import authenticate
        from accounts.roles import ROLE_ADMIN, assign_role

        staff = self.make_user(
            username="locked_adm", email="locked_adm@example.com", is_staff=True
        )
        assign_role(staff, ROLE_ADMIN)
        staff.locked_until = timezone.now() + timedelta(minutes=15)
        staff.save(update_fields=["locked_until"])

        self.assertIsNone(authenticate(username=staff.username, password=GOOD_PASSWORD))

        res_get = self.client.get("/admin/login/?next=/admin/")
        self.assertEqual(res_get.status_code, 302)
        self.assertTrue(res_get.url.startswith("/login/?next="))

        res_post = self.client.post(
            "/admin/login/",
            {"username": staff.username, "password": GOOD_PASSWORD},
        )
        self.assertEqual(res_post.status_code, 302)
        self.assertTrue(res_post.url.startswith("/login/"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_aud_h07_authenticated_non_staff_hitting_admin_login_gets_403_no_redirect_loop(self):
        from accounts.roles import ROLE_CUSTOMER, assign_role

        cust = self.make_user(username="nonstaff_adm", email="nonstaff_adm@example.com")
        assign_role(cust, ROLE_CUSTOMER)
        self.client.force_login(cust)

        res = self.client.get("/admin/login/?next=/admin/")
        self.assertEqual(res.status_code, 403)
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=cust,
                event_type=SecurityEvent.ACCESS_DENIED,
                status=SecurityEvent.STATUS_BLOCKED,
                description__contains="admin_login_denied",
            ).exists()
        )

    def test_review_login_view_sensitive_variables_and_admin_login_redirect_edge_cases(self):
        import sys
        from unittest.mock import patch
        from urllib.parse import parse_qs, urlsplit
        from django.views.debug import SafeExceptionReporterFilter
        from accounts.roles import ROLE_ADMIN, assign_role
        from accounts.views import login_view

        # login_view wajib menyembunyikan variabel lokal `password` saat terjadi exception
        user = self.make_user(username="sens_u", email="sens_u@example.com")
        secret_pw = "SuperSecret!Pass2026"
        tb = None
        with patch("accounts.views.authenticate", side_effect=RuntimeError("boom")):
            try:
                self.client.post(
                    reverse("accounts:login"),
                    {"username": user.username, "password": secret_pw},
                )
            except RuntimeError:
                tb = sys.exc_info()[2]
        self.assertIsNotNone(tb)
        # Temukan frame milik login_view dan pastikan password terscrub oleh SafeExceptionReporterFilter
        filt = SafeExceptionReporterFilter()
        login_frame = None
        cur = tb
        while cur is not None:
            if cur.tb_frame.f_code.co_name == "login_view":
                login_frame = cur.tb_frame
                break
            cur = cur.tb_next
        self.assertIsNotNone(login_frame)
        scrubbed = dict(filt.get_traceback_frame_variables(None, login_frame))
        self.assertEqual(scrubbed.get("password"), SafeExceptionReporterFilter.cleansed_substitute)
        self.assertEqual(getattr(login_view.__wrapped__, "sensitive_variables", None), ("password",))

        # Multi-param ?next= harus ter-encode penuh (tidak memotong &q=budi)
        deep_next = "/admin/accounts/user/?is_active__exact=1&q=budi"
        res_anon = self.client.get("/admin/login/", {"next": deep_next})
        self.assertEqual(res_anon.status_code, 302)
        parsed = urlsplit(res_anon.url)
        self.assertEqual(parsed.path, "/login/")
        self.assertEqual(parse_qs(parsed.query).get("next"), [deep_next])

        # Staff yang sudah login mengunjungi /admin/login/?next=/admin/login/ tidak boleh loop
        staff = self.make_user(username="staff_noloop", email="staff_noloop@example.com", is_staff=True)
        assign_role(staff, ROLE_ADMIN)
        self.client.force_login(staff)
        res_loop = self.client.get("/admin/login/?next=/admin/login/")
        self.assertEqual(res_loop.status_code, 302)
        self.assertEqual(res_loop.url, "/admin/")

        # Superuser tanpa is_staff=True wajib ditolak 403 agar tidak bounce antara /admin/ dan /admin/login/
        su_nonstaff = self.make_user(
            username="su_nostaff",
            email="su_nostaff@example.com",
            is_staff=False,
            is_superuser=True,
        )
        self.client.force_login(su_nonstaff)
        res_su = self.client.get("/admin/login/?next=/admin/")
        self.assertEqual(res_su.status_code, 403)

    def test_review_admin_product_edit_preserves_db_stock_under_lock_even_without_disabled_fields(self):
        from unittest.mock import patch
        from accounts.roles import ROLE_ADMIN, assign_role
        from catalog.forms import ProductForm
        from catalog.models import Category, Product

        admin_u = self.make_user(username="adm_lockstock", email="adm_lockstock@example.com", is_staff=True)
        assign_role(admin_u, ROLE_ADMIN)
        cat = Category.objects.create(name="Tenda Review", slug="tenda-review")
        prod = Product.objects.create(
            category=cat,
            name="Tenda Lock",
            slug="tenda-lock",
            price_per_day=30000,
            total_stock=5,
            available_stock=4,
        )

        orig_init = ProductForm.__init__

        def unlocked_init(form_self, *args, **kwargs):
            orig_init(form_self, *args, **kwargs)
            form_self.fields["total_stock"].disabled = False
            form_self.fields["available_stock"].disabled = False

        self.client.force_login(admin_u)
        with patch.object(ProductForm, "__init__", unlocked_init):
            res = self.client.post(
                reverse("accounts:admin_product_edit", args=[prod.pk]),
                {
                    "category": cat.pk,
                    "name": "Tenda Lock Updated",
                    "slug": prod.slug,
                    "price_per_day": 35000,
                    "price_type": "FLAT",
                    "total_stock": 999,
                    "available_stock": 888,
                    "condition": "SANGAT_BAIK",
                    "is_active": "on",
                },
            )
        self.assertEqual(res.status_code, 302)
        prod.refresh_from_db()
        self.assertEqual(prod.name, "Tenda Lock Updated")
        self.assertEqual(prod.total_stock, 5)
        self.assertEqual(prod.available_stock, 4)


class P1PreMergeLowFixesTests(BaseAuthTest):
    """Regresi pre-merge LOW-01, LOW-02, LOW-03."""

    def test_low_01_overlong_login_identifier_skips_user_db_lookup_and_bumps_ip_ratelimit(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        from accounts import ratelimit

        long_ident = "a" * 300
        with CaptureQueriesContext(connection) as ctx:
            res = self.client.post(
                reverse("accounts:login"),
                {"username": long_ident, "password": GOOD_PASSWORD},
            )
        self.assertEqual(res.status_code, 200)
        user_selects = [
            q["sql"]
            for q in ctx.captured_queries
            if "accounts_user" in q["sql"] and q["sql"].lstrip().upper().startswith("SELECT")
        ]
        self.assertEqual(user_selects, [])

        # Flood identifier panjang tetap naikkan IP RL sampai 429
        for _ in range(settings.RATE_LIMIT_LOGIN_ATTEMPTS - 1):
            self.client.post(
                reverse("accounts:login"),
                {"username": long_ident, "password": GOOD_PASSWORD},
            )
        blocked = self.client.post(
            reverse("accounts:login"),
            {"username": long_ident, "password": GOOD_PASSWORD},
        )
        self.assertEqual(blocked.status_code, 429)

        # Identifier valid dengan spasi di tepi tetap bisa login setelah .strip()
        ratelimit.reset_all()
        user = self.make_user(username="strip_ok", email="strip_ok@example.com")
        ok = self.client.post(
            reverse("accounts:login"),
            {"username": f"  {user.username}  ", "password": GOOD_PASSWORD},
        )
        self.assertEqual(ok.status_code, 302)

    def test_low_02_admin_reset_password_clears_per_user_ratelimit_without_clearing_attacker_ip(self):
        from accounts import ratelimit
        from accounts.roles import ROLE_ADMIN, ROLE_CUSTOMER, assign_role

        admin_u = self.make_user(username="adm_low02", email="adm_low02@example.com", is_staff=True)
        assign_role(admin_u, ROLE_ADMIN)
        victim = self.make_user(username="vic_low02", email="vic_low02@example.com")
        assign_role(victim, ROLE_CUSTOMER)

        attacker_ip = "203.0.113.55"
        # Penuhi batas per-user (distribusi IP) & batas IP penyerang
        for idx in range(settings.RATE_LIMIT_LOGIN_USER_ATTEMPTS):
            ratelimit.login_bump(f"198.51.100.{idx + 1}", victim.username, user_pk=victim.pk)
        for _ in range(settings.RATE_LIMIT_LOGIN_ATTEMPTS):
            ratelimit.login_bump(attacker_ip, "other_target")
        self.assertTrue(ratelimit.login_blocked("192.0.2.10", victim.username, user_pk=victim.pk))
        self.assertTrue(ratelimit.login_blocked(attacker_ip, "other_target"))

        self.client.force_login(admin_u)
        new_pw = "Baru!Aman2027"
        res = self.client.post(
            reverse("accounts:admin_user_manage", args=[victim.pk]),
            {
                "action": "reset_password",
                "new_password": new_pw,
                "new_password_confirmation": new_pw,
            },
        )
        self.assertEqual(res.status_code, 302)

        # Counter per-user bersih sehingga korban bisa login dari IP bersih; IP penyerang tetap diblokir
        self.assertFalse(ratelimit.login_blocked("192.0.2.10", victim.username, user_pk=victim.pk))
        self.assertTrue(ratelimit.login_blocked(attacker_ip, "other_target"))

        self.client.logout()
        login_res = self.client.post(
            reverse("accounts:login"),
            {"username": victim.username, "password": new_pw},
            REMOTE_ADDR="192.0.2.10",
        )
        self.assertEqual(login_res.status_code, 302)

    def test_low_03_backend_rejects_empty_password_and_overlong_identifier_without_argon2(self):
        from unittest.mock import patch
        from django.contrib.auth import authenticate

        user = self.make_user(username="empty_be_u", email="empty_be@example.com")
        with patch.object(
            User, "check_password", side_effect=AssertionError("check_password must not run")
        ), patch.object(
            User, "set_password", side_effect=AssertionError("set_password must not run")
        ):
            self.assertIsNone(authenticate(username=user.username, password=""))
            self.assertIsNone(authenticate(username="tidak_ada_user_low03", password=""))
            self.assertIsNone(authenticate(username="x" * 300, password=GOOD_PASSWORD))


class P2LegacyHashUpgradeTests(BaseAuthTest):
    """Pengujian P2 AUD-M20: rotasi password hash PBKDF2 legacy ke Argon2id."""

    def test_aud_m20_legacy_pbkdf2_migration_expires_password_and_login_upgrades_to_argon2(self):
        import importlib
        from datetime import timedelta
        from django.apps import apps
        from django.contrib.auth.hashers import PBKDF2PasswordHasher
        from django.utils import timezone

        legacy_hash = PBKDF2PasswordHasher().encode(GOOD_PASSWORD, salt="p2legacysalt")
        self.assertTrue(legacy_hash.startswith("pbkdf2_"))

        legacy_u = self.make_user(username="legacy_m20", email="legacy_m20@example.com")
        User.objects.filter(pk=legacy_u.pk).update(
            password=legacy_hash,
            password_changed_at=timezone.now(),
        )
        modern_u = self.make_user(username="modern_m20", email="modern_m20@example.com")
        modern_ts = timezone.now() - timedelta(days=1)
        User.objects.filter(pk=modern_u.pk).update(password_changed_at=modern_ts)

        mod = importlib.import_module("accounts.migrations.0016_expire_legacy_pbkdf2_passwords")
        mod.expire_legacy_pbkdf2_passwords(apps, schema_editor=None)

        legacy_u.refresh_from_db()
        modern_u.refresh_from_db()

        self.assertTrue(legacy_u.is_active)
        self.assertTrue(legacy_u.password_expired)
        self.assertFalse(modern_u.password_expired)
        self.assertEqual(modern_u.password_changed_at, modern_ts)

        # Login pertama memverifikasi PBKDF2 lalu otomatis meng-upgrade hash ke Argon2id
        login_res = self.client.post(
            reverse("accounts:login"),
            {"username": legacy_u.username, "password": GOOD_PASSWORD},
        )
        self.assertEqual(login_res.status_code, 302)

        legacy_u.refresh_from_db()
        self.assertTrue(legacy_u.password.startswith("argon2$"))
        self.assertTrue(legacy_u.password_expired)

        # Request berikutnya dipaksa rotasi password oleh PasswordExpiryMiddleware
        home_res = self.client.get(reverse("home"))
        self.assertEqual(home_res.status_code, 302)
        self.assertEqual(
            home_res["Location"],
            reverse("accounts:password_change"),
        )


class TemplateInlineScriptAuditTests(TestCase):
    """Regresi Task 2: seluruh template ter-track bebas inline <script> dan atribut on*=."""

    def test_no_tracked_template_contains_inline_script_or_inline_event_handlers(self):
        import re
        from pathlib import Path
        from django.conf import settings

        tpl_root = Path(settings.BASE_DIR) / "templates"
        inline_scripts = []
        inline_handlers = []

        for html_file in sorted(tpl_root.rglob("*.html")):
            if "honeypot" in html_file.parts:
                continue
            rel = str(html_file.relative_to(settings.BASE_DIR))
            text = html_file.read_text(encoding="utf-8")

            for m in re.finditer(r"<script\b([^>]*)>", text, flags=re.I):
                attrs = m.group(1)
                if not re.search(r'\bsrc\s*=', attrs, flags=re.I) and not re.search(
                    r'\btype\s*=\s*["\']application/json["\']', attrs, flags=re.I
                ):
                    inline_scripts.append(f"{rel}:{text[:m.start()].count(chr(10)) + 1}")

            for m in re.finditer(r"<[^>]*?\s(on[a-z]+)\s*=", text, flags=re.I):
                inline_handlers.append(
                    f"{rel}:{text[:m.start()].count(chr(10)) + 1} ({m.group(1)})"
                )

        self.assertEqual(inline_scripts, [], f"Inline <script> masih ada: {inline_scripts}")
        self.assertEqual(inline_handlers, [], f"Inline event handler masih ada: {inline_handlers}")

    def test_ui_common_loaded_before_loader_and_main_js_has_no_duplicate_nav_bindings(self):
        from pathlib import Path
        from django.conf import settings

        base = Path(settings.BASE_DIR)
        loader_tpl = (base / "templates/partials/loader.html").read_text(encoding="utf-8")
        ui_pos = loader_tpl.find("assets/js/ui-common.js")
        loader_pos = loader_tpl.find("assets/js/loader.js")
        self.assertGreaterEqual(ui_pos, 0, "ui-common.js belum dimuat di partials/loader.html")
        self.assertGreater(loader_pos, ui_pos, "ui-common.js harus dimuat sebelum loader.js")

        main_js = (base / "static/assets/js/main.js").read_text(encoding="utf-8")
        self.assertNotIn("kategoriItem", main_js)
        self.assertNotIn("hamburger", main_js)

    def test_external_js_modules_exist_and_have_valid_syntax(self):
        import shutil
        import subprocess
        from pathlib import Path
        from django.conf import settings

        js_dir = Path(settings.BASE_DIR) / "static/assets/js"
        required = (
            "main.js",
            "ui-common.js",
            "auth-forms.js",
            "scan-lookup.js",
            "return-inspection.js",
        )
        node_bin = shutil.which("node")
        for name in required:
            path = js_dir / name
            self.assertTrue(path.is_file(), f"Berkas JS tidak ditemukan: {path}")
            if node_bin:
                proc = subprocess.run(
                    [node_bin, "--check", str(path)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(
                    proc.returncode,
                    0,
                    f"Syntax error di {name}: {proc.stderr or proc.stdout}",
                )


class ContentSecurityPolicyHeaderTests(BaseAuthTest):
    """Regresi Task 3: header Content-Security-Policy ketat (script-src 'self')."""

    @staticmethod
    def _parse_csp(header_value: str) -> dict[str, list[str]]:
        directives = {}
        for raw_part in (header_value or "").split(";"):
            part = raw_part.strip()
            if not part:
                continue
            tokens = part.split()
            directives[tokens[0].lower()] = tokens[1:]
        return directives

    def _assert_strict_csp(self, resp):
        header = resp.headers.get("Content-Security-Policy")
        self.assertTrue(bool(header), "Header Content-Security-Policy harus ada pada response.")
        csp = self._parse_csp(header)
        self.assertEqual(csp.get("default-src"), ["'self'"])
        self.assertEqual(csp.get("script-src"), ["'self'"])
        self.assertNotIn("'unsafe-inline'", csp.get("script-src", []))
        self.assertNotIn("'unsafe-eval'", csp.get("script-src", []))
        self.assertIn("'self'", csp.get("style-src", []))
        self.assertIn("'unsafe-inline'", csp.get("style-src", []))
        self.assertIn("'self'", csp.get("img-src", []))
        self.assertIn("data:", csp.get("img-src", []))
        self.assertEqual(csp.get("font-src"), ["'self'"])
        self.assertEqual(csp.get("connect-src"), ["'self'"])
        self.assertEqual(csp.get("object-src"), ["'none'"])
        self.assertEqual(csp.get("base-uri"), ["'self'"])
        self.assertEqual(csp.get("form-action"), ["'self'"])
        self.assertEqual(csp.get("frame-ancestors"), ["'none'"])

    def test_strict_csp_header_present_on_public_auth_and_error_pages(self):
        for url, expected_status in (
            (reverse("home"), 200),
            (reverse("accounts:login"), 200),
            (reverse("accounts:register"), 200),
            (reverse("catalog:product_list"), 200),
            (reverse("rentals:cart_detail"), 200),
            ("/halaman-tidak-ada-csp/", 404),
        ):
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, expected_status)
                self._assert_strict_csp(resp)

    def test_strict_csp_header_present_on_authenticated_admin_dashboard(self):
        import re
        from accounts.roles import ROLE_ADMIN, assign_role

        admin_u = self.make_user(username="adm_csp", email="adm_csp@example.com", is_staff=True)
        assign_role(admin_u, ROLE_ADMIN)
        self.client.force_login(admin_u)

        resp = self.client.get(reverse("accounts:admin_dashboard"))
        self.assertEqual(resp.status_code, 200)
        self._assert_strict_csp(resp)

        html = resp.content.decode("utf-8")
        srcs = re.findall(r'<script\b[^>]*\bsrc=["\']([^"\']+)["\']', html, flags=re.I)
        static_srcs = [s for s in srcs if "/static/" in s]
        self.assertGreaterEqual(len(static_srcs), 3)
        for src in static_srcs:
            self.assertTrue(
                src.endswith(f"?v={settings.STATIC_ASSET_VERSION}"),
                f"Script {src} di /dashboard/admin/ belum membawa ?v={settings.STATIC_ASSET_VERSION}",
            )


class P2AppRateLimitTests(BaseAuthTest):
    """Regresi Task 1 (AUD-M04, AUD-M18): TTL rate-limit tetap & reset O(1) berbasis epoch."""

    def test_aud_m04_bump_preserves_window_ttl_instead_of_default_300s(self):
        from unittest.mock import patch
        from accounts import ratelimit

        recorded_timeouts = []
        orig_set = ratelimit.cache.set

        def spy_set(key, value, timeout=None, *args, **kwargs):
            recorded_timeouts.append((key, value, timeout))
            return orig_set(key, value, timeout, *args, **kwargs)

        with patch.object(ratelimit.cache, "set", side_effect=spy_set):
            c1 = ratelimit.bump("rl:test:m04:long", 600)
            c2 = ratelimit.bump("rl:test:m04:long", 600)
            s1 = ratelimit.bump("rl:test:m04:short", 60)
            s2 = ratelimit.bump("rl:test:m04:short", 60)

        self.assertEqual((c1, c2), (1, 2))
        self.assertEqual((s1, s2), (1, 2))
        self.assertEqual(ratelimit.attempt_count("rl:test:m04:long"), 2)
        long_sets = [t for k, _, t in recorded_timeouts if k == "rl:test:m04:long"]
        short_sets = [t for k, _, t in recorded_timeouts if k == "rl:test:m04:short"]
        self.assertTrue(long_sets and all(500 <= t <= 600 for t in long_sets), long_sets)
        self.assertTrue(short_sets and all(1 <= t <= 60 for t in short_sets), short_sets)

    def test_aud_m18_reset_all_and_reset_ip_are_o1_and_preserve_unrelated_cache(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        from accounts import ratelimit
        from accounts.roles import ROLE_ADMIN, assign_role

        ratelimit.cache.set("unrelated_key_m18", "keep_value", 300)
        admin_u = self.make_user(username="adm_m18", email="adm_m18@example.com", is_staff=True)
        assign_role(admin_u, ROLE_ADMIN)
        target = self.make_user(username="tgt_m18", email="tgt_m18@example.com")

        ip_a = "203.0.113.10"
        ip_b = "203.0.113.20"
        for _ in range(settings.RATE_LIMIT_LOGIN_ATTEMPTS):
            ratelimit.login_bump(ip_a, target.username)
            ratelimit.login_bump(ip_b, "other_user")

        self.assertTrue(ratelimit.login_blocked(ip_a, target.username))
        self.assertTrue(ratelimit.login_blocked(ip_b, "other_user"))

        self.client.force_login(admin_u)
        with CaptureQueriesContext(connection) as ctx:
            res = self.client.post(
                reverse("accounts:admin_reset_ratelimit"),
                {"ip": ip_a},
            )
        self.assertEqual(res.status_code, 302)

        full_user_scans = [
            q["sql"]
            for q in ctx.captured_queries
            if "accounts_user" in q["sql"] and "WHERE" not in q["sql"].upper()
        ]
        self.assertEqual(full_user_scans, [], f"Query O(N) user masih berjalan: {full_user_scans}")
        self.assertFalse(ratelimit.login_blocked(ip_a, target.username))
        self.assertFalse(ratelimit.login_blocked(ip_a, "anything_else"))
        self.assertTrue(ratelimit.login_blocked(ip_b, "other_user"))

        ratelimit.reset_all()
        self.assertFalse(ratelimit.login_blocked(ip_b, "other_user"))
        self.assertEqual(ratelimit.cache.get("unrelated_key_m18"), "keep_value")


class P2AppAuthAndSessionHardeningTests(BaseAuthTest):
    """Regresi Task 2 (AUD-M05, AUD-M06, AUD-M07, AUD-M08, AUD-M10)."""

    def test_aud_m05_disable_lockout_and_demotion_invalidate_existing_sessions(self):
        from django.test import Client
        from accounts.roles import ROLE_ADMIN, ROLE_CASHIER, ROLE_CUSTOMER, assign_role

        admin_u = self.make_user(username="adm_m05", email="adm_m05@example.com", is_staff=True)
        assign_role(admin_u, ROLE_ADMIN)

        # 1) Disable -> re-enable tidak menghidupkan kembali session cookie lama
        u1 = self.make_user(username="sess_u1", email="sess_u1@example.com")
        assign_role(u1, ROLE_CUSTOMER)
        c1 = Client()
        self.assertEqual(
            c1.post(reverse("accounts:login"), {"username": u1.username, "password": GOOD_PASSWORD}).status_code,
            302,
        )
        self.assertEqual(c1.get(reverse("accounts:dashboard")).status_code, 200)

        adm_client = Client()
        adm_client.force_login(admin_u)
        adm_client.post(reverse("accounts:admin_user_toggle", args=[u1.pk]))
        adm_client.post(reverse("accounts:admin_user_toggle", args=[u1.pk]))
        res1 = c1.get(reverse("accounts:dashboard"))
        self.assertEqual(res1.status_code, 302)
        self.assertIn("/login/", res1["Location"])

        # 2) Lockout mencabut session aktif
        u2 = self.make_user(username="sess_u2", email="sess_u2@example.com")
        assign_role(u2, ROLE_CUSTOMER)
        c2 = Client()
        self.assertEqual(
            c2.post(reverse("accounts:login"), {"username": u2.username, "password": GOOD_PASSWORD}).status_code,
            302,
        )
        for idx in range(settings.ACCOUNT_LOCKOUT_THRESHOLD):
            Client().post(
                reverse("accounts:login"),
                {"username": u2.username, "password": "Salah#Banget1"},
                REMOTE_ADDR=f"198.51.100.{idx + 1}",
            )
        u2.refresh_from_db()
        self.assertTrue(u2.is_locked)
        res2 = c2.get(reverse("accounts:dashboard"))
        self.assertEqual(res2.status_code, 302)
        self.assertIn("/login/", res2["Location"])

        # 3) Demosi role dari Admin mencabut session aktif & is_staff
        u3 = self.make_user(username="sess_u3", email="sess_u3@example.com", is_staff=True)
        assign_role(u3, ROLE_ADMIN)
        c3 = Client()
        self.assertEqual(
            c3.post(reverse("accounts:login"), {"username": u3.username, "password": GOOD_PASSWORD}).status_code,
            302,
        )
        assign_role(u3, ROLE_CASHIER)
        u3.refresh_from_db()
        self.assertFalse(u3.is_staff)
        res3 = c3.get(reverse("accounts:dashboard"))
        self.assertEqual(res3.status_code, 302)
        self.assertIn("/login/", res3["Location"])

    def test_aud_m06_assign_role_and_setrole_clear_is_staff_and_get_does_not_write_roles(self):
        from unittest.mock import patch
        from django.core.management import call_command
        from accounts.roles import ROLE_ADMIN, ROLE_CASHIER, ROLE_CUSTOMER, assign_role

        u = self.make_user(username="role_demote_u", email="role_demote@example.com")
        assign_role(u, ROLE_ADMIN)
        u.refresh_from_db()
        self.assertTrue(u.is_staff)

        assign_role(u, ROLE_CASHIER)
        u.refresh_from_db()
        self.assertFalse(u.is_staff)

        assign_role(u, ROLE_ADMIN)
        call_command("setrole", u.username, ROLE_CUSTOMER)
        u.refresh_from_db()
        self.assertFalse(u.is_staff)

        adm = self.make_user(username="adm_get_m06", email="adm_get_m06@example.com", is_staff=True)
        assign_role(adm, ROLE_ADMIN)
        self.client.force_login(adm)
        with patch("accounts.roles.ensure_roles", side_effect=AssertionError("ensure_roles dipanggil saat GET")):
            self.assertEqual(self.client.get(reverse("accounts:admin_user_add")).status_code, 200)
            self.assertEqual(self.client.get(reverse("accounts:admin_user_manage", args=[u.pk])).status_code, 200)

    def test_aud_m07_locked_login_returns_generic_error_and_register_hides_duplicate_field(self):
        u = self.make_user(username="enum_u", email="enum@example.com")
        User.objects.filter(pk=u.pk).update(
            failed_login_attempts=10,
            locked_until=timezone.now() + timedelta(minutes=15),
        )
        res_lock = self.client.post(
            reverse("accounts:login"),
            {"username": u.username, "password": GOOD_PASSWORD},
        )
        body_lock = res_lock.content.decode("utf-8")
        self.assertIn("Username/email atau password tidak valid.", body_lock)
        self.assertNotIn("sementara tidak dapat digunakan", body_lock)

        res_dup_u = self.client.post(
            reverse("accounts:register"),
            self.register_payload(username=u.username, email="baru_lain@example.com"),
        )
        res_dup_e = self.client.post(
            reverse("accounts:register"),
            self.register_payload(username="user_lain_99", email=u.email),
        )
        for res in (res_dup_u, res_dup_e):
            html = res.content.decode("utf-8")
            self.assertEqual(res.status_code, 200)
            self.assertNotIn("sudah digunakan", html)
            self.assertNotIn("sudah terdaftar", html)
            self.assertIn("Registrasi gagal. Periksa kembali data yang Anda masukkan.", html)

    def test_aud_m08_password_change_ratelimited_logged_blocks_aba_and_admin_reset_expires(self):
        from accounts.forms import PasswordChangeForm
        from accounts.roles import ROLE_ADMIN, ROLE_CUSTOMER, assign_role

        admin_u = self.make_user(username="adm_m08", email="adm_m08@example.com", is_staff=True)
        assign_role(admin_u, ROLE_ADMIN)
        victim = self.make_user(username="vic_m08", email="vic_m08@example.com")
        assign_role(victim, ROLE_CUSTOMER)

        # Admin reset memaksa password_expired = True
        self.client.force_login(admin_u)
        new_pw = "Rotasi!Baru2027"
        res_adm = self.client.post(
            reverse("accounts:admin_user_manage", args=[victim.pk]),
            {"action": "reset_password", "new_password": new_pw, "new_password_confirmation": new_pw},
        )
        self.assertEqual(res_adm.status_code, 302)
        victim.refresh_from_db()
        self.assertTrue(victim.password_expired)

        # Cegah reuse A -> B -> A
        pw_b = "Baru!Aman2027X"
        f_ab = PasswordChangeForm(
            victim,
            {"current_password": new_pw, "new_password": pw_b, "new_password_confirmation": pw_b},
        )
        self.assertTrue(f_ab.is_valid(), f_ab.errors)
        victim.set_password(pw_b)
        victim.save(update_fields=["password", "password_changed_at", "previous_password_hash"])

        f_aba = PasswordChangeForm(
            victim,
            {"current_password": pw_b, "new_password": new_pw, "new_password_confirmation": new_pw},
        )
        self.assertFalse(f_aba.is_valid())

        # Salah current password mencatat PASSWORD_CHANGED FAILURE dan dibatasi 429
        self.client.force_login(victim)
        for _ in range(settings.RATE_LIMIT_LOGIN_ATTEMPTS):
            r_fail = self.client.post(
                reverse("accounts:password_change"),
                {"current_password": "Salah!Password9", "new_password": "Lain!Password9", "new_password_confirmation": "Lain!Password9"},
            )
            self.assertEqual(r_fail.status_code, 200)
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=victim,
                event_type=SecurityEvent.PASSWORD_CHANGED,
                status=SecurityEvent.STATUS_FAILURE,
            ).exists()
        )
        r_429 = self.client.post(
            reverse("accounts:password_change"),
            {"current_password": pw_b, "new_password": "Lain!Password9", "new_password_confirmation": "Lain!Password9"},
        )
        self.assertEqual(r_429.status_code, 429)

    def test_aud_m10_registration_rejects_unicode_homograph_username(self):
        from accounts.forms import RegistrationForm

        form = RegistrationForm(data=self.register_payload(username="\u0430dmin"))
        self.assertFalse(form.is_valid())
        self.assertIn("username", form.errors)


class P2AppCsvAuditAndJsRedirectTests(BaseAuthTest):
    """Pengujian P2-App Task 3: sanitasi CSV, audit log lengkap, dan URL guard JS (AUD-M09, AUD-M11, AUD-M17)."""

    def test_aud_m09_csv_safe_neutralizes_leading_whitespace_newline_and_pipe(self):
        from accounts.views import _csv_safe

        for payload in ("\n=1+1", "  +cmd", "\t@SUM(A1)", "|calc", " \r\n-2+3"):
            sanitized = _csv_safe(payload)
            self.assertTrue(
                sanitized.startswith("'"),
                msg=f"Expected leading apostrophe for {payload!r}, got {sanitized!r}",
            )

    def test_aud_m11_audit_events_logged_and_failed_login_hides_raw_identifier(self):
        import io
        from django.contrib import admin as dj_admin
        from django.core.management import call_command
        from django.test import RequestFactory

        from accounts.roles import ROLE_ADMIN, ROLE_CASHIER, assign_role
        from accounts.security import log_event

        # 1) Login gagal (form valid & form invalid) tidak mencatat identifier mentah ke SecurityEvent
        secret_like = "AccidentalPass#99"
        self.client.post(
            reverse("accounts:login"),
            {"username": secret_like, "password": "WrongPassword!1"},
        )
        self.client.post(
            reverse("accounts:login"),
            {"username": secret_like, "password": ""},
        )
        failed_events = list(
            SecurityEvent.objects.filter(event_type=SecurityEvent.LOGIN_FAILED)
        )
        self.assertGreaterEqual(len(failed_events), 2)
        for ev in failed_events:
            self.assertNotIn(secret_like, ev.description)
            self.assertIn("id_hash=", ev.description)

        # 2) Update profil di /settings/ dicatat ke SecurityEvent
        u_prof = self.make_user(username="prof_m11", email="prof_m11@example.com")
        self.client.force_login(u_prof)
        res_prof = self.client.post(
            reverse("accounts:settings"),
            {
                "form_type": "profile",
                "first_name": "PendakiBaru",
                "last_name": "Selatan",
                "email": u_prof.email,
                "phone_number": "081234567890",
            },
        )
        self.assertEqual(res_prof.status_code, 200)
        u_prof.refresh_from_db()
        self.assertEqual(u_prof.first_name, "PendakiBaru")
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=u_prof,
                event_type=SecurityEvent.ADMIN_USER_UPDATED,
                description__contains="action=self_profile_update",
            ).exists()
        )

        # 3) Ekspor CSV keamanan & laporan dicatat ke SecurityEvent
        adm = self.make_user(
            username="adm_m11", email="adm_m11@example.com", is_staff=True
        )
        assign_role(adm, ROLE_ADMIN)
        self.client.force_login(adm)
        r_sec_csv = self.client.get(reverse("accounts:admin_security"), {"export": "csv"})
        self.assertEqual(r_sec_csv.status_code, 200)
        r_rep_csv = self.client.get(reverse("accounts:admin_reports"), {"export": "csv"})
        self.assertEqual(r_rep_csv.status_code, 200)
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=adm,
                event_type=SecurityEvent.ADMIN_SECURITY_OVERRIDE,
                description__contains="action=export_security_csv",
            ).exists()
        )
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=adm,
                event_type=SecurityEvent.ADMIN_SECURITY_OVERRIDE,
                description__contains="action=export_reports_csv",
            ).exists()
        )

        # 4) setrole management command dicatat ke SecurityEvent
        out = io.StringIO()
        call_command("setrole", u_prof.username, ROLE_CASHIER, stdout=out)
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=u_prof,
                event_type=SecurityEvent.ADMIN_USER_UPDATED,
                description__contains="action=cli_setrole",
            ).exists()
        )

        # 5) Django UserAdmin.save_model dicatat ke SecurityEvent
        user_admin = dj_admin.site._registry[User]
        rf = RequestFactory()
        req = rf.post("/admin/accounts/user/")
        req.user = adm
        req.META["REMOTE_ADDR"] = "127.0.0.1"
        target_u = self.make_user(username="djadm_t", email="djadm_t@example.com")

        class _DummyForm:
            changed_data = ["first_name"]

        target_u.first_name = "ChangedByAdmin"
        user_admin.save_model(req, target_u, _DummyForm(), change=True)
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=adm,
                event_type=SecurityEvent.ADMIN_USER_UPDATED,
                description__contains="action=django_admin_user_change",
            ).exists()
        )

        # 6) Log formatting mencegah newline/quote injection menjadi baris tunggal desc="..."
        with self.assertLogs("trailgear.security", level="INFO") as cm:
            log_event(
                None,
                SecurityEvent.LOGIN_FAILED,
                SecurityEvent.STATUS_FAILURE,
                description='line1\nfake=INJECTED\r"quoted"',
            )
        self.assertEqual(len(cm.output), 1)
        self.assertNotIn("\n", cm.output[0])
        self.assertNotIn("\r", cm.output[0])
        self.assertIn('desc="', cm.output[0])

    def test_aud_m17_js_redirect_helpers_block_backslash_urls(self):
        import shutil
        import subprocess

        js_files = [
            settings.BASE_DIR / "static" / "assets" / "js" / "scan-lookup.js",
            settings.BASE_DIR / "static" / "assets" / "js" / "cart-add.js",
            settings.BASE_DIR / "static" / "assets" / "js" / "ui-common.js",
        ]
        node_bin = shutil.which("node")
        for path in js_files:
            content = path.read_text(encoding="utf-8")
            self.assertIn(
                "new URL(",
                content,
                msg=f"{path.name} harus memvalidasi URL same-origin via new URL(...)",
            )
            self.assertIn(
                "window.location.origin",
                content,
                msg=f"{path.name} harus memeriksa origin === window.location.origin",
            )
            self.assertTrue(
                r"\\" in content,
                msg=f"{path.name} harus menolak backslash pada URL",
            )
            if node_bin:
                proc = subprocess.run(
                    [node_bin, "--check", str(path)],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)


class P2AppCryptoSettingsAndDocsTests(BaseAuthTest):
    """Pengujian P2-App Task 6: strict PII decrypt, key rotation, fail-closed settings & redaksi docs (AUD-M15, AUD-M16, AUD-M19)."""

    def test_aud_m15_strict_decrypt_rejects_plaintext_normalize_phone_and_rotate_command(self):
        import base64
        import os as _os
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from django.core.management import call_command
        from django.utils import timezone
        from config.crypto import (
            ENC_V1_PREFIX,
            LEGACY_V1_AAD,
            DecryptionError,
            decrypt_value,
            encrypt_value,
            normalize_phone,
            parse_field_encryption_keys,
        )
        from rentals.models import RentalOrder

        # 1) Non-empty plaintext ditolak saat ALLOW_LEGACY_PLAINTEXT_PII=False
        with self.assertRaises(DecryptionError):
            decrypt_value("081234567890", context="accounts.user.phone_number")
        self.assertEqual(decrypt_value("", context="accounts.user.phone_number"), "")
        self.assertIsNone(decrypt_value(None, context="accounts.user.phone_number"))

        tok = encrypt_value("Jl. Sindoro 12", context="accounts.user.address")
        self.assertEqual(decrypt_value(tok, context="accounts.user.address"), "Jl. Sindoro 12")

        # Kompatibilitas baca token legacy enc:v1 tetap terjaga
        kid, key_bytes = parse_field_encryption_keys(
            settings.FIELD_ENCRYPTION_KEYS, debug=settings.DEBUG, secret_key=settings.SECRET_KEY
        )[0]
        nonce = b"1" * 12
        ct = AESGCM(key_bytes).encrypt(nonce, b"legacy-v1-val", LEGACY_V1_AAD)
        v1_tok = f"{ENC_V1_PREFIX}{kid}:{base64.urlsafe_b64encode(nonce + ct).decode('ascii')}"
        self.assertEqual(decrypt_value(v1_tok, context="accounts.user.address"), "legacy-v1-val")

        # ALLOW_LEGACY_PLAINTEXT_PII=True / allow_plaintext=True mengizinkan plaintext
        with override_settings(ALLOW_LEGACY_PLAINTEXT_PII=True):
            self.assertEqual(
                decrypt_value("081234567890", context="accounts.user.phone_number"),
                "081234567890",
            )
        self.assertEqual(
            decrypt_value("081234567890", context="accounts.user.phone_number", allow_plaintext=True),
            "081234567890",
        )

        # 2) normalize_phone menangani awalan 0062, +620, dan 00620
        self.assertEqual(normalize_phone("00628123456789"), "08123456789")
        self.assertEqual(normalize_phone("+6208123456789"), "08123456789")
        self.assertEqual(normalize_phone("006208123456789"), "08123456789")

        # 3) rotate_pii_keys memutar enkripsi User & RentalOrder, termasuk menjaga NIK masked
        from django.db import connection

        u = self.make_user(
            username="rot_m15",
            email="rot_m15@example.com",
            phone_number="081211112222",
            address="Jl. Prau No. 5",
        )
        o_active = RentalOrder.objects.create(
            user=u,
            full_name="Rot User",
            phone_number="081211112222",
            id_card_number="3301234567890011",
            pickup_plan_date=timezone.localdate(),
            return_plan_date=timezone.localdate(),
        )
        o_masked = RentalOrder.objects.create(
            user=u,
            full_name="Rot Masked",
            phone_number="081211112222",
            id_card_number="3301********0099",
            id_card_hash="",
            id_card_last4="0099",
            id_card_masked_at=timezone.now(),
            status=RentalOrder.Status.KEMBALI,
            pickup_plan_date=timezone.localdate(),
            return_plan_date=timezone.localdate(),
        )

        with connection.cursor() as cursor:
            cursor.execute("SELECT address FROM accounts_user WHERE id = %s", [u.pk])
            raw_addr_before = cursor.fetchone()[0]

        new_k_b64 = base64.urlsafe_b64encode(_os.urandom(32)).decode("ascii")
        rotated_keys = f"krot2:{new_k_b64},{settings.FIELD_ENCRYPTION_KEYS}"
        prev_env = _os.environ.get("FIELD_ENCRYPTION_KEYS")
        _os.environ["FIELD_ENCRYPTION_KEYS"] = rotated_keys
        try:
            with override_settings(FIELD_ENCRYPTION_KEYS=rotated_keys):
                if hasattr(parse_field_encryption_keys, "cache_clear"):
                    parse_field_encryption_keys.cache_clear()
                call_command("rotate_pii_keys", dry_run=True)
                with connection.cursor() as cursor:
                    cursor.execute("SELECT address FROM accounts_user WHERE id = %s", [u.pk])
                    self.assertEqual(cursor.fetchone()[0], raw_addr_before)

                call_command("rotate_pii_keys")
                with connection.cursor() as cursor:
                    cursor.execute("SELECT address FROM accounts_user WHERE id = %s", [u.pk])
                    raw_addr_after = cursor.fetchone()[0]
                    cursor.execute("SELECT id_card_number FROM rentals_rental_order WHERE id = %s", [o_active.pk])
                    raw_nik_after = cursor.fetchone()[0]
                self.assertTrue(raw_addr_after.startswith("enc:v2:krot2:"))
                self.assertTrue(raw_nik_after.startswith("enc:v2:krot2:"))

                o_masked.refresh_from_db()
                self.assertEqual(o_masked.id_card_number, "3301********0099")
                self.assertEqual(o_masked.id_card_hash, "")
        finally:
            if prev_env is None:
                _os.environ.pop("FIELD_ENCRYPTION_KEYS", None)
            else:
                _os.environ["FIELD_ENCRYPTION_KEYS"] = prev_env
            if hasattr(parse_field_encryption_keys, "cache_clear"):
                parse_field_encryption_keys.cache_clear()

    def test_aud_m16_settings_source_defaults_fail_closed_when_debug_false(self):
        import base64
        import json
        import os as _os
        import subprocess
        import sys

        clean_env = {
            k: v
            for k, v in _os.environ.items()
            if not k.startswith(("DJANGO_", "FIELD_", "DB_", "ALLOW_LEGACY_PLAINTEXT"))
        }
        clean_env.update(
            {
                "DJANGO_SKIP_DOTENV": "1",
                "DJANGO_SETTINGS_MODULE": "config.settings",
                "DJANGO_SECRET_KEY": "p2app-prod-check-secret-" + ("Z9x!" * 12),
                "FIELD_ENCRYPTION_KEYS": "k1:" + base64.urlsafe_b64encode(b"B" * 32).decode("ascii"),
                "FIELD_HASH_PEPPER": "c" * 64,
                "DJANGO_ALLOWED_HOSTS": "example.com",
            }
        )
        script = (
            "import json, django; django.setup(); "
            "from django.conf import settings; "
            "print(json.dumps({"
            "'DEBUG': settings.DEBUG, "
            "'ALLOW_LEGACY_PLAINTEXT_PII': getattr(settings, 'ALLOW_LEGACY_PLAINTEXT_PII', None), "
            "'SESSION_COOKIE_SECURE': settings.SESSION_COOKIE_SECURE, "
            "'CSRF_COOKIE_SECURE': settings.CSRF_COOKIE_SECURE, "
            "'SECURE_SSL_REDIRECT': settings.SECURE_SSL_REDIRECT, "
            "'SECURE_HSTS_SECONDS': settings.SECURE_HSTS_SECONDS, "
            "'sslmode': settings.DATABASES['default']['OPTIONS'].get('sslmode')"
            "}))"
        )
        proc = subprocess.run(
            [sys.executable, "-c", script],
            cwd=str(settings.BASE_DIR),
            env=clean_env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        parsed = json.loads(proc.stdout.strip())
        self.assertIs(parsed["DEBUG"], False)
        self.assertIs(parsed["ALLOW_LEGACY_PLAINTEXT_PII"], False)
        self.assertIs(parsed["SESSION_COOKIE_SECURE"], True)
        self.assertIs(parsed["CSRF_COOKIE_SECURE"], True)
        self.assertIs(parsed["SECURE_SSL_REDIRECT"], True)
        self.assertEqual(parsed["SECURE_HSTS_SECONDS"], 31536000)
        self.assertEqual(parsed["sslmode"], "require")

        chk = subprocess.run(
            [sys.executable, "manage.py", "check", "--deploy"],
            cwd=str(settings.BASE_DIR),
            env=clean_env,
            capture_output=True,
            text=True,
        )
        combined = chk.stdout + "\n" + chk.stderr
        for code in ("security.W004", "security.W008", "security.W012", "security.W016"):
            self.assertNotIn(code, combined)

    def test_aud_m19_cheat_sheet_redacts_internal_topology_and_honeypot_paths(self):
        doc_path = settings.BASE_DIR / "docs" / "cheat-sheet-log-dan-database.md"
        content = doc_path.read_text(encoding="utf-8")
        for forbidden in (
            "5439",
            "admin1",
            "/phpmyadmin",
            "/wp-login.php",
            "/backup.sql",
            "3306",
            "6379",
            "8081",
            "tg-node-03",
        ):
            self.assertNotIn(
                forbidden,
                content,
                msg=f"Tokoh/topologi sensitif '{forbidden}' masih ada di cheat-sheet.",
            )

    def test_review_fixes_static_version_cashier_demotion_and_pw_form_guard(self):
        from accounts.forms import PasswordChangeForm
        from accounts.roles import ROLE_CASHIER, ROLE_CUSTOMER, assign_role

        # 1) STATIC_ASSET_VERSION bumped pasca perubahan JS
        self.assertGreaterEqual(settings.STATIC_ASSET_VERSION, "20261221")

        # 2) Demosi Cashier -> Customer via assign_role merotasi session_nonce
        c = self.make_user(username="demote_cas", email="demote_cas@example.com")
        assign_role(c, ROLE_CASHIER)
        nonce_before = c.session_nonce
        assign_role(c, ROLE_CUSTOMER)
        c.refresh_from_db()
        self.assertNotEqual(c.session_nonce, nonce_before)

        # 3) PasswordChangeForm tidak membocorkan error previous_password_hash saat current_password salah
        old_pw = "Lama!Aman2026X"
        c.set_password(old_pw)
        c.save(update_fields=["password", "password_changed_at", "previous_password_hash"])
        c.set_password("Baru!Aman2026Y")
        c.save(update_fields=["password", "password_changed_at", "previous_password_hash"])
        f_bad_cur = PasswordChangeForm(
            c,
            {
                "current_password": "Salah!Password9",
                "new_password": old_pw,
                "new_password_confirmation": old_pw,
            },
        )
        self.assertFalse(f_bad_cur.is_valid())
        self.assertIn("current_password", f_bad_cur.errors)
        self.assertNotIn("new_password", f_bad_cur.errors)


class PiiAccessLogDedupTests(TestCase):
    """Task 3: deduplikasi log_pii_access per-request dan cache 5 detik."""

    def setUp(self):
        from django.test import RequestFactory

        cache.clear()
        self.factory = RequestFactory()
        self.staff = User.objects.create_user(
            username="pii_staff_u",
            email="pii_staff_u@example.com",
            password="Staff!Pass2026_8a",
        )

    def test_same_request_deduplicated_and_cache_suppresses_repeat(self):
        from accounts.security import log_pii_access

        req1 = self.factory.get("/orders/TG-20261224-0001/")
        first = log_pii_access(
            req1,
            order_code="TG-20261224-0001",
            nik_masked="3301********0099",
            phone_masked="0812****8899",
            jalur="order_detail",
            user=self.staff,
        )
        second_same_req = log_pii_access(
            req1,
            order_code="TG-20261224-0001",
            nik_masked="3301********0099",
            phone_masked="0812****8899",
            jalur="order_detail",
            user=self.staff,
        )
        req2 = self.factory.get("/orders/TG-20261224-0001/")
        third_within_ttl = log_pii_access(
            req2,
            order_code="TG-20261224-0001",
            nik_masked="3301********0099",
            phone_masked="0812****8899",
            jalur="order_detail",
            user=self.staff,
        )
        other_order = log_pii_access(
            req2,
            order_code="TG-20261224-0002",
            nik_masked="3301********0099",
            phone_masked="0812****8899",
            jalur="order_detail",
            user=self.staff,
        )

        self.assertTrue(first)
        self.assertFalse(second_same_req)
        self.assertFalse(third_within_ttl)
        self.assertTrue(other_order)
        events = SecurityEvent.objects.filter(
            event_type=SecurityEvent.PII_REVEALED
        ).order_by("id")
        self.assertEqual(events.count(), 2)
        self.assertIn("nik=3301********0099", events[0].description)
        self.assertIn("phone=0812****8899", events[0].description)
        self.assertIn("jalur=order_detail", events[0].description)


class FriendHardeningPortTests(TestCase):
    """Regresi untuk 3 perbaikan terpilih: UAR rolvaliduntil, pg_hardening_p2.sql, dan DJANGO_ADMIN_URL."""

    def test_uar_handles_rolvaliduntil_infinity_and_neg_infinity(self):
        from django.db import connection
        from accounts.views import _build_user_access_review

        if connection.vendor != "postgresql":
            self.skipTest("Memerlukan PostgreSQL.")

        with connection.cursor() as cur:
            cur.execute("DROP ROLE IF EXISTS tg_uar_inf_test")
            cur.execute("DROP ROLE IF EXISTS tg_uar_neginf_test")
            cur.execute("CREATE ROLE tg_uar_inf_test NOLOGIN VALID UNTIL 'infinity'")
            cur.execute("CREATE ROLE tg_uar_neginf_test NOLOGIN VALID UNTIL '-infinity'")
        try:
            _, db_rows, _ = _build_user_access_review()
        finally:
            with connection.cursor() as cur:
                cur.execute("DROP ROLE IF EXISTS tg_uar_inf_test")
                cur.execute("DROP ROLE IF EXISTS tg_uar_neginf_test")

        by_name = {row["rolname"]: row for row in db_rows}
        self.assertIn("tg_uar_inf_test", by_name)
        self.assertIsNone(by_name["tg_uar_inf_test"]["rolvaliduntil"])
        self.assertEqual(by_name["tg_uar_inf_test"]["badge"], "active")

        self.assertIn("tg_uar_neginf_test", by_name)
        self.assertIsNotNone(by_name["tg_uar_neginf_test"]["rolvaliduntil"])
        self.assertEqual(by_name["tg_uar_neginf_test"]["badge"], "cancelled")

    def test_pg_hardening_p2_sql_sets_constraints_immediate(self):
        from pathlib import Path
        from django.conf import settings

        sql_path = Path(settings.BASE_DIR) / "scripts" / "pg_hardening_p2.sql"
        text = sql_path.read_text(encoding="utf-8")
        immediate_idx = text.find("SET CONSTRAINTS ALL IMMEDIATE;")
        alter_fn_idx = text.find(
            "ALTER FUNCTION public.enforce_maker_checker_order() OWNER TO postgres;"
        )
        self.assertNotEqual(immediate_idx, -1)
        self.assertNotEqual(alter_fn_idx, -1)
        self.assertLess(immediate_idx, alter_fn_idx)

    @override_settings(DJANGO_ADMIN_URL="panel-internal/")
    def test_password_expiry_middleware_respects_custom_admin_url(self):
        from django.http import HttpResponse
        from django.test import RequestFactory
        from accounts.middleware import PasswordExpiryMiddleware

        rf = RequestFactory()
        mw = PasswordExpiryMiddleware(lambda req: HttpResponse("ok"))
        self.assertTrue(mw._is_allowed(rf.get("/panel-internal/password_change/")))
        self.assertTrue(mw._is_allowed(rf.get("/panel-internal/logout/")))
        self.assertFalse(mw._is_allowed(rf.get("/admin/password_change/")))


class StealthStaffPortalPrefixTests(BaseAuthTest):
    """Regresi Task 1: prefiks rahasia portal staf/SecOps, probe pasif 404, & robots.txt."""

    @unittest.skipUnless(
        importlib.util.find_spec("accounts.honeypot") is not None,
        "Modul accounts.honeypot tidak tersedia (di-ignore dari repo).",
    )
    def test_robots_txt_does_not_leak_dashboard_prefix(self):
        resp = self.client.get("/robots.txt")
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode("utf-8")
        self.assertNotIn("/dashboard/", body)
        self.assertIn("/internal_api_docs.md", body)
        self.assertIn("/api/v1/internal/orders", body)

    def test_custom_staff_and_secops_prefixes_route_and_hide_legacy_paths(self):
        import importlib
        from django.conf import settings as dj_settings
        from django.urls import clear_url_caches, reverse

        import accounts.urls as accounts_urls
        import config.urls as config_urls
        import rentals.urls as rentals_urls
        import secops.urls as secops_urls
        from accounts.roles import ROLE_ADMIN, assign_role, ensure_roles
        from secops import middleware as secops_mw

        ensure_roles()
        # Pastikan setting baru terdefinisi dan ternormalisasi
        self.assertTrue(hasattr(dj_settings, "STAFF_PORTAL_PREFIX"))
        self.assertTrue(hasattr(dj_settings, "SECOPS_API_PREFIX"))
        self.assertTrue(dj_settings.STAFF_PORTAL_PREFIX.endswith("/"))
        self.assertTrue(dj_settings.SECOPS_API_PREFIX.endswith("/"))

        admin_user = self.make_user(username="stealth_prefix_admin", email="spa@example.com")
        assign_role(admin_user, ROLE_ADMIN)

        try:
            with override_settings(
                STAFF_PORTAL_PREFIX="ops-9f8e7d/",
                SECOPS_API_PREFIX="api/sec-9f8e7d/",
            ):
                for mod in (accounts_urls, rentals_urls, secops_urls, config_urls):
                    importlib.reload(mod)
                clear_url_caches()

                self.assertEqual(reverse("accounts:admin_dashboard"), "/ops-9f8e7d/admin/")
                self.assertEqual(reverse("accounts:cashier_dashboard"), "/ops-9f8e7d/cashier/")
                self.assertEqual(reverse("rentals:staff_order_list"), "/ops-9f8e7d/orders/")
                self.assertEqual(
                    reverse("secops:console"), "/ops-9f8e7d/admin/security-console/"
                )
                self.assertEqual(reverse("secops:api_events"), "/api/sec-9f8e7d/events")
                # Dashboard pelanggan tetap di /dashboard/
                self.assertEqual(reverse("accounts:dashboard"), "/dashboard/")

                # Path lama harus 404 (dan TIDAK PERNAH 429/403 meski GET/POST melebihi kuota)
                for _ in range(11):
                    self.assertEqual(self.client.get("/dashboard/admin/").status_code, 404)
                self.assertEqual(self.client.post("/dashboard/admin/", {}).status_code, 404)
                for legacy_path in (
                    "/dashboard/admin/users/",
                    "/dashboard/admin/security-console/",
                    "/dashboard/cashier/",
                    "/dashboard/orders/",
                    "/api/secops/events",
                ):
                    self.assertEqual(
                        self.client.get(legacy_path).status_code,
                        404,
                        msg=f"Path lama {legacy_path} harus 404 saat prefiks kustom aktif",
                    )

                # SecOps console memakai reverse() untuk endpoint API-nya
                self.client.force_login(admin_user)
                resp = self.client.get("/ops-9f8e7d/admin/security-console/")
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, "/api/sec-9f8e7d/events")
                self.assertNotContains(resp, '"/api/secops/events"')

                # Middleware SecOps mengenali prefiks kustom secara dinamis
                self.assertTrue(secops_mw._should_skip_path("/api/sec-9f8e7d/events"))
                self.assertTrue(
                    secops_mw._is_sensitive_route("/ops-9f8e7d/admin/users/1/manage/")
                )
        finally:
            for mod in (accounts_urls, rentals_urls, secops_urls, config_urls):
                importlib.reload(mod)
            clear_url_caches()


class StealthRoleAccessTests(BaseAuthTest):
    """Regresi Task 2: Full Stealth 404 pada @role_required & @admin_required."""

    def setUp(self):
        super().setUp()
        from accounts.roles import (
            ROLE_ADMIN,
            ROLE_CASHIER,
            ROLE_CUSTOMER,
            assign_role,
            ensure_roles,
        )

        ensure_roles()
        self.customer = self.make_user(username="st_cust", email="st_cust@example.com")
        self.cashier = self.make_user(username="st_cashier", email="st_cashier@example.com")
        self.admin = self.make_user(username="st_admin", email="st_admin@example.com")
        assign_role(self.customer, ROLE_CUSTOMER)
        assign_role(self.cashier, ROLE_CASHIER)
        assign_role(self.admin, ROLE_ADMIN)

    def test_anonymous_staff_and_secops_routes_return_404_without_redirect(self):
        from django.urls import reverse

        targets = [
            reverse("accounts:admin_dashboard"),
            reverse("accounts:admin_users"),
            reverse("accounts:admin_security"),
            reverse("accounts:cashier_dashboard"),
            reverse("rentals:staff_order_list"),
            reverse("secops:console"),
            reverse("secops:api_events"),
            reverse("secops:api_summary"),
            reverse("secops:api_health"),
            reverse("secops:api_detections"),
        ]
        for url in targets:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 404, msg=f"Anonim GET {url} harus 404")
            self.assertNotIn("Location", resp)
        # POST anonim ke endpoint GET-only SecOps juga harus 404 (bukan 405)
        self.assertEqual(self.client.post(reverse("secops:api_health")).status_code, 404)

    def test_wrong_role_authenticated_returns_404_and_logs_access_denied(self):
        from django.urls import reverse

        self.client.force_login(self.customer)
        for url in (
            reverse("accounts:admin_dashboard"),
            reverse("accounts:cashier_dashboard"),
            reverse("rentals:staff_order_list"),
            reverse("secops:console"),
            reverse("secops:api_summary"),
        ):
            before = SecurityEvent.objects.filter(
                event_type=SecurityEvent.ACCESS_DENIED,
                status=SecurityEvent.STATUS_BLOCKED,
                user=self.customer,
            ).count()
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 404, msg=f"Customer GET {url} harus 404")
            after = SecurityEvent.objects.filter(
                event_type=SecurityEvent.ACCESS_DENIED,
                status=SecurityEvent.STATUS_BLOCKED,
                user=self.customer,
            ).count()
            self.assertEqual(
                after, before + 1, msg=f"ACCESS_DENIED harus tetap tercatat untuk {url}"
            )

        self.client.force_login(self.cashier)
        resp_admin = self.client.get(reverse("accounts:admin_dashboard"))
        self.assertEqual(resp_admin.status_code, 404)
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.ACCESS_DENIED,
                status=SecurityEvent.STATUS_BLOCKED,
                user=self.cashier,
            ).exists()
        )

    def test_admin_and_cashier_login_still_redirect_to_portal(self):
        from django.urls import reverse

        res_admin = self.client.post(
            reverse("accounts:login"),
            {"username": self.admin.username, "password": GOOD_PASSWORD},
        )
        self.assertRedirects(res_admin, reverse("accounts:admin_dashboard"))

        self.client.logout()
        res_cashier = self.client.post(
            reverse("accounts:login"),
            {"username": self.cashier.username, "password": GOOD_PASSWORD},
        )
        self.assertRedirects(res_cashier, reverse("accounts:cashier_dashboard"))

    def test_slashless_staff_and_legacy_probes_return_404_not_301(self):
        import importlib
        from django.urls import clear_url_caches

        import accounts.urls as accounts_urls
        import config.urls as config_urls
        import rentals.urls as rentals_urls
        import secops.urls as secops_urls

        for slashless in (
            "/dashboard/admin",
            "/dashboard/cashier",
            "/dashboard/orders",
            "/dashboard/admin/security-console",
        ):
            resp = self.client.get(slashless)
            self.assertEqual(resp.status_code, 404, msg=f"GET {slashless} harus 404, bukan 301")

        try:
            with override_settings(
                STAFF_PORTAL_PREFIX="ops-9f8e7d/",
                SECOPS_API_PREFIX="api/sec-9f8e7d/",
            ):
                for mod in (accounts_urls, rentals_urls, secops_urls, config_urls):
                    importlib.reload(mod)
                clear_url_caches()

                for slashless in (
                    "/dashboard/admin",
                    "/dashboard/cashier",
                    "/ops-9f8e7d/admin",
                    "/ops-9f8e7d/cashier",
                    "/ops-9f8e7d/orders",
                ):
                    self.assertEqual(
                        self.client.get(slashless).status_code,
                        404,
                        msg=f"GET {slashless} harus 404",
                    )
                self.assertEqual(self.client.post("/ops-9f8e7d/admin", {}).status_code, 404)
        finally:
            for mod in (accounts_urls, rentals_urls, secops_urls, config_urls):
                importlib.reload(mod)
            clear_url_caches()

    def test_csrf_enforced_post_to_staff_and_secops_returns_404_for_anon_and_customer_but_403_for_admin(self):
        from django.test import Client
        from django.urls import reverse

        csrf_client = Client(enforce_csrf_checks=True)
        toggle_url = reverse("accounts:admin_user_toggle", args=[self.customer.pk])
        lookup_url = reverse("rentals:staff_order_lookup")
        secops_url = reverse("secops:api_health")

        # Anonim POST tanpa token CSRF -> 404 (bukan 403)
        for url in (toggle_url, lookup_url, secops_url):
            self.assertEqual(
                csrf_client.post(url, {}).status_code,
                404,
                msg=f"Anonim POST CSRF-enforced ke {url} harus 404",
            )

        # Customer POST tanpa token CSRF -> 404 (bukan 403)
        csrf_client.force_login(self.customer)
        for url in (toggle_url, lookup_url, secops_url):
            self.assertEqual(
                csrf_client.post(url, {}).status_code,
                404,
                msg=f"Customer POST CSRF-enforced ke {url} harus 404",
            )

        # Admin sah POST tanpa token CSRF pada endpoint mutasi tetap 403 (proteksi CSRF aktif)
        csrf_client.force_login(self.admin)
        self.assertEqual(csrf_client.post(toggle_url, {}).status_code, 403)

    def test_secops_middleware_normalizes_empty_slash_and_slashless_prefixes(self):
        from secops import middleware as secops_mw

        with override_settings(SECOPS_API_PREFIX="", STAFF_PORTAL_PREFIX="ops-noslash"):
            self.assertFalse(secops_mw._should_skip_path("/products/"))
            self.assertTrue(secops_mw._should_skip_path("/api/secops/events"))
            self.assertTrue(
                secops_mw._is_sensitive_route("/ops-noslash/admin/users/1/manage/")
            )

        with override_settings(SECOPS_API_PREFIX="/", STAFF_PORTAL_PREFIX="   "):
            self.assertFalse(secops_mw._should_skip_path("/products/"))
            self.assertTrue(
                secops_mw._is_sensitive_route("/dashboard/admin/users/1/manage/")
            )

        with override_settings(SECOPS_API_PREFIX="api/sec-abc"):
            self.assertFalse(secops_mw._should_skip_path("/api/sec-abc-other/"))
            self.assertTrue(secops_mw._should_skip_path("/api/sec-abc/events"))

    def test_acc03_rule_detects_customer_probing_custom_staff_prefix(self):
        from datetime import datetime, timedelta, timezone as dt_tz
        from secops.engine import run as run_rules
        from secops.envelope import Actor, build

        now = datetime.now(dt_tz.utc)
        events = [
            build(
                uid=f"db:{i}",
                kind="audit",
                ts=now - timedelta(seconds=i * 5),
                event_type="ACCESS_DENIED",
                status="BLOCKED",
                actor=Actor(user_id=self.customer.pk, role="Customer"),
                target={"path": f"/ops-secret99/admin/users/{i}/"},
            )
            for i in range(1, 4)
        ]
        # Tanpa override prefix, path kustom tidak cocok /dashboard/admin
        self.assertNotIn(
            "ACC-03", {d["rule_id"] for d in run_rules(events, events).to_dict()["detections"]}
        )
        with override_settings(STAFF_PORTAL_PREFIX="ops-secret99/"):
            report = run_rules(events, events)
        rule_ids = {d["rule_id"] for d in report.to_dict()["detections"]}
        self.assertIn("ACC-03", rule_ids)

    @unittest.skipUnless(
        importlib.util.find_spec("accounts.honeypot") is not None,
        "Modul accounts.honeypot tidak tersedia (di-ignore dari repo).",
    )
    def test_stealth_404_probe_quota_isolated_from_robots_txt(self):
        import importlib
        from django.urls import clear_url_caches

        import accounts.urls as accounts_urls
        import config.urls as config_urls
        import rentals.urls as rentals_urls
        import secops.urls as secops_urls

        cache.clear()
        try:
            with override_settings(
                STAFF_PORTAL_PREFIX="ops-9f8e7d/",
                SECOPS_API_PREFIX="api/sec-9f8e7d/",
            ):
                for mod in (accounts_urls, rentals_urls, secops_urls, config_urls):
                    importlib.reload(mod)
                clear_url_caches()

                for _ in range(12):
                    self.assertEqual(self.client.get("/dashboard/admin/").status_code, 404)
                # /robots.txt tidak boleh ikut terkena 429
                self.assertEqual(self.client.get("/robots.txt").status_code, 200)
        finally:
            for mod in (accounts_urls, rentals_urls, secops_urls, config_urls):
                importlib.reload(mod)
            clear_url_caches()









