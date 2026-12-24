"""Model untuk aplikasi accounts TrailGear.

Berisi:
- User         : custom user model (AbstractUser) untuk AUTH_USER_MODEL
- SecurityEvent: catatan peristiwa keamanan (login, register, rate limit, dst)

Catatan keamanan:
- Password TIDAK PERNAH disimpan/di-log di sini; Django menangani hashing
  (PBKDF2-SHA256 default) beserta salt dan verifikasi.
"""

from datetime import timedelta
import secrets

from django.contrib.auth.models import AbstractUser
from django.db import models, transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from config.crypto import blind_index, extract_last4, normalize_phone
from config.fields import EncryptedCharField, EncryptedTextField


class User(AbstractUser):
    """Custom user model TrailGear.

    Mewarisi seluruh mekanisme Django (password hashing, permission, group,
    is_staff/is_superuser, last_login, date_joined) lalu menambahkan:
    - email unik
    - phone_number opsional
    """

    # AbstractUser.email hanya blank=True, di sini dibuat unik.
    email = models.EmailField("email address", max_length=254, unique=True)
    phone_number = EncryptedCharField(
        "nomor telepon",
        plaintext_max_length=20,
        blank=True,
        default="",
        help_text="Opsional. Contoh: 08123456789",
    )
    address = EncryptedTextField(
        "alamat",
        blank=True,
        default="",
        help_text="Alamat pengiriman/pengambilan. Opsional.",
    )
    phone_hash = models.CharField(
        "hash nomor telepon",
        max_length=64,
        blank=True,
        default="",
        db_index=True,
        editable=False,
    )
    phone_last4 = models.CharField(
        "4 digit terakhir telepon",
        max_length=4,
        blank=True,
        default="",
        db_index=True,
        editable=False,
    )

    # --- Account lockout (lapisan kedua setelah rate limiting) -------------
    failed_login_attempts = models.PositiveIntegerField(
        "percobaan login gagal",
        default=0,
        help_text="Jumlah kegagalan login berturut-turut. Direset saat login berhasil.",
    )
    locked_until = models.DateTimeField(
        "terkunci sampai",
        null=True,
        blank=True,
        help_text="Akun menolak login sampai waktu ini (temporary lockout).",
    )

    # --- Password expiry (adaptasi MySQL PASSWORD EXPIRE INTERVAL 30 DAY) ---
    password_changed_at = models.DateTimeField(
        "password diubah pada",
        null=True,
        blank=True,
        help_text="Dipakai untuk menghitung masa berlaku password (PASSWORD_MAX_AGE_DAYS).",
    )
    session_nonce = models.CharField(
        "nonce sesi",
        max_length=32,
        blank=True,
        default="",
        editable=False,
    )
    previous_password_hash = models.CharField(
        "hash password sebelumnya",
        max_length=255,
        blank=True,
        default="",
        editable=False,
    )

    class Meta:
        verbose_name = "user"
        verbose_name_plural = "users"
        ordering = ["-date_joined"]

    def __str__(self):
        return self.username

    # --- Account lockout ---------------------------------------------------
    @property
    def is_locked(self):
        """True bila akun sedang dalam masa lockout."""
        return bool(self.locked_until and self.locked_until > timezone.now())

    def register_failed_login(self):
        """Naikkan counter secara atomik; kunci akun bila mencapai threshold.

        Return True jika akun BARU terkunci pada pemanggilan ini.
        Jika masa lockout sebelumnya sudah berakhir, counter direset ke 1 agar
        satu kegagalan pasca-expiry tidak langsung mengunci ulang permanen (AUD-H04).
        """
        from django.conf import settings

        now = timezone.now()
        newly_locked = False
        with transaction.atomic():
            locked = User.objects.select_for_update().get(pk=self.pk)
            if locked.locked_until and locked.locked_until > now:
                self.failed_login_attempts = locked.failed_login_attempts
                self.locked_until = locked.locked_until
                return False

            if locked.locked_until is not None and locked.locked_until <= now:
                locked.failed_login_attempts = 1
                locked.locked_until = None
            else:
                locked.failed_login_attempts += 1

            if locked.failed_login_attempts >= settings.ACCOUNT_LOCKOUT_THRESHOLD:
                locked.locked_until = now + timedelta(
                    minutes=settings.ACCOUNT_LOCKOUT_DURATION
                )
                locked.session_nonce = secrets.token_hex(16)
                newly_locked = True

            fields = ["failed_login_attempts", "locked_until"]
            if newly_locked:
                fields.append("session_nonce")
            locked.save(update_fields=fields)
            self.failed_login_attempts = locked.failed_login_attempts
            self.locked_until = locked.locked_until
            self.session_nonce = locked.session_nonce
        return newly_locked

    def rotate_session_nonce(self, save=True):
        """Putar nonce sesi agar seluruh cookie sesi lama langsung gugur (AUD-M05)."""
        self.session_nonce = secrets.token_hex(16)
        if save and self.pk:
            User.objects.filter(pk=self.pk).update(session_nonce=self.session_nonce)
        return self.session_nonce

    def get_session_auth_hash(self):
        base_hash = super().get_session_auth_hash()
        return salted_hmac(
            "accounts.User.session_nonce",
            f"{base_hash}:{self.session_nonce}",
        ).hexdigest()

    def force_password_expiry(self, save=True):
        """Tandai password kadaluarsa agar login berikutnya memaksa rotasi (AUD-M08)."""
        from django.conf import settings

        max_age = max(int(getattr(settings, "PASSWORD_MAX_AGE_DAYS", 30)), 1)
        expired_at = timezone.now() - timedelta(days=max_age + 1)
        self.password_changed_at = expired_at
        if save and self.pk:
            User.objects.filter(pk=self.pk).update(password_changed_at=expired_at)
        return self.password_changed_at

    def reset_login_lock(self):
        """Reset counter dan lepaskan lock (dipanggil saat login berhasil)."""
        User.objects.filter(pk=self.pk).update(
            failed_login_attempts=0, locked_until=None
        )
        self.failed_login_attempts = 0
        self.locked_until = None

    # --- Password expiry ---------------------------------------------------
    def set_password(self, raw_password):
        """Hash password lewat Django, simpan hash lama (anti A->B->A), & catat waktu."""
        old_pw = getattr(self, "password", "") or ""
        if old_pw and not old_pw.startswith("!") and raw_password is not None:
            self.previous_password_hash = old_pw
        super().set_password(raw_password)
        self.password_changed_at = timezone.now()

    def sync_pii_indexes(self):
        """Sinkronkan blind index dan 4 digit terakhir untuk pencarian telepon."""
        self.phone_hash = blind_index("phone", normalize_phone(self.phone_number))
        self.phone_last4 = extract_last4(self.phone_number)

    def save(self, *args, **kwargs):
        """Pastikan password_changed_at & indeks PII tersinkron untuk jalur save().

        `User.objects.create_user()` / `create_superuser()` mengisi kolom
        password langsung (tanpa set_password), jadi timestamp distempel di
        sini. Tidak menimpa nilai yang sudah ada.
        """
        update_fields = kwargs.get("update_fields")
        if self.password_changed_at is None and self.password:
            self.password_changed_at = timezone.now()
            if update_fields is not None:
                update_fields = set(update_fields) | {"password_changed_at"}
        if update_fields is None or "phone_number" in update_fields:
            self.sync_pii_indexes()
            if update_fields is not None:
                update_fields = set(update_fields) | {"phone_hash", "phone_last4"}
        if update_fields is not None:
            kwargs["update_fields"] = update_fields
        super().save(*args, **kwargs)

    @property
    def password_expired(self):
        """True bila umur password melebihi PASSWORD_MAX_AGE_DAYS."""
        from django.conf import settings

        if self.password_changed_at is None:
            # User lama tanpa data historis: jangan dipaksa ganti.
            return False
        batas = timedelta(days=settings.PASSWORD_MAX_AGE_DAYS)
        return (timezone.now() - self.password_changed_at) > batas

    @property
    def password_expires_at(self):
        from django.conf import settings

        if self.password_changed_at is None:
            return None
        return self.password_changed_at + timedelta(days=settings.PASSWORD_MAX_AGE_DAYS)

    @property
    def display_name(self):
        full = f"{self.first_name} {self.last_name}".strip()
        return full or self.username


class SecurityEvent(models.Model):
    """Audit log peristiwa keamanan.

    Tidak boleh menyimpan password, password_confirmation, session id,
    token, atau SECRET_KEY.
    """

    REGISTER_SUCCESS = "REGISTER_SUCCESS"
    REGISTER_FAILED = "REGISTER_FAILED"
    LOGIN_SUCCESS = "LOGIN_SUCCESS"
    LOGIN_FAILED = "LOGIN_FAILED"
    LOGOUT = "LOGOUT"
    RATE_LIMIT_REGISTER = "RATE_LIMIT_REGISTER"
    RATE_LIMIT_LOGIN = "RATE_LIMIT_LOGIN"
    PASSWORD_CHANGED = "PASSWORD_CHANGED"
    ACCOUNT_DISABLED = "ACCOUNT_DISABLED"
    ACCESS_DENIED = "ACCESS_DENIED"
    ACCOUNT_LOCKED = "ACCOUNT_LOCKED"
    PAYMENT_PROOF_UPLOADED = "PAYMENT_PROOF_UPLOADED"
    PAYMENT_PROOF_REJECTED = "PAYMENT_PROOF_REJECTED"
    RETURN_COMPLETED = "RETURN_COMPLETED"
    FINE_PAID = "FINE_PAID"
    ORDER_CANCELLED = "ORDER_CANCELLED"
    ORDER_APPROVED = "ORDER_APPROVED"
    MAKER_CHECKER_VIOLATION = "MAKER_CHECKER_VIOLATION"
    ADMIN_USER_UPDATED = "ADMIN_USER_UPDATED"
    ADMIN_SECURITY_OVERRIDE = "ADMIN_SECURITY_OVERRIDE"
    ADMIN_CATALOG_UPDATED = "ADMIN_CATALOG_UPDATED"
    PII_REVEALED = "PII_REVEALED"
    SECURITY_CONSOLE_VIEWED = "SECURITY_CONSOLE_VIEWED"

    EVENT_CHOICES = [
        (REGISTER_SUCCESS, "Register berhasil"),
        (REGISTER_FAILED, "Register gagal"),
        (LOGIN_SUCCESS, "Login berhasil"),
        (LOGIN_FAILED, "Login gagal"),
        (LOGOUT, "Logout"),
        (RATE_LIMIT_REGISTER, "Rate limit register"),
        (RATE_LIMIT_LOGIN, "Rate limit login"),
        (PASSWORD_CHANGED, "Password diubah"),
        (ACCOUNT_DISABLED, "Akun dinonaktifkan"),
        (ACCESS_DENIED, "Akses ditolak"),
        (ACCOUNT_LOCKED, "Akun terkunci sementara"),
        (PAYMENT_PROOF_UPLOADED, "Bukti pembayaran diunggah"),
        (PAYMENT_PROOF_REJECTED, "Berkas bukti pembayaran ditolak"),
        (RETURN_COMPLETED, "Pengembalian alat diproses"),
        (FINE_PAID, "Denda keterlambatan dilunasi"),
        (ORDER_CANCELLED, "Pesanan dibatalkan pelanggan"),
        (ORDER_APPROVED, "Pesanan diverifikasi/disetujui checker"),
        (MAKER_CHECKER_VIOLATION, "Pelanggaran pemisahan role Maker-Checker"),
        (ADMIN_USER_UPDATED, "Admin mengubah role/status akun"),
        (ADMIN_SECURITY_OVERRIDE, "Admin membuka blokir/reset keamanan"),
        (ADMIN_CATALOG_UPDATED, "Admin mengelola barang/kategori/stok"),
        (PII_REVEALED, "Akses data identitas (PII)"),
        (SECURITY_CONSOLE_VIEWED, "Membuka Security Console"),
    ]

    STATUS_SUCCESS = "SUCCESS"
    STATUS_FAILURE = "FAILURE"
    STATUS_BLOCKED = "BLOCKED"

    STATUS_CHOICES = [
        (STATUS_SUCCESS, "Success"),
        (STATUS_FAILURE, "Failure"),
        (STATUS_BLOCKED, "Blocked"),
    ]

    user = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="security_events",
    )
    event_type = models.CharField(max_length=32, choices=EVENT_CHOICES, db_index=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True, default="")
    description = models.TextField(blank=True, default="")
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "security event"
        verbose_name_plural = "security events"
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["event_type", "-timestamp"]),
            models.Index(fields=["ip_address", "-timestamp"]),
        ]

    def __str__(self):
        return f"{self.timestamp:%Y-%m-%d %H:%M:%S} {self.event_type} {self.status}"
