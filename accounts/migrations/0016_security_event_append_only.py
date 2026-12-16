"""Jadikan tabel security event append-only di level database.

Larangan hapus di Django Admin (``SecurityEventAdmin.has_delete_permission``)
hanya menutup SATU jalur. Siapa pun yang memegang kredensial DB aplikasi
(atau shell `manage.py shell`) masih bisa menjalankan DELETE biasa. Karena
satu-satunya alasan menghapus baris audit adalah menghilangkan jejak, aturan
di level tabel adalah lapisan yang benar.

Catatan: PostgreSQL-only. ``flush``/``TRUNCATE`` yang dipakai runner test
TIDAK terpengaruh aturan ini (TRUNCATE bukan DELETE), sehingga test suite
tetap bisa membersihkan tabel antar-test seperti biasa.
"""

from django.db import migrations

RULE_SQL = """
CREATE RULE sec_events_no_delete AS
    ON DELETE TO accounts_securityevent
    DO INSTEAD NOTHING;
"""

DROP_SQL = "DROP RULE IF EXISTS sec_events_no_delete ON accounts_securityevent;"


def create_rule(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(RULE_SQL)


def drop_rule(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(DROP_SQL)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0015_alter_securityevent_event_type"),
    ]

    operations = [
        migrations.RunPython(create_rule, drop_rule),
    ]
