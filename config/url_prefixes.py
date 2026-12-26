"""Helper normalisasi & pencocokan prefiks URL portal staf dan API SecOps."""

from __future__ import annotations

from django.conf import settings

DEFAULT_STAFF_PORTAL_PREFIX = "dashboard/"
DEFAULT_SECOPS_API_PREFIX = "api/secops/"
_STAFF_SECTIONS = ("admin", "cashier", "orders", "returns")


def normalize_url_prefix(raw: str | None, default: str) -> str:
    """Normalisasi prefiks URL: trim spasi/slash, fallback ke default, akhiri '/'."""
    cleaned = (raw or "").strip().strip("/")
    if not cleaned:
        cleaned = default.strip().strip("/")
    return f"{cleaned}/"


def get_staff_portal_prefix() -> str:
    return normalize_url_prefix(
        getattr(settings, "STAFF_PORTAL_PREFIX", DEFAULT_STAFF_PORTAL_PREFIX),
        DEFAULT_STAFF_PORTAL_PREFIX,
    )


def get_secops_api_prefix() -> str:
    return normalize_url_prefix(
        getattr(settings, "SECOPS_API_PREFIX", DEFAULT_SECOPS_API_PREFIX),
        DEFAULT_SECOPS_API_PREFIX,
    )


def _matches_section(path: str, prefix: str, sections: tuple[str, ...]) -> bool:
    p = path or "/"
    for sec in sections:
        base = f"/{prefix}{sec}"
        if p == base or p.startswith(f"{base}/"):
            return True
    return False


def _matches_prefix(path: str, prefix: str) -> bool:
    p = path or "/"
    base = f"/{prefix.rstrip('/')}"
    return p == base or p.startswith(f"{base}/")


def is_admin_or_secops_path(path: str) -> bool:
    return _matches_section(path, get_staff_portal_prefix(), ("admin",)) or _matches_prefix(
        path, get_secops_api_prefix()
    )


def is_staff_or_secops_path(path: str) -> bool:
    return _matches_section(
        path, get_staff_portal_prefix(), _STAFF_SECTIONS
    ) or _matches_prefix(path, get_secops_api_prefix())


def is_legacy_staff_or_secops_path(path: str) -> bool:
    if get_staff_portal_prefix() != DEFAULT_STAFF_PORTAL_PREFIX and _matches_section(
        path, DEFAULT_STAFF_PORTAL_PREFIX, _STAFF_SECTIONS
    ):
        return True
    if get_secops_api_prefix() != DEFAULT_SECOPS_API_PREFIX and _matches_prefix(
        path, DEFAULT_SECOPS_API_PREFIX
    ):
        return True
    return False
