"""Matcher pola serangan untuk telemetri HTTP (F5).

Prinsip yang dipegang:

1. **Dijalankan saat request lewat**, bukan saat data dibaca. Dengan begitu
   payload tidak perlu disimpan untuk bisa dideteksi — console tetap bisa
   menemukan SQLi/XSS/path traversal walau `SECOPS_CAPTURE_PAYLOAD=0`.
2. **Hanya nama sinyal yang disimpan** (`signals: ["sqli_strong"]`), bukan
   payload. Tabel telemetri tidak pernah menjadi arsip serangan berisi PII.
3. **Konfirmasi berlapis.** Pola "lemah" tidak pernah berdiri sendiri:
   ia butuh pola kedua atau ciri struktural. Ini yang menjaga agar pencarian
   kata "black or white" tidak dianggap SQL injection.
4. **Tanpa regex catastrophik.** Semua pola linear (tanpa kuantifier
   bersarang) supaya penyerang tidak bisa membebani CPU lewat regex.
"""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import unquote_plus

# --------------------------------------------------------------- normalisasi
SPACE_RE = re.compile(r"\s+")
SQL_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)

#: Batas ukuran teks yang dipindai (payload sangat panjang hanya dipotong).
MAX_SCAN_CHARS = 2048


def _variants(text: str) -> list[str]:
    """Dua bentuk normalisasi: komentar dibuang, dan komentar jadi spasi.

    Keduanya perlu. `un/**/ion` dirancang untuk menipu filter berbasis
    substring (bentuk pertama menangkapnya menjadi "union"), sedangkan
    `union/**/select` adalah dua token sah di SQL (bentuk kedua menangkapnya
    menjadi "union select").
    """
    value = unquote_plus(unquote_plus(text or "")).replace("\x00", "")
    value = unicodedata.normalize("NFKC", value)
    joined = SPACE_RE.sub(" ", SQL_COMMENT_RE.sub("", value)).strip()[:MAX_SCAN_CHARS]
    spaced = SPACE_RE.sub(" ", SQL_COMMENT_RE.sub(" ", value)).strip()[:MAX_SCAN_CHARS]
    return [joined] if joined == spaced else [joined, spaced]


def normalize(text: str) -> str:
    """Normalisasi untuk pencocokan.

    Decode dua kali menutup bypass `%253C` (double-encoding), NFKC menutup
    huruf fullwidth (`ＳＥＬＥＣＴ`), dan komentar SQL penyela (`un/**/ion`)
    dibuang supaya kata kuncinya utuh.
    """
    if not text:
        return ""
    value = unquote_plus(text)
    value = unquote_plus(value)
    value = unicodedata.normalize("NFKC", value).replace("\x00", "")
    value = SQL_COMMENT_RE.sub("", value)
    return SPACE_RE.sub(" ", value).strip()[:MAX_SCAN_CHARS]


# -------------------------------------------------------------------- pola
# Catatan: semuanya tanpa nested quantifier (aman dari backtracking).
SQLI_STRONG = (
    r"\bunion\s+(?:all\s+)?select\b",
    r"\b(?:pg_|my)?sleep\s*\(\s*\d",
    r"\bbenchmark\s*\(",
    r"\binformation_schema\b",
    r"\bxp_cmdshell\b",
    r"\binto\s+(?:out|dump)file\b",
    r";\s*(?:select|insert|update|delete|drop|alter|create)\b",
    r"\bwaitfor\s+delay\b",
    r"\bload_file\s*\(",
    r"\bextractvalue\s*\(",
    r"\bupdatexml\s*\(",
)
SQLI_WEAK = (
    r"'\s*(?:or|and)\s+'?\w+'?\s*=\s*'?\w+",
    r"\b(?:or|and)\b\s+\d+\s*=\s*\d+",
    r"--\s*$",
    r"'\s*#",
)

XSS_STRONG = (
    r"<\s*script\b",
    r"</\s*script\s*>",
    r"<\s*svg\b[^>]{0,80}\bon\w+\s*=",
    r"<\s*iframe\b",
    r"<\s*img\b[^>]{0,80}\bonerror\s*=",
    r"javascript\s*:",
    r"data\s*:\s*text/html",
    r"document\.cookie",
    r"document\.write\s*\(",
    r"\beval\s*\(",
)
XSS_WEAK = (
    r"\bon(?:error|load|click|focus|mouseover|animationstart)\s*=",
    r"<\s*svg\b",
    r"<\s*body\b",
)

TRAV_STRONG = (
    r"\.\./",
    r"\.\.\\",
    r"%2e%2e%2f",
    r"%252e%252e",
    r"\.\.\.\.//",
    r"/etc/passwd",
    r"/etc/shadow",
    r"/proc/self/",
    r"win\.ini",
    r"boot\.ini",
    r"php://(?:filter|input|fd)",
    r"expect://",
    r"phar://",
    r"\bC:\\\\",
)

RCE_STRONG = (
    r"[;&|`]\s*(?:id|whoami|uname|cat|ls|dir|wget|curl|nc|bash|sh|python)\b",
    r"\$\([^)]{1,80}\)",
    r"`[^`]{1,80}`",
    r"\bbash\s+-i\b",
    r"/dev/tcp/",
    r"\bnc\s+-e\b",
    r"mkfifo",
    r"\bcurl\s+http[^\s|]{0,120}\|\s*(?:sh|bash)",
    r"\bpowershell\b",
    r"\bcertutil\b",
    r"\bmshta\b",
)
RCE_DESERIALIZE = (
    r"\bgASV[A-Za-z0-9+/]{8,}",
    r"\bgAJ9[A-Za-z0-9+/]{8,}",
    r"\x80\x04\x95",
    r"!!python/object",
    r"\brO0AB",
    r"O:8:\"stdClass\"",
)
RCE_JNDI = (
    r"\$\{jndi:(?:ldap|rmi|dns)://",
    r"\$\{lower:",
    r"\$\{env:",
)

SSRF_STRONG = (
    r"169\.254\.169\.254",
    r"metadata\.google\.internal",
    r"100\.100\.100\.200",
    r"\b(?:file|gopher|dict|jar)://",
    r"\b(?:127\.0\.0\.1|0\.0\.0\.0|localhost)\b",
    r"2130706433",
    r"0x7f000001",
)

#: Aturan khusus: sinyal yang hanya boleh dihitung bila parameter sensitif.
FILENAME_KEYS = ("file", "path", "doc", "template", "page", "img", "proof", "berkas")
URL_KEYS = ("next", "redirect", "return", "url", "callback", "target")


def _compile(patterns: tuple[str, ...]) -> list[re.Pattern]:
    return [re.compile(p, re.IGNORECASE) for p in patterns]


_COMPILED = {
    "sqli_strong": _compile(SQLI_STRONG),
    "sqli_weak": _compile(SQLI_WEAK),
    "xss_strong": _compile(XSS_STRONG),
    "xss_weak": _compile(XSS_WEAK),
    "trav_strong": _compile(TRAV_STRONG),
    "rce_strong": _compile(RCE_STRONG),
    "rce_deserialize": _compile(RCE_DESERIALIZE),
    "rce_jndi": _compile(RCE_JNDI),
    "ssrf_strong": _compile(SSRF_STRONG),
}

#: Sinyal yang dianggap cukup kuat untuk berdiri sendiri.
STRONG_SIGNALS = frozenset(
    {"sqli_strong", "xss_strong", "trav_strong", "rce_strong",
     "rce_deserialize", "rce_jndi", "ssrf_strong"}
)


def _any(patterns: list[re.Pattern], text: str) -> bool:
    return any(pattern.search(text) for pattern in patterns)


def structural_score(text: str) -> int:
    """Ciri struktural yang menambah keyakinan pada sinyal lemah."""
    score = 0
    if text.count("'") >= 2:
        score += 1
    if text.count('"') >= 2:
        score += 1
    if "--" in text or ";" in text:
        score += 1
    if text.count("(") >= 2:
        score += 1
    return score


def scan(payload: str, keys: list[str] | None = None) -> list[str]:
    """Kembalikan daftar nama sinyal untuk satu payload (query+body).

    `keys` adalah nama parameter yang dikirim; dipakai untuk menaikkan
    keyakinan pada pola yang hanya berbahaya di parameter tertentu
    (path traversal di `?file=`, open redirect di `?next=`).
    """
    text = normalize(payload)
    if not text:
        return []

    variants = _variants(payload)
    signal_names: list[str] = []
    keys = [k.lower() for k in (keys or [])]

    if any(_any(_COMPILED["sqli_strong"], v) for v in variants):
        signal_names.append("sqli_strong")
    elif _any(_COMPILED["sqli_weak"], text) and structural_score(text) >= 2:
        signal_names.append("sqli_weak")

    if any(_any(_COMPILED["xss_strong"], v) for v in variants):
        signal_names.append("xss_strong")
    elif _any(_COMPILED["xss_weak"], text) and ("<" in text or ">" in text):
        signal_names.append("xss_weak")

    if any(_any(_COMPILED["trav_strong"], v) for v in variants):
        signal_names.append("trav_strong")
    elif any(k in FILENAME_KEYS for k in keys) and (".." in text or "/" in text):
        signal_names.append("trav_filename")

    if any(_any(_COMPILED["rce_strong"], v) for v in variants):
        signal_names.append("rce_strong")
    if any(_any(_COMPILED["rce_deserialize"], v) for v in variants):
        signal_names.append("rce_deserialize")
    if any(_any(_COMPILED["rce_jndi"], v) for v in variants):
        signal_names.append("rce_jndi")

    if any(_any(_COMPILED["ssrf_strong"], v) for v in variants):
        # Loopback pada parameter URL tetap menarik; pada parameter lain
        # (mis. `q=127.0.0.1`) itu sekadar pencarian.
        if any(k in URL_KEYS for k in keys) or "://" in text:
            signal_names.append("ssrf_strong")

    return signal_names


def is_suspicious(signals: list[str]) -> bool:
    return bool(signals)


def severity_of(signals: list[str]) -> str:
    """Severity tertinggi yang bisa disimpulkan dari sekumpulan sinyal."""
    if any(s in STRONG_SIGNALS for s in signals):
        return "high"
    return "medium" if signals else "info"

