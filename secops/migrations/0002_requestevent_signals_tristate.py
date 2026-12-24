# Perubahan semantik `signals`: daftar kosong -> NULL.
#
# Sebelumnya `signals` bertipe JSONField(default=list), sehingga "belum
# diperiksa" dan "sudah diperiksa dan bersih" sama-sama tersimpan sebagai
# `[]`. Setelah migrasi ini:
#
#   NULL  = belum diperiksa
#   []    = sudah dipindai, tidak ada pola
#   [...] = pola terdeteksi
#
# Baris lama yang berisi `[]` TIDAK diubah: kita tidak bisa tahu mana yang
# benar-benar sudah dipindai. Membiarkannya `[]` salah untuk baris yang belum
# pernah diperiksa, jadi migrasi ini memindahkan semua `[]` lama menjadi NULL
# (konservatif: "belum diperiksa" adalah klaim yang paling jujur untuk data
# historis yang dipindai oleh versi matcher yang masih berubah-ubah).

from django.db import migrations, models


def forwards_nullify_empty(apps, schema_editor):
    RequestEvent = apps.get_model("secops", "RequestEvent")
    RequestEvent.objects.filter(signals=[]).update(signals=None)


def backwards_restore_empty(apps, schema_editor):
    RequestEvent = apps.get_model("secops", "RequestEvent")
    RequestEvent.objects.filter(signals__isnull=True).update(signals=[])


class Migration(migrations.Migration):

    dependencies = [
        ("secops", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="requestevent",
            name="signals",
            field=models.JSONField(blank=True, default=None, null=True),
        ),
        migrations.RunPython(forwards_nullify_empty, backwards_restore_empty),
    ]
