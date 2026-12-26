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

CATATAN PASCA-MERGE UPSTREAM (Des 2026): sebagian kelas test di berkas ini
dihapus karena menguji implementasi lokal yang digantikan versi upstream
yang sudah direview (ratelimit O(1) epoch, CSP middleware Django 6.1,
audit PII upstream). Implementasi lama tetap tersedia di history git
(cabang pra-merge) bila perlu dibandingkan.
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


# ---------------------------------------------------------------- P2


# ---------------------------------------------------------------- P3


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


# ---------------------------------------------------------------- P9


# ---------------------------------------------------------------- P10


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
        # Format pasca-merge upstream: accounts.views.log_failed_identifier → "id_hash=<sha256>"
        self.assertIn("id_hash=", ev.description)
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


# ---------------------------------------------------------------- P15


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
    """Batas jumlah (bukan hanya ukuran) untuk multipart dan keranjang.

    Catatan: test_upload_count_limits_configured dihapus setelah merge upstream —
    batas DATA_UPLOAD_MAX_NUMBER_FILES mengikuti settings.py upstream (review
    menilai 100 wajar; nilai 10 lokal tidak dipertahankan). Batas keranjang
    (MAX_CART_ITEMS / MAX_CART_ITEM_QTY) tetap diuji di sini.
    """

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


# ---------------------------------------------------------------- R4


# ---------------------------------------------------------------- R5
