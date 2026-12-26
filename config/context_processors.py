"""Context processor global untuk informasi kontak & lokasi resmi TrailGear Rent."""

from django.conf import settings

from .site_info import (
    STORE_ADDRESS,
    STORE_EMAIL,
    STORE_HOURS,
    WHATSAPP_DEFAULT_TEXT,
    WHATSAPP_DISPLAY,
    WHATSAPP_FORGOT_PASSWORD_TEXT,
    WHATSAPP_NUMBER,
    build_whatsapp_url,
)


def site_info(request):
    """Suntikkan variabel `site_info` & `static_version` ke seluruh template Django."""
    return {
        "static_version": settings.STATIC_ASSET_VERSION,
        "site_info": {
            "whatsapp_number": WHATSAPP_NUMBER,
            "whatsapp_display": WHATSAPP_DISPLAY,
            "whatsapp_url": build_whatsapp_url(WHATSAPP_DEFAULT_TEXT),
            "whatsapp_forgot_password_url": build_whatsapp_url(WHATSAPP_FORGOT_PASSWORD_TEXT),
            "address": STORE_ADDRESS,
            "hours": STORE_HOURS,
            "email": STORE_EMAIL,
        }
    }
