"""Pangkas telemetri HTTP (`secops_requestevent`) sesuai retensi.

Kenapa perintah terpisah, bukan tombol di UI:

- tabel ini **bukan** bukti audit. Ia telemetri berisik yang memang harus
  bisa dibuang setelah 30 hari (lihat docstring `secops/models.py`);
- penghapusan lewat UI akan menjadi jalur yang bisa dipakai untuk menghapus
  jejak — persis yang tidak boleh ada di console keamanan;
- pemangkasan harus bisa dijalankan non-interaktif (cron/systemd timer).

Yang TIDAK pernah disentuh perintah ini: `accounts_securityevent`. Tabel itu
append-only dan bukti; memangkasnya harus lewat keputusan manusia, bukan cron.

Contoh:

    manage.py secops_purge --dry-run          # lihat berapa yang akan dibuang
    manage.py secops_purge                    # pakai SECOPS["HTTP_RETENTION_DAYS"]
    manage.py secops_purge --days 7 --batch 2000 --vacuum
"""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone


class Command(BaseCommand):
    help = "Hapus telemetri HTTP (secops_requestevent) yang lebih tua dari retensi."

    def add_arguments(self, parser):
        parser.add_argument(
            "--days",
            type=int,
            default=None,
            help="Umur maksimum baris dalam hari (default: SECOPS['HTTP_RETENTION_DAYS']).",
        )
        parser.add_argument(
            "--batch",
            type=int,
            default=None,
            help="Jumlah baris per DELETE (default: SECOPS['PURGE_BATCH']).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Hitung saja, tidak menghapus.",
        )
        parser.add_argument(
            "--vacuum",
            action="store_true",
            help="Jalankan VACUUM (ANALYZE) setelah pemangkasan.",
        )

    def handle(self, *args, **options):
        from secops.models import RequestEvent

        cfg = getattr(settings, "SECOPS", {}) or {}

        days = options["days"] if options["days"] is not None else int(cfg.get("HTTP_RETENTION_DAYS", 30))
        if days < 1:
            raise CommandError("--days minimal 1: retensi 0 hari akan menghapus seluruh telemetri.")

        batch = options["batch"] if options["batch"] is not None else int(cfg.get("PURGE_BATCH", 5000))
        if batch < 1:
            raise CommandError("--batch minimal 1.")

        cutoff = timezone.now() - timedelta(days=days)
        qs = RequestEvent.objects.filter(ts__lt=cutoff)

        total = qs.count()
        self.stdout.write(
            f"cutoff={cutoff.isoformat()} retensi={days}hari baris_layak_hapus={total}"
        )
        if total == 0:
            self.stdout.write(self.style.SUCCESS("tidak ada yang perlu dipangkas"))
            return

        if options["dry_run"]:
            self.stdout.write(self.style.WARNING("dry-run: tidak ada baris dihapus"))
            return

        deleted = 0
        while True:
            # Ambil pk dulu, lalu hapus per potong: satu DELETE besar akan
            # menahan lock lama dan membengkakkan WAL.
            pks = list(qs.values_list("pk", flat=True)[:batch])
            if not pks:
                break
            chunk, _ = RequestEvent.objects.filter(pk__in=pks).delete()
            deleted += len(pks)
            self.stdout.write(f"  dihapus {deleted}/{total}")

        if options["vacuum"]:
            # VACUUM tidak boleh berjalan di dalam transaksi.
            connection.close()
            try:
                with connection.cursor() as cursor:
                    cursor.execute("VACUUM (ANALYZE) secops_requestevent")
                self.stdout.write("vacuum: selesai")
            except Exception as exc:
                self.stdout.write(
                    self.style.WARNING(
                        f"vacuum: dilewati (butuh owner tabel / role postgres): {exc}"
                    )
                )

        self.stdout.write(self.style.SUCCESS(f"selesai: {deleted} baris telemetri dihapus"))
