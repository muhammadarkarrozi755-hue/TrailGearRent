"""Mesin deteksi: mengubah aliran event menjadi temuan (detection).

Batas tanggung jawab yang dijaga:

- `engine/*` **tidak** mengimpor model Django. Ia hanya bekerja pada
  `Envelope`, sehingga bisa diuji dengan data sintetis tanpa database.
- Setiap rule menyatakan **jendela** dan **ambang** secara eksplisit.
  Angka yang tidak punya jendela bukan deteksi, melainkan opini.
- Deteksi yang dihasilkan **selalu** membawa bukti (`evidence`: uid event),
  sehingga bisa diperiksa ulang oleh manusia.
"""

from .detect import Detection, RuleReport, run

__all__ = ["Detection", "RuleReport", "run"]
