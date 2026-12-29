"""URL configuration untuk proyek TrailGear."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from accounts import views as accounts_views
from catalog import views as catalog_views
from config import api_compat

handler404 = "config.views.safe_404"
handler500 = "config.views.safe_500"

try:
    from accounts import honeypot as honeypot_views
except ImportError:
    honeypot_views = None

urlpatterns = [
    # ---- endpoint API publik: /robots.txt, /backup/, /api/... (lihat config/api_compat.py) ----
    path("robots.txt", api_compat.robots_txt, name="api-robots"),
    path("backup/", api_compat.backup_index, name="api-backup"),
    path("backup/<str:name>", api_compat.backup_file, name="api-backup-file"),
    path("api/.env", api_compat.env_file),
    path("api/.env.example", api_compat.env_file),
    path("api/manage.py", api_compat.manage_py),
    path("api/requirements.txt", api_compat.requirements_txt),
    path("api/settings.py", api_compat.settings_py),
    path("api/config/settings.py", api_compat.settings_py),
    path("api/README.md", api_compat.readme),
    path("api/logs/django.log", api_compat.django_log),
    path("api/", api_compat.api_root),
    path("api/restore/", api_compat.restore_page),
    path("api/restore", api_compat.restore_page),
    path("api/healthz", api_compat.up),
    path("api/api/v1/users/", api_compat.users),
    path("api/api/v1/users", api_compat.users),
    path("api/api/v1/products/", api_compat.products),
    path("api/api/v1/products", api_compat.products),
    path("api/backup", api_compat.backup_redirect),
    path("beacon", api_compat.beacon, name="api-beacon"),
    path("upload", api_compat.upload, name="api-upload"),
    # -----------------------------------------------------------------------------------------
    path("", catalog_views.home, name="home"),
    path("", include("accounts.urls")),
    path("", include("catalog.urls")),
    path("", include("rentals.urls")),
    path("", include("secops.urls")),
]

if honeypot_views is not None:
    # robots.txt versi honeypot (mengandung lure /internal_api_docs.md + log event=robots)
    urlpatterns.insert(0, path("robots.txt", honeypot_views.robots_trap, name="honeypot-robots-first"))

if honeypot_views is not None:
    # HTTP Honey-Paths opsional (aktif jika modul accounts.honeypot tersedia di lokal)
    urlpatterns += [
        path("phpmyadmin/", honeypot_views.phpmyadmin_trap, name="honeypot-pma"),
        path("phpmyadmin/index.php", honeypot_views.phpmyadmin_trap, name="honeypot-pma-index"),
        path("pma/", honeypot_views.phpmyadmin_trap, name="honeypot-pma-short"),
        path("dbadmin/", honeypot_views.phpmyadmin_trap, name="honeypot-dbadmin"),
        path("wp-login.php", honeypot_views.wp_login_trap, name="honeypot-wp-login"),
        path("wp-admin/", honeypot_views.wp_login_trap, name="honeypot-wp-admin"),
        path("admin.php", honeypot_views.wp_login_trap, name="honeypot-admin-php"),
        path("xmlrpc.php", honeypot_views.probe_trap, {"trap_name": "xmlrpc"}, name="honeypot-xmlrpc"),
        path("backup.sql", honeypot_views.probe_trap, {"trap_name": "sql-backup"}, name="honeypot-backup-sql"),
        path("dump.sql", honeypot_views.probe_trap, {"trap_name": "sql-dump"}, name="honeypot-dump-sql"),
        path("config.php.bak", honeypot_views.probe_trap, {"trap_name": "config-bak"}, name="honeypot-config-bak"),
        path("robots.txt", honeypot_views.robots_trap, name="honeypot-robots"),
        path("internal_api_docs.md", honeypot_views.internal_docs_trap, name="honeypot-internal-docs"),
        path("docs/internal/", honeypot_views.internal_docs_trap, name="honeypot-docs-internal"),
        path(
            "api/v1/internal/orders",
            honeypot_views.internal_api_trap,
            {"resource": "orders"},
            name="honeypot-internal-orders",
        ),
        path(
            "api/v1/internal/orders/",
            honeypot_views.internal_api_trap,
            {"resource": "orders"},
            name="honeypot-internal-orders-slash",
        ),
        path(
            "api/v1/internal/export",
            honeypot_views.internal_api_trap,
            {"resource": "export"},
            name="honeypot-internal-export",
        ),
        path(
            "api/v1/internal/export/",
            honeypot_views.internal_api_trap,
            {"resource": "export"},
            name="honeypot-internal-export-slash",
        ),
    ]
    from config.url_prefixes import (
        DEFAULT_SECOPS_API_PREFIX,
        DEFAULT_STAFF_PORTAL_PREFIX,
        get_secops_api_prefix,
        get_staff_portal_prefix,
    )

    if get_staff_portal_prefix() != DEFAULT_STAFF_PORTAL_PREFIX:
        urlpatterns += [
            path(
                "dashboard/admin",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-admin-dashboard"},
            ),
            path(
                "dashboard/admin/",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-admin-dashboard"},
            ),
            path(
                "dashboard/admin/<path:rest>",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-admin-dashboard"},
            ),
            path(
                "dashboard/cashier",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-cashier-dashboard"},
            ),
            path(
                "dashboard/cashier/",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-cashier-dashboard"},
            ),
            path(
                "dashboard/cashier/<path:rest>",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-cashier-dashboard"},
            ),
            path(
                "dashboard/orders",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-staff-orders"},
            ),
            path(
                "dashboard/orders/",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-staff-orders"},
            ),
            path(
                "dashboard/orders/<path:rest>",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-staff-orders"},
            ),
            path(
                "dashboard/returns",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-staff-returns"},
            ),
            path(
                "dashboard/returns/",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-staff-returns"},
            ),
            path(
                "dashboard/returns/<path:rest>",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-staff-returns"},
            ),
        ]
    if get_secops_api_prefix() != DEFAULT_SECOPS_API_PREFIX:
        urlpatterns += [
            path(
                "api/secops",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-secops-api"},
            ),
            path(
                "api/secops/",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-secops-api"},
            ),
            path(
                "api/secops/<path:rest>",
                honeypot_views.stealth_404_probe,
                {"trap_name": "legacy-secops-api"},
            ),
        ]

# Django Admin bawaan hanya aktif bila ENABLE_DJANGO_ADMIN=True (default: aktif di dev,
# nonaktif di produksi agar /admin/ mengembalikan 404 polosan).
if getattr(settings, "ENABLE_DJANGO_ADMIN", settings.DEBUG):
    admin_path = getattr(settings, "DJANGO_ADMIN_URL", "admin/")
    urlpatterns.append(
        path(
            f"{admin_path}login/",
            accounts_views.admin_login_redirect,
            name="django-admin-login",
        )
    )
    urlpatterns.append(path(admin_path, admin.site.urls))

# Aset frontend yang direferensikan relatif oleh JavaScript lama
# (assets/js/main.js memakai path "assets/img/...") akan diminta dari akar
# domain, bukan dari /static/. Redirect permanen ke pipeline static Django
# supaya gambar produk/ikon tetap tampil tanpa menduplikasi file.
urlpatterns += [
    path(
        "assets/<path:path>",
        RedirectView.as_view(url="/static/assets/%(path)s", permanent=True),
        name="frontend-assets",
    ),
]

# Kompatibilitas URL statis lama (Frontend/*.html). Link/bookmark lama
# seperti /login.html tidak boleh berakhir 404.
LEGACY_PAGES = {
    "index.html": "/",
    "login.html": "/login/",
    "register.html": "/register/",
    "transaction.html": "/transaction/",
    "settings.html": "/settings/",
    "dashboard.html": "/dashboard/",
    "forgot-password.html": "/login/",
}
urlpatterns += [
    path(old, RedirectView.as_view(url=new, permanent=True), name=f"legacy-{old}")
    for old, new in LEGACY_PAGES.items()
]
