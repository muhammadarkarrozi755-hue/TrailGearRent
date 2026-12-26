"""Handler error tingkat proyek (patch H-01)."""

import logging
import sys
import uuid

from django.conf import settings
from django.db.utils import InterfaceError, OperationalError
from django.http import HttpResponse
from django.template import loader

logger = logging.getLogger("django.request")


def _error_ref() -> str:
    return uuid.uuid4().hex[:8].upper()


def _render(template, context, status, *, ref=None, headers=None):
    try:
        html = loader.render_to_string(template, context)
        response = HttpResponse(html, status=status)
    except Exception:  # pragma: no cover - template rusak tidak boleh 500
        response = HttpResponse(
            "Terjadi gangguan pada server.", status=status, content_type="text/plain"
        )
    response["Cache-Control"] = "no-store"
    if ref:
        response["X-Error-Reference"] = ref
    for key, val in (headers or {}).items():
        response[key] = val
    return response


def safe_404(request, exception=None):
    ref = _error_ref()
    return _render("404.html", {"error_ref": ref}, 404, ref=ref)


def safe_500(request):
    exc = sys.exc_info()[1] or getattr(request, "_tg_last_exc", None)
    ref = _error_ref()
    path = getattr(request, "path", "-")
    if isinstance(exc, (OperationalError, InterfaceError)):
        logger.error(
            "DB_UNAVAILABLE ref=%s path=%s %s",
            ref,
            path,
            f"{type(exc).__name__}: {exc}"[:400],
        )
        retry_after = str(getattr(settings, "DB_RETRY_AFTER_SECONDS", 30))
        return _render(
            "503.html",
            {"error_ref": ref},
            503,
            ref=ref,
            headers={"Retry-After": retry_after},
        )
    logger.error(
        "UNHANDLED ref=%s path=%s method=%s",
        ref,
        path,
        getattr(request, "method", "-"),
    )
    return _render("500.html", {"error_ref": ref}, 500, ref=ref)


def safe_503(request):
    ref = _error_ref()
    retry_after = str(getattr(settings, "DB_RETRY_AFTER_SECONDS", 30))
    return _render(
        "503.html",
        {"error_ref": ref},
        503,
        ref=ref,
        headers={"Retry-After": retry_after},
    )


def safe_csrf_failure(request, reason=""):
    """Cegah oracle 403 CSRF pada POST anonim/non-staf ke route staf & SecOps."""
    from django.views.csrf import csrf_failure as django_csrf_failure

    from accounts.roles import ROLE_ADMIN, ROLE_CASHIER, has_role
    from config.url_prefixes import is_admin_or_secops_path, is_staff_or_secops_path

    path = getattr(request, "path", "")
    if is_staff_or_secops_path(path):
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return safe_404(request)
        if is_admin_or_secops_path(path) and not has_role(user, ROLE_ADMIN):
            return safe_404(request)
        if not has_role(user, ROLE_ADMIN, ROLE_CASHIER):
            return safe_404(request)
    return django_csrf_failure(request, reason=reason)
