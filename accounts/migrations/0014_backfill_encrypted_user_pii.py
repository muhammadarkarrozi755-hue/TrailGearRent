"""Data migration idempoten: enkripsi phone_number & address User serta isi blind index."""

from django.db import migrations

from config.crypto import blind_index, extract_last4, normalize_phone


def backfill_user_pii(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    for user in User.objects.all().iterator():
        phone_val = user.phone_number or ""
        addr_val = user.address or ""
        user.phone_number = phone_val
        user.address = addr_val
        user.phone_hash = blind_index("phone", normalize_phone(phone_val))
        user.phone_last4 = extract_last4(phone_val)
        user.save(
            update_fields=["phone_number", "address", "phone_hash", "phone_last4"]
        )


class Migration(migrations.Migration):

    dependencies = [
        (
            "accounts",
            "0013_user_phone_hash_user_phone_last4_alter_user_address_and_more",
        ),
    ]

    operations = [
        migrations.RunPython(backfill_user_pii, migrations.RunPython.noop),
    ]
