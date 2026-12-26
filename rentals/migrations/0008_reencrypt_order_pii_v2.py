"""Data migration: re-enkripsi PII RentalOrder ke enc:v2 (AAD per-kolom)."""

from django.db import migrations


def reencrypt_order_pii_v2(apps, schema_editor):
    RentalOrder = apps.get_model("rentals", "RentalOrder")
    for order in RentalOrder.objects.all().iterator():
        phone_val = order.phone_number or ""
        nik_val = order.id_card_number or ""
        if phone_val or nik_val:
            order.phone_number = phone_val
            order.id_card_number = nik_val
            order.save(update_fields=["phone_number", "id_card_number"])


class Migration(migrations.Migration):

    dependencies = [
        ("rentals", "0007_backfill_encrypted_order_pii"),
    ]

    operations = [
        migrations.RunPython(reencrypt_order_pii_v2, migrations.RunPython.noop),
    ]
