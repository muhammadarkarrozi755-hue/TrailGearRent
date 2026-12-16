"""Test patch P1 (security/p1-delta).

Empat perubahan yang diuji di sini:

1. ``PII_EXPORTED`` tercatat setiap kali laporan CSV (data pelanggan) diunduh,
   dan ekspor dibatasi per akun (bukan per IP).
2. Rate limit per-USER pada endpoint PII: lookup kasir (NIK 16 digit), detail
   pesanan untuk staf, berkas bukti bayar, dan pemeriksaan pengembalian.
3. ``PAYMENT_PROOF_VIEWED`` tercatat saat staf membuka bukti transfer pelanggan
   (sebelumnya hanya penolakan yang tercatat).
4. ``SecurityEvent`` append-only: tidak ada tombol hapus di Django Admin dan
   DELETE di level database tidak berpengaruh (rule PostgreSQL).

Semua test memakai LocMemCache agar counter rate limit tidak menulis ke tabel
cache bersama selama suite berjalan.
"""

import os
import shutil
import tempfile
from datetime import date, timedelta

from django.contrib.admin.sites import site as admin_site
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.db import connection
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from accounts.admin import SecurityEventAdmin
from accounts.models import SecurityEvent
from accounts.roles import ROLE_ADMIN, ROLE_CASHIER, ROLE_CUSTOMER, assign_role
from catalog.models import Category, Product
from rentals import services
from rentals.models import Cart, RentalOrder

User = get_user_model()

TOMORROW = date.today() + timedelta(days=1)
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"0" * 64

LOCMEM = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "p1-delta",
    }
}


@override_settings(CACHES=LOCMEM)
class P1Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(
            name="Tenda", slug="tenda", order=1, is_active=True
        )
        cls.product = Product.objects.create(
            category=cls.category,
            name="Tenda Dome 4P",
            slug="tenda-dome-4p",
            price_per_day=25000,
            total_stock=5,
            available_stock=5,
            is_active=True,
        )

        cls.customer = User.objects.create_user(
            username="budi", email="budi@example.com", password="Rahasia#123"
        )
        assign_role(cls.customer, ROLE_CUSTOMER)

        cls.cashier = User.objects.create_user(
            username="kasir", email="kasir@example.com", password="Rahasia#123"
        )
        assign_role(cls.cashier, ROLE_CASHIER)

        cls.admin_user = User.objects.create_user(
            username="admin", email="admin@example.com", password="Rahasia#123"
        )
        assign_role(cls.admin_user, ROLE_ADMIN)

    def setUp(self):
        # Counter sliding-window disimpan di cache; LocMem bertahan antar-test
        # dalam satu proses, jadi harus dibersihkan manual.
        cache.clear()

    def make_order(self, user=None):
        user = user or self.customer
        cart, _ = Cart.objects.get_or_create(user=user)
        services.add_item_to_cart(
            cart,
            self.product,
            start_date=TOMORROW,
            duration_days=2,
            quantity=1,
        )
        return services.create_order_from_cart(
            cart,
            user,
            {
                "full_name": "Budi Santoso",
                "phone_number": "081234567890",
                "id_card_number": "3301234567890001",
                "id_card_type": RentalOrder.IdCardType.KTP,
                "pickup_plan_date": TOMORROW,
                "return_plan_date": TOMORROW + timedelta(days=3),
                "notes": "Ambil sore",
            },
        )


# ---------------------------------------------------------------------------
# 1. Rate limit per-user pada endpoint PII
# ---------------------------------------------------------------------------
@override_settings(
    CACHES=LOCMEM,
    RATE_LIMIT_PII_LOOKUP_ATTEMPTS=3,
    RATE_LIMIT_PII_LOOKUP_WINDOW=600,
)
class StaffLookupRateLimitTests(P1Base):
    def test_lookup_blocked_after_limit(self):
        order = self.make_order()
        self.client.force_login(self.cashier)
        url = reverse("rentals:staff_order_lookup")

        for i in range(3):
            response = self.client.get(url, {"q": order.order_code})
            self.assertNotEqual(
                response.status_code, 429, f"permintaan sah ke-{i + 1} ikut diblokir"
            )

        response = self.client.get(url, {"q": order.order_code})
        self.assertEqual(response.status_code, 429)
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.PII_RATE_LIMITED,
                status=SecurityEvent.STATUS_BLOCKED,
                user=self.cashier,
            ).exists()
        )

    def test_lookup_json_mode_returns_429_json(self):
        order = self.make_order()
        self.client.force_login(self.cashier)
        url = reverse("rentals:staff_order_lookup")
        headers = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}

        for _ in range(3):
            self.client.get(url, {"q": order.order_code}, **headers)

        response = self.client.get(url, {"q": order.order_code}, **headers)
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["ok"], False)

    def test_nik_enumeration_is_limited(self):
        """Pola enumerasi NIK 16 digit harus berhenti, bukan jalan terus."""
        self.make_order()
        self.client.force_login(self.cashier)
        url = reverse("rentals:staff_order_lookup")

        codes = [f"330123456789{i:04d}" for i in range(6)]
        statuses = [
            self.client.get(url, {"q": code}, HTTP_X_REQUESTED_WITH="XMLHttpRequest").status_code
            for code in codes
        ]
        self.assertIn(429, statuses)
        self.assertEqual(statuses[-1], 429)

    def test_limit_is_per_user_not_global(self):
        """Satu kasir kehabisan kuota tidak boleh mengunci kasir/admin lain."""
        order = self.make_order()
        url = reverse("rentals:staff_order_lookup")

        self.client.force_login(self.cashier)
        for _ in range(4):
            self.client.get(url, {"q": order.order_code})

        self.client.force_login(self.admin_user)
        response = self.client.get(url, {"q": order.order_code})
        self.assertNotEqual(response.status_code, 429)

    def test_authenticated_anonymous_has_no_quota(self):
        """Tanpa login, guard tidak boleh melempar AttributeError."""
        url = reverse("rentals:staff_order_lookup")
        response = self.client.get(url, {"q": "TG-20260101-AAAA"})
        # role_required yang menangani -> redirect ke login, bukan 500.
        self.assertEqual(response.status_code, 302)


# ---------------------------------------------------------------------------
# 2. Detail pesanan & berkas bukti bayar
# ---------------------------------------------------------------------------
@override_settings(
    CACHES=LOCMEM,
    RATE_LIMIT_PII_LOOKUP_ATTEMPTS=2,
    RATE_LIMIT_PII_LOOKUP_WINDOW=600,
)
class OrderDetailRateLimitTests(P1Base):
    def test_staff_order_detail_throttled(self):
        order = self.make_order()
        self.client.force_login(self.cashier)
        url = reverse("rentals:order_detail", args=[order.order_code])

        self.assertNotEqual(self.client.get(url).status_code, 429)
        self.assertNotEqual(self.client.get(url).status_code, 429)
        self.assertEqual(self.client.get(url).status_code, 429)

    @override_settings(RATE_LIMIT_PII_LOOKUP_ATTEMPTS=1000)
    def test_customer_own_order_detail_not_throttled(self):
        order = self.make_order()
        self.client.force_login(self.customer)
        url = reverse("rentals:order_detail", args=[order.order_code])
        for _ in range(5):
            self.assertEqual(self.client.get(url).status_code, 200)


@override_settings(CACHES=LOCMEM, RATE_LIMIT_PII_FILE_ATTEMPTS=2)
class PaymentProofAccessTests(P1Base):
    def setUp(self):
        super().setUp()
        self.media_root = tempfile.mkdtemp(prefix="tg-p1-proof-")
        override = override_settings(MEDIA_ROOT=self.media_root)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(shutil.rmtree, self.media_root, True)

        self.order = self.make_order()
        self.order.payment_method = RentalOrder.PaymentMethod.TRANSFER_BCA
        self.order.payment_proof.save("bukti.jpg", ContentFile(JPEG_BYTES), save=True)

    def proof_url(self):
        return reverse("rentals:payment_proof", args=[self.order.order_code])

    @staticmethod
    def consume(response):
        """Habiskan isi FileResponse TANPA `response.close()`.

        `close()` mengirim sinyal `request_finished`, dan di dalam atomic block
        milik TestCase sinyal itu membuat Django menutup koneksi database
        (autocommit=False != AUTOCOMMIT=True) — test berikutnya lalu gagal
        dengan "the connection is closed". Mengonsumsi streaming_content
        menutup berkas yang sama tanpa menyentuh koneksi DB.
        """
        if getattr(response, "streaming", False):
            b"".join(response.streaming_content)

    def test_staff_view_is_audited(self):
        self.client.force_login(self.cashier)
        response = self.client.get(self.proof_url())
        self.assertEqual(response.status_code, 200)
        self.consume(response)

        event = SecurityEvent.objects.filter(
            event_type=SecurityEvent.PAYMENT_PROOF_VIEWED,
            user=self.cashier,
        ).first()
        self.assertIsNotNone(event)
        self.assertIn(self.order.order_code, event.description)

    def test_owner_view_not_logged_as_staff_access(self):
        self.client.force_login(self.customer)
        response = self.client.get(self.proof_url())
        self.assertEqual(response.status_code, 200)
        self.consume(response)
        self.assertFalse(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.PAYMENT_PROOF_VIEWED
            ).exists()
        )

    def test_proof_download_throttled_per_user(self):
        self.client.force_login(self.cashier)
        for _ in range(2):
            response = self.client.get(self.proof_url())
            self.assertEqual(response.status_code, 200)
            self.consume(response)

        response = self.client.get(self.proof_url())
        self.assertEqual(response.status_code, 429)

    def test_other_customer_still_denied(self):
        other = User.objects.create_user(
            username="siti", email="siti@example.com", password="Rahasia#123"
        )
        assign_role(other, ROLE_CUSTOMER)
        self.client.force_login(other)
        self.assertEqual(self.client.get(self.proof_url()).status_code, 403)


# ---------------------------------------------------------------------------
# 3. Audit & pembatasan ekspor CSV (PII massal)
# ---------------------------------------------------------------------------
@override_settings(CACHES=LOCMEM, RATE_LIMIT_PII_EXPORT_ATTEMPTS=1)
class CsvExportAuditTests(P1Base):
    def test_reports_export_is_logged(self):
        self.make_order()
        self.client.force_login(self.admin_user)
        url = reverse("accounts:admin_reports") + "?export=csv"

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])

        event = SecurityEvent.objects.filter(
            event_type=SecurityEvent.PII_EXPORTED, user=self.admin_user
        ).first()
        self.assertIsNotNone(event)
        self.assertIn("rental_orders", event.description)

    def test_export_throttled_after_limit(self):
        self.make_order()
        self.client.force_login(self.admin_user)
        url = reverse("accounts:admin_reports") + "?export=csv"

        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 429)
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.PII_RATE_LIMITED, user=self.admin_user
            ).exists()
        )

    def test_throttled_export_is_not_logged_as_exported(self):
        self.make_order()
        self.client.force_login(self.admin_user)
        url = reverse("accounts:admin_reports") + "?export=csv"
        self.client.get(url)          # sukses
        self.client.get(url)          # diblokir

        self.assertEqual(
            SecurityEvent.objects.filter(event_type=SecurityEvent.PII_EXPORTED).count(),
            1,
        )


@override_settings(CACHES=LOCMEM)
class SecurityEventExportAuditTests(P1Base):
    def test_security_events_export_is_logged(self):
        self.client.force_login(self.admin_user)
        url = reverse("accounts:admin_security") + "?export=csv"

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

        event = SecurityEvent.objects.filter(
            event_type=SecurityEvent.PII_EXPORTED, user=self.admin_user
        ).first()
        self.assertIsNotNone(event)
        self.assertIn("security_events", event.description)


# ---------------------------------------------------------------------------
# 4. Audit log append-only
# ---------------------------------------------------------------------------
@override_settings(CACHES=LOCMEM)
class SecurityEventAppendOnlyTests(P1Base):
    def make_superuser(self):
        return User.objects.create_superuser(
            username="root", email="root@example.com", password="Rahasia#123"
        )

    def test_admin_denies_delete_for_superuser(self):
        request = RequestFactory().get("/admin/")
        request.user = self.make_superuser()
        model_admin = SecurityEventAdmin(SecurityEvent, admin_site)

        self.assertFalse(model_admin.has_delete_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request, obj=None))

    def test_delete_selected_action_removed(self):
        request = RequestFactory().get("/admin/")
        request.user = self.make_superuser()
        model_admin = SecurityEventAdmin(SecurityEvent, admin_site)

        self.assertNotIn("delete_selected", model_admin.get_actions(request))

    def test_database_rule_blocks_orm_delete(self):
        if connection.vendor != "postgresql":
            self.skipTest("rule append-only hanya dipasang di PostgreSQL")

        event = SecurityEvent.objects.create(
            event_type=SecurityEvent.LOGIN_SUCCESS,
            status=SecurityEvent.STATUS_SUCCESS,
            description="append-only probe",
        )
        SecurityEvent.objects.filter(pk=event.pk).delete()
        self.assertTrue(
            SecurityEvent.objects.filter(pk=event.pk).exists(),
            "DELETE pada security event seharusnya diabaikan oleh rule DB",
        )
