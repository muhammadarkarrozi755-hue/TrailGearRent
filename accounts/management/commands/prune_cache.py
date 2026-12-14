"""Bersihkan entri kedaluwarsa dari tabel cache (DatabaseCache).

Django hanya membuang entri kedaluwarsa secara probabilistik: ``_cull``
dipanggil sesekali saat ada penulisan (``cull_frequency``, default 3). Artinya
kalau trafik berhenti atau sebuah kunci tidak pernah diakses lagi, barisnya
tertinggal di tabel selamanya dan tabel membengkak.

Perintah ini menghapus **hanya** baris yang sudah kedaluwarsa — entri aktif
tidak disentuh. Aman dijalankan berulang, dan aman dijalankan saat aplikasi
hidup (hanya DELETE dengan predikat ``expires < now()``).

Jadwalkan lewat cron, misalnya tiap jam::

    0 * * * * cd /path/ke/proyek && .venv/bin/python manage.py prune_cache

Gunakan ``--dry-run`` untuk melihat berapa baris yang akan dihapus tanpa
menghapus apa pun.
"""

from django.conf import settings
from django.core.cache import caches
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone


class Command(BaseCommand):
    help = "Hapus entri kedaluwarsa dari tabel cache DatabaseCache."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Hitung saja, jangan hapus apa pun.",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=1000,
            help="Jumlah baris per DELETE (default 1000) agar tidak mengunci tabel lama.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        batch = max(1, options["batch_size"])

        backend_name = connection.settings_dict.get("NAME")
        cache_backend = caches["default"]
        if not hasattr(cache_backend, "_table"):
            raise CommandError(
                f"Cache backend saat ini '{cache_backend.__class__.__name__}', "
                "bukan DatabaseCache. Perintah ini hanya relevan untuk DatabaseCache."
            )

        table = cache_backend._table
        quoted = connection.ops.quote_name(table)
        expires = connection.ops.quote_name("expires")
        now = timezone.now()

        with connection.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) FROM {quoted} WHERE {expires} < %s", [now])
            total_expired = cur.fetchone()[0]
            cur.execute(f"SELECT COUNT(*) FROM {quoted}")
            total_rows = cur.fetchone()[0]

        # Entri DatabaseCache dengan expires = NULL berarti "tidak kedaluwarsa"
        # (cache.set(..., timeout=None)); jangan pernah dihapus.
        if dry_run:
            self.stdout.write(
                f"[dry-run] db={backend_name} tabel={table} "
                f"total={total_rows} kedaluwarsa={total_expired}"
            )
            return

        deleted = 0
        while True:
            with connection.cursor() as cur:
                # Hapus bertahap: ambil dulu PK-nya agar tiap DELETE pendek.
                cur.execute(
                    f"SELECT ctid FROM {quoted} WHERE {expires} < %s LIMIT %s",
                    [now, batch],
                )
                rows = [r[0] for r in cur.fetchall()]
                if not rows:
                    break
                placeholders = ",".join(["%s"] * len(rows))
                cur.execute(
                    f"DELETE FROM {quoted} WHERE ctid IN ({placeholders})", rows
                )
                deleted += cur.rowcount
            if len(rows) < batch:
                break

        remaining = total_rows - deleted
        self.stdout.write(
            self.style.SUCCESS(
                f"db={backend_name} tabel={table} "
                f"dihapus={deleted} sisa={remaining} "
                f"(sebelumnya total={total_rows})"
            )
        )
