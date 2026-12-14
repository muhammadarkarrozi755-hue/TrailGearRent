"""Sumber data tunggal (Single Source of Truth) untuk informasi kontak toko TrailGear Rent."""

from urllib.parse import quote

# Nomor WhatsApp resmi (format internasional tanpa "+") untuk tautan wa.me.
WHATSAPP_NUMBER = "6283129724187"

# Format tampilan nomor WhatsApp yang mudah dibaca pengunjung.
WHATSAPP_DISPLAY = "+62 831-2972-4187"

# Alamat fisik toko resmi.
STORE_ADDRESS = (
    "Jl. Dr. Soetomo No.1, Karangcengis, Sidakaya, "
    "Kec. Cilacap Sel., Kabupaten Cilacap, Jawa Tengah 53212"
)

# Jam operasional & email resmi.
STORE_HOURS = "Setiap hari, 09:00 - 20:00 WIB"
STORE_EMAIL = "halo@trailgearrent.com"

# Pesan bawaan WhatsApp.
WHATSAPP_DEFAULT_TEXT = (
    "Halo Admin TrailGear Rent, saya ingin bertanya mengenai penyewaan peralatan outdoor."
)
WHATSAPP_FORGOT_PASSWORD_TEXT = (
    "Halo Admin TrailGear Rent, saya lupa password akun saya. "
    "Mohon bantuan untuk reset password."
)


def build_whatsapp_url(message: str = "") -> str:
    """Bangun tautan wa.me resmi dengan pesan URL-encoded (opsional)."""
    cleaned = (message or "").strip()
    if cleaned:
        return f"https://wa.me/{WHATSAPP_NUMBER}?text={quote(cleaned)}"
    return f"https://wa.me/{WHATSAPP_NUMBER}"
