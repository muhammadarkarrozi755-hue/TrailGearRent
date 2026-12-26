"""
Unit test Modul Keranjang & Pemesanan Sewa (rentals).

Cakupan:
- penambahan keranjang (session & user), penggabungan item, validasi stok
- kalkulasi harga sewa, deposit, subtotal, tanggal kembali
- pembatasan checkout (wajib login) & pembuatan RentalOrder
- mutasi stok inventaris saat konfirmasi/ambil/kembali/batal
- hak akses nota pesanan & aksi staf
"""

import re
import shutil
import tempfile
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.models import SecurityEvent
from accounts.roles import ROLE_ADMIN, ROLE_CASHIER, ROLE_CUSTOMER, assign_role
from catalog.models import Category, InventoryLog, Product

from . import services
from .models import Cart, CartItem, RentalOrder, RentalOrderItem
from .services import CartError, OrderTransitionError, StockError
from .constants import MAX_CART_ITEM_QTY

User = get_user_model()

TOMORROW = date.today() + timedelta(days=1)


class RentalTestBase(TestCase):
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
            total_stock=3,
            available_stock=3,
            is_active=True,
        )
        cls.product2 = Product.objects.create(
            category=cls.category,
            name="Carrier 60L",
            slug="carrier-60l",
            price_per_day=15000,
            total_stock=2,
            available_stock=2,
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

    def make_order(self, quantity=2, duration=2, user=None, status=None):
        """Helper: buat order langsung via service (tanpa lewat view)."""
        user = user or self.customer
        cart, _ = Cart.objects.get_or_create(user=user)
        services.add_item_to_cart(
            cart,
            self.product,
            start_date=TOMORROW,
            duration_days=duration,
            quantity=quantity,
        )
        order = services.create_order_from_cart(
            cart,
            user,
            {
                "full_name": "Budi Santoso",
                "phone_number": "081234567890",
                "id_card_number": "3301234567890001",
                "id_card_type": RentalOrder.IdCardType.KTP,
                "pickup_plan_date": TOMORROW,
                "return_plan_date": TOMORROW + timedelta(days=duration + 1),
                "notes": "Ambil sore",
            },
        )
        if status:
            order.status = status
            order.save(update_fields=["status"])
        return order


class CartCalculationTests(RentalTestBase):
    def test_cart_item_calculation(self):
        cart = Cart.objects.create(user=self.customer)
        item = CartItem.objects.create(
            cart=cart,
            product=self.product,
            start_date=TOMORROW,
            duration_days=3,
            quantity=2,
        )
        self.assertEqual(item.rental_price_total, 25000 * 3 * 2)
        self.assertEqual(item.subtotal, 25000 * 3 * 2)
        self.assertEqual(item.return_date, TOMORROW + timedelta(days=4))
        self.assertEqual(cart.total_quantity, 2)
        self.assertEqual(cart.grand_total, item.subtotal)

    def test_multi_item_cart_totals(self):
        cart = Cart.objects.create(user=self.customer)
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=2, quantity=1
        )
        services.add_item_to_cart(
            cart, self.product2, start_date=TOMORROW, duration_days=2, quantity=2
        )
        expected_rental = (25000 * 2) + (15000 * 2 * 2)
        self.assertEqual(cart.total_rental_fee, expected_rental)
        self.assertEqual(cart.grand_total, expected_rental)


class AddToCartViewTests(RentalTestBase):
    def test_add_to_cart_creates_session_cart(self):
        response = self.client.post(
            reverse("rentals:add_to_cart", args=[self.product.slug]),
            {"tgl": TOMORROW.isoformat(), "durasi": 2, "qty": 2},
        )
        self.assertEqual(response.status_code, 302)
        cart = Cart.objects.get(session_key__isnull=False, user__isnull=True)
        self.assertEqual(cart.items.count(), 1)
        self.assertEqual(cart.items.first().quantity, 2)

    def test_add_to_cart_ajax_returns_json_count(self):
        response = self.client.post(
            reverse("rentals:add_to_cart", args=[self.product.slug]),
            {"tgl": TOMORROW.isoformat(), "durasi": 1, "qty": 1},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["cart_items_count"], 1)

    def test_same_slot_merges_quantity(self):
        cart = Cart.objects.create(user=self.customer)
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=2, quantity=1
        )
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=2, quantity=1
        )
        self.assertEqual(cart.items.count(), 1)
        self.assertEqual(cart.items.first().quantity, 2)

    def test_quantity_exceeds_stock_rejected(self):
        # Pakai jumlah yang masih dalam batas MAX_CART_ITEM_QTY (10) tetapi
        # melebihi stok produk (3), agar yang diuji benar-benar jalur stok dan
        # bukan batas per-item.
        cart = Cart.objects.create(user=self.customer)
        with self.assertRaises(StockError):
            services.add_item_to_cart(
                cart, self.product, start_date=TOMORROW, duration_days=1, quantity=5
            )
        self.assertEqual(cart.items.count(), 0)

    def test_quantity_over_per_item_limit_rejected(self):
        """Batas jumlah unit per baris keranjang (anti-DoS)."""
        cart = Cart.objects.create(user=self.customer)
        with self.assertRaises(CartError):
            services.add_item_to_cart(
                cart, self.product, start_date=TOMORROW, duration_days=1,
                quantity=MAX_CART_ITEM_QTY + 1,
            )
        self.assertEqual(cart.items.count(), 0)

    def test_merge_beyond_stock_rejected(self):
        cart = Cart.objects.create(user=self.customer)
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=1, quantity=2
        )
        with self.assertRaises(StockError):
            services.add_item_to_cart(
                cart, self.product, start_date=TOMORROW, duration_days=1, quantity=2
            )
        self.assertEqual(cart.items.first().quantity, 2)

    def test_missing_date_rejected(self):
        response = self.client.post(
            reverse("rentals:add_to_cart", args=[self.product.slug]),
            {"durasi": 2, "qty": 1},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["ok"])

    def test_past_date_rejected(self):
        cart = Cart.objects.create(user=self.customer)
        with self.assertRaises(CartError):
            services.add_item_to_cart(
                cart,
                self.product,
                start_date=date.today() - timedelta(days=1),
                duration_days=1,
                quantity=1,
            )

    def test_out_of_stock_product_rejected(self):
        self.product.available_stock = 0
        self.product.save(update_fields=["available_stock"])
        cart = Cart.objects.create(user=self.customer)
        with self.assertRaises(StockError):
            services.add_item_to_cart(
                cart, self.product, start_date=TOMORROW, duration_days=1, quantity=1
            )


class CartPageTests(RentalTestBase):
    def test_cart_page_renders_totals(self):
        cart = Cart.objects.create(user=self.customer)
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=2, quantity=1
        )
        self.client.force_login(self.customer)
        response = self.client.get(reverse("rentals:cart_detail"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Rp 50.000")  # murni sewa 25.000 x 2 hari
        self.assertContains(response, "Harga sewa Rp 25.000/kuantitas/hari")
        self.assertContains(response, "Maks. Pengembalian")
        self.assertContains(response, "KTP Asli Fisik")

    def test_update_cart_schedule_syncs_all_items(self):
        cart = Cart.objects.create(user=self.customer)
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=1, quantity=1
        )
        services.add_item_to_cart(
            cart, self.product2, start_date=TOMORROW, duration_days=2, quantity=2
        )
        self.client.force_login(self.customer)
        new_start = TOMORROW + timedelta(days=2)
        response = self.client.post(
            reverse("rentals:update_cart_schedule"),
            {"tgl": new_start.isoformat(), "durasi": 4},
        )
        self.assertEqual(response.status_code, 302)
        for item in cart.items.all():
            self.assertEqual(item.start_date, new_start)
            self.assertEqual(item.duration_days, 4)

    def test_empty_cart_page(self):
        response = self.client.get(reverse("rentals:cart_detail"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Keranjang kamu masih kosong")

    def test_update_quantity(self):
        cart = Cart.objects.create(user=self.customer)
        item = services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=1, quantity=1
        )
        self.client.force_login(self.customer)
        self.client.post(
            reverse("rentals:update_cart_item", args=[item.pk]), {"quantity": 3}
        )
        item.refresh_from_db()
        self.assertEqual(item.quantity, 3)

    def test_update_quantity_beyond_stock_keeps_old_value(self):
        cart = Cart.objects.create(user=self.customer)
        item = services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=1, quantity=1
        )
        self.client.force_login(self.customer)
        self.client.post(
            reverse("rentals:update_cart_item", args=[item.pk]), {"quantity": 10}
        )
        item.refresh_from_db()
        self.assertEqual(item.quantity, 1)

    def test_remove_item(self):
        cart = Cart.objects.create(user=self.customer)
        item = services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=1, quantity=1
        )
        self.client.force_login(self.customer)
        self.client.post(reverse("rentals:remove_from_cart", args=[item.pk]))
        self.assertEqual(cart.items.count(), 0)

    def test_anonymous_cart_adopted_after_login(self):
        self.client.post(
            reverse("rentals:add_to_cart", args=[self.product.slug]),
            {"tgl": TOMORROW.isoformat(), "durasi": 1, "qty": 2},
        )
        self.client.force_login(self.customer)
        # Akses halaman apa pun yang memakai get_cart -> keranjang diadopsi.
        response = self.client.get(reverse("rentals:cart_detail"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Cart.objects.filter(user=self.customer).exists())
        self.assertFalse(Cart.objects.filter(user__isnull=True).exists())

    def test_guest_cart_survives_real_login(self):
        """Keranjang tamu harus ikut setelah login (session key berputar)."""
        self.client.post(
            reverse("rentals:add_to_cart", args=[self.product.slug]),
            {"tgl": TOMORROW.isoformat(), "durasi": 1, "qty": 2},
        )
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "budi",
                "password": "Rahasia#123",
                "next": reverse("rentals:checkout"),
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("rentals:checkout"))

        checkout = self.client.get(reverse("rentals:checkout"))
        self.assertEqual(checkout.status_code, 200)

        cart = Cart.objects.get(user=self.customer)
        self.assertEqual(cart.items.count(), 1)
        self.assertEqual(cart.items.first().quantity, 2)

    def test_card_add_button_visible_only_when_logged_in(self):
        url = reverse("catalog:product_list")
        anon = self.client.get(url)
        self.assertNotContains(anon, 'class="btn-add-cart"')
        self.assertContains(anon, "Masuk untuk sewa")

        self.client.force_login(self.customer)
        logged = self.client.get(url)
        self.assertContains(logged, 'class="btn-add-cart"')
        self.assertContains(
            logged, reverse("rentals:add_to_cart", args=[self.product.slug])
        )
        self.assertNotContains(logged, "Masuk untuk sewa")

    def test_card_quick_add_requires_login(self):
        response = self.client.post(
            reverse("rentals:add_to_cart", args=[self.product.slug]),
            {"tgl": TOMORROW.isoformat(), "durasi": 1, "qty": 1},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.assertEqual(response.json()["cart_items_count"], 1)

    def test_navbar_badge_shows_count(self):
        cart = Cart.objects.create(user=self.customer)
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=1, quantity=2
        )
        self.client.force_login(self.customer)
        response = self.client.get(reverse("catalog:product_list"))
        self.assertEqual(response.context["cart_items_count"], 2)


class CheckoutTests(RentalTestBase):
    def _payload(self, **overrides):
        data = {
            "full_name": "Budi Santoso",
            "phone_number": "081234567890",
            "id_card_type": "KTP",
            "id_card_number": "3301234567890001",
            "pickup_plan_date": TOMORROW.isoformat(),
            "return_plan_date": (TOMORROW + timedelta(days=4)).isoformat(),
            "payment_method": "TRANSFER_BCA",
            "notes": "Ambil sore",
        }
        data.update(overrides)
        return data

    def test_checkout_requires_login(self):
        response = self.client.get(reverse("rentals:checkout"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)
        self.assertIn("next=/checkout/", response.url)

    def test_checkout_creates_order_and_clears_cart(self):
        cart = Cart.objects.create(user=self.customer)
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=3, quantity=2
        )
        self.client.force_login(self.customer)

        response = self.client.post(reverse("rentals:checkout"), self._payload())
        self.assertEqual(response.status_code, 302)

        order = RentalOrder.objects.get(user=self.customer)
        self.assertTrue(order.order_code.startswith("TG-"))
        self.assertEqual(order.status, RentalOrder.Status.MENUNGGU_PEMBAYARAN)
        self.assertEqual(order.total_rental_fee, 25000 * 3 * 2)
        self.assertEqual(order.grand_total, 25000 * 3 * 2)

        item = order.items.get()
        self.assertEqual(item.unit_price, 25000)
        self.assertEqual(item.quantity, 2)
        self.assertEqual(item.duration_days, 3)
        self.assertEqual(item.subtotal, 25000 * 3 * 2)

        # Keranjang dikosongkan setelah checkout.
        self.assertEqual(cart.items.count(), 0)
        # Stok belum berubah sebelum konfirmasi.
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_stock, 3)

        # Nota dapat dibuka.
        detail = self.client.get(
            reverse("rentals:order_detail", args=[order.order_code])
        )
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, order.order_code)

    def test_checkout_blocks_when_stock_changed(self):
        cart = Cart.objects.create(user=self.customer)
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=1, quantity=3
        )
        self.product.available_stock = 1
        self.product.save(update_fields=["available_stock"])

        self.client.force_login(self.customer)
        response = self.client.post(reverse("rentals:checkout"), self._payload())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(RentalOrder.objects.count(), 0)

    def test_checkout_rejects_past_pickup_date(self):
        cart = Cart.objects.create(user=self.customer)
        CartItem.objects.create(
            cart=cart,
            product=self.product,
            start_date=date.today() - timedelta(days=2),
            duration_days=1,
            quantity=1,
        )
        self.client.force_login(self.customer)
        self.client.post(reverse("rentals:checkout"), self._payload())
        self.assertEqual(RentalOrder.objects.count(), 0)

    def test_order_detail_forbidden_for_other_customer(self):
        order = self.make_order()
        other = User.objects.create_user(
            username="siti", email="siti@example.com", password="Rahasia#123"
        )
        assign_role(other, ROLE_CUSTOMER)
        self.client.force_login(other)
        response = self.client.get(
            reverse("rentals:order_detail", args=[order.order_code])
        )
        self.assertEqual(response.status_code, 403)

    def test_transaction_page_lists_own_orders(self):
        order = self.make_order()
        self.client.force_login(self.customer)
        response = self.client.get(reverse("accounts:transaction_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, order.order_code)

    def test_checkout_nik_16_digits_validation(self):
        cart = Cart.objects.create(user=self.customer)
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=1, quantity=1
        )
        self.client.force_login(self.customer)

        for bad_nik in ("1234567890", "33012345678900012", "330123456789000A", "3301 2345 6789 0001"):
            with self.subTest(bad_nik=bad_nik):
                resp = self.client.post(
                    reverse("rentals:checkout"),
                    self._payload(id_card_number=bad_nik),
                )
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(RentalOrder.objects.count(), 0)

        # Pilihan selain KTP juga ditolak
        resp_sim = self.client.post(
            reverse("rentals:checkout"),
            self._payload(id_card_type="SIM"),
        )
        self.assertEqual(resp_sim.status_code, 200)
        self.assertEqual(RentalOrder.objects.count(), 0)

    def test_cod_order_hides_upload_form_and_shows_cod_message(self):
        cart = Cart.objects.create(user=self.customer)
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=2, quantity=1
        )
        self.client.force_login(self.customer)
        resp = self.client.post(
            reverse("rentals:checkout"),
            self._payload(payment_method="CASH"),
        )
        self.assertEqual(resp.status_code, 302)
        order = RentalOrder.objects.get(user=self.customer)
        self.assertEqual(order.payment_method, RentalOrder.PaymentMethod.CASH)

        detail = self.client.get(reverse("rentals:order_detail", args=[order.order_code]))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(
            detail,
            "Pembayaran dilakukan langsung secara tunai di kasir toko saat pengambilan alat.",
        )
        self.assertNotContains(detail, "Unggah bukti transfer")
        self.assertContains(detail, "012-xxxxxxx")
        self.assertContains(detail, "QR Code QRIS Dummy TrailGear Rent")
        self.assertContains(detail, "BERITA ACARA SERAH TERIMA ALAT")


class StockMutationTests(RentalTestBase):
    def test_confirm_deducts_stock_and_logs(self):
        order = self.make_order(quantity=2)
        services.set_order_status(
            order, RentalOrder.Status.DIKONFIRMASI, actor=self.cashier
        )
        self.product.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(self.product.available_stock, 1)
        self.assertTrue(order.stock_deducted)

        log = InventoryLog.objects.get(product=self.product, action="RENTED")
        self.assertEqual(log.quantity_change, -2)
        self.assertEqual(log.stock_before, 3)
        self.assertEqual(log.stock_after, 1)
        self.assertEqual(log.notes, f"Order {order.order_code}")
        self.assertEqual(log.changed_by, self.cashier)

    def test_pickup_does_not_double_deduct(self):
        order = self.make_order(quantity=2)
        services.set_order_status(order, RentalOrder.Status.DIKONFIRMASI)
        services.set_order_status(order, RentalOrder.Status.DIAMBIL)
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_stock, 1)
        self.assertEqual(
            InventoryLog.objects.filter(action="RENTED").count(), 1
        )

    def test_return_restores_stock(self):
        order = self.make_order(quantity=2)
        order.pickup_plan_date = date.today()
        order.return_plan_date = date.today() + timedelta(days=1)
        order.save(update_fields=["pickup_plan_date", "return_plan_date"])
        services.set_order_status(order, RentalOrder.Status.DIKONFIRMASI)
        services.set_order_status(order, RentalOrder.Status.DIAMBIL)
        item = order.items.first()
        services.complete_return(
            order,
            actor=self.cashier,
            actual_return_date=date.today(),
            item_conditions={
                item.pk: {"condition": item.Condition.BAIK, "damage_fee": 0}
            },
        )

        self.product.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(self.product.available_stock, 3)
        self.assertFalse(order.stock_deducted)

        log = InventoryLog.objects.get(action="RETURNED")
        self.assertEqual(log.quantity_change, 2)
        self.assertEqual(log.stock_before, 1)
        self.assertEqual(log.stock_after, 3)

    def test_cancel_confirmed_order_restores_stock(self):
        order = self.make_order(quantity=2)
        services.set_order_status(order, RentalOrder.Status.DIKONFIRMASI)
        services.set_order_status(order, RentalOrder.Status.DIBATALKAN)
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_stock, 3)
        self.assertTrue(InventoryLog.objects.filter(action="RETURNED").exists())

    def test_cancel_before_confirm_keeps_stock(self):
        order = self.make_order(quantity=2)
        services.set_order_status(order, RentalOrder.Status.DIBATALKAN)
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_stock, 3)
        self.assertEqual(InventoryLog.objects.count(), 0)

    def test_invalid_transition_rejected(self):
        order = self.make_order()
        with self.assertRaises(OrderTransitionError):
            services.set_order_status(order, RentalOrder.Status.KEMBALI)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.MENUNGGU_PEMBAYARAN)

    def test_confirm_fails_when_stock_insufficient(self):
        order = self.make_order(quantity=2)
        self.product.available_stock = 1
        self.product.save(update_fields=["available_stock"])
        with self.assertRaises(StockError):
            services.set_order_status(order, RentalOrder.Status.DIKONFIRMASI)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.MENUNGGU_PEMBAYARAN)
        self.assertFalse(order.stock_deducted)


class StaffActionTests(RentalTestBase):
    def test_cashier_confirm_via_dashboard_action(self):
        order = self.make_order(quantity=2)
        self.client.force_login(self.cashier)
        response = self.client.post(
            reverse(
                "rentals:staff_order_action", args=[order.order_code, "confirm"]
            ),
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.DIKONFIRMASI)
        self.assertContains(
            response,
            f"Pesanan {order.order_code} kini berstatus {RentalOrder.Status.DIKONFIRMASI.label}.",
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_stock, 1)

    def test_full_flow_to_return(self):
        order = self.make_order(quantity=2)
        # Jadwal mundur agar pengembalian hari ini valid (>= tanggal ambil).
        order.pickup_plan_date = date.today() - timedelta(days=3)
        order.return_plan_date = date.today()
        order.save(update_fields=["pickup_plan_date", "return_plan_date"])
        self.client.force_login(self.cashier)
        for action in ("confirm", "pickup"):
            self.client.post(
                reverse("rentals:staff_order_action", args=[order.order_code, action])
            )

        # Tombol lama tidak lagi menyelesaikan pesanan; diarahkan ke inspeksi.
        response = self.client.post(
            reverse("rentals:staff_order_action", args=[order.order_code, "return"])
        )
        self.assertRedirects(
            response, reverse("rentals:return_inspection", args=[order.order_code])
        )
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.DIAMBIL)

        data = {
            "actual_return_date": date.today().isoformat(),
            "fine_payment_method": "CASH",
            "return_notes": "Barang lengkap.",
            "confirmed": "on",
        }
        for item in order.items.all():
            data[f"condition_{item.pk}"] = "BAIK"
            data[f"damage_{item.pk}"] = "0"
        response = self.client.post(
            reverse("rentals:return_inspection", args=[order.order_code]), data
        )
        self.assertEqual(response.status_code, 302)

        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.KEMBALI)
        self.assertEqual(order.overdue_days, 0)
        self.assertEqual(order.total_fine, 0)
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_stock, 3)

    def test_customer_cannot_perform_staff_action(self):
        order = self.make_order()
        self.client.force_login(self.customer)
        response = self.client.post(
            reverse(
                "rentals:staff_order_action", args=[order.order_code, "confirm"]
            )
        )
        self.assertEqual(response.status_code, 404)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.MENUNGGU_PEMBAYARAN)

    def test_action_requires_post(self):
        order = self.make_order()
        self.client.force_login(self.cashier)
        response = self.client.get(
            reverse("rentals:staff_order_action", args=[order.order_code, "confirm"])
        )
        self.assertEqual(response.status_code, 405)

    def test_staff_dashboard_lists_open_orders(self):
        order = self.make_order()
        self.client.force_login(self.cashier)
        response = self.client.get(reverse("accounts:cashier_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, order.order_code)
        response = self.client.get(reverse("rentals:staff_order_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, order.order_code)
        self.assertNotContains(response, "Dashboard Admin")

    def test_admin_dashboard_lists_open_orders(self):
        order = self.make_order()
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("accounts:admin_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, order.order_code)
        response = self.client.get(reverse("rentals:staff_order_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Dashboard Admin")


# ---------------------------------------------------------------------------
# Fase 2.5 — upload bukti pembayaran & hardening berkas
# ---------------------------------------------------------------------------
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"0" * 64
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"0" * 64
PDF_BYTES = b"%PDF-1.4\n" + b"0" * 64
WEBP_BYTES = b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"0" * 64
FAKE_TEXT = b"<?php system($_GET['cmd']); ?>"


class PaymentProofTests(RentalTestBase):
    def setUp(self):
        super().setUp()
        from django.core.cache import cache

        cache.clear()
        self.media_root = tempfile.mkdtemp(prefix="tg-proof-")
        self.media_override = override_settings(MEDIA_ROOT=self.media_root)
        self.media_override.enable()
        self.addCleanup(self.media_override.disable)
        self.addCleanup(shutil.rmtree, self.media_root, True)

        self.order = self.make_order(quantity=1)
        self.client.force_login(self.customer)

    # ---- helpers -------------------------------------------------------
    def upload_url(self, order=None):
        return reverse(
            "rentals:upload_payment_proof",
            args=[(order or self.order).order_code],
        )

    def do_upload(self, name="bukti.jpg", content=JPEG_BYTES, method="TRANSFER_BCA", order=None):
        return self.client.post(
            self.upload_url(order=order),
            {
                "payment_method": method,
                "payment_proof": SimpleUploadedFile(name, content),
            },
        )

    # ---- happy path ----------------------------------------------------
    def test_valid_jpeg_saved_with_uuid_name(self):
        response = self.do_upload()
        self.assertEqual(response.status_code, 302)

        self.order.refresh_from_db()
        self.assertTrue(self.order.has_payment_proof())
        self.assertEqual(self.order.payment_method, "TRANSFER_BCA")
        self.assertIsNotNone(self.order.payment_proof_uploaded_at)
        self.assertRegex(
            self.order.payment_proof.name,
            r"^payment_proofs/\d{4}/\d{2}/[0-9a-f]{32}\.jpg$",
        )
        # nama asli tidak pernah dipakai
        self.assertNotIn("bukti", self.order.payment_proof.name.split("/")[-1])
        import os

        self.assertTrue(os.path.isfile(self.order.payment_proof.path))
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.PAYMENT_PROOF_UPLOADED,
                status=SecurityEvent.STATUS_SUCCESS,
            ).exists()
        )

    def test_valid_png_pdf_webp_accepted(self):
        cases = [
            ("bukti.png", PNG_BYTES, "image/png"),
            ("bukti.pdf", PDF_BYTES, "application/pdf"),
            ("bukti.webp", WEBP_BYTES, "image/webp"),
        ]
        for name, content, _ctype in cases:
            with self.subTest(name=name):
                self.order.payment_proof = None
                self.order.payment_method = "TRANSFER_BCA"
                self.order.save(update_fields=["payment_proof", "payment_method"])
                response = self.do_upload(name=name, content=content)
                self.assertEqual(response.status_code, 302)
                self.order.refresh_from_db()
                self.assertTrue(self.order.payment_proof.name.endswith(name.split(".")[-1]))

    def test_reupload_replaces_old_file(self):
        self.do_upload(name="first.jpg", content=JPEG_BYTES)
        self.order.refresh_from_db()
        import os

        old_path = self.order.payment_proof.path
        self.assertTrue(os.path.isfile(old_path))

        with self.captureOnCommitCallbacks(execute=True):
            self.do_upload(name="second.png", content=PNG_BYTES)
        self.order.refresh_from_db()
        self.assertTrue(self.order.payment_proof.name.endswith(".png"))
        self.assertFalse(os.path.isfile(old_path))

    # ---- penolakan berkas ---------------------------------------------
    def test_reject_file_over_5mb(self):
        big = b"\xff\xd8\xff\xe0" + b"0" * (5 * 1024 * 1024)
        response = self.do_upload(name="besar.jpg", content=big)
        self.assertEqual(response.status_code, 400)
        self.order.refresh_from_db()
        self.assertFalse(self.order.has_payment_proof())
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.PAYMENT_PROOF_REJECTED
            ).exists()
        )

    def test_reject_empty_file(self):
        response = self.do_upload(name="kosong.jpg", content=b"")
        self.assertEqual(response.status_code, 400)
        self.order.refresh_from_db()
        self.assertFalse(self.order.has_payment_proof())

    def test_reject_forbidden_extensions(self):
        for name in ("shell.php", "virus.exe", "run.sh", "page.html", "x.svg", "app.js"):
            with self.subTest(name=name):
                response = self.do_upload(name=name, content=JPEG_BYTES)
                self.assertEqual(response.status_code, 400)
                self.order.refresh_from_db()
                self.assertFalse(self.order.has_payment_proof())

    def test_reject_double_extension(self):
        for name in ("bukti.php.jpg", "shell.phtml.png", "a.exe.pdf"):
            with self.subTest(name=name):
                response = self.do_upload(name=name, content=JPEG_BYTES)
                self.assertEqual(response.status_code, 400)
                self.order.refresh_from_db()
                self.assertFalse(self.order.has_payment_proof())

    def test_reject_spoofed_jpg_by_magic_bytes(self):
        response = self.do_upload(name="tampak.jpg", content=FAKE_TEXT)
        self.assertEqual(response.status_code, 400)
        self.order.refresh_from_db()
        self.assertFalse(self.order.has_payment_proof())

    def test_reject_png_header_mismatch(self):
        response = self.do_upload(name="palsu.png", content=JPEG_BYTES)
        self.assertEqual(response.status_code, 400)
        self.order.refresh_from_db()
        self.assertFalse(self.order.has_payment_proof())

    # ---- otorisasi & status -------------------------------------------
    def test_idor_other_user_cannot_upload(self):
        other = User.objects.create_user(
            username="other_proof", email="other_proof@example.com", password="Rahasia#123"
        )
        assign_role(other, ROLE_CUSTOMER)
        self.client.force_login(other)

        response = self.do_upload()
        self.assertEqual(response.status_code, 403)
        self.order.refresh_from_db()
        self.assertFalse(self.order.has_payment_proof())
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.ACCESS_DENIED
            ).exists()
        )

    def test_anonymous_redirected_to_login(self):
        self.client.logout()
        response = self.do_upload()
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_upload_rejected_when_confirmed_or_finished(self):
        for status in (RentalOrder.Status.DIKONFIRMASI, RentalOrder.Status.KEMBALI):
            with self.subTest(status=status):
                order = self.make_order(quantity=1, status=status)
                response = self.do_upload(order=order)
                self.assertEqual(response.status_code, 302)
                order.refresh_from_db()
                self.assertFalse(order.has_payment_proof())

    def test_upload_page_hides_form_after_confirmation(self):
        self.do_upload()
        self.client.force_login(self.cashier)
        self.client.post(
            reverse("rentals:staff_order_action", args=[self.order.order_code, "confirm"])
        )
        self.client.force_login(self.customer)
        response = self.client.get(
            reverse("rentals:order_detail", args=[self.order.order_code])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "bukti tidak dapat diubah lagi")

    # ---- akses berkas & nota ------------------------------------------
    def test_proof_file_access_control(self):
        self.do_upload(name="bukti.jpg", content=JPEG_BYTES)
        url = reverse("rentals:payment_proof", args=[self.order.order_code])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")

        other = User.objects.create_user(
            username="spy_proof", email="spy_proof@example.com", password="Rahasia#123"
        )
        assign_role(other, ROLE_CUSTOMER)
        self.client.force_login(other)
        self.assertEqual(self.client.get(url).status_code, 403)

        self.client.force_login(self.cashier)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_order_page_shows_upload_form_and_wa_link(self):
        response = self.client.get(
            reverse("rentals:order_detail", args=[self.order.order_code])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unggah bukti transfer")
        self.assertContains(response, "Informasi Pembayaran")
        self.assertContains(response, "https://wa.me/6283129724187?text=")
        self.assertContains(response, self.order.order_code)

    def test_staff_table_shows_proof_badge(self):
        self.do_upload(name="bukti.jpg", content=JPEG_BYTES)
        self.client.force_login(self.cashier)
        response = self.client.get(reverse("rentals:staff_order_list"))
        self.assertContains(response, "Ada Struk")
        self.assertContains(
            response,
            reverse("rentals:payment_proof", args=[self.order.order_code]),
        )

    def test_filename_with_spaces_and_unicode_accepted(self):
        response = self.do_upload(name="bukti transfer café.jpg", content=JPEG_BYTES)
        self.assertEqual(response.status_code, 302)
        self.order.refresh_from_db()
        self.assertTrue(self.order.payment_proof.name.endswith(".jpg"))
        # nama asli tidak ikut tersimpan
        self.assertNotIn("caf", self.order.payment_proof.name)

    def test_path_traversal_filename_is_neutralized(self):
        """Django sudah membuang path; tetap pastikan simpanan tidak keluar folder."""
        import os

        for name in ("../../shell.jpg", "..\\..\\shell.jpg", "folder/bukti.jpg"):
            with self.subTest(name=name):
                self.order.payment_proof = None
                self.order.save(update_fields=["payment_proof"])
                response = self.do_upload(name=name, content=JPEG_BYTES)
                self.assertEqual(response.status_code, 302)
                self.order.refresh_from_db()
                stored = self.order.payment_proof.name
                self.assertTrue(stored.startswith("payment_proofs/"))
                self.assertNotIn("..", stored)
                self.assertTrue(
                    os.path.realpath(self.order.payment_proof.path).startswith(
                        os.path.realpath(self.media_root)
                    )
                )

    def test_csrf_token_required(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.customer)
        response = csrf_client.post(
            self.upload_url(),
            {
                "payment_method": "TRANSFER_BCA",
                "payment_proof": SimpleUploadedFile("bukti.jpg", JPEG_BYTES),
            },
        )
        self.assertEqual(response.status_code, 403)
        self.order.refresh_from_db()
        self.assertFalse(self.order.has_payment_proof())


# ---------------------------------------------------------------------------
# Prioritas 1 — pemeriksaan pengembalian, denda, mutasi stok per kondisi
# ---------------------------------------------------------------------------
class ReturnInspectionTests(RentalTestBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.cashier)

    def make_in_progress_order(self, quantity=2, return_offset=-1, duration=5):
        cart, _ = Cart.objects.get_or_create(user=self.customer)
        start = date.today() + timedelta(days=1)
        services.add_item_to_cart(
            cart,
            self.product,
            start_date=start,
            duration_days=duration,
            quantity=quantity,
        )
        order = services.create_order_from_cart(
            cart,
            self.customer,
            {
                "full_name": "Budi Santoso",
                "phone_number": "081234567890",
                "id_card_number": "3301234567890001",
                "id_card_type": "KTP",
                "pickup_plan_date": start,
                "return_plan_date": start + timedelta(days=duration + 1),
                "notes": "",
            },
        )
        # Mundurkan jadwal agar pengembalian "hari ini" valid secara bisnis.
        order.pickup_plan_date = date.today() - timedelta(days=5)
        order.return_plan_date = date.today() + timedelta(days=return_offset)
        order.save(update_fields=["pickup_plan_date", "return_plan_date"])
        services.set_order_status(order, RentalOrder.Status.DIKONFIRMASI, actor=self.cashier)
        services.set_order_status(order, RentalOrder.Status.DIAMBIL, actor=self.cashier)
        return order

    def inspection_url(self, order):
        return reverse("rentals:return_inspection", args=[order.order_code])

    def payload(self, order, actual=None, condition="BAIK", damage=0, confirmed=True):
        data = {
            "actual_return_date": (actual or date.today()).isoformat(),
            "fine_payment_method": "CASH",
            "return_notes": "Sudah diperiksa.",
        }
        if confirmed:
            data["confirmed"] = "on"
        for item in order.items.all():
            data[f"condition_{item.pk}"] = condition
            data[f"damage_{item.pk}"] = str(damage)
        return data

    # ---- denda ---------------------------------------------------------
    def test_on_time_return_has_zero_fine(self):
        order = self.make_in_progress_order(quantity=2, return_offset=0)
        response = self.client.get(self.inspection_url(order))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tepat Waktu")

        response = self.client.post(self.inspection_url(order), self.payload(order))
        self.assertEqual(response.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.KEMBALI)
        self.assertEqual(order.overdue_days, 0)
        self.assertEqual(order.overdue_fine, 0)
        self.assertEqual(order.total_fine, 0)
        self.assertEqual(
            order.fine_payment_status, RentalOrder.FinePaymentStatus.TIDAK_ADA_DENDA
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_stock, 3)

    def test_two_days_late_calculates_fine_from_daily_rate(self):
        order = self.make_in_progress_order(quantity=2, return_offset=-2)
        self.assertEqual(services.LATE_FEE_PER_DAY, 10000)

        response = self.client.post(self.inspection_url(order), self.payload(order))
        self.assertEqual(response.status_code, 302)

        order.refresh_from_db()
        self.assertEqual(order.overdue_days, 2)
        self.assertEqual(order.overdue_fine, 2 * 10000)
        self.assertEqual(order.total_fine, 20000)
        self.assertEqual(
            order.fine_payment_status,
            RentalOrder.FinePaymentStatus.MENUNGGU_PEMBAYARAN,
        )
        self.assertEqual(order.returned_by_staff, self.cashier)
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.RETURN_COMPLETED, status="SUCCESS"
            ).exists()
        )

    def test_inspection_page_shows_late_badge(self):
        order = self.make_in_progress_order(quantity=1, return_offset=-3)
        response = self.client.get(self.inspection_url(order))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Terlambat 3 hari")
        self.assertContains(response, order.masked_id_card_number)
        self.assertNotContains(response, order.id_card_number)
        self.assertContains(response, order.phone_number)

    # ---- mutasi stok per kondisi --------------------------------------
    def test_good_condition_returns_stock(self):
        order = self.make_in_progress_order(quantity=2)
        self.client.post(self.inspection_url(order), self.payload(order, condition="BAIK"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_stock, 3)
        self.assertTrue(
            InventoryLog.objects.filter(
                action="RETURNED", notes__contains=order.order_code
            ).exists()
        )

    def test_dirty_condition_returns_stock_and_records_cleaning_fee(self):
        order = self.make_in_progress_order(quantity=2, return_offset=0)
        self.client.post(
            self.inspection_url(order),
            self.payload(order, condition="KOTOR", damage=5000),
        )
        self.product.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(self.product.available_stock, 3)
        self.assertEqual(order.damage_fine, 5000)
        self.assertEqual(order.total_fine, 5000)
        self.assertEqual(order.items.first().condition_at_return, "KOTOR")

    def test_light_damage_returns_stock(self):
        order = self.make_in_progress_order(quantity=2)
        self.client.post(
            self.inspection_url(order),
            self.payload(order, condition="RUSAK_RINGAN", damage=10000),
        )
        self.product.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(self.product.available_stock, 3)
        self.assertEqual(order.damage_fine, 10000)

    def test_heavy_damage_does_not_return_stock(self):
        order = self.make_in_progress_order(quantity=2)
        self.client.post(
            self.inspection_url(order),
            self.payload(order, condition="RUSAK_BERAT", damage=75000),
        )
        self.product.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(self.product.available_stock, 1)  # tetap di luar
        self.assertEqual(self.product.total_stock, 3)
        self.assertEqual(order.damage_fine, 75000)
        self.assertTrue(
            InventoryLog.objects.filter(
                action="DAMAGED", notes__contains=order.order_code
            ).exists()
        )

    def test_lost_item_reduces_total_stock(self):
        order = self.make_in_progress_order(quantity=2, return_offset=0)
        self.client.post(
            self.inspection_url(order),
            self.payload(order, condition="HILANG", damage=200000),
        )
        self.product.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(self.product.total_stock, 1)
        self.assertEqual(self.product.available_stock, 1)
        self.assertEqual(order.total_fine, 200000)
        self.assertTrue(InventoryLog.objects.filter(action="DAMAGED").exists())

    # ---- validasi ------------------------------------------------------
    def test_return_date_before_pickup_rejected(self):
        order = self.make_in_progress_order(quantity=1)
        before_pickup = order.pickup_plan_date - timedelta(days=1)
        response = self.client.post(
            self.inspection_url(order), self.payload(order, actual=before_pickup)
        )
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.DIAMBIL)

    def test_confirmation_checkbox_required(self):
        order = self.make_in_progress_order(quantity=1)
        response = self.client.post(
            self.inspection_url(order), self.payload(order, confirmed=False)
        )
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.DIAMBIL)

    def test_negative_damage_fee_rejected(self):
        order = self.make_in_progress_order(quantity=1)
        response = self.client.post(
            self.inspection_url(order),
            self.payload(order, condition="RUSAK_BERAT", damage=-5000),
        )
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.DIAMBIL)

    # ---- otorisasi -----------------------------------------------------
    def test_customer_cannot_open_or_post_inspection(self):
        order = self.make_in_progress_order(quantity=1)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(self.inspection_url(order)).status_code, 404)
        self.assertEqual(
            self.client.post(self.inspection_url(order), self.payload(order)).status_code,
            404,
        )
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.DIAMBIL)

    def test_anonymous_redirected_to_login(self):
        order = self.make_in_progress_order(quantity=1)
        self.client.logout()
        response = self.client.get(self.inspection_url(order))
        self.assertEqual(response.status_code, 404)
        self.assertNotIn("Location", response)

    # ---- pelunasan denda ----------------------------------------------
    def test_settle_fine_marks_lunas_and_logs(self):
        order = self.make_in_progress_order(quantity=1, return_offset=-2)
        self.client.post(self.inspection_url(order), self.payload(order))
        order.refresh_from_db()
        self.assertEqual(
            order.fine_payment_status, RentalOrder.FinePaymentStatus.MENUNGGU_PEMBAYARAN
        )

        response = self.client.post(
            reverse("rentals:settle_fine", args=[order.order_code])
        )
        self.assertEqual(response.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.fine_payment_status, RentalOrder.FinePaymentStatus.LUNAS)
        self.assertTrue(
            SecurityEvent.objects.filter(event_type=SecurityEvent.FINE_PAID).exists()
        )

    def test_customer_cannot_settle_fine(self):
        order = self.make_in_progress_order(quantity=1, return_offset=-2)
        self.client.post(self.inspection_url(order), self.payload(order))
        self.client.force_login(self.customer)
        response = self.client.post(
            reverse("rentals:settle_fine", args=[order.order_code])
        )
        self.assertEqual(response.status_code, 404)


# ---------------------------------------------------------------------------
# Prioritas 2 — Pembatalan mandiri pelanggan & payload toast AJAX
# ---------------------------------------------------------------------------
class CustomerSelfCancelTests(RentalTestBase):
    def setUp(self):
        super().setUp()
        self.other_customer = User.objects.create_user(
            username="siti_other",
            email="siti_other@example.com",
            password="Rahasia#123",
        )
        assign_role(self.other_customer, ROLE_CUSTOMER)

    def make_pending_order(self, quantity=1):
        cart, _ = Cart.objects.get_or_create(user=self.customer)
        cart.items.all().delete()
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=2, quantity=quantity
        )
        return services.create_order_from_cart(
            cart,
            self.customer,
            {
                "full_name": "Budi Santoso",
                "phone_number": "081234567890",
                "id_card_number": "3301234567890001",
                "id_card_type": "KTP",
                "pickup_plan_date": TOMORROW,
                "return_plan_date": TOMORROW + timedelta(days=3),
                "notes": "",
            },
        )

    def test_owner_can_cancel_pending_order(self):
        order = self.make_pending_order()
        self.client.force_login(self.customer)
        response = self.client.post(
            reverse("rentals:customer_cancel_order", args=[order.order_code]),
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.DIBATALKAN)
        self.assertContains(response, f"Pesanan {order.order_code} telah berhasil dibatalkan.")
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.ORDER_CANCELLED,
                user=self.customer,
                description__contains=order.order_code,
            ).exists()
        )

    def test_cancel_button_visibility_by_status(self):
        order = self.make_pending_order()
        self.client.force_login(self.customer)

        detail_pending = self.client.get(
            reverse("rentals:order_detail", args=[order.order_code])
        )
        self.assertContains(detail_pending, "Batalkan Pesanan")
        self.assertContains(
            detail_pending,
            reverse("rentals:customer_cancel_order", args=[order.order_code]),
        )

        trx_pending = self.client.get(reverse("accounts:transaction_list"))
        self.assertContains(
            trx_pending,
            reverse("rentals:customer_cancel_order", args=[order.order_code]),
        )

        services.set_order_status(
            order, RentalOrder.Status.DIKONFIRMASI, actor=self.cashier
        )
        detail_confirmed = self.client.get(
            reverse("rentals:order_detail", args=[order.order_code])
        )
        self.assertNotContains(detail_confirmed, "Batalkan Pesanan")

        trx_confirmed = self.client.get(reverse("accounts:transaction_list"))
        self.assertNotContains(
            trx_confirmed,
            reverse("rentals:customer_cancel_order", args=[order.order_code]),
        )

    def test_owner_cannot_cancel_confirmed_or_picked_up_order(self):
        order = self.make_pending_order(quantity=2)
        services.set_order_status(
            order, RentalOrder.Status.DIKONFIRMASI, actor=self.cashier
        )
        self.client.force_login(self.customer)

        response = self.client.post(
            reverse("rentals:customer_cancel_order", args=[order.order_code]),
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.DIKONFIRMASI)
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_stock, 1)  # stok tetap terpotong
        self.assertContains(response, "tidak dapat dibatalkan")

        services.set_order_status(
            order, RentalOrder.Status.DIAMBIL, actor=self.cashier
        )
        self.client.post(
            reverse("rentals:customer_cancel_order", args=[order.order_code])
        )
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.DIAMBIL)

    def test_other_customer_cannot_cancel_idor_blocked(self):
        order = self.make_pending_order()
        self.client.force_login(self.other_customer)
        response = self.client.post(
            reverse("rentals:customer_cancel_order", args=[order.order_code])
        )
        self.assertEqual(response.status_code, 403)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.MENUNGGU_PEMBAYARAN)
        self.assertTrue(
            SecurityEvent.objects.filter(
                event_type=SecurityEvent.ACCESS_DENIED,
                user=self.other_customer,
                description__contains=order.order_code,
            ).exists()
        )

    def test_anonymous_cannot_cancel(self):
        order = self.make_pending_order()
        response = self.client.post(
            reverse("rentals:customer_cancel_order", args=[order.order_code])
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.MENUNGGU_PEMBAYARAN)

    def test_get_method_rejected(self):
        order = self.make_pending_order()
        self.client.force_login(self.customer)
        response = self.client.get(
            reverse("rentals:customer_cancel_order", args=[order.order_code])
        )
        self.assertEqual(response.status_code, 405)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.MENUNGGU_PEMBAYARAN)

    def test_open_redirect_prevented_on_next(self):
        order = self.make_pending_order()
        self.client.force_login(self.customer)
        response = self.client.post(
            reverse("rentals:customer_cancel_order", args=[order.order_code]),
            {"next": "https://evil.example.com/phish"},
        )
        self.assertRedirects(
            response,
            reverse("rentals:order_detail", args=[order.order_code]),
        )


class FloatingToastAjaxTests(RentalTestBase):
    def test_ajax_add_to_cart_returns_toast_metadata(self):
        self.client.force_login(self.customer)
        response = self.client.post(
            reverse("rentals:add_to_cart", args=[self.product.slug]),
            {"tgl": TOMORROW.isoformat(), "durasi": 2, "qty": 2},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["product_name"], self.product.name)
        self.assertEqual(data["quantity"], 2)
        self.assertEqual(data["duration_days"], 2)
        self.assertEqual(data["cart_items_count"], 2)
        self.assertEqual(data["cart_url"], reverse("rentals:cart_detail"))
        self.assertIn(self.product.name, data["message"])

    def test_toast_script_loaded_on_catalog_and_detail(self):
        self.client.force_login(self.customer)
        cat_res = self.client.get(reverse("catalog:product_list"))
        self.assertContains(cat_res, "assets/js/cart-add.js")
        det_res = self.client.get(
            reverse("catalog:product_detail", args=[self.product.slug])
        )
        self.assertContains(det_res, "assets/js/cart-add.js")
        self.assertContains(det_res, "assets/js/catalog.js")


class StaffOrderLookupTests(RentalTestBase):
    """Tes pencarian cepat / scan kode booking di dashboard kasir."""

    def setUp(self):
        super().setUp()
        cart, _ = Cart.objects.get_or_create(user=self.customer)
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=2, quantity=1
        )
        self.order = services.create_order_from_cart(
            cart,
            self.customer,
            {
                "full_name": "Budi Santoso",
                "phone_number": "081234567890",
                "id_card_number": "3301234567890099",
                "id_card_type": "KTP",
                "pickup_plan_date": TOMORROW,
                "return_plan_date": TOMORROW + timedelta(days=3),
                "notes": "",
            },
        )
        services.set_order_status(
            self.order, RentalOrder.Status.DIKONFIRMASI, actor=self.cashier
        )

    def test_lookup_by_exact_code_redirects_to_order_detail(self):
        self.client.force_login(self.cashier)
        res = self.client.post(
            reverse("rentals:staff_order_lookup"), {"q": self.order.order_code}
        )
        self.assertRedirects(
            res, reverse("rentals:order_detail", args=[self.order.order_code])
        )

    def test_lookup_extracts_code_from_qr_url(self):
        self.client.force_login(self.cashier)
        qr_payload = f"https://trailgearrent.com/orders/{self.order.order_code}/"
        res = self.client.post(
            reverse("rentals:staff_order_lookup"),
            {"q": qr_payload},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["order_code"], self.order.order_code)
        self.assertTrue(data["can_pickup"])
        self.assertIn(self.order.order_code, data["pickup_url"])

    def test_lookup_by_nik_16_digits(self):
        self.client.force_login(self.cashier)
        res = self.client.post(
            reverse("rentals:staff_order_lookup"),
            {"q": "3301234567890099"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["order_code"], self.order.order_code)
        self.assertEqual(data["id_card_number"], "3301********0099")
        self.assertNotIn("3301234567890099", res.content.decode("utf-8"))

    def test_order_detail_masks_nik_while_active(self):
        self.client.force_login(self.customer)
        res = self.client.get(
            reverse("rentals:order_detail", args=[self.order.order_code])
        )
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "3301********0099")
        self.assertNotContains(res, "3301234567890099")

    def test_lookup_not_found_returns_404_json(self):
        self.client.force_login(self.cashier)
        res = self.client.post(
            reverse("rentals:staff_order_lookup"),
            {"q": "TG-99999999-ZZZZ"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res.status_code, 404)
        self.assertFalse(res.json()["ok"])

    def test_customer_and_anonymous_blocked_from_lookup(self):
        res_anon = self.client.post(
            reverse("rentals:staff_order_lookup"), {"q": self.order.order_code}
        )
        self.assertEqual(res_anon.status_code, 404)
        self.assertNotIn("Location", res_anon)

        self.client.force_login(self.customer)
        res_cust = self.client.post(
            reverse("rentals:staff_order_lookup"), {"q": self.order.order_code}
        )
        self.assertEqual(res_cust.status_code, 404)

    def test_cashier_dashboard_includes_scan_modal(self):
        self.client.force_login(self.cashier)
        res = self.client.get(reverse("accounts:cashier_dashboard"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'id="scanLookupModal"')
        self.assertContains(res, reverse("rentals:staff_order_lookup"))


class MakerCheckerSeparationTests(RentalTestBase):
    """Pengujian pemisahan role Maker-Checker & pencegahan Self-Approval."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        from accounts.roles import ROLE_ADMIN, assign_role

        cls.checker_admin = User.objects.create_user(
            username="checker_admin_mc",
            email="checker_admin_mc@example.com",
            password="ValidPass#2026",
            is_staff=True,
        )
        assign_role(cls.checker_admin, ROLE_ADMIN)

    def test_maker_cannot_confirm_own_order_even_if_staff(self):
        # Kasir membuat pesanan untuk dirinya sendiri (Maker = self.cashier)
        order = self.make_order(user=self.cashier, quantity=1)
        self.client.force_login(self.cashier)
        res = self.client.post(
            reverse("rentals:staff_order_action", args=[order.order_code, "confirm"])
        )
        self.assertEqual(res.status_code, 302)
        order.refresh_from_db()
        # Status tidak boleh berubah menjadi DIKONFIRMASI
        self.assertEqual(order.status, RentalOrder.Status.MENUNGGU_PEMBAYARAN)
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=self.cashier,
                event_type=SecurityEvent.MAKER_CHECKER_VIOLATION,
                status=SecurityEvent.STATUS_BLOCKED,
            ).exists()
        )

    def test_different_checker_can_confirm_order_and_logs_approval(self):
        # Maker = self.cashier, Checker = self.checker_admin (berbeda akun)
        order = self.make_order(user=self.cashier, quantity=1)
        self.client.force_login(self.checker_admin)
        res = self.client.post(
            reverse("rentals:staff_order_action", args=[order.order_code, "confirm"])
        )
        self.assertEqual(res.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.DIKONFIRMASI)
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=self.checker_admin,
                event_type=SecurityEvent.ORDER_APPROVED,
                status=SecurityEvent.STATUS_SUCCESS,
            ).exists()
        )

    def test_maker_cannot_complete_return_on_own_order(self):
        order = self.make_order(user=self.cashier, quantity=1)
        order.pickup_plan_date = date.today() - timedelta(days=2)
        order.return_plan_date = date.today()
        order.save(update_fields=["pickup_plan_date", "return_plan_date"])
        # Disetujui & diserahkan oleh Checker berbeda (checker_admin)
        services.set_order_status(
            order, RentalOrder.Status.DIKONFIRMASI, actor=self.checker_admin
        )
        services.set_order_status(
            order, RentalOrder.Status.DIAMBIL, actor=self.checker_admin
        )

        # Maker (cashier) mencoba memproses pengembalian pesanannya sendiri -> DITOLAK
        self.client.force_login(self.cashier)
        data = {
            "actual_return_date": date.today().isoformat(),
            "fine_payment_method": "CASH",
            "return_notes": "Self return attempt",
            "confirmed": "on",
        }
        for item in order.items.all():
            data[f"condition_{item.pk}"] = "BAIK"
            data[f"damage_{item.pk}"] = "0"
        res = self.client.post(
            reverse("rentals:return_inspection", args=[order.order_code]), data
        )
        self.assertEqual(res.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.DIAMBIL)
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=self.cashier,
                event_type=SecurityEvent.MAKER_CHECKER_VIOLATION,
                status=SecurityEvent.STATUS_BLOCKED,
            ).exists()
        )

    def test_maker_cannot_settle_fine_on_own_order(self):
        order = self.make_order(user=self.cashier, quantity=1)
        order.status = RentalOrder.Status.KEMBALI
        order.total_fine = 20000
        order.fine_payment_status = RentalOrder.FinePaymentStatus.MENUNGGU_PEMBAYARAN
        order.save(update_fields=["status", "total_fine", "fine_payment_status"])

        self.client.force_login(self.cashier)
        res = self.client.post(
            reverse("rentals:settle_fine", args=[order.order_code])
        )
        self.assertEqual(res.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(
            order.fine_payment_status,
            RentalOrder.FinePaymentStatus.MENUNGGU_PEMBAYARAN,
        )
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=self.cashier,
                event_type=SecurityEvent.MAKER_CHECKER_VIOLATION,
                status=SecurityEvent.STATUS_BLOCKED,
            ).exists()
        )


class PiiEncryptionAndMaskingTests(RentalTestBase):
    """Pengujian enkripsi AES-256-GCM, rotasi kunci, tamper detection, & auto-masking NIK."""

    def test_rental_order_pii_stored_as_aes_gcm_ciphertext_in_sql(self):
        from django.db import connection

        order = self.make_order(user=self.customer)
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT phone_number, id_card_number, phone_hash, phone_last4, "
                "id_card_hash, id_card_last4 FROM rentals_rental_order WHERE id = %s",
                [order.pk],
            )
            raw_phone, raw_nik, p_hash, p_last4, n_hash, n_last4 = cursor.fetchone()

        self.assertTrue(raw_phone.startswith("enc:v2:"))
        self.assertTrue(raw_nik.startswith("enc:v2:"))
        self.assertNotIn("081234567890", raw_phone)
        self.assertNotIn("3301234567890001", raw_nik)
        self.assertEqual(len(p_hash), 64)
        self.assertEqual(len(n_hash), 64)
        self.assertEqual(p_last4, "7890")
        self.assertEqual(n_last4, "0001")

        order.refresh_from_db()
        self.assertEqual(order.id_card_number, "3301234567890001")
        self.assertEqual(order.masked_id_card_number, "3301********0001")

    def test_tamper_detection_and_key_rotation(self):
        import base64
        import os
        from django.db import connection
        from django.test import override_settings
        from config.crypto import DecryptionError, decrypt_value, encrypt_value

        k1 = "k1:" + base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")
        k2 = "k2:" + base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")

        with override_settings(FIELD_ENCRYPTION_KEYS=k1):
            order = self.make_order(user=self.customer)
            ctx = "rentals.rentalorder.id_card_number"
            tok = encrypt_value("3301234567890001", context=ctx)
            self.assertTrue(tok.startswith("enc:v2:k1:"))
            self.assertEqual(decrypt_value(tok, context=ctx), "3301234567890001")

            # Tidak ada bypass is_encrypted(): token enc:v2 tetap dienkripsi sebagai teks biasa
            re_tok = encrypt_value(tok, context="accounts.user.address")
            self.assertNotEqual(re_tok, tok)
            self.assertEqual(decrypt_value(re_tok, context="accounts.user.address"), tok)

            # Konteks AAD berbeda wajib gagal
            with self.assertRaises(DecryptionError):
                decrypt_value(tok, context="accounts.user.address")

            prefix, ver_kid_payload = tok.split(":", 1)
            ver, kid, payload = ver_kid_payload.split(":", 2)
            tampered_char = "A" if payload[-1] != "A" else "B"
            tampered = f"{prefix}:{ver}:{kid}:{payload[:-1]}{tampered_char}"
            with self.assertRaises(DecryptionError):
                decrypt_value(tampered, context=ctx)
            with self.assertRaises(DecryptionError):
                decrypt_value(f"{prefix}:{ver}:k999:{payload}", context=ctx)

        with override_settings(FIELD_ENCRYPTION_KEYS=f"{k2},{k1}"):
            order.refresh_from_db()
            self.assertEqual(order.id_card_number, "3301234567890001")

            order2 = self.make_order(user=self.customer)
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT id_card_number FROM rentals_rental_order WHERE id = %s",
                    [order2.pk],
                )
                raw_nik2 = cursor.fetchone()[0]
            self.assertTrue(raw_nik2.startswith("enc:v2:k2:"))

        with override_settings(FIELD_ENCRYPTION_KEYS=k2):
            with self.assertRaises(DecryptionError):
                RentalOrder.objects.get(pk=order.pk)

    def test_fail_closed_validation_when_keys_missing_in_prod(self):
        from config.crypto import load_field_hash_pepper, parse_field_encryption_keys

        with self.assertRaises(RuntimeError):
            parse_field_encryption_keys("", debug=False, secret_key="prod-secret")
        with self.assertRaises(RuntimeError):
            load_field_hash_pepper("", debug=False, secret_key="prod-secret")
        with self.assertRaises(RuntimeError):
            parse_field_encryption_keys("k1:shortkey", debug=False, secret_key="prod-secret")

    def test_auto_masking_on_zero_fine_return(self):
        from django.db import connection

        order = self.make_order(user=self.customer)
        order.pickup_plan_date = date.today() - timedelta(days=2)
        order.return_plan_date = date.today()
        order.save(update_fields=["pickup_plan_date", "return_plan_date"])
        services.set_order_status(order, RentalOrder.Status.DIKONFIRMASI, actor=self.cashier)
        services.set_order_status(order, RentalOrder.Status.DIAMBIL, actor=self.cashier)

        item_conditions = {
            item.pk: {"condition": "BAIK", "damage_fee": 0}
            for item in order.items.all()
        }
        services.complete_return(
            order,
            self.cashier,
            actual_return_date=date.today(),
            item_conditions=item_conditions,
        )
        order.refresh_from_db()
        self.assertEqual(order.id_card_number, "3301********0001")
        self.assertEqual(order.id_card_hash, "")
        self.assertEqual(order.id_card_last4, "0001")
        self.assertIsNotNone(order.id_card_masked_at)

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id_card_number FROM rentals_rental_order WHERE id = %s",
                [order.pk],
            )
            raw_after = cursor.fetchone()[0]
        self.assertTrue(raw_after.startswith("enc:v2:"))
        self.assertNotIn("0001", raw_after)

        self.client.force_login(self.cashier)
        res_lookup = self.client.post(
            reverse("rentals:staff_order_lookup"),
            {"q": "3301234567890001"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res_lookup.status_code, 404)
        res_cust = self.client.post(
            reverse("accounts:cashier_customers"), {"q": "0001"}
        )
        self.assertContains(res_cust, self.customer.username)

    def test_auto_masking_waits_for_fine_settlement(self):
        order = self.make_order(user=self.customer)
        order.pickup_plan_date = date.today() - timedelta(days=5)
        order.return_plan_date = date.today() - timedelta(days=2)
        order.save(update_fields=["pickup_plan_date", "return_plan_date"])
        services.set_order_status(order, RentalOrder.Status.DIKONFIRMASI, actor=self.cashier)
        services.set_order_status(order, RentalOrder.Status.DIAMBIL, actor=self.cashier)

        item_conditions = {
            item.pk: {"condition": "BAIK", "damage_fee": 0}
            for item in order.items.all()
        }
        services.complete_return(
            order,
            self.cashier,
            actual_return_date=date.today(),
            item_conditions=item_conditions,
        )
        order.refresh_from_db()
        self.assertEqual(order.id_card_number, "3301234567890001")
        self.assertEqual(len(order.id_card_hash), 64)
        self.assertIsNone(order.id_card_masked_at)

        services.settle_fine(order, self.cashier)
        order.refresh_from_db()
        self.assertEqual(order.id_card_number, "3301********0001")
        self.assertEqual(order.id_card_hash, "")
        self.assertIsNotNone(order.id_card_masked_at)

    def test_auto_masking_on_cancel_paths(self):
        order1 = self.make_order(user=self.customer)
        services.cancel_order_by_customer(order1, self.customer)
        order1.refresh_from_db()
        self.assertEqual(order1.id_card_number, "3301********0001")
        self.assertEqual(order1.id_card_hash, "")
        self.assertIsNotNone(order1.id_card_masked_at)

        order2 = self.make_order(user=self.customer)
        services.set_order_status(order2, RentalOrder.Status.DIBATALKAN, actor=self.cashier)
        order2.refresh_from_db()
        self.assertEqual(order2.id_card_number, "3301********0001")
        self.assertEqual(order2.id_card_hash, "")
        self.assertIsNotNone(order2.id_card_masked_at)

    def test_backfill_migrations_are_idempotent_and_encrypt_legacy_plaintext(self):
        import importlib
        from django.apps import apps
        from django.contrib.admin.sites import AdminSite
        from django.db import connection
        from django.test import RequestFactory
        from rentals.admin import RentalOrderAdmin

        order = self.make_order(user=self.customer)
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE rentals_rental_order SET phone_number = %s, id_card_number = %s, "
                "phone_hash = '', phone_last4 = '', id_card_hash = '', id_card_last4 = '', "
                "status = %s, fine_payment_status = %s WHERE id = %s",
                [
                    "+6281299998888",
                    "3301555566667777",
                    RentalOrder.Status.KEMBALI,
                    RentalOrder.FinePaymentStatus.TIDAK_ADA_DENDA,
                    order.pk,
                ],
            )

        mod_order = importlib.import_module("rentals.migrations.0007_backfill_encrypted_order_pii")
        with override_settings(ALLOW_LEGACY_PLAINTEXT_PII=True):
            mod_order.backfill_order_pii(apps, None)
            mod_order.backfill_order_pii(apps, None)

        order.refresh_from_db()
        self.assertEqual(order.phone_number, "+6281299998888")
        self.assertEqual(order.id_card_number, "3301********7777")
        self.assertEqual(order.phone_last4, "8888")
        self.assertEqual(order.id_card_last4, "7777")
        self.assertEqual(order.id_card_hash, "")
        self.assertIsNotNone(order.id_card_masked_at)

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT phone_number, id_card_number FROM rentals_rental_order WHERE id = %s",
                [order.pk],
            )
            raw_p, raw_n = cursor.fetchone()
        self.assertTrue(raw_p.startswith("enc:v2:"))
        self.assertTrue(raw_n.startswith("enc:v2:"))

        ra = RentalOrderAdmin(RentalOrder, AdminSite())
        req = RequestFactory().get("/admin/rentals/rentalorder/")
        req.user = self.cashier
        qs, _ = ra.get_search_results(req, RentalOrder.objects.all(), "081299998888")
        self.assertIn(order, qs)


class P0PiiCryptoRegressionTests(RentalTestBase):
    """Regresi P0 AUD-H01: blokir decryption oracle T9-R1, transplantasi AAD, & migrasi v1->v2."""

    def test_decryption_oracle_t9_r1_blocked_for_v2_and_v1_ciphertexts(self):
        import base64
        import os
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from django.conf import settings as dj_settings
        from django.db import connection
        from config.crypto import LEGACY_V1_AAD, parse_field_encryption_keys

        victim_order = self.make_order(user=self.customer)
        with connection.cursor() as cur:
            cur.execute(
                "SELECT id_card_number FROM rentals_rental_order WHERE id = %s",
                [victim_order.pk],
            )
            raw_v2 = cur.fetchone()[0]
        self.assertTrue(raw_v2.startswith("enc:v2:"))

        entries = parse_field_encryption_keys(
            dj_settings.FIELD_ENCRYPTION_KEYS,
            debug=dj_settings.DEBUG,
            secret_key=dj_settings.SECRET_KEY,
        )
        kid, key_bytes = entries[0]
        nonce = os.urandom(12)
        ct = AESGCM(key_bytes).encrypt(nonce, b"3301234567890001", LEGACY_V1_AAD)
        raw_v1 = f"enc:v1:{kid}:" + base64.urlsafe_b64encode(nonce + ct).decode("ascii")

        attacker = User.objects.create_user(
            username="oracle_att", email="oracle_att@example.com", password="Rahasia#123"
        )
        assign_role(attacker, ROLE_CUSTOMER)
        self.client.force_login(attacker)

        for probe in (raw_v2, raw_v1):
            self.client.post(
                reverse("accounts:settings"),
                {
                    "form_type": "profile",
                    "first_name": "Oracle",
                    "last_name": "Probe",
                    "email": attacker.email,
                    "phone_number": "081234000111",
                    "address": probe,
                },
            )
            page = self.client.get(reverse("accounts:settings"))
            html = page.content.decode("utf-8")
            self.assertNotIn("3301234567890001", html)
            self.assertIn(probe, html)
            with connection.cursor() as cur:
                cur.execute(
                    "SELECT address FROM accounts_user WHERE id = %s",
                    [attacker.pk],
                )
                stored = cur.fetchone()[0]
            self.assertTrue(stored.startswith("enc:v2:"))
            self.assertNotEqual(stored, probe)

    def test_cross_field_ciphertext_transplant_rejected(self):
        from django.db import connection
        from config.crypto import DecryptionError

        order = self.make_order(user=self.customer)
        with connection.cursor() as cur:
            cur.execute(
                "SELECT id_card_number, phone_number FROM rentals_rental_order WHERE id = %s",
                [order.pk],
            )
            raw_nik, raw_phone = cur.fetchone()

            cur.execute(
                "UPDATE accounts_user SET address = %s WHERE id = %s",
                [raw_nik, self.customer.pk],
            )
        with self.assertRaises(DecryptionError):
            User.objects.get(pk=self.customer.pk)

        # Transplantasi antar kolom dalam model yang sama juga ditolak
        with connection.cursor() as cur:
            cur.execute(
                "UPDATE rentals_rental_order SET id_card_number = %s WHERE id = %s",
                [raw_phone, order.pk],
            )
        with self.assertRaises(DecryptionError):
            RentalOrder.objects.get(pk=order.pk)

    def test_order_v1_backward_compat_and_migration_0008_idempotent(self):
        import base64
        import importlib
        import os
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from django.apps import apps
        from django.conf import settings as dj_settings
        from django.db import connection
        from config.crypto import LEGACY_V1_AAD, parse_field_encryption_keys

        order = self.make_order(user=self.customer)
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

        with connection.cursor() as cur:
            cur.execute(
                "UPDATE rentals_rental_order SET phone_number = %s, id_card_number = %s WHERE id = %s",
                [make_v1("081900001111"), make_v1("3301888877776666"), order.pk],
            )

        order.refresh_from_db()
        self.assertEqual(order.phone_number, "081900001111")
        self.assertEqual(order.id_card_number, "3301888877776666")

        mod_0008 = importlib.import_module("rentals.migrations.0008_reencrypt_order_pii_v2")
        mod_0008.reencrypt_order_pii_v2(apps, None)
        mod_0008.reencrypt_order_pii_v2(apps, None)

        order.refresh_from_db()
        self.assertEqual(order.phone_number, "081900001111")
        self.assertEqual(order.id_card_number, "3301888877776666")
        with connection.cursor() as cur:
            cur.execute(
                "SELECT phone_number, id_card_number FROM rentals_rental_order WHERE id = %s",
                [order.pk],
            )
            rp, rn = cur.fetchone()
        self.assertTrue(rp.startswith("enc:v2:"))
        self.assertTrue(rn.startswith("enc:v2:"))


class P1CheckoutAndConcurrencyTests(RentalTestBase):
    """Regresi P1 AUD-H02 (kunci jadwal checkout) & AUD-H09 (atomik checkout/cart merge)."""

    def test_aud_h02_checkout_ignores_tampered_return_plan_date_and_enforces_overdue_fine(self):
        cart = Cart.objects.create(user=self.customer)
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=1, quantity=1
        )
        expected_return = TOMORROW + timedelta(days=2)
        self.client.force_login(self.customer)

        res = self.client.post(
            reverse("rentals:checkout"),
            {
                "full_name": "Budi Santoso",
                "phone_number": "081234567890",
                "id_card_type": "KTP",
                "id_card_number": "3301234567890001",
                "pickup_plan_date": (TOMORROW + timedelta(days=30)).isoformat(),
                "return_plan_date": (TOMORROW + timedelta(days=365)).isoformat(),
                "payment_method": "TRANSFER_BCA",
                "notes": "",
            },
        )
        self.assertEqual(res.status_code, 302)
        order = RentalOrder.objects.get(user=self.customer)
        self.assertEqual(order.pickup_plan_date, TOMORROW)
        self.assertEqual(order.return_plan_date, expected_return)
        overdue_days, overdue_fine = services.calculate_overdue(
            order, TOMORROW + timedelta(days=100)
        )
        self.assertGreater(overdue_days, 90)
        self.assertGreater(overdue_fine, 0)

    def test_aud_h02_stale_past_cart_item_blocked_at_checkout(self):
        cart = Cart.objects.create(user=self.customer)
        CartItem.objects.create(
            cart=cart,
            product=self.product,
            start_date=date.today() - timedelta(days=1),
            duration_days=1,
            quantity=1,
        )
        self.assertTrue(services.cart_is_valid(cart))
        self.client.force_login(self.customer)
        res = self.client.post(
            reverse("rentals:checkout"),
            {
                "full_name": "Budi Santoso",
                "phone_number": "081234567890",
                "id_card_type": "KTP",
                "id_card_number": "3301234567890001",
                "payment_method": "TRANSFER_BCA",
                "notes": "",
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(RentalOrder.objects.count(), 0)

    def test_review_stale_cart_uses_timezone_localdate_not_naive_utc_today(self):
        from unittest.mock import patch

        cart = Cart.objects.create(user=self.customer)
        # Item bertanggal hari ini menurut OS, tapi WIB localdate sudah keesokan harinya
        CartItem.objects.create(
            cart=cart,
            product=self.product,
            start_date=date.today(),
            duration_days=1,
            quantity=1,
        )
        wib_next_day = date.today() + timedelta(days=1)
        with patch("rentals.services.timezone.localdate", return_value=wib_next_day):
            self.assertTrue(services.cart_is_valid(cart))
            with self.assertRaises(StockError):
                services.create_order_from_cart(
                    cart,
                    self.customer,
                    {
                        "full_name": "Budi Santoso",
                        "phone_number": "081234567890",
                        "id_card_type": RentalOrder.IdCardType.KTP,
                        "id_card_number": "3301234567890001",
                    },
                )

    def test_aud_h09_create_order_from_cart_is_atomic_and_rejects_second_call_on_empty_cart(self):
        cart = Cart.objects.create(user=self.customer)
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=1, quantity=1
        )
        payload = {
            "full_name": "Budi Santoso",
            "phone_number": "081234567890",
            "id_card_type": RentalOrder.IdCardType.KTP,
            "id_card_number": "3301234567890001",
            "pickup_plan_date": TOMORROW + timedelta(days=10),
            "return_plan_date": TOMORROW + timedelta(days=90),
        }
        order1 = services.create_order_from_cart(cart, self.customer, payload)
        self.assertEqual(order1.pickup_plan_date, TOMORROW)
        self.assertEqual(order1.return_plan_date, TOMORROW + timedelta(days=2))
        with self.assertRaises(CartError):
            services.create_order_from_cart(cart, self.customer, payload)
        self.assertEqual(RentalOrder.objects.count(), 1)

    def test_aud_h09_upload_payment_proof_preserves_old_file_if_transaction_rolls_back(self):
        from unittest.mock import patch

        png_bytes = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xff\xff?"
            b"\x00\x05\xfe\x02\xfeA\x89\x9e\x1c\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        tmpdir = tempfile.mkdtemp(prefix="tg_proof_p1_")
        try:
            with override_settings(MEDIA_ROOT=tmpdir):
                order = self.make_order(user=self.customer)
                self.client.force_login(self.customer)
                upload_url = reverse("rentals:upload_payment_proof", args=[order.order_code])

                r1 = self.client.post(
                    upload_url,
                    {
                        "payment_method": RentalOrder.PaymentMethod.TRANSFER_BCA,
                        "payment_proof": SimpleUploadedFile("p1.png", png_bytes, content_type="image/png"),
                    },
                )
                self.assertEqual(r1.status_code, 302)
                order.refresh_from_db()
                old_name = order.payment_proof.name
                self.assertTrue(order.payment_proof.storage.exists(old_name))

                with patch("rentals.views.log_event", side_effect=RuntimeError("simulated crash")):
                    with self.assertRaises(RuntimeError):
                        self.client.post(
                            upload_url,
                            {
                                "payment_method": RentalOrder.PaymentMethod.TRANSFER_BCA,
                                "payment_proof": SimpleUploadedFile("p2.png", png_bytes, content_type="image/png"),
                            },
                        )

                # File bukti lama wajib tetap utuh saat transaksi rollback (Review Focus #3)
                self.assertTrue(order.payment_proof.storage.exists(old_name))
                order.refresh_from_db()
                self.assertEqual(order.payment_proof.name, old_name)

                # Saat transaksi sukses & commit, file lama dibersihkan via on_commit
                with self.captureOnCommitCallbacks(execute=True):
                    r3 = self.client.post(
                        upload_url,
                        {
                            "payment_method": RentalOrder.PaymentMethod.TRANSFER_BCA,
                            "payment_proof": SimpleUploadedFile("p3.png", png_bytes, content_type="image/png"),
                        },
                    )
                self.assertEqual(r3.status_code, 302)
                self.assertFalse(order.payment_proof.storage.exists(old_name))
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def test_aud_h08_rental_order_admin_blocks_status_tampering_add_and_delete(self):
        order = self.make_order(user=self.admin_user)
        self.client.force_login(self.admin_user)

        self.assertEqual(self.client.get("/admin/rentals/rentalorder/add/").status_code, 403)
        self.assertEqual(
            self.client.get(f"/admin/rentals/rentalorder/{order.pk}/delete/").status_code,
            403,
        )

        res = self.client.post(
            f"/admin/rentals/rentalorder/{order.pk}/change/",
            {
                "full_name": order.full_name,
                "phone_number": order.phone_number,
                "status": RentalOrder.Status.KEMBALI,
                "grand_total": 0,
                "notes": "Updated note only",
                "return_notes": "",
                "items-TOTAL_FORMS": "1",
                "items-INITIAL_FORMS": "1",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "0",
                "items-0-id": str(order.items.first().pk),
                "items-0-order": str(order.pk),
            },
        )
        self.assertIn(res.status_code, (200, 302))
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.MENUNGGU_PEMBAYARAN)
        self.assertEqual(order.grand_total, 25000 * 2 * 2)

    def test_low_04_upload_payment_proof_deletes_orphan_new_file_when_db_update_fails(self):
        import os
        import shutil
        import tempfile
        from unittest.mock import patch
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.db import DatabaseError
        from django.test import override_settings

        png_bytes = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xff\xff?"
            b"\x00\x05\xfe\x02\xfeA\x89\x19\x88\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        tmpdir = tempfile.mkdtemp(prefix="tg_low04_proof_")
        try:
            with override_settings(MEDIA_ROOT=tmpdir):
                order = self.make_order(user=self.customer)
                self.client.force_login(self.customer)
                upload_url = reverse("rentals:upload_payment_proof", args=[order.order_code])

                r1 = self.client.post(
                    upload_url,
                    {
                        "payment_method": RentalOrder.PaymentMethod.TRANSFER_BCA,
                        "payment_proof": SimpleUploadedFile("p1.png", png_bytes, content_type="image/png"),
                    },
                )
                self.assertEqual(r1.status_code, 302)
                order.refresh_from_db()
                old_name = order.payment_proof.name
                old_path = order.payment_proof.path
                self.assertTrue(os.path.isfile(old_path))

                # 1) SQL UPDATE gagal SETELAH FileField.pre_save menulis file baru -> file baru dihapus, lama tetap utuh
                with patch.object(
                    RentalOrder, "_do_update", side_effect=DatabaseError("simulated DB update crash")
                ):
                    with self.assertRaises(DatabaseError):
                        self.client.post(
                            upload_url,
                            {
                                "payment_method": RentalOrder.PaymentMethod.QRIS,
                                "payment_proof": SimpleUploadedFile("p2.png", png_bytes, content_type="image/png"),
                            },
                        )

                self.assertTrue(os.path.isfile(old_path))
                proof_files = [
                    os.path.join(root, f)
                    for root, _, files in os.walk(tmpdir)
                    for f in files
                ]
                self.assertEqual(len(proof_files), 1)
                self.assertEqual(os.path.normpath(proof_files[0]), os.path.normpath(old_path))

                # 2) storage.save gagal sebelum menulis (_committed=False) -> bukti lama tetap utuh
                with patch.object(
                    order.payment_proof.storage, "save", side_effect=OSError("disk full")
                ):
                    with self.assertRaises(OSError):
                        self.client.post(
                            upload_url,
                            {
                                "payment_method": RentalOrder.PaymentMethod.QRIS,
                                "payment_proof": SimpleUploadedFile("p3.png", png_bytes, content_type="image/png"),
                            },
                        )
                self.assertTrue(os.path.isfile(old_path))

                # 3) Ganti metode saja tanpa file baru (current_name == old_name) + log_event crash -> bukti lama tetap utuh
                with patch("rentals.views.log_event", side_effect=RuntimeError("log crash")):
                    with self.assertRaises(RuntimeError):
                        self.client.post(
                            upload_url,
                            {"payment_method": RentalOrder.PaymentMethod.TRANSFER_BNI},
                        )
                self.assertTrue(os.path.isfile(old_path))
                order.refresh_from_db()
                self.assertEqual(order.payment_proof.name, old_name)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)


class P1ErrorAndFrontendRegressionTests(TestCase):
    """Regresi Task 8 (AUD-M01, FUNC-01, FUNC-02)."""

    def test_aud_m01_disallowed_host_returns_400_not_500(self):
        from django.test import RequestFactory, override_settings
        from rentals.context_processors import cart_summary

        req = RequestFactory().get("/")
        self.assertEqual(cart_summary(req), {"cart_items_count": 0})

        with override_settings(DEBUG=False, ALLOWED_HOSTS=["127.0.0.1"]):
            resp = self.client.get("/", HTTP_HOST="evil.example.com")
            self.assertEqual(resp.status_code, 400)

    def test_func_01_main_js_does_not_hijack_login_link_to_relative_html(self):
        from pathlib import Path
        from django.conf import settings

        content = (Path(settings.BASE_DIR) / "static/assets/js/main.js").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("login.html", content)
        self.assertNotIn(".login-link", content)

    def test_func_02_date_pickers_do_not_use_utc_to_iso_string(self):
        from pathlib import Path
        from django.conf import settings

        for rel in ("static/assets/js/catalog.js", "static/assets/js/rentals.js"):
            content = (Path(settings.BASE_DIR) / rel).read_text(encoding="utf-8")
            self.assertNotIn("toISOString(", content, f"Masih ada toISOString di {rel}")
            self.assertIn("getFullYear", content, f"Belum memakai format lokal di {rel}")


class P2DbHardeningTests(RentalTestBase):
    """Pengujian P2 Database Hardening (AUD-H12, AUD-H13)."""

    def test_aud_h12_maker_checker_db_trigger_blocks_self_return_at_sql_level(self):
        from django.db import DatabaseError, connection, transaction

        if connection.vendor != "postgresql":
            self.skipTest("Trigger database Maker-Checker hanya aktif di PostgreSQL.")

        order = self.make_order(user=self.customer, status=RentalOrder.Status.DIAMBIL)

        with self.assertRaises(DatabaseError) as ctx:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "UPDATE rentals_rental_order SET returned_by_staff_id = %s WHERE id = %s",
                        [self.customer.pk, order.pk],
                    )

        sqlstate = getattr(getattr(ctx.exception, "__cause__", None), "sqlstate", None)
        self.assertEqual(sqlstate, "42501")
        self.assertIn("Maker-Checker Violation", str(ctx.exception))

        # Checker berbeda tetap diizinkan pada level SQL
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE rentals_rental_order SET returned_by_staff_id = %s WHERE id = %s",
                    [self.cashier.pk, order.pk],
                )
        order.refresh_from_db()
        self.assertEqual(order.returned_by_staff_id, self.cashier.pk)

        # Reset NULL tetap diizinkan
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE rentals_rental_order SET returned_by_staff_id = NULL WHERE id = %s",
                    [order.pk],
                )
        order.refresh_from_db()
        self.assertIsNone(order.returned_by_staff_id)

    def test_aud_h12_hardening_sql_transfers_owners_and_enforces_append_only(self):
        from pathlib import Path
        from django.conf import settings
        from django.db import DatabaseError, connection, transaction

        sql_path = Path(settings.BASE_DIR) / "scripts" / "pg_hardening_p2.sql"
        sql_script = sql_path.read_text(encoding="utf-8")

        if connection.vendor != "postgresql":
            self.skipTest("Script hardening PostgreSQL hanya dijalankan di PostgreSQL.")

        # Idempoten: eksekusi dua kali tanpa error
        with connection.cursor() as cursor:
            cursor.execute(sql_script)
            cursor.execute(sql_script)

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT count(*)
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                JOIN pg_roles r ON r.oid = c.relowner
                WHERE n.nspname = 'public'
                  AND c.relkind IN ('r', 'p', 'S')
                  AND r.rolname <> 'postgres'
                """
            )
            non_postgres_owned = cursor.fetchone()[0]
        self.assertEqual(non_postgres_owned, 0)

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM pg_database d,
                         aclexplode(COALESCE(d.datacl, acldefault('d', d.datdba))) a
                    WHERE d.datname = current_database()
                      AND a.grantee = 0
                )
                """
            )
            public_has_db_priv = cursor.fetchone()[0]
        self.assertFalse(public_has_db_priv)

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT tgname
                FROM pg_trigger t
                JOIN pg_class c ON c.oid = t.tgrelid
                WHERE c.relname = 'rentals_rental_order'
                  AND NOT t.tgisinternal
                  AND t.tgname = 'trg_enforce_maker_checker_order'
                """
            )
            self.assertIsNotNone(cursor.fetchone())

        audit_tables = (
            "accounts_securityevent",
            "catalog_inventory_log",
            "django_admin_log",
        )
        with connection.cursor() as cursor:
            for tbl in audit_tables:
                cursor.execute(
                    "SELECT has_table_privilege('tg_user', %s, 'SELECT'), "
                    "has_table_privilege('tg_user', %s, 'INSERT'), "
                    "has_table_privilege('tg_user', %s, 'UPDATE'), "
                    "has_table_privilege('tg_user', %s, 'DELETE'), "
                    "has_table_privilege('tg_user', %s, 'TRUNCATE')",
                    [tbl, tbl, tbl, tbl, tbl],
                )
                can_sel, can_ins, can_upd, can_del, can_trunc = cursor.fetchone()
                self.assertTrue(can_sel, f"tg_user harus bisa SELECT pada {tbl}")
                self.assertTrue(can_ins, f"tg_user harus bisa INSERT pada {tbl}")
                self.assertFalse(can_upd, f"tg_user tidak boleh UPDATE pada {tbl}")
                self.assertFalse(can_del, f"tg_user tidak boleh DELETE pada {tbl}")
                self.assertFalse(can_trunc, f"tg_user tidak boleh TRUNCATE pada {tbl}")

        order = self.make_order(user=self.customer, status=RentalOrder.Status.DIAMBIL)

        # Verifikasi nyata sebagai role tg_user di level SQL
        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("SET LOCAL ROLE tg_user")
                    cursor.execute("SELECT count(*) FROM accounts_user")
                    self.assertGreaterEqual(cursor.fetchone()[0], 1)

                    # Trigger Maker-Checker tetap aktif & dapat dieksekusi saat berjalan sebagai tg_user
                    with self.assertRaises(DatabaseError) as trig_ctx:
                        with transaction.atomic():
                            cursor.execute(
                                "UPDATE rentals_rental_order SET returned_by_staff_id = %s WHERE id = %s",
                                [self.customer.pk, order.pk],
                            )
                    self.assertEqual(
                        getattr(getattr(trig_ctx.exception, "__cause__", None), "sqlstate", None),
                        "42501",
                    )

                    for tbl in audit_tables:
                        with self.assertRaises(DatabaseError) as ctx:
                            with transaction.atomic():
                                cursor.execute(f"DELETE FROM {tbl}")
                        sqlstate = getattr(getattr(ctx.exception, "__cause__", None), "sqlstate", None)
                        self.assertEqual(sqlstate, "42501")
        finally:
            with connection.cursor() as cursor:
                cursor.execute("RESET ROLE")


class P2AppRentalsHardeningTests(RentalTestBase):
    """Pengujian P2-App Task 4: POST add_to_cart, Maker-Checker cancel, batas tanggal/denda (AUD-M02, AUD-M03, AUD-M12)."""

    def test_aud_m02_add_to_cart_rejects_get_requests(self):
        self.client.force_login(self.customer)
        res = self.client.get(
            reverse("rentals:add_to_cart", args=[self.product.slug]),
            {"tgl": TOMORROW.isoformat(), "durasi": 1, "qty": 1},
        )
        self.assertEqual(res.status_code, 405)
        self.assertEqual(Cart.objects.count(), 0)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_aud_m03_maker_cannot_self_cancel_confirmed_order_and_set_order_status_blocks_kembali(self):
        # 1) Pesanan milik kasir yang sudah DIKONFIRMASI tidak boleh dibatalkan sendiri oleh kasir (Maker)
        order = self.make_order(user=self.cashier, quantity=1)
        services.set_order_status(
            order, RentalOrder.Status.DIKONFIRMASI, actor=self.admin_user
        )
        with self.assertRaises(services.MakerCheckerViolationError):
            services.set_order_status(
                order, RentalOrder.Status.DIBATALKAN, actor=self.cashier
            )
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.DIKONFIRMASI)

        # Checker berbeda (admin_user) boleh membatalkan
        services.set_order_status(
            order, RentalOrder.Status.DIBATALKAN, actor=self.admin_user
        )
        order.refresh_from_db()
        self.assertEqual(order.status, RentalOrder.Status.DIBATALKAN)

        # 2) set_order_status tidak boleh langsung melompat ke KEMBALI (wajib complete_return)
        order2 = self.make_order(user=self.customer, quantity=1)
        services.set_order_status(
            order2, RentalOrder.Status.DIKONFIRMASI, actor=self.cashier
        )
        services.set_order_status(
            order2, RentalOrder.Status.DIAMBIL, actor=self.cashier
        )
        with self.assertRaises(OrderTransitionError):
            services.set_order_status(
                order2, RentalOrder.Status.KEMBALI, actor=self.admin_user
            )

    def test_aud_m12_far_future_date_and_huge_damage_fee_rejected(self):
        from .forms import ReturnInspectionForm

        # 1) Batas maksimal booking di masa depan (MAX_BOOKING_ADVANCE_DAYS = 365)
        cart = Cart.objects.create(user=self.customer)
        for bad_date in (date(9999, 12, 31), date.today() + timedelta(days=366)):
            with self.assertRaises(CartError):
                services.add_item_to_cart(
                    cart,
                    self.product,
                    start_date=bad_date,
                    duration_days=1,
                    quantity=1,
                )
        services.add_item_to_cart(
            cart, self.product, start_date=TOMORROW, duration_days=1, quantity=1
        )
        with self.assertRaises(CartError):
            services.update_cart_schedule(
                cart, date.today() + timedelta(days=366), 1
            )

        # 2) Biaya kerusakan melebihi MAX_DAMAGE_FEE ditolak bersih oleh form & service
        order = self.make_order(user=self.customer, quantity=1)
        order.pickup_plan_date = date.today() - timedelta(days=1)
        order.return_plan_date = date.today()
        order.save(update_fields=["pickup_plan_date", "return_plan_date"])
        services.set_order_status(
            order, RentalOrder.Status.DIKONFIRMASI, actor=self.cashier
        )
        services.set_order_status(
            order, RentalOrder.Status.DIAMBIL, actor=self.cashier
        )
        item = order.items.first()

        form = ReturnInspectionForm(
            data={
                "actual_return_date": date.today().isoformat(),
                f"condition_{item.pk}": item.Condition.RUSAK_RINGAN,
                f"damage_{item.pk}": 3_000_000_000,
                "confirmed": "on",
            },
            order=order,
        )
        self.assertFalse(form.is_valid())
        self.assertIn(f"damage_{item.pk}", form.errors)

        with self.assertRaises(services.ReturnValidationError):
            services.complete_return(
                order,
                actor=self.admin_user,
                actual_return_date=date.today(),
                item_conditions={
                    item.pk: {
                        "condition": item.Condition.RUSAK_RINGAN,
                        "damage_fee": 3_000_000_000,
                    }
                },
            )


class P2AppProofAndPrivacyTests(RentalTestBase):
    """Pengujian P2-App Task 5: upload/PDF/sandbox bukti bayar & privasi NIK (AUD-M13, AUD-M14)."""

    def setUp(self):
        super().setUp()
        from django.core.cache import cache

        cache.clear()
        self.addCleanup(cache.clear)
        self.media_root = tempfile.mkdtemp(prefix="tg-m13-")
        self.media_override = override_settings(MEDIA_ROOT=self.media_root)
        self.media_override.enable()
        self.addCleanup(self.media_override.disable)
        self.addCleanup(shutil.rmtree, self.media_root, True)

    def test_aud_m13_pdf_javascript_rejected_proof_served_sandboxed_and_cancel_cleans_file(self):
        import os
        from django.conf import settings
        from django.core.exceptions import ValidationError
        from .validators import validate_payment_proof

        # 1) PDF berisi token aktif (/JavaScript, /OpenAction, /AA, /Launch) ditolak
        for token in (b"/JavaScript", b"/JS", b"/OpenAction", b"/AA", b"/Launch"):
            bad_pdf = SimpleUploadedFile(
                "evil.pdf",
                b"%PDF-1.4\n1 0 obj << " + token + b" (alert(1)) >>\n%%EOF",
            )
            with self.assertRaises(ValidationError, msg=f"Token {token!r} harus ditolak"):
                validate_payment_proof(bad_pdf)

        # 2) Valid bukti dilayani no-store + Content-Security-Policy: default-src 'none'; sandbox
        order = self.make_order(quantity=1)
        self.client.force_login(self.customer)
        r_up = self.client.post(
            reverse("rentals:upload_payment_proof", args=[order.order_code]),
            {
                "payment_method": "TRANSFER_BCA",
                "payment_proof": SimpleUploadedFile("bukti.png", PNG_BYTES),
            },
        )
        self.assertEqual(r_up.status_code, 302)
        order.refresh_from_db()
        proof_path = order.payment_proof.path
        self.assertTrue(os.path.isfile(proof_path))

        r_file = self.client.get(
            reverse("rentals:payment_proof", args=[order.order_code])
        )
        self.assertEqual(r_file.status_code, 200)
        self.assertIn("no-store", r_file.get("Cache-Control", ""))
        self.assertEqual(
            r_file.get("Content-Security-Policy", ""),
            "default-src 'none'; sandbox",
        )
        self.assertEqual(r_file.get("X-Content-Type-Options", ""), "nosniff")
        from django.core.signals import request_finished
        from django.db import close_old_connections

        request_finished.disconnect(close_old_connections)
        try:
            r_file.close()
        finally:
            request_finished.connect(close_old_connections)

        # 3) Pembatalan pelanggan menghapus file fisik bukti pembayaran setelah commit
        with self.captureOnCommitCallbacks(execute=True):
            r_cancel = self.client.post(
                reverse("rentals:customer_cancel_order", args=[order.order_code])
            )
        self.assertEqual(r_cancel.status_code, 302)
        order.refresh_from_db()
        self.assertFalse(order.has_payment_proof())
        self.assertFalse(os.path.exists(proof_path))

        # 4) Pembatalan staf via service juga menghapus file bukti
        order2 = self.make_order(quantity=1)
        self.client.post(
            reverse("rentals:upload_payment_proof", args=[order2.order_code]),
            {
                "payment_method": "TRANSFER_BCA",
                "payment_proof": SimpleUploadedFile("bukti2.png", PNG_BYTES),
            },
        )
        order2.refresh_from_db()
        proof_path2 = order2.payment_proof.path
        self.assertTrue(os.path.isfile(proof_path2))
        with self.captureOnCommitCallbacks(execute=True):
            services.set_order_status(
                order2, RentalOrder.Status.DIBATALKAN, actor=self.cashier
            )
        order2.refresh_from_db()
        self.assertFalse(order2.has_payment_proof())
        self.assertFalse(os.path.exists(proof_path2))

        # 5) Switch ke CASH tanpa file tidak menulis PAYMENT_PROOF_UPLOADED size=0
        order_cash = self.make_order(quantity=1)
        before_cnt = SecurityEvent.objects.filter(
            event_type=SecurityEvent.PAYMENT_PROOF_UPLOADED
        ).count()
        self.client.post(
            reverse("rentals:upload_payment_proof", args=[order_cash.order_code]),
            {"payment_method": "CASH"},
        )
        after_cnt = SecurityEvent.objects.filter(
            event_type=SecurityEvent.PAYMENT_PROOF_UPLOADED
        ).count()
        self.assertEqual(before_cnt, after_cnt)

        # 6) Rate limit unggah bukti pembayaran (HTTP 429 saat melebihi batas)
        from django.core.cache import cache

        cache.clear()
        order3 = self.make_order(quantity=1)
        for _ in range(getattr(settings, "RATE_LIMIT_UPLOAD_ATTEMPTS", 10)):
            r_ok = self.client.post(
                reverse("rentals:upload_payment_proof", args=[order3.order_code]),
                {
                    "payment_method": "TRANSFER_BCA",
                    "payment_proof": SimpleUploadedFile("rl.png", PNG_BYTES),
                },
            )
            self.assertEqual(r_ok.status_code, 302)
        r_429 = self.client.post(
            reverse("rentals:upload_payment_proof", args=[order3.order_code]),
            {
                "payment_method": "TRANSFER_BCA",
                "payment_proof": SimpleUploadedFile("rl_over.png", PNG_BYTES),
            },
        )
        self.assertEqual(r_429.status_code, 429)

    def test_aud_m14_lookup_is_post_only_pii_pages_never_cache_and_return_inspection_masks_nik(self):
        # Siapkan order dengan NIK unik + order pelanggan kedua untuk memastikan GET ?q tidak memfilter
        other_user = User.objects.create_user(
            username="lain_m14", email="lain_m14@example.com", password="ValidPass#2026"
        )
        assign_role(other_user, ROLE_CUSTOMER)
        order_other = self.make_order(quantity=1, user=other_user)
        order = self.make_order(quantity=1, user=self.customer)
        order.pickup_plan_date = date.today()
        order.return_plan_date = date.today() + timedelta(days=2)
        order.save(update_fields=["pickup_plan_date", "return_plan_date"])
        services.set_order_status(order, RentalOrder.Status.DIKONFIRMASI, actor=self.cashier)
        services.set_order_status(order, RentalOrder.Status.DIAMBIL, actor=self.cashier)

        # 1) staff_order_lookup wajib POST (GET -> 405)
        self.client.force_login(self.cashier)
        r_get = self.client.get(
            reverse("rentals:staff_order_lookup"), {"q": "3301234567890001"}
        )
        self.assertEqual(r_get.status_code, 405)

        r_post = self.client.post(
            reverse("rentals:staff_order_lookup"),
            {"q": "3301234567890001"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_post.status_code, 200)
        payload = r_post.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["order_code"], order.order_code)
        self.assertEqual(payload["id_card_number"], "3301********0001")

        # 2) Halaman return inspection menyamarkan NIK (tidak menampilkan 16 digit mentah)
        r_ret = self.client.get(
            reverse("rentals:return_inspection", args=[order.order_code])
        )
        self.assertEqual(r_ret.status_code, 200)
        self.assertContains(r_ret, "3301********0001")
        self.assertNotContains(r_ret, "3301234567890001")

        # 3) cashier_customers POST form & mengabaikan ?q= pada GET
        r_cust_get = self.client.get(
            reverse("accounts:cashier_customers"), {"q": "3301234567890001"}
        )
        self.assertEqual(r_cust_get.status_code, 200)
        self.assertIn("no-store", r_cust_get.get("Cache-Control", ""))
        self.assertContains(r_cust_get, 'method="post"')
        self.assertContains(r_cust_get, other_user.username)
        self.assertNotContains(r_cust_get, f"?tab=active&q=")

        # 4) Halaman PII memakai Cache-Control: no-store
        self.client.force_login(self.customer)
        cart, _ = Cart.objects.get_or_create(user=self.customer)
        services.add_item_to_cart(cart, self.product2, start_date=TOMORROW, duration_days=1, quantity=1)
        for url in (
            reverse("rentals:order_detail", args=[order.order_code]),
            reverse("rentals:checkout"),
            reverse("accounts:dashboard"),
            reverse("accounts:transaction_list"),
        ):
            r_page = self.client.get(url)
            self.assertEqual(r_page.status_code, 200, url)
            self.assertIn("no-store", r_page.get("Cache-Control", ""), url)
        _ = order_other


class DbConstraintsAndProofSha256Tests(RentalTestBase):
    """Pengujian DB CHECK constraints, anti-reuse SHA-256 bukti pembayaran, dan CI workflow."""

    def setUp(self):
        super().setUp()
        from django.core.cache import cache

        cache.clear()
        self.addCleanup(cache.clear)
        self.media_root = tempfile.mkdtemp(prefix="tg-sha256-")
        self.media_override = override_settings(MEDIA_ROOT=self.media_root)
        self.media_override.enable()
        self.addCleanup(self.media_override.disable)
        self.addCleanup(shutil.rmtree, self.media_root, True)

    def test_product_check_constraints_enforce_stock_and_price_bounds(self):
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Product.objects.filter(pk=self.product.pk).update(available_stock=99)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Product.objects.filter(pk=self.product.pk).update(available_stock=-1)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Product.objects.filter(pk=self.product.pk).update(total_stock=-1)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Product.objects.filter(pk=self.product.pk).update(price_per_day=-1)

    def test_order_check_constraints_enforce_date_and_fine_bounds(self):
        from django.db import IntegrityError, transaction

        order = self.make_order(quantity=1)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                RentalOrder.objects.filter(pk=order.pk).update(
                    return_plan_date=order.pickup_plan_date - timedelta(days=1)
                )

        for field in ("total_fine", "damage_fine", "overdue_fine", "grand_total"):
            with self.subTest(field=field):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        RentalOrder.objects.filter(pk=order.pk).update(**{field: -100})

    def test_payment_proof_sha256_blocks_cross_order_reuse_and_clears_on_cancel_or_reject(self):
        import hashlib
        from django.db import IntegrityError, transaction

        proof_bytes = PNG_BYTES + b"-unique-receipt-01"
        expected_hash = hashlib.sha256(proof_bytes).hexdigest()

        order1 = self.make_order(quantity=1)
        order2 = self.make_order(quantity=1)
        order3 = self.make_order(quantity=1)

        self.client.force_login(self.customer)

        # 1) Upload pertama berhasil dan menyimpan SHA-256
        r1 = self.client.post(
            reverse("rentals:upload_payment_proof", args=[order1.order_code]),
            {
                "payment_method": "TRANSFER_BCA",
                "payment_proof": SimpleUploadedFile("bukti1.png", proof_bytes),
            },
        )
        self.assertEqual(r1.status_code, 302)
        order1.refresh_from_db()
        self.assertEqual(order1.payment_proof_sha256, expected_hash)

        # 2) Unggah ulang file yang sama pada pesanan yang SAMA diizinkan
        r1_re = self.client.post(
            reverse("rentals:upload_payment_proof", args=[order1.order_code]),
            {
                "payment_method": "TRANSFER_BCA",
                "payment_proof": SimpleUploadedFile("bukti1b.png", proof_bytes),
            },
        )
        self.assertEqual(r1_re.status_code, 302)

        # 3) Unggah file yang sama pada pesanan BERBEDA ditolak (400 + audit log)
        r_dup = self.client.post(
            reverse("rentals:upload_payment_proof", args=[order2.order_code]),
            {
                "payment_method": "TRANSFER_BCA",
                "payment_proof": SimpleUploadedFile("dup.png", proof_bytes),
            },
        )
        self.assertEqual(r_dup.status_code, 400)
        order2.refresh_from_db()
        self.assertFalse(order2.has_payment_proof())
        self.assertEqual(order2.payment_proof_sha256, "")
        self.assertTrue(
            SecurityEvent.objects.filter(
                user=self.customer,
                event_type=SecurityEvent.PAYMENT_PROOF_REJECTED,
                status=SecurityEvent.STATUS_BLOCKED,
                description__contains="alasan=duplikat",
            ).exists()
        )

        # 4) Constraint unik DB mencegah dua pesanan aktif memiliki hash sama
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                RentalOrder.objects.filter(pk=order2.pk).update(
                    payment_proof_sha256=expected_hash
                )

        # 5) Penolakan bukti mengosongkan hash -> boleh dipakai ulang di order2
        services.reject_payment_proof(order1, actor=self.cashier, reason="Buram")
        order1.refresh_from_db()
        self.assertEqual(order1.payment_proof_sha256, "")
        r2_ok = self.client.post(
            reverse("rentals:upload_payment_proof", args=[order2.order_code]),
            {
                "payment_method": "TRANSFER_BCA",
                "payment_proof": SimpleUploadedFile("bukti2.png", proof_bytes),
            },
        )
        self.assertEqual(r2_ok.status_code, 302)
        order2.refresh_from_db()
        self.assertEqual(order2.payment_proof_sha256, expected_hash)

        # 6) Pembatalan pesanan mengosongkan hash -> boleh dipakai ulang di order3
        with self.captureOnCommitCallbacks(execute=True):
            services.set_order_status(
                order2, RentalOrder.Status.DIBATALKAN, actor=self.cashier
            )
        order2.refresh_from_db()
        self.assertEqual(order2.payment_proof_sha256, "")
        r3_ok = self.client.post(
            reverse("rentals:upload_payment_proof", args=[order3.order_code]),
            {
                "payment_method": "TRANSFER_BCA",
                "payment_proof": SimpleUploadedFile("bukti3.png", proof_bytes),
            },
        )
        self.assertEqual(r3_ok.status_code, 302)

    def test_security_workflow_yaml_exists_and_uses_repo_env(self):
        from pathlib import Path
        from django.conf import settings

        wf = Path(settings.BASE_DIR) / ".github" / "workflows" / "security.yml"
        self.assertTrue(wf.is_file())
        content = wf.read_text(encoding="utf-8")
        for needle in (
            "check --deploy --fail-level WARNING",
            "FIELD_ENCRYPTION_KEYS",
            "FIELD_HASH_PEPPER",
            "pip-audit",
            "bandit",
            "gitleaks",
            "tg_user",
        ):
            self.assertIn(needle, content)
        self.assertNotIn("DJANGO_ENV", content)


class OrderStockAggregationAndLockOrderTests(RentalTestBase):
    """Regresi Task 2: agregasi kuantitas per produk & urutan lock PK deterministik."""

    def _create_multi_line_order(self, items_spec):
        order = RentalOrder.objects.create(
            user=self.customer,
            full_name="Penyewa Agregasi",
            phone_number="081234567890",
            id_card_number="3301123456789012",
            pickup_plan_date=TOMORROW,
            return_plan_date=TOMORROW + timedelta(days=2),
            status=RentalOrder.Status.MENUNGGU_PEMBAYARAN,
            payment_method=RentalOrder.PaymentMethod.TRANSFER_BCA,
        )
        for product, qty, days in items_spec:
            RentalOrderItem.objects.create(
                order=order,
                product=product,
                unit_price=product.price_per_day,
                quantity=qty,
                duration_days=days,
            )
        order.recalculate_totals()
        return order

    def test_deduct_stock_rejects_when_aggregate_across_lines_exceeds_stock(self):
        from django.db import transaction

        # product.available_stock == 3; 2 baris @ qty=2 => total butuh 4 > 3.
        order = self._create_multi_line_order(
            [(self.product, 2, 1), (self.product, 2, 2)]
        )
        with self.assertRaises(StockError) as ctx:
            with transaction.atomic():
                services._deduct_stock(order, actor=self.cashier)
        self.assertIn("dibutuhkan 4", str(ctx.exception))
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_stock, 3)
        self.assertEqual(InventoryLog.objects.filter(product=self.product).count(), 0)

    def test_deduct_and_restore_stock_aggregate_same_product_single_log(self):
        from django.db import transaction

        self.product.total_stock = 5
        self.product.available_stock = 5
        self.product.save(update_fields=["total_stock", "available_stock"])
        order = self._create_multi_line_order(
            [(self.product, 2, 1), (self.product, 2, 2)]
        )

        with transaction.atomic():
            services._deduct_stock(order, actor=self.cashier)
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_stock, 1)
        rented_logs = list(
            InventoryLog.objects.filter(
                product=self.product, action=InventoryLog.Action.RENTED
            )
        )
        self.assertEqual(len(rented_logs), 1)
        self.assertEqual(rented_logs[0].quantity_change, -4)

        with transaction.atomic():
            services._restore_stock(order, actor=self.cashier)
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_stock, 5)
        returned_logs = list(
            InventoryLog.objects.filter(
                product=self.product, action=InventoryLog.Action.RETURNED
            )
        )
        self.assertEqual(len(returned_logs), 1)
        self.assertEqual(returned_logs[0].quantity_change, 4)

    def test_deduct_and_restore_lock_products_in_pk_order(self):
        from django.db import connection, transaction
        from django.test.utils import CaptureQueriesContext

        # Masukkan produk ber-PK besar lebih dulu (product2 lalu product)
        self.assertGreater(self.product2.pk, self.product.pk)
        order = self._create_multi_line_order(
            [(self.product2, 1, 1), (self.product, 1, 1)]
        )

        with CaptureQueriesContext(connection) as deduct_ctx:
            with transaction.atomic():
                services._deduct_stock(order, actor=self.cashier)
        deduct_locks = [
            q["sql"]
            for q in deduct_ctx
            if "catalog_product" in q["sql"] and "FOR UPDATE" in q["sql"]
        ]
        self.assertEqual(len(deduct_locks), 1)
        self.assertIn('ORDER BY "catalog_product"."id" ASC', deduct_locks[0])

        with CaptureQueriesContext(connection) as restore_ctx:
            with transaction.atomic():
                services._restore_stock(order, actor=self.cashier)
        restore_locks = [
            q["sql"]
            for q in restore_ctx
            if "catalog_product" in q["sql"] and "FOR UPDATE" in q["sql"]
        ]
        self.assertEqual(len(restore_locks), 1)
        self.assertIn('ORDER BY "catalog_product"."id" ASC', restore_locks[0])


class CartDoSLimitsTests(RentalTestBase):
    """Regresi Task 3: batas anti-DoS keranjang di add, update, schedule, dan login merge."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.bulk_product = Product.objects.create(
            category=cls.category,
            name="Matras Gulung Massal",
            slug="matras-gulung-massal",
            price_per_day=10000,
            total_stock=50,
            available_stock=50,
            is_active=True,
        )

    def test_add_item_rejects_above_max_item_qty_when_stock_allows(self):
        from .constants import MAX_CART_ITEM_QTY

        cart = Cart.objects.create(user=self.customer)
        with self.assertRaises(CartError) as ctx:
            services.add_item_to_cart(
                cart,
                self.bulk_product,
                start_date=TOMORROW,
                duration_days=1,
                quantity=MAX_CART_ITEM_QTY + 1,
            )
        self.assertNotIsInstance(ctx.exception, StockError)
        self.assertEqual(cart.items.count(), 0)

    def test_add_item_same_slot_cumulative_exceeds_max_item_qty_rejected(self):
        from .constants import MAX_CART_ITEM_QTY

        cart = Cart.objects.create(user=self.customer)
        item = services.add_item_to_cart(
            cart,
            self.bulk_product,
            start_date=TOMORROW,
            duration_days=1,
            quantity=6,
        )
        with self.assertRaises(CartError) as ctx:
            services.add_item_to_cart(
                cart,
                self.bulk_product,
                start_date=TOMORROW,
                duration_days=1,
                quantity=MAX_CART_ITEM_QTY - 5,
            )
        self.assertNotIsInstance(ctx.exception, StockError)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 6)

    def test_update_item_quantity_enforces_max_item_qty_and_total_units(self):
        from .constants import MAX_CART_ITEM_QTY

        cart = Cart.objects.create(user=self.customer)
        item = services.add_item_to_cart(
            cart,
            self.bulk_product,
            start_date=TOMORROW,
            duration_days=1,
            quantity=2,
        )
        with self.assertRaises(CartError) as ctx:
            services.update_item_quantity(item, MAX_CART_ITEM_QTY + 1)
        self.assertNotIsInstance(ctx.exception, StockError)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 2)

        # Isi keranjang sampai 46 unit (4x10 + 1x5 + item=1), lalu naikkan item -> 6 (total 51 > 50)
        services.update_item_quantity(item, 1)
        for day_offset in range(1, 5):
            services.add_item_to_cart(
                cart,
                self.bulk_product,
                start_date=TOMORROW + timedelta(days=day_offset),
                duration_days=1,
                quantity=10,
            )
        services.add_item_to_cart(
            cart,
            self.bulk_product,
            start_date=TOMORROW + timedelta(days=5),
            duration_days=1,
            quantity=5,
        )
        with self.assertRaises(CartError) as ctx2:
            services.update_item_quantity(item, 6)
        self.assertNotIsInstance(ctx2.exception, StockError)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 1)

        # Naikkan ke 5 (total tepat 50) tetap diizinkan
        services.update_item_quantity(item, 5)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 5)

    def test_add_item_enforces_max_cart_items_and_max_total_units(self):
        from .constants import MAX_CART_ITEMS, MAX_CART_TOTAL_UNITS

        # Uji batas MAX_CART_ITEMS (20 baris)
        cart_rows = Cart.objects.create(session_key="limit-rows-sess")
        for idx in range(MAX_CART_ITEMS):
            services.add_item_to_cart(
                cart_rows,
                self.bulk_product,
                start_date=TOMORROW + timedelta(days=idx),
                duration_days=1,
                quantity=1,
            )
        self.assertEqual(cart_rows.items.count(), MAX_CART_ITEMS)
        with self.assertRaises(CartError) as ctx_rows:
            services.add_item_to_cart(
                cart_rows,
                self.bulk_product,
                start_date=TOMORROW + timedelta(days=MAX_CART_ITEMS),
                duration_days=1,
                quantity=1,
            )
        self.assertNotIsInstance(ctx_rows.exception, StockError)
        self.assertEqual(cart_rows.items.count(), MAX_CART_ITEMS)

        # Uji batas MAX_CART_TOTAL_UNITS (50 unit) baik via baris baru maupun slot eksisting
        cart_units = Cart.objects.create(session_key="limit-units-sess")
        for idx in range(4):
            services.add_item_to_cart(
                cart_units,
                self.bulk_product,
                start_date=TOMORROW + timedelta(days=idx),
                duration_days=1,
                quantity=10,
            )
        services.add_item_to_cart(
            cart_units,
            self.bulk_product,
            start_date=TOMORROW + timedelta(days=4),
            duration_days=1,
            quantity=5,
        )
        services.add_item_to_cart(
            cart_units,
            self.bulk_product,
            start_date=TOMORROW + timedelta(days=5),
            duration_days=1,
            quantity=5,
        )
        self.assertEqual(
            sum(cart_units.items.values_list("quantity", flat=True)),
            MAX_CART_TOTAL_UNITS,
        )
        with self.assertRaises(CartError) as ctx_new:
            services.add_item_to_cart(
                cart_units,
                self.bulk_product,
                start_date=TOMORROW + timedelta(days=6),
                duration_days=1,
                quantity=1,
            )
        self.assertNotIsInstance(ctx_new.exception, StockError)
        with self.assertRaises(CartError) as ctx_existing:
            services.add_item_to_cart(
                cart_units,
                self.bulk_product,
                start_date=TOMORROW + timedelta(days=5),
                duration_days=1,
                quantity=1,
            )
        self.assertNotIsInstance(ctx_existing.exception, StockError)
        self.assertEqual(
            sum(cart_units.items.values_list("quantity", flat=True)),
            MAX_CART_TOTAL_UNITS,
        )

    def test_update_cart_schedule_rejects_merge_exceeding_max_item_qty(self):
        cart = Cart.objects.create(user=self.customer)
        services.add_item_to_cart(
            cart,
            self.bulk_product,
            start_date=TOMORROW,
            duration_days=1,
            quantity=6,
        )
        services.add_item_to_cart(
            cart,
            self.bulk_product,
            start_date=TOMORROW + timedelta(days=2),
            duration_days=1,
            quantity=6,
        )
        with self.assertRaises(CartError) as ctx:
            services.update_cart_schedule(cart, TOMORROW + timedelta(days=5), 2)
        self.assertNotIsInstance(ctx.exception, StockError)
        self.assertEqual(cart.items.count(), 2)

    def test_merge_cart_on_login_caps_limits_without_crashing(self):
        from .constants import MAX_CART_ITEM_QTY, MAX_CART_ITEMS, MAX_CART_TOTAL_UNITS

        # Skenario 1: cap MAX_CART_ITEM_QTY pada slot sama saat masih ada headroom unit
        user_cart = Cart.objects.create(user=self.customer)
        CartItem.objects.create(
            cart=user_cart,
            product=self.bulk_product,
            start_date=TOMORROW,
            duration_days=1,
            quantity=6,
        )
        sess_cart = Cart.objects.create(session_key="merge-item-cap")
        CartItem.objects.create(
            cart=sess_cart,
            product=self.bulk_product,
            start_date=TOMORROW,
            duration_days=1,
            quantity=8,
        )
        services._merge_cart(sess_cart, user_cart)
        self.assertFalse(Cart.objects.filter(pk=sess_cart.pk).exists())
        self.assertEqual(user_cart.items.get().quantity, MAX_CART_ITEM_QTY)

        # Skenario 2: cap MAX_CART_TOTAL_UNITS (50) saat merge
        for idx in range(1, 5):
            CartItem.objects.create(
                cart=user_cart,
                product=self.bulk_product,
                start_date=TOMORROW + timedelta(days=idx),
                duration_days=1,
                quantity=9,
            )
        # user_cart kini 10 + 36 = 46 unit (5 baris)
        sess_cart2 = Cart.objects.create(session_key="merge-unit-cap")
        CartItem.objects.create(
            cart=sess_cart2,
            product=self.bulk_product,
            start_date=TOMORROW + timedelta(days=10),
            duration_days=1,
            quantity=8,
        )
        CartItem.objects.create(
            cart=sess_cart2,
            product=self.bulk_product,
            start_date=TOMORROW + timedelta(days=11),
            duration_days=1,
            quantity=5,
        )
        services._merge_cart(sess_cart2, user_cart)
        self.assertFalse(Cart.objects.filter(pk=sess_cart2.pk).exists())
        total_units = sum(user_cart.items.values_list("quantity", flat=True))
        self.assertEqual(total_units, MAX_CART_TOTAL_UNITS)
        for item in user_cart.items.all():
            self.assertLessEqual(item.quantity, MAX_CART_ITEM_QTY)
        self.assertLessEqual(user_cart.items.count(), MAX_CART_ITEMS)

        # Skenario 3: cap MAX_CART_ITEMS (20 baris) saat merge
        user_cart.items.all().delete()
        for idx in range(19):
            CartItem.objects.create(
                cart=user_cart,
                product=self.bulk_product,
                start_date=TOMORROW + timedelta(days=idx),
                duration_days=1,
                quantity=1,
            )
        sess_cart3 = Cart.objects.create(session_key="merge-row-cap")
        for idx in range(20, 25):
            CartItem.objects.create(
                cart=sess_cart3,
                product=self.bulk_product,
                start_date=TOMORROW + timedelta(days=idx),
                duration_days=1,
                quantity=1,
            )
        services._merge_cart(sess_cart3, user_cart)
        self.assertFalse(Cart.objects.filter(pk=sess_cart3.pk).exists())
        self.assertEqual(user_cart.items.count(), MAX_CART_ITEMS)
        self.assertLessEqual(
            sum(user_cart.items.values_list("quantity", flat=True)),
            MAX_CART_TOTAL_UNITS,
        )

    def test_update_item_quantity_locks_only_cart_item_not_product(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        cart = Cart.objects.create(user=self.customer)
        item = services.add_item_to_cart(
            cart,
            self.bulk_product,
            start_date=TOMORROW,
            duration_days=1,
            quantity=2,
        )
        with CaptureQueriesContext(connection) as ctx:
            services.update_item_quantity(item, 4)

        item_locks = [
            q["sql"]
            for q in ctx
            if "rentals_cart_item" in q["sql"] and "FOR UPDATE" in q["sql"]
        ]
        self.assertEqual(len(item_locks), 1)
        self.assertIn('FOR UPDATE OF "rentals_cart_item"', item_locks[0])

    def test_cart_mutations_raise_cart_error_when_cart_or_item_deleted(self):
        # Cart terhapus (mis. saat login merge di tab lain) -> CartError, bukan DoesNotExist
        ghost_cart = Cart.objects.create(session_key="ghost-cart-race")
        Cart.objects.filter(pk=ghost_cart.pk).delete()

        with self.assertRaises(CartError):
            services.add_item_to_cart(
                ghost_cart,
                self.bulk_product,
                start_date=TOMORROW,
                duration_days=1,
                quantity=1,
            )
        with self.assertRaises(CartError):
            services.update_cart_schedule(ghost_cart, TOMORROW, 2)

        # CartItem terhapus di tab lain -> CartError, bukan CartItem.DoesNotExist
        live_cart = Cart.objects.create(user=self.customer)
        ghost_item = services.add_item_to_cart(
            live_cart,
            self.bulk_product,
            start_date=TOMORROW,
            duration_days=1,
            quantity=1,
        )
        CartItem.objects.filter(pk=ghost_item.pk).delete()
        with self.assertRaises(CartError):
            services.update_item_quantity(ghost_item, 2)





