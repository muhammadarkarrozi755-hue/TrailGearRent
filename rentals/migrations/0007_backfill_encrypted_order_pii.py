"""Data migration idempoten: enkripsi PII RentalOrder, isi blind index, dan redaksi NIK pesanan selesai."""

from django.db import migrations
from django.utils import timezone

from config.crypto import (
    blind_index,
    extract_last4,
    mask_nik,
    normalize_nik,
    normalize_phone,
)


def backfill_order_pii(apps, schema_editor):
    RentalOrder = apps.get_model("rentals", "RentalOrder")
    now = timezone.now()
    for order in RentalOrder.objects.all().iterator():
        phone_val = order.phone_number or ""
        nik_val = order.id_card_number or ""

        order.phone_number = phone_val
        order.phone_hash = blind_index("phone", normalize_phone(phone_val))
        order.phone_last4 = extract_last4(phone_val)
        order.id_card_last4 = extract_last4(nik_val)

        should_redact = order.status == "DIBATALKAN" or (
            order.status == "KEMBALI"
            and order.fine_payment_status in ("TIDAK_ADA_DENDA", "LUNAS")
        )
        if should_redact:
            order.id_card_number = mask_nik(nik_val) if nik_val else nik_val
            order.id_card_hash = ""
            if order.id_card_masked_at is None:
                order.id_card_masked_at = now
        else:
            order.id_card_number = nik_val
            norm_nik = normalize_nik(nik_val)
            order.id_card_hash = blind_index("nik", norm_nik) if norm_nik else ""

        order.save(
            update_fields=[
                "phone_number",
                "id_card_number",
                "phone_hash",
                "phone_last4",
                "id_card_hash",
                "id_card_last4",
                "id_card_masked_at",
            ]
        )


class Migration(migrations.Migration):

    dependencies = [
        (
            "rentals",
            "0006_rentalorder_id_card_hash_rentalorder_id_card_last4_and_more",
        ),
    ]

    operations = [
        migrations.RunPython(backfill_order_pii, migrations.RunPython.noop),
    ]
