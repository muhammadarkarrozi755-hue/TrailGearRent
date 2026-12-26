"""Validator media produk katalog TrailGear (dipakai bersama oleh model & form)."""

import re

from django.core.exceptions import ValidationError

from rentals.validators import (
    HEADER_SIZE,
    IMAGE_EXTENSIONS,
    MAGIC_LABEL,
    MAX_UPLOAD_BYTES,
    _matches_magic_bytes,
    validate_original_name,
)

SAFE_STATIC_IMAGE_RE = re.compile(r"^[A-Za-z0-9_.-]+\.(jpg|jpeg|png|webp)$", re.IGNORECASE)


def validate_static_image_filename(raw_name: str) -> str:
    """Validasi nama berkas statis produk agar bebas path traversal & CSS/HTML injection."""
    fname = (raw_name or "").strip()
    if not fname:
        return ""
    if "/" in fname or "\\" in fname or ".." in fname:
        raise ValidationError("Nama file gambar statis tidak boleh mengandung path folder.")
    if not SAFE_STATIC_IMAGE_RE.fullmatch(fname):
        raise ValidationError(
            "Nama file statis hanya boleh huruf/angka/underscore/strip dan berekstensi .jpg/.jpeg/.png/.webp."
        )
    return fname


def validate_product_image(uploaded_file) -> str:
    """Validasi unggahan gambar produk (hanya gambar asli JPG/PNG/WEBP, bukan PDF/SVG/script)."""
    ext = validate_original_name(getattr(uploaded_file, "name", ""))
    if ext not in IMAGE_EXTENSIONS:
        raise ValidationError("Gambar produk harus berformat JPG, JPEG, PNG, atau WEBP.")

    size = int(getattr(uploaded_file, "size", 0) or 0)
    if size <= 0:
        raise ValidationError("Berkas gambar kosong tidak dapat diunggah.")
    if size > MAX_UPLOAD_BYTES:
        raise ValidationError("Ukuran gambar produk maksimal 5 MB.")

    try:
        uploaded_file.seek(0)
        header = uploaded_file.read(HEADER_SIZE)
    finally:
        uploaded_file.seek(0)

    if not isinstance(header, (bytes, bytearray)) or not _matches_magic_bytes(ext, bytes(header)):
        expected = MAGIC_LABEL.get(ext, "gambar")
        raise ValidationError(f"Isi berkas bukan {expected} yang valid.")

    return ext
