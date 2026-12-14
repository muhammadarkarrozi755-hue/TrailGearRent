"""Routing aplikasi catalog TrailGear."""

from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    path("products/", views.product_list, name="product_list"),
    path("product/<slug:slug>/", views.product_detail, name="product_detail"),
    path(
        "media/products/<str:filename>",
        views.product_media_file,
        name="product_media",
    ),
    # Halaman Informasi, Tentang TrailGear, & Layanan Bantuan (Footer & Navbar)
    path("cara-sewa/", views.info_page, {"page_key": "cara-sewa"}, name="page_cara_sewa"),
    path(
        "cara-jadi-member/",
        views.info_page,
        {"page_key": "cara-jadi-member"},
        name="page_cara_jadi_member",
    ),
    path(
        "cara-pengembalian/",
        views.info_page,
        {"page_key": "cara-pengembalian"},
        name="page_cara_pengembalian",
    ),
    path(
        "syarat-dan-ketentuan/",
        views.info_page,
        {"page_key": "syarat-dan-ketentuan"},
        name="page_syarat_ketentuan",
    ),
    path(
        "tentang-kami/",
        views.info_page,
        {"page_key": "tentang-kami"},
        name="page_tentang_kami",
    ),
    path("kontak/", views.info_page, {"page_key": "kontak"}, name="page_kontak"),
]
