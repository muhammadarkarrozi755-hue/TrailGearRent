"""Unit tests untuk model, seeder, dan views aplikasi catalog."""

from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db.models import Count
from django.test import TestCase
from django.urls import reverse

from .models import Category, InventoryLog, Product


class CatalogModelTests(TestCase):
    """Pengujian model Category, Product, dan InventoryLog."""

    def setUp(self):
        self.category = Category.objects.create(
            name="Carrier 50L - 100L",
            slug="Carrier",
            order=1,
        )

    def test_create_product_and_properties(self):
        p = Product.objects.create(
            category=self.category,
            name="Carrier Osprey Atmos 65L",
            slug="Carrier-Osprey-Atmos-65L",
            price_per_day=95000,
            total_stock=5,
            available_stock=4,
            image_filename="products_gIVPh1AX193uQVzBUZpT.jpg",
        )
        self.assertEqual(p.formatted_price, "Rp 95.000")
        self.assertTrue(p.in_stock)
        self.assertEqual(
            p.get_image_url(),
            "/static/assets/img/product/products_gIVPh1AX193uQVzBUZpT.jpg",
        )

    def test_available_stock_cannot_exceed_total_stock(self):
        p = Product(
            category=self.category,
            name="Tenda Invalid",
            slug="tenda-invalid",
            price_per_day=30000,
            total_stock=3,
            available_stock=5,
        )
        with self.assertRaises(ValidationError):
            p.full_clean()

    def test_seed_catalog_command_populates_max_7_per_category(self):
        call_command("seed_catalog", "--reset")
        self.assertEqual(Category.objects.count(), 23)
        self.assertEqual(Product.objects.count(), 156)
        self.assertEqual(InventoryLog.objects.count(), 156)

        cats = Category.objects.annotate(c=Count("products"))
        for cat in cats:
            self.assertLessEqual(cat.c, 7, f"Kategori {cat.name} melebihi 7 barang")
            self.assertGreaterEqual(cat.c, 1, f"Kategori {cat.name} kosong")


class CatalogViewTests(TestCase):
    """Pengujian halaman beranda, /products/, filter, pencarian, jadwal, dan detail produk."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_catalog", "--reset")

    def test_home_renders_featured_products_from_db(self):
        resp = self.client.get(reverse("home"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.context["featured_products"]), 16)
        self.assertContains(resp, "Carrier - Quenstown - 50L - Coklat Muda")

    def test_product_list_renders_paginated_items_and_categories(self):
        resp = self.client.get(reverse("catalog:product_list"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.context["categories"]), 23)
        self.assertEqual(resp.context["paginator"].count, 156)
        self.assertEqual(len(resp.context["products"]), 20)
        self.assertContains(resp, "Daftar Peralatan")

    def test_product_list_filter_by_category_and_search(self):
        url = reverse("catalog:product_list")
        resp = self.client.get(url, {"cat": ["Carrier", "Tenda4Orang"]})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["paginator"].count, 14)

        resp_search = self.client.get(url, {"q": "Osprey"})
        self.assertEqual(resp_search.status_code, 200)
        self.assertGreaterEqual(resp_search.context["paginator"].count, 1)
        for p in resp_search.context["products"]:
            self.assertIn("osprey", p.name.lower())

    def test_product_list_schedule_and_sorting(self):
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        url = reverse("catalog:product_list")
        resp = self.client.get(url, {"tgl": tomorrow, "durasi": "3", "sort": "termurah"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["schedule"]["duration"], 3)
        prices = [p.price_per_day for p in resp.context["products"]]
        self.assertEqual(prices, sorted(prices))

    def test_product_detail_page(self):
        product = Product.objects.first()
        url = reverse("catalog:product_detail", kwargs={"slug": product.slug})
        resp = self.client.get(url, {"durasi": "4"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, product.name)
        self.assertContains(resp, "https://wa.me/6283129724187?text=")
        self.assertContains(resp, "Tanya via WhatsApp")
        self.assertEqual(resp.context["estimated_total"], product.price_per_day * 4)


class SiteInfoAndFooterPagesTests(TestCase):
    """Pengujian kontak WA resmi, alamat Cilacap, 6 halaman footer, dan header/footer seragam."""

    EXPECTED_ADDRESS = (
        "Jl. Dr. Soetomo No.1, Karangcengis, Sidakaya, "
        "Kec. Cilacap Sel., Kabupaten Cilacap, Jawa Tengah 53212"
    )
    EXPECTED_WA_DISPLAY = "+62 831-2972-4187"
    EXPECTED_WA_PREFIX = "https://wa.me/6283129724187"

    def test_six_info_pages_render_correctly(self):
        pages = [
            ("catalog:page_cara_sewa", "Cara Sewa"),
            ("catalog:page_cara_jadi_member", "Cara Jadi Member"),
            ("catalog:page_cara_pengembalian", "Cara Pengembalian"),
            ("catalog:page_syarat_ketentuan", "Syarat dan Ketentuan"),
            ("catalog:page_tentang_kami", "Tentang Kami"),
            ("catalog:page_kontak", "Kontak Kami"),
        ]
        for url_name, title in pages:
            with self.subTest(url_name=url_name):
                resp = self.client.get(reverse(url_name))
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, title)
                self.assertContains(resp, self.EXPECTED_ADDRESS)
                self.assertContains(resp, self.EXPECTED_WA_DISPLAY)
                self.assertContains(resp, self.EXPECTED_WA_PREFIX)
                self.assertNotContains(resp, "foresta.adv")
                self.assertNotContains(resp, "Jl. xxx")
                self.assertNotContains(resp, "Lorem ipsum")

    def test_info_pages_reflect_real_rental_rules(self):
        from rentals.constants import LATE_FEE_PER_DAY

        fee = f"Rp {LATE_FEE_PER_DAY:,}".replace(",", ".")
        for url_name in ("catalog:page_cara_pengembalian", "catalog:page_syarat_ketentuan"):
            with self.subTest(url_name=url_name):
                self.assertContains(self.client.get(reverse(url_name)), fee)
        self.assertContains(self.client.get(reverse("catalog:page_cara_sewa")), "KTP asli")

    def test_home_and_auth_pages_use_unified_contacts_and_live_cart(self):
        for url in [reverse("home"), reverse("accounts:login"), reverse("accounts:register")]:
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, self.EXPECTED_ADDRESS)
                self.assertContains(resp, self.EXPECTED_WA_DISPLAY)
                self.assertContains(resp, self.EXPECTED_WA_PREFIX)
                self.assertContains(resp, reverse("rentals:cart_detail"))
                self.assertContains(resp, reverse("catalog:page_cara_sewa"))
                self.assertContains(resp, reverse("catalog:page_kontak"))
                self.assertNotContains(resp, "Jl. xxx")
                self.assertNotContains(resp, "foresta.adv")

    def test_login_forgot_password_links_to_whatsapp(self):
        resp = self.client.get(reverse("accounts:login"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Lupa password? Hubungi admin via WhatsApp")
        self.assertContains(resp, "reset%20password")


class P1CatalogAdminAndSafeImageTests(TestCase):
    """Regresi P1 AUD-H08: hardening ProductAdmin, InventoryLogAdmin, model clean, & tag <img>."""

    def setUp(self):
        from django.contrib.auth import get_user_model
        from accounts.roles import ROLE_ADMIN, assign_role

        User = get_user_model()
        self.category = Category.objects.create(name="Tenda Uji", slug="tenda-uji", order=1)
        self.product = Product.objects.create(
            category=self.category,
            name="Tenda Aman 2P",
            slug="tenda-aman-2p",
            price_per_day=30000,
            total_stock=4,
            available_stock=4,
            image_filename="tenda_test.jpg",
        )
        self.admin = User.objects.create_user(
            username="adm_cat_p1",
            email="adm_cat_p1@example.com",
            password="Kuat!Sekali2026",
            is_staff=True,
        )
        assign_role(self.admin, ROLE_ADMIN)
        self.su = User.objects.create_superuser(
            username="su_cat_p1",
            email="su_cat_p1@example.com",
            password="Kuat!Sekali2026",
        )

    def test_aud_h08_product_admin_blocks_svg_upload_css_injection_and_stock_edit(self):
        import shutil
        import tempfile
        from django.core.exceptions import ValidationError
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings

        self.client.force_login(self.admin)

        tmpdir = tempfile.mkdtemp(prefix="tg_p1_media_")
        try:
            with override_settings(MEDIA_ROOT=tmpdir):
                svg_file = SimpleUploadedFile(
                    "bad.svg",
                    b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
                    content_type="image/svg+xml",
                )
                res_svg = self.client.post(
                    "/admin/catalog/product/add/",
                    {
                        "category": self.category.pk,
                        "name": "Produk SVG",
                        "slug": "produk-svg",
                        "price_per_day": 25000,
                        "price_type": "FLAT",
                        "total_stock": 2,
                        "available_stock": 2,
                        "condition": "SANGAT_BAIK",
                        "image": svg_file,
                        "is_active": "on",
                    },
                )
                self.assertEqual(res_svg.status_code, 200)
                self.assertFalse(Product.objects.filter(name="Produk SVG").exists())
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

        res_css = self.client.post(
            "/admin/catalog/product/add/",
            {
                "category": self.category.pk,
                "name": "Produk CSS",
                "slug": "produk-css",
                "price_per_day": 25000,
                "price_type": "FLAT",
                "total_stock": 2,
                "available_stock": 2,
                "condition": "SANGAT_BAIK",
                "image_filename": "x.jpg');border:1px solid red;/*",
                "is_active": "on",
            },
        )
        self.assertEqual(res_css.status_code, 200)
        self.assertFalse(Product.objects.filter(name="Produk CSS").exists())

        # Model.full_clean() sendiri juga wajib menolak payload CSS pada image_filename
        bad_prod = Product(
            category=self.category,
            name="Model Bad CSS",
            slug="model-bad-css",
            price_per_day=10000,
            total_stock=1,
            available_stock=1,
            image_filename="x.jpg');border:1px solid red;/*",
        )
        with self.assertRaises(ValidationError):
            bad_prod.full_clean()

        # Tambah produk valid via ProductAdmin tetap menyimpan stok awal + InventoryLog(RESTOCK)
        res_add = self.client.post(
            "/admin/catalog/product/add/",
            {
                "category": self.category.pk,
                "name": "Kompor Valid Admin",
                "slug": "kompor-valid-admin",
                "price_per_day": 15000,
                "price_type": "FLAT",
                "total_stock": 3,
                "available_stock": 3,
                "condition": "SANGAT_BAIK",
                "image_filename": "kompor.jpg",
                "is_active": "on",
            },
        )
        self.assertEqual(res_add.status_code, 302)
        created_prod = Product.objects.get(slug="kompor-valid-admin")
        self.assertEqual(created_prod.total_stock, 3)
        self.assertEqual(created_prod.available_stock, 3)
        self.assertTrue(
            InventoryLog.objects.filter(
                product=created_prod,
                action=InventoryLog.Action.RESTOCK,
                stock_after=3,
            ).exists()
        )

        # Edit lewat ProductAdmin tidak boleh mengubah stok eksisting
        res_edit = self.client.post(
            f"/admin/catalog/product/{self.product.pk}/change/",
            {
                "category": self.category.pk,
                "name": "Tenda Aman 2P Updated",
                "slug": self.product.slug,
                "price_per_day": 35000,
                "price_type": "FLAT",
                "total_stock": 99,
                "available_stock": 99,
                "condition": "SANGAT_BAIK",
                "image_filename": "tenda_test.jpg",
                "is_active": "on",
            },
        )
        self.assertEqual(res_edit.status_code, 302)
        self.product.refresh_from_db()
        self.assertEqual(self.product.name, "Tenda Aman 2P Updated")
        self.assertEqual(self.product.total_stock, 4)
        self.assertEqual(self.product.available_stock, 4)

    def test_aud_h08_inventory_log_admin_is_strictly_readonly_even_for_superuser(self):
        from django.contrib.admin.sites import AdminSite
        from django.test import RequestFactory
        from catalog.admin import InventoryLogAdmin

        log = InventoryLog.objects.create(
            product=self.product,
            changed_by=self.admin,
            action=InventoryLog.Action.RESTOCK,
            quantity_change=4,
            stock_before=0,
            stock_after=4,
            notes="Stok awal",
        )
        ila = InventoryLogAdmin(InventoryLog, AdminSite())
        req_su = RequestFactory().post("/admin/catalog/inventorylog/")
        req_su.user = self.su
        self.assertFalse(ila.has_add_permission(req_su))
        self.assertFalse(ila.has_change_permission(req_su, log))
        self.assertFalse(ila.has_delete_permission(req_su, log))

        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.get(f"/admin/catalog/inventorylog/{log.pk}/delete/").status_code,
            403,
        )

    def test_aud_h08_product_templates_render_img_tags_without_inline_background_image(self):
        from datetime import date, timedelta
        from rentals.models import Cart
        from rentals import services as rental_services

        cart = Cart.objects.create(user=self.admin)
        rental_services.add_item_to_cart(
            cart, self.product, start_date=date.today() + timedelta(days=1), duration_days=1, quantity=1
        )
        self.client.force_login(self.admin)

        for url in (
            reverse("catalog:product_list"),
            reverse("catalog:product_detail", args=[self.product.slug]),
            reverse("rentals:cart_detail"),
            reverse("accounts:admin_products"),
        ):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            html = resp.content.decode("utf-8")
            self.assertNotIn("background-image:url(", html, f"Masih ada background-image di {url}")
            self.assertIn(f'src="{self.product.get_image_url()}"', html, f"Tag <img> hilang di {url}")

    def test_review_product_clean_does_not_open_missing_persisted_image_but_still_blocks_uploaded_svg(self):
        from django.core.exceptions import ValidationError
        from django.core.files.uploadedfile import SimpleUploadedFile

        persisted = Product(
            category=self.category,
            name="Persisted Missing Media",
            slug="persisted-missing-media",
            price_per_day=15000,
            total_stock=2,
            available_stock=2,
            image="products/does_not_exist_on_disk.png",
        )
        # Tidak boleh membuka berkas di disk atau melempar FileNotFoundError
        persisted.full_clean()

        svg_prod = Product(
            category=self.category,
            name="Uploaded SVG Model",
            slug="uploaded-svg-model",
            price_per_day=15000,
            total_stock=2,
            available_stock=2,
            image=SimpleUploadedFile(
                "evil.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>", content_type="image/svg+xml"
            ),
        )
        with self.assertRaises(ValidationError):
            svg_prod.full_clean()


class FrontendAssetAndMetadataTests(TestCase):
    """Regresi Task 1: bug path main.js, meta description Cilacap-Banyumas, & cache-busting JS."""

    def test_home_meta_description_uses_cilacap_banyumas_not_jadetabek(self):
        resp = self.client.get(reverse("home"))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertNotIn("JADETABEK", html)
        self.assertIn("Cilacap-Banyumas", html)
        self.assertRegex(
            html,
            r'<meta\s+name="description"\s+content="[^"]*Cilacap-Banyumas[^"]*"',
        )

    def test_main_js_uses_absolute_static_paths_for_testimonial_assets(self):
        from pathlib import Path
        from django.conf import settings

        base = Path(settings.BASE_DIR)
        main_js = (base / "static/assets/js/main.js").read_text(encoding="utf-8")
        self.assertIn("/static/assets/img/icons/star-black.svg", main_js)
        self.assertIn("/static/assets/img/avatar/avatar.jpg", main_js)
        self.assertNotIn('src="assets/img/', main_js)
        self.assertNotIn('"assets/img/', main_js)
        self.assertTrue((base / "static/assets/img/icons/star-black.svg").is_file())
        self.assertTrue((base / "static/assets/img/avatar/avatar.jpg").is_file())

    def test_rendered_script_tags_include_static_version_query(self):
        import re
        from django.conf import settings

        ver = getattr(settings, "STATIC_ASSET_VERSION", "")
        self.assertTrue(bool(ver), "STATIC_ASSET_VERSION harus diset di settings.")

        for url in (
            reverse("home"),
            reverse("catalog:product_list"),
            reverse("rentals:cart_detail"),
        ):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            html = resp.content.decode("utf-8")
            srcs = re.findall(r'<script\b[^>]*\bsrc=["\']([^"\']+)["\']', html, flags=re.I)
            static_srcs = [s for s in srcs if "/static/" in s]
            self.assertGreaterEqual(len(static_srcs), 3, f"Script static kurang di {url}")
            for src in static_srcs:
                self.assertTrue(
                    src.endswith(f"?v={ver}"),
                    f"Script {src} di {url} belum memiliki ?v={ver}",
                )
