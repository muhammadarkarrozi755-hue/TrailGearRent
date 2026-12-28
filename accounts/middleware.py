"""Middleware password expiry (adaptasi MySQL PASSWORD EXPIRE INTERVAL 30 DAY).

User yang password-nya sudah melewati PASSWORD_MAX_AGE_DAYS hanya boleh:
- mengakses halaman ganti password,
- logout,
- aset statis.

Semua request lain dialihkan ke halaman ganti password. Middleware ini TIDAK
menyentuh user anonim, dan tidak mengubah mekanisme authentication lain
(rate limiting, lockout, RBAC).
"""

from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse


class PasswordExpiryMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.change_path = reverse("accounts:password_change")

    def __call__(self, request):
        user = getattr(request, "user", None)

        if (
            user is not None
            and user.is_authenticated
            and not self._is_allowed(request)
            and user.password_expired
        ):
            # State "expired" TIDAK boleh dibawa lewat query string: klien bisa
            # memalsukan ?expired=1 untuk memaksa banner "password kedaluwarsa".
            # Halaman ganti password menurunkannya sendiri dari
            # request.user.password_expired (otoritatif, sisi server).
            return redirect(self.change_path)

        return self.get_response(request)

    def _is_allowed(self, request):
        path = request.path

        # Aset statis tidak boleh dialihkan.
        if path.startswith(settings.STATIC_URL) or path.startswith("/static/"):
            return True

        # Halaman ganti password itu sendiri.
        if path == self.change_path or path.startswith(self.change_path):
            return True

        # Proses yang dibutuhkan: login/logout/registrasi.
        if path.startswith(("/login/", "/logout/", "/register/")):
            return True

        # Django admin: hanya ganti password & logout yang diizinkan.
        # Prefix dibaca dari settings karena DJANGO_ADMIN_URL sekarang bisa
        # diacak (temuan K2) — hardcode "/admin/" akan melewati middleware ini.
        admin_prefix = getattr(settings, "DJANGO_ADMIN_URL", "admin/").lstrip("/")
        if path.startswith(f"/{admin_prefix}password_change/") or path == f"/{admin_prefix}logout/":
            return True

        return False


class PermissionsPolicyMiddleware:
    """Pasang header Permissions-Policy pada setiap respons.

    Django 6.1 belum punya setting bawaan untuk header ini. Tidak menimpa
    header yang sudah diset view (mis. respons berkas dengan kebijakan
    sendiri), sama seperti perilaku CSP middleware Django.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.policy = getattr(settings, "PERMISSIONS_POLICY", "")

    def __call__(self, request):
        response = self.get_response(request)
        if self.policy and "Permissions-Policy" not in response:
            response["Permissions-Policy"] = self.policy
        return response
