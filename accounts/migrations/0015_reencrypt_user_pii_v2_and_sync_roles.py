"""Data migration: re-enkripsi PII User ke enc:v2 (AAD per-kolom) & sinkronisasi role Admin least-privilege."""

from django.db import migrations
from django.db.models import Q

from accounts.roles import ADMIN_ALLOWED_PERMISSIONS, ROLE_ADMIN


def reencrypt_user_pii_and_sync_roles(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    for user in User.objects.all().iterator():
        phone_val = user.phone_number or ""
        addr_val = user.address or ""
        if phone_val or addr_val:
            user.phone_number = phone_val
            user.address = addr_val
            user.save(update_fields=["phone_number", "address"])

    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    admin_group = Group.objects.filter(name=ROLE_ADMIN).first()
    if admin_group is not None and Permission.objects.exists():
        perm_q = Q()
        for app_label, codename in ADMIN_ALLOWED_PERMISSIONS:
            perm_q |= Q(content_type__app_label=app_label, codename=codename)
        perms = Permission.objects.filter(perm_q)
        if perms.exists():
            admin_group.permissions.set(perms)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0014_backfill_encrypted_user_pii"),
    ]

    operations = [
        migrations.RunPython(reencrypt_user_pii_and_sync_roles, migrations.RunPython.noop),
    ]
