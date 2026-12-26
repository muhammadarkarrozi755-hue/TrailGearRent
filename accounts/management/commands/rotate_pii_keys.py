"""Rotasi ulang enkripsi AEAD PII & blind index ke kunci utama FIELD_ENCRYPTION_KEYS saat ini."""

from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import User
from config import crypto
from config.crypto import blind_index, extract_last4, normalize_nik, normalize_phone
from rentals.models import RentalOrder


def _rotate_all(dry_run: bool = False) -> tuple[int, int]:
    """Re-enkripsi seluruh PII User dan RentalOrder; kembalikan (jumlah_user, jumlah_order)."""
    crypto._compile_keyring.cache_clear()
    crypto._compile_pepper_bytes.cache_clear()
    crypto.get_encryption_keyring()
    crypto.get_hash_pepper_bytes()

    user_count = 0
    order_count = 0

    for user in User.objects.all().iterator():
        phone_val = user.phone_number or ""
        addr_val = user.address or ""
        user_count += 1
        if not dry_run:
            user.phone_number = phone_val
            user.address = addr_val
            user.phone_hash = blind_index("phone", normalize_phone(phone_val))
            user.phone_last4 = extract_last4(phone_val)
            user.save(
                update_fields=["phone_number", "address", "phone_hash", "phone_last4"]
            )

    for order in RentalOrder.objects.all().iterator():
        phone_val = order.phone_number or ""
        nik_val = order.id_card_number or ""
        order_count += 1
        if not dry_run:
            order.phone_number = phone_val
            order.phone_hash = blind_index("phone", normalize_phone(phone_val))
            order.phone_last4 = extract_last4(phone_val)
            order.id_card_number = nik_val
            order.id_card_last4 = extract_last4(nik_val)
            norm_nik = normalize_nik(nik_val)
            if order.id_card_masked_at or not norm_nik:
                order.id_card_hash = ""
            else:
                order.id_card_hash = blind_index("nik", norm_nik)
            order.save(
                update_fields=[
                    "phone_number",
                    "id_card_number",
                    "phone_hash",
                    "phone_last4",
                    "id_card_hash",
                    "id_card_last4",
                ]
            )

    return user_count, order_count


class Command(BaseCommand):
    help = "Rotasi ciphertext AEAD PII & blind index ke kunci/pepper aktif saat ini."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Uji dekripsi & hitung baris tanpa menulis ulang ke database.",
        )

    def handle(self, *args, **options):
        dry_run = bool(options.get("dry_run"))
        if dry_run:
            u_cnt, o_cnt = _rotate_all(dry_run=True)
            self.stdout.write(
                self.style.SUCCESS(
                    f"DRY-RUN rotasi PII terverifikasi: user={u_cnt}, order={o_cnt}."
                )
            )
            return

        with transaction.atomic():
            u_cnt, o_cnt = _rotate_all(dry_run=False)
        self.stdout.write(
            self.style.SUCCESS(
                f"Rotasi enkripsi PII selesai: user={u_cnt}, order={o_cnt}."
            )
        )
