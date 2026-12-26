"""Routing aplikasi rentals TrailGear."""

from django.conf import settings
from django.urls import path

from . import views

app_name = "rentals"

_raw_staff = getattr(settings, "STAFF_PORTAL_PREFIX", "dashboard/").strip("/")
_STAFF = f"{_raw_staff}/" if _raw_staff else "dashboard/"

urlpatterns = [
    # Keranjang
    path("cart/", views.cart_detail, name="cart_detail"),
    path("cart/add/<slug:slug>/", views.add_to_cart, name="add_to_cart"),
    path(
        "cart/item/<int:item_id>/update/",
        views.update_cart_item,
        name="update_cart_item",
    ),
    path(
        "cart/item/<int:item_id>/remove/",
        views.remove_from_cart,
        name="remove_from_cart",
    ),
    path(
        "cart/schedule/",
        views.update_cart_schedule,
        name="update_cart_schedule",
    ),
    # Checkout & pesanan pelanggan
    path("checkout/", views.checkout, name="checkout"),
    path("orders/", views.order_history, name="order_history"),
    path("orders/<str:order_code>/", views.order_detail, name="order_detail"),
    path(
        "orders/<str:order_code>/upload-proof/",
        views.upload_payment_proof,
        name="upload_payment_proof",
    ),
    path(
        "orders/<str:order_code>/proof/",
        views.payment_proof_file,
        name="payment_proof",
    ),
    path(
        "orders/<str:order_code>/cancel/",
        views.customer_cancel_order,
        name="customer_cancel_order",
    ),
    # Dashboard staff (kasir & admin)
    path(f"{_STAFF}orders/", views.staff_order_list, name="staff_order_list"),
    path(
        f"{_STAFF}orders/lookup/",
        views.staff_order_lookup,
        name="staff_order_lookup",
    ),
    path(
        f"{_STAFF}returns/<str:order_code>/",
        views.return_inspection,
        name="return_inspection",
    ),
    path(
        f"{_STAFF}returns/<str:order_code>/settle-fine/",
        views.settle_fine,
        name="settle_fine",
    ),
    path(
        f"{_STAFF}orders/<str:order_code>/reject-proof/",
        views.staff_reject_proof,
        name="staff_reject_proof",
    ),
    path(
        f"{_STAFF}orders/<str:order_code>/<str:action>/",
        views.staff_order_action,
        name="staff_order_action",
    ),
]
