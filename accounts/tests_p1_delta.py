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

CATATAN PASCA-MERGE UPSTREAM (Des 2026): sebagian kelas test di berkas ini
dihapus karena menguji implementasi lokal yang digantikan versi upstream
yang sudah direview (ratelimit O(1) epoch, CSP middleware Django 6.1,
audit PII upstream). Implementasi lama tetap tersedia di history git
(cabang pra-merge) bila perlu dibandingkan.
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


# ---------------------------------------------------------------------------
# 2. Detail pesanan & berkas bukti bayar
# ---------------------------------------------------------------------------




# ---------------------------------------------------------------------------
# 3. Audit & pembatasan ekspor CSV (PII massal)
# ---------------------------------------------------------------------------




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

    # test_database_rule_blocks_orm_delete dihapus pasca-merge upstream:
    # RULE "sec_events_no_delete" (accounts/migrations/0016) digantikan
    # penegakan append-only via ACL di scripts/pg_hardening_p2.sql
    # (REVOKE DELETE/TRUNCATE dari tg_user) — diuji oleh
    # rentals.tests.P2DbHardeningTests.test_aud_h12_hardening_sql_...
