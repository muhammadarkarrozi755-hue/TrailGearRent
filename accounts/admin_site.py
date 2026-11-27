"""Admin site TrailGear: pertahanan login /admin/login/ (temuan C2 + C1b).

Latar belakang
--------------
``config/urls.py`` memasang ``admin.site.urls`` bawaan Django. Tiga pertahanan
— rate limit 5/10 menit, account lockout 10x/15 menit, dan audit
``SecurityEvent`` — hanya dipasang di ``accounts/views.py:login_view``.
``AdminSite.login()`` memakai ``LoginView`` + ``AdminAuthenticationForm``
yang memanggil ``authenticate()`` tanpa menyentuh ketiganya, sehingga
``POST /admin/login/`` bisa di-brute-force tanpa batas, tanpa lockout, dan
tanpa jejak audit.

Catatan temuan turunan (diverifikasi runtime)
---------------------------------------------
Memasang ``if user.is_locked: return None`` di ``EmailOrUsernameBackend``
TERNYATA TIDAK CUKUP: ``settings.AUTHENTICATION_BACKENDS`` memuat dua backend,
dan ``django.contrib.auth.backends.ModelBackend`` kedua tetap memverifikasi
password akun terkunci sehingga ``authenticate()`` tetap mengembalikan user.
Bukti: setelah patch backend saja, login admin yang terkunci masih berhasil
(302 -> /admin/). Karena itu penolakan dipasang di DUA lapis:

1. ``login()``  — cek ``is_locked`` SEBELUM ``authenticate()`` sama sekali.
2. ``TrailGearAuthenticationForm.confirm_login_allowed()`` — penolakan kedua
   bila lewat form, sebagai defence-in-depth.

Strategi pemasangan
-------------------
Modul ini mengubah kelas instance tunggal ``django.contrib.admin.site``
(``admin.site.__class__ = TrailGearAdminSite``): objeknya tidak diganti, jadi
registrasi model dari ``@admin.register(...)`` tetap hidup dan URL ``/admin/...``
tidak berubah. ``accounts.apps.AccountsConfig.ready()`` memuat modul ini saat
Django boot (runserver, test, migrate) supaya aturan berlaku di semua proses.

Lapisan yang ditegakkan
-----------------------
1. rate limit 5/10 menit per-IP + per-identitas   (temuan C2)
2. account lockout sebelum authenticate() + form  (temuan C2)
3. audit LOGIN_SUCCESS / LOGIN_FAILED / ACCOUNT_LOCKED (temuan C1b)
"""

from django.conf import settings
from django.contrib import admin
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.forms.utils import ErrorDict
from django.shortcuts import render
from django.utils.translation import gettext_lazy as _

from .models import SecurityEvent
from .ratelimit import client_ip, identity_hash, login_bump, login_blocked, login_reset
from .security import log_event
from .views import GENERIC_LOGIN_ERROR, RATE_LIMIT_LOGIN_ERROR

LOCKOUT_THRESHOLD_NOTE = (
    f"threshold={{threshold}} durasi={{duration}}menit"
)


class TrailGearAuthenticationForm(AdminAuthenticationForm):
    """Penolakan lockout lapis kedua (defence-in-depth, temuan C2).

    ``AdminAuthenticationForm`` hanya memeriksa ``is_staff``/``is_active``.
    Karena ``ModelBackend`` kedua tetap mengautentikasi akun terkunci,
    penolakan juga dipasang di titik tempat ``LoginView`` memanggil
    ``form.confirm_login_allowed(user)``.
    """

    def confirm_login_allowed(self, user):
        if user.is_locked:
            raise ValidationError(GENERIC_LOGIN_ERROR, code="locked")
        super().confirm_login_allowed(user)


class TrailGearAdminSite(admin.AdminSite):
    """``AdminSite`` dengan pertahanan yang semula hanya ada di login_view."""

    # Dipakai AdminSite.login(): authentication_form=self.login_form or Admin...
    login_form = TrailGearAuthenticationForm

    def login(self, request, extra_context=None):
        identifier = (
            (request.POST.get("username") or "").strip() if request.method == "POST" else ""
        )
        ip = client_ip(request)

        if request.method == "POST":
            # --- lapisan 1: rate limit (per-IP + per-identitas) ---
            if login_blocked(ip, identifier):
                log_event(
                    request,
                    SecurityEvent.RATE_LIMIT_LOGIN,
                    SecurityEvent.STATUS_BLOCKED,
                    description="Batas percobaan login /admin/login/ tercapai.",
                )
                return self._login_error(request, RATE_LIMIT_LOGIN_ERROR, status=429)

            # --- lapisan 2: account lockout SEBELUM authenticate() ---
            if identifier:
                known = self._lookup(identifier)
                if known is not None and known.is_locked:
                    # Semantik disamakan dengan login_view: bump counter,
                    # TIDAK menaikkan failed_login_attempts (hindari lock
                    # berkepanjangan), tetap tercatat sebagai LOGIN_FAILED.
                    login_bump(ip, identifier)
                    log_event(
                        request,
                        SecurityEvent.LOGIN_FAILED,
                        SecurityEvent.STATUS_FAILURE,
                        user=known,
                        description="Akun terkunci sementara; login /admin/login/ ditolak.",
                    )
                    return self._login_error(request, GENERIC_LOGIN_ERROR, status=200)

        response = super().login(request, extra_context)

        # --- lapisan 3: audit (temuan C1b) ---
        # Sebelumnya login admin yang BERHASIL maupun GAGAL tidak pernah
        # menulis SecurityEvent sama sekali: setelah eksploitasi C2 tidak ada
        # bukti siapa masuk dan kapan (LogEntry hanya mencatat aksi edit).
        self._audit_attempt(request, identifier, ip)
        return response

    @staticmethod
    def _lookup(identifier):
        User = get_user_model()
        return (
            User.objects.filter(username__iexact=identifier).first()
            or User.objects.filter(email__iexact=identifier).first()
        )

    def _login_error(self, request, message, status=200):
        """Render ulang form login admin dengan pesan non-field.

        admin/login.html hanya merender ``form.non_field_errors()``, jadi pesan
        ditanam di form — sama seperti login_view yang memakai konteks
        ``{"error": ...}``.
        """
        # Form TANPA data (unbound): bila form ikut terikat dengan POST, add_error()
        # memanggil full_clean() dan menambahkan pesan "kredensial salah" dari
        # authenticate() — pesan pertahanan jadi bersembunyi di bawahnya.
        # Unbound tidak mengisi cleaned_data (full_clean berhenti lebih dulu),
        # padahal add_error() membaca atribut itu, jadi kedua state diisi manual.
        form = AdminAuthenticationForm(request)
        form._errors = ErrorDict()
        form.cleaned_data = {}
        form.add_error(None, message)
        context = {
            **self.each_context(request),
            "title": _("Log in"),
            "subtitle": None,
            "app_path": request.get_full_path(),
            "username": request.user.get_username(),
            "next": request.GET.get("next", ""),
            "form": form,
            "app_list": [],
        }
        return render(request, "admin/login.html", context, status=status)

    def _audit_attempt(self, request, identifier, ip):
        """Tulis SecurityEvent LOGIN_SUCCESS / LOGIN_FAILED / ACCOUNT_LOCKED.

        Semantik kegagalan disamakan dengan accounts/views.py:login_view:
        akun terkunci dicatat tanpa menaikkan counter; keberhasilan me-reset
        counter akun + rate limit IP.
        """
        if request.user.is_authenticated:
            user = request.user
            user.reset_login_lock()
            login_reset(ip, identifier)
            log_event(
                request,
                SecurityEvent.LOGIN_SUCCESS,
                SecurityEvent.STATUS_SUCCESS,
                user=user,
                description=f"user_id={user.pk} jalur=/admin/login/",
            )
            return

        if not identifier:
            return  # POST tanpa identifier: gagal di form, tidak ada akun dirujuk

        known = self._lookup(identifier)

        if known is not None and known.is_locked:
            # Sudah dicatat di lapisan 2 sebelum authenticate(); jangan dobel.
            return

        if known is not None:
            newly_locked = known.register_failed_login()
            if newly_locked:
                log_event(
                    request,
                    SecurityEvent.ACCOUNT_LOCKED,
                    SecurityEvent.STATUS_BLOCKED,
                    user=known,
                    description=LOCKOUT_THRESHOLD_NOTE.format(
                        threshold=settings.ACCOUNT_LOCKOUT_THRESHOLD,
                        duration=settings.ACCOUNT_LOCKOUT_DURATION,
                    ),
                )

        login_bump(ip, identifier)
        log_event(
            request,
            SecurityEvent.LOGIN_FAILED,
            SecurityEvent.STATUS_FAILURE,
            user=None,
            description=f"identifier_hash={identity_hash(identifier)} jalur=/admin/login/",
        )


# Ganti kelas instance tunggal: registrasi model & nama site tetap sama.
admin.site.__class__ = TrailGearAdminSite  # type: ignore[assignment]