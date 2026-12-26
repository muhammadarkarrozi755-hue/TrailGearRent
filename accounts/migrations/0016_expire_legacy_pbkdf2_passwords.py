"""Data migration (AUD-M20): kadaluarsakan password akun PBKDF2 legacy agar otomatis rotasi saat login."""

from datetime import timedelta

from django.conf import settings
from django.db import migrations
from django.db.models import Q
from django.utils import timezone


def expire_legacy_pbkdf2_passwords(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    max_age_days = getattr(settings, "PASSWORD_MAX_AGE_DAYS", 30)
    cutoff = timezone.now() - timedelta(days=max_age_days)
    expired_at = cutoff - timedelta(days=1)
    User.objects.filter(
        password__startswith="pbkdf2_",
    ).filter(
        Q(password_changed_at__isnull=True) | Q(password_changed_at__gt=cutoff)
    ).update(password_changed_at=expired_at)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0015_reencrypt_user_pii_v2_and_sync_roles"),
    ]

    operations = [
        migrations.RunPython(expire_legacy_pbkdf2_passwords, migrations.RunPython.noop),
    ]
