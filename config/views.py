"""Handler error tingkat proyek (patch H-01 pentest 2026-12-22).

Dipasang lewat ``config/urls.py`` sebagai ``handler404`` / ``handler500``.
Ini adalah jaring pengaman kedua: bila exception lolos dari
``SafeErrorMiddleware`` (mis. terjadi saat render template atau di handler
yang dipanggil di luar rantai middleware), Django tetap memanggil handler
ini — bukan halaman teknis DEBUG.

Catatan: dengan DEBUG=True, Django memanggil ``technical_404_response`` /
``technical_500_response`` alih-alih handler ini. Karena itu middleware
tetap lapis utama; handler ini untuk DEBUG=False (produksi) + kasus tepi.
"""

from django.template import loader
from django.http import HttpResponse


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
