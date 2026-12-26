"""Konstanta informasi pembayaran TrailGear Rent."""

from config.site_info import WHATSAPP_NUMBER

# Tarif denda keterlambatan harian tetap (Rp 10.000 / hari).
LATE_FEE_PER_DAY = 10_000

# Batas anti-DoS keranjang belanja.
MAX_CART_ITEMS = 20
MAX_CART_ITEM_QTY = 10
MAX_CART_TOTAL_UNITS = 50

BANK_ACCOUNTS = [
    {
        "method": "TRANSFER_BCA",
        "bank": "BCA",
        "number": "029-xxxxxxx",
        "holder": "TrailGear Rent",
    },
    {
        "method": "TRANSFER_MANDIRI",
        "bank": "Mandiri",
        "number": "138-xxxxxxx",
        "holder": "TrailGear Rent",
    },
    {
        "method": "TRANSFER_BNI",
        "bank": "BNI",
        "number": "012-xxxxxxx",
        "holder": "TrailGear Rent",
    },
    {
        "method": "QRIS",
        "bank": "QRIS",
        "number": "Scan QRIS di kasir",
        "holder": "TrailGear Rent",
    },
    {
        "method": "CASH",
        "bank": "Tunai",
        "number": "Bayar langsung di toko",
        "holder": "Kasir TrailGear",
    },
]

PAYMENT_INSTRUCTIONS = [
    "Transfer sesuai nominal total biaya sewa (tanpa deposit).",
    "Cantumkan kode booking pada berita/keterangan transfer.",
    "Unggah foto/screenshot bukti transfer (JPG, PNG, WEBP, atau PDF, maks. 5 MB).",
    "Kasir memverifikasi bukti, lalu status pesanan berubah menjadi Dikonfirmasi.",
    "Jaminan sewa berupa KTP asli fisik yang wajib dibawa saat pengambilan alat.",
]
