"""Handler error tingkat proyek (patch H-01)."""

from django.http import HttpResponse
from django.template import loader


def _render(template, context, status):
    try:
        html = loader.render_to_string(template, context)
    except Exception:  # pragma: no cover - template rusak tidak boleh 500
        return HttpResponse(
            "Terjadi gangguan pada server.", status=status, content_type="text/plain"
        )
    response = HttpResponse(html, status=status)
    response["Cache-Control"] = "no-store"
    return response


def safe_404(request, exception):
    return _render("404.html", {}, 404)


def safe_500(request):
    return _render("500.html", {}, 500)


def safe_503(request):
    return _render("503.html", {}, 503)
