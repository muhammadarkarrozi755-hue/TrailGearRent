"""Authentication backend: login dengan username ATAU email.

Django default hanya menerima username. Backend ini mencari user berdasarkan
username (case-insensitive) atau email (case-insensitive). Pesan error tetap
generik di layer view agar tidak terjadi user enumeration.

Password selalu diverifikasi oleh Django (`check_password`) — tidak ada
perbandingan plaintext.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q


def _lock_check(identifier):
    """Kembalikan True bila akun untuk identifier ini sedang terkunci.

    Dipakai bersama oleh kedua backend: begitu satu jalur lupa memeriksa,
    jalur lainnya tetap menolak. Tanpa ini, ``ModelBackend`` bawaan menerima
    password yang benar walau ``locked_until`` masih berlaku (temuan: lockout
    bisa dilewati, sekaligus akun sah bisa dikunci orang lain / DoS).
    """
    if not identifier:
        return False
    UserModel = get_user_model()
    user = (
        UserModel._default_manager.filter(
            Q(username__iexact=identifier) | Q(email__iexact=identifier)
        )
        .order_by("id")
        .first()
    )
    return bool(user is not None and user.is_locked)


class EmailOrUsernameBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        UserModel = get_user_model()

        if username is None:
            username = kwargs.get(UserModel.USERNAME_FIELD)
        if not username or password is None:
            return None

        identifier = username.strip()
        if not identifier:
            return None

        user = (
            UserModel._default_manager.filter(
                Q(username__iexact=identifier) | Q(email__iexact=identifier)
            )
            .order_by("id")
            .first()
        )

        if user is None:
            # Kurangi perbedaan waktu respons antara "user tidak ada" dan
            # "password salah" (mitigasi timing-based user enumeration).
            UserModel().set_password(password)
            return None

        # Account lockout di sini = temuan C2 (tembusan /admin/login/).
        # Sebelumnya locked_until hanya dicek di accounts/views.py:login_view,
        # sehingga jalur lain (AdminSite.login -> AuthenticationForm ->
        # authenticate()) menerima password benar walau akun terkunci.
        # Menolak di sini membuat semua pemanggil authenticate() ikut terlindungi.
        if user.is_locked:
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None


class LockingModelBackend(ModelBackend):
    """``ModelBackend`` dengan pemeriksaan lockout.

    Django mencoba ``AUTHENTICATION_BACKENDS`` berurutan dan berhenti di backend
    pertama yang mengembalikan user. ``ModelBackend`` bawaan tidak mengenal
    ``locked_until``, sehingga akun yang terkunci tetap bisa masuk lewat backend
    itu — dan itu membuat akun sah bisa dikunci orang lain (DoS) sekaligus
    melemahkan lockout.

    Subclass ini menutup celah tersebut untuk jalur mana pun yang memanggil
    ``authenticate()`` tanpa memeriksa lockout lebih dulu.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        UserModel = get_user_model()
        identifier = username or kwargs.get(UserModel.USERNAME_FIELD)
        if identifier and password is not None:
            identifier = str(identifier).strip()
            if _lock_check(identifier):
                return None
        return super().authenticate(
            request, username=username, password=password, **kwargs
        )
