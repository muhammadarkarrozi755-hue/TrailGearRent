"""Hapus RULE sec_events_no_delete — digantikan ACL append-only upstream.

Rule ``ON DELETE ... DO INSTEAD NOTHING`` dari 0016 membuat DELETE pada
accounts_securityevent menjadi no-op yang "berhasil" tanpa error. Pendekatan
upstream (scripts/pg_hardening_p2.sql) menegakkan append-only lewat REVOKE
DELETE/TRUNCATE dari tg_user sehingga pelanggaran ditolak eksplisit (SQLSTATE
42501) dan terdeteksi oleh test rentals.tests.P2DbHardeningTests. Rule lokal
dihapus agar perilaku tunggal yang konsisten.
"""

from django.db import migrations

DROP_SQL = "DROP RULE IF EXISTS sec_events_no_delete ON accounts_securityevent;"
CREATE_SQL = """
CREATE RULE sec_events_no_delete AS
    ON DELETE TO accounts_securityevent
    DO INSTEAD NOTHING;
"""


def drop_rule(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(DROP_SQL)


def recreate_rule(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(CREATE_SQL)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0020_alter_securityevent_event_type"),
    ]

    operations = [
        migrations.RunPython(drop_rule, recreate_rule),
    ]
