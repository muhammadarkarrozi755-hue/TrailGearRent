"""Helper kriptografi level aplikasi untuk data PII TrailGear Rent.

Menyediakan:
- Enkripsi AEAD AES-256-GCM berversi (``enc:v2:<kid>:<base64(nonce + ct)>``)
  dengan AAD terikat pada konteks model/kolom serta kompatibilitas baca
  ``enc:v1:`` (AAD global lama) untuk backup/data sebelum migrasi, plus
  dukungan rotasi banyak kunci lewat ``FIELD_ENCRYPTION_KEYS``.
- Blind index deterministik HMAC-SHA256 (``blind_index``) memakai
  ``FIELD_HASH_PEPPER`` terpisah untuk pencarian exact tanpa dekripsi massal.
- Normalisasi nomor telepon & NIK serta masking permanen NIK KTP.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
from functools import lru_cache

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ENC_V1_PREFIX = "enc:v1:"
ENC_V2_PREFIX = "enc:v2:"
ENC_PREFIX = ENC_V2_PREFIX
LEGACY_V1_AAD = b"trailgear:pii:v1"
AAD = LEGACY_V1_AAD
NONCE_BYTES = 12


def _build_v2_aad(context: str, kid: str) -> bytes:
    clean_ctx = (context or "generic").strip() or "generic"
    return f"trailgear:pii:v2:{clean_ctx}:{kid}".encode("utf-8")


class DecryptionError(ValueError):
    """Dilempar saat ciphertext rusak, dimodifikasi, atau kuncinya salah."""


def _decode_b64_key(b64_text: str) -> bytes:
    cleaned = b64_text.strip()
    if not cleaned:
        raise RuntimeError("Kunci enkripsi base64 tidak boleh kosong.")
    padded = cleaned + "=" * (-len(cleaned) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
    except Exception as exc:
        raise RuntimeError("Format base64 pada FIELD_ENCRYPTION_KEYS tidak valid.") from exc
    if len(raw) != 32:
        raise RuntimeError(
            f"Setiap kunci AES-256-GCM harus tepat 32 byte (diterima {len(raw)} byte)."
        )
    return raw


def parse_field_encryption_keys(
    raw: str, *, debug: bool, secret_key: str
) -> list[tuple[str, bytes]]:
    """Parse daftar kunci dari ``FIELD_ENCRYPTION_KEYS`` (urutan pertama = kunci utama)."""
    raw_clean = (raw or "").strip()
    if not raw_clean:
        if not debug:
            raise RuntimeError(
                "FIELD_ENCRYPTION_KEYS belum diset di produksi (DEBUG=False)."
            )
        dev_key = hashlib.sha256(f"trailgear:dev-enc:{secret_key}".encode("utf-8")).digest()
        return [("kdev", dev_key)]

    parsed: list[tuple[str, bytes]] = []
    seen_kids: set[str] = set()
    for part in raw_clean.split(","):
        item = part.strip()
        if not item:
            continue
        if ":" in item:
            kid, b64_part = item.split(":", 1)
            kid = kid.strip()
            if not kid or any(ch.isspace() for ch in kid) or ":" in kid:
                raise RuntimeError(
                    f"Key ID (kid) tidak valid pada FIELD_ENCRYPTION_KEYS: '{kid}'."
                )
            key_bytes = _decode_b64_key(b64_part)
        else:
            key_bytes = _decode_b64_key(item)
            kid = hashlib.sha256(key_bytes).hexdigest()[:8]

        if kid in seen_kids:
            raise RuntimeError(f"Duplikasi key ID '{kid}' di FIELD_ENCRYPTION_KEYS.")
        seen_kids.add(kid)
        parsed.append((kid, key_bytes))

    if not parsed:
        raise RuntimeError("FIELD_ENCRYPTION_KEYS tidak berisi kunci yang valid.")
    return parsed


def load_field_hash_pepper(raw: str, *, debug: bool, secret_key: str) -> str:
    """Validasi atau turunkan pepper dev untuk HMAC-SHA256 blind index."""
    cleaned = (raw or "").strip()
    if not cleaned:
        if not debug:
            raise RuntimeError(
                "FIELD_HASH_PEPPER belum diset di produksi (DEBUG=False)."
            )
        return hashlib.sha256(f"trailgear:dev-pepper:{secret_key}".encode("utf-8")).hexdigest()

    if len(cleaned.encode("utf-8")) < 32:
        raise RuntimeError("FIELD_HASH_PEPPER harus minimal 32 byte.")
    return cleaned


@lru_cache(maxsize=16)
def _compile_keyring(
    raw_keys: str, debug: bool, secret_key: str
) -> tuple[str, dict[str, AESGCM]]:
    entries = parse_field_encryption_keys(raw_keys, debug=debug, secret_key=secret_key)
    primary_kid = entries[0][0]
    keyring = {kid: AESGCM(key_bytes) for kid, key_bytes in entries}
    return primary_kid, keyring


def get_encryption_keyring() -> tuple[str, dict[str, AESGCM]]:
    """Ambil (primary_kid, {kid: AESGCM}) sesuai konfigurasi Django aktif."""
    from django.conf import settings

    return _compile_keyring(
        getattr(settings, "FIELD_ENCRYPTION_KEYS", ""),
        bool(getattr(settings, "DEBUG", False)),
        getattr(settings, "SECRET_KEY", ""),
    )


@lru_cache(maxsize=16)
def _compile_pepper_bytes(raw_pepper: str, debug: bool, secret_key: str) -> bytes:
    return load_field_hash_pepper(
        raw_pepper, debug=debug, secret_key=secret_key
    ).encode("utf-8")


def get_hash_pepper_bytes() -> bytes:
    """Ambil byte pepper HMAC sesuai konfigurasi Django aktif."""
    from django.conf import settings

    return _compile_pepper_bytes(
        getattr(settings, "FIELD_HASH_PEPPER", ""),
        bool(getattr(settings, "DEBUG", False)),
        getattr(settings, "SECRET_KEY", ""),
    )


def is_encrypted(value: str | None) -> bool:
    return isinstance(value, str) and (
        value.startswith(ENC_V2_PREFIX) or value.startswith(ENC_V1_PREFIX)
    )


def _parse_token_payload(rest: str) -> tuple[str, bytes, bytes]:
    if ":" not in rest:
        raise DecryptionError("Format token terenkripsi tidak valid.")
    kid, payload_b64 = rest.split(":", 1)

    padded = payload_b64 + "=" * (-len(payload_b64) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
    except Exception as exc:
        raise DecryptionError("Payload base64 terenkripsi rusak.") from exc

    if len(raw) < NONCE_BYTES + 16:
        raise DecryptionError("Panjang payload ciphertext tidak memenuhi standar AEAD.")

    return kid, raw[:NONCE_BYTES], raw[NONCE_BYTES:]


def encrypt_value(plaintext: str | None, *, context: str = "generic") -> str | None:
    """Enkripsi string non-kosong dengan AES-256-GCM enc:v2 dan AAD per-konteks."""
    if plaintext is None or plaintext == "":
        return plaintext

    primary_kid, keyring = get_encryption_keyring()
    nonce = os.urandom(NONCE_BYTES)
    aad = _build_v2_aad(context, primary_kid)
    ciphertext = keyring[primary_kid].encrypt(nonce, str(plaintext).encode("utf-8"), aad)
    encoded = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")
    return f"{ENC_V2_PREFIX}{primary_kid}:{encoded}"


def decrypt_value(
    token: str | None, *, context: str = "generic", allow_plaintext: bool | None = None
) -> str | None:
    """Dekripsi token enc:v2: (AAD terikat konteks) atau enc:v1: (legacy read-only).

    Saat ``allow_plaintext`` False (default via ``settings.ALLOW_LEGACY_PLAINTEXT_PII``),
    nilai non-kosong tanpa prefiks ``enc:v1:`` / ``enc:v2:`` ditolak (``DecryptionError``).
    """
    if token is None or token == "":
        return token

    if token.startswith(ENC_V2_PREFIX):
        kid, nonce, ciphertext = _parse_token_payload(token[len(ENC_V2_PREFIX) :])
        _, keyring = get_encryption_keyring()
        cipher = keyring.get(kid)
        if cipher is None:
            raise DecryptionError(
                "Gagal mendekripsi data PII: key ID tidak ditemukan di keyring."
            )
        try:
            plaintext_bytes = cipher.decrypt(
                nonce, ciphertext, _build_v2_aad(context, kid)
            )
            return plaintext_bytes.decode("utf-8")
        except (InvalidTag, UnicodeDecodeError) as exc:
            raise DecryptionError(
                "Gagal mendekripsi data PII: kunci, konteks kolom, atau ciphertext tidak cocok."
            ) from exc

    if not token.startswith(ENC_V1_PREFIX):
        if allow_plaintext is None:
            allow_plaintext = _allow_legacy_plaintext_pii()
        if allow_plaintext:
            return token
        raise DecryptionError(
            "Data PII tidak terenkripsi ditolak (ALLOW_LEGACY_PLAINTEXT_PII=False)."
        )

    kid, nonce, ciphertext = _parse_token_payload(token[len(ENC_V1_PREFIX) :])
    _, keyring = get_encryption_keyring()

    candidates: list[AESGCM] = []
    if kid in keyring:
        candidates.append(keyring[kid])
    for other_kid, cipher in keyring.items():
        if other_kid != kid:
            candidates.append(cipher)

    for cipher in candidates:
        try:
            plaintext_bytes = cipher.decrypt(nonce, ciphertext, LEGACY_V1_AAD)
            return plaintext_bytes.decode("utf-8")
        except (InvalidTag, UnicodeDecodeError):
            continue

    raise DecryptionError(
        "Gagal mendekripsi data PII: kunci tidak cocok atau ciphertext dimodifikasi."
    )


def _allow_legacy_plaintext_pii() -> bool:
    try:
        from django.conf import settings
        from django.core.exceptions import ImproperlyConfigured

        try:
            return bool(getattr(settings, "ALLOW_LEGACY_PLAINTEXT_PII", False))
        except ImproperlyConfigured:
            return False
    except ImportError:
        return False


def normalize_phone(value: str | None) -> str:
    """Normalkan nomor telepon ke format digit lokal ``08...`` (7-15 digit)."""
    if not value:
        return ""
    digits = "".join(ch for ch in str(value) if ch.isascii() and ch.isdigit())
    if digits.startswith("00620") and len(digits) >= 12:
        digits = "0" + digits[5:]
    elif digits.startswith("0062") and len(digits) >= 11:
        digits = "0" + digits[4:]
    elif digits.startswith("620") and len(digits) >= 10:
        digits = "0" + digits[3:]
    elif digits.startswith("62") and len(digits) >= 9:
        digits = "0" + digits[2:]
    if len(digits) < 7 or len(digits) > 15:
        return ""
    return digits


def normalize_nik(value: str | None) -> str:
    """Kembalikan 16 digit NIK bila utuh; kembalikan ``''`` bila kosong atau tersamar."""
    if not value or "*" in str(value):
        return ""
    cleaned = str(value).strip()
    if re.fullmatch(r"\d{16}", cleaned):
        return cleaned
    return ""


def extract_last4(value: str | None) -> str:
    """Ambil 4 digit angka terakhir untuk indeks pencarian terbatas."""
    if not value:
        return ""
    digits = "".join(ch for ch in str(value) if ch.isascii() and ch.isdigit())
    return digits[-4:] if len(digits) >= 4 else ""


def mask_nik(value: str | None) -> str:
    """Samarkan NIK 16 digit menjadi ``3301********0001`` (idempoten)."""
    if not value:
        return ""
    s = str(value).strip()
    if not s:
        return ""
    if "*" in s:
        return s
    digits = "".join(ch for ch in s if ch.isascii() and ch.isdigit())
    if len(digits) == 16 and len(digits) == len(s):
        return f"{digits[:4]}********{digits[-4:]}"
    if len(s) >= 5:
        return f"{s[:2]}{'*' * (len(s) - 4)}{s[-2:]}"
    return "*" * len(s)


def blind_index(namespace: str, normalized_value: str) -> str:
    """Hitung HMAC-SHA256 hex 64 karakter dengan namespace domain terpisah."""
    if not normalized_value:
        return ""
    payload = f"{namespace}:{normalized_value}".encode("utf-8")
    return hmac.new(get_hash_pepper_bytes(), payload, hashlib.sha256).hexdigest()


def build_phone_lookup_q(query: str, prefix: str = ""):
    """Bangun query Q pencarian telepon lewat blind index (penuh) atau last4 (4 digit)."""
    from django.db.models import Q

    raw = (query or "").strip()
    if not raw:
        return Q(pk__in=[])
    if re.fullmatch(r"\d{4}", raw):
        return Q(**{f"{prefix}phone_last4": raw})
    norm = normalize_phone(raw)
    if norm:
        return Q(**{f"{prefix}phone_hash": blind_index("phone", norm)})
    return Q(pk__in=[])


def build_nik_lookup_q(query: str, prefix: str = ""):
    """Bangun query Q pencarian NIK lewat blind index (16 digit) atau last4 (4 digit)."""
    from django.db.models import Q

    raw = (query or "").strip()
    if not raw:
        return Q(pk__in=[])
    if re.fullmatch(r"\d{4}", raw):
        return Q(**{f"{prefix}id_card_last4": raw})
    norm = normalize_nik(raw)
    if norm:
        return Q(**{f"{prefix}id_card_hash": blind_index("nik", norm)})
    return Q(pk__in=[])
