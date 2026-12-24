"""Uji label aksi manusiawi (taxonomy.LABELS).

Console tidak boleh menampilkan kode mesin (`LOGIN_FAILED`) sebagai satu-satunya
keterangan: analis butuh kalimat aksi. Uji ini menjaga agar setiap tipe yang
dikenal taxonomy punya label, dan label tidak pernah sekadar mengulang kodenya.
"""

from __future__ import annotations

import unittest

from secops.taxonomy import CAT_ADMIN, EVENT_TAXONOMY, INFO, LABELS, classify, label_of


class LabelCoverageTests(unittest.TestCase):
    def test_semua_tipe_taxonomy_punya_label(self):
        hilang = sorted(set(EVENT_TAXONOMY) - set(LABELS))
        self.assertEqual(hilang, [], f"tipe tanpa label: {hilang}")

    def test_semua_label_punya_taxonomy(self):
        tanpa_tax = sorted(set(LABELS) - set(EVENT_TAXONOMY))
        self.assertEqual(tanpa_tax, [], f"label tanpa taxonomy: {tanpa_tax}")
        self.assertEqual(classify("SECURITY_CONSOLE_VIEWED"), (CAT_ADMIN, INFO))

    def test_label_bukan_ulangan_kode(self):
        for kode, label in LABELS.items():
            self.assertNotEqual(label, kode, f"label {kode} hanya mengulang kode")
            self.assertTrue(label.strip(), f"label {kode} kosong")
            self.assertTrue(label[0].isupper(), f"label {kode} tidak diawali huruf besar")

    def test_label_tidak_berakhir_titik(self):
        for kode, label in LABELS.items():
            self.assertFalse(label.endswith("."), f"label {kode} berakhir titik")

    def test_fallback_untuk_tipe_baru(self):
        # Tipe yang belum dipetakan tetap tampil (apa adanya), bukan kosong.
        self.assertEqual(label_of("TIPE_BARU"), "TIPE_BARU")
        self.assertEqual(label_of(None), "Tanpa tipe")
        self.assertEqual(label_of(""), "Tanpa tipe")

    def test_contoh_label_kunci(self):
        self.assertEqual(label_of("LOGIN_FAILED"), "Gagal login (kredensial salah)")
        self.assertEqual(label_of("PII_REVEALED"), "Membuka NIK/telepon pelanggan")
        self.assertEqual(label_of("HTTP_4XX"), "Request ditolak (4xx)")
