"""Routing aplikasi accounts TrailGear."""

from django.conf import settings
from django.urls import path

from . import views

app_name = "accounts"

_raw_staff = getattr(settings, "STAFF_PORTAL_PREFIX", "dashboard/").strip("/")
_STAFF = f"{_raw_staff}/" if _raw_staff else "dashboard/"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("register/", views.register, name="register"),
    path("logout/", views.logout_view, name="logout"),
    path(f"{_STAFF}admin/", views.admin_dashboard, name="admin_dashboard"),
    path(f"{_STAFF}admin/users/", views.admin_users, name="admin_users"),
    path(f"{_STAFF}admin/users/add/", views.admin_user_add, name="admin_user_add"),
    path(
        f"{_STAFF}admin/users/<int:user_id>/manage/",
        views.admin_user_manage,
        name="admin_user_manage",
    ),
    path(f"{_STAFF}admin/staff/", views.admin_staff, name="admin_staff"),
    path(
        f"{_STAFF}admin/users/<int:user_id>/toggle/",
        views.admin_user_toggle,
        name="admin_user_toggle",
    ),
    path(f"{_STAFF}admin/products/", views.admin_products, name="admin_products"),
    path(f"{_STAFF}admin/products/add/", views.admin_product_form, name="admin_product_add"),
    path(
        f"{_STAFF}admin/products/<int:product_id>/edit/",
        views.admin_product_form,
        name="admin_product_edit",
    ),
    path(
        f"{_STAFF}admin/products/<int:product_id>/stock/",
        views.admin_product_stock,
        name="admin_product_stock",
    ),
    path(f"{_STAFF}admin/categories/", views.admin_categories, name="admin_categories"),
    path(
        f"{_STAFF}admin/categories/<int:cat_id>/edit/",
        views.admin_categories,
        name="admin_category_edit",
    ),
    path(
        f"{_STAFF}admin/inventory-logs/",
        views.admin_inventory_logs,
        name="admin_inventory_logs",
    ),
    path(f"{_STAFF}admin/rentals/", views.admin_rentals, name="admin_rentals"),
    path(f"{_STAFF}admin/payments/", views.admin_payments, name="admin_payments"),
    path(f"{_STAFF}admin/security/", views.admin_security, name="admin_security"),
    path(
        f"{_STAFF}admin/security/reset-ratelimit/",
        views.admin_reset_ratelimit,
        name="admin_reset_ratelimit",
    ),
    path(f"{_STAFF}admin/reports/", views.admin_reports, name="admin_reports"),
    path(
        f"{_STAFF}admin/settings/",
        views.admin_profile_settings,
        name="admin_profile_settings",
    ),
    path(f"{_STAFF}cashier/", views.cashier_dashboard, name="cashier_dashboard"),
    path(
        f"{_STAFF}cashier/customers/",
        views.cashier_customers,
        name="cashier_customers",
    ),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("settings/", views.settings_view, name="settings"),
    path("transaction/", views.transaction_list, name="transaction_list"),
    path("account/password/", views.password_change, name="password_change"),
]
