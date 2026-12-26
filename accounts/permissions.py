"""Proteksi view berbasis role (Django Groups) dengan Full Stealth 404.

Contoh:
    @role_required(ROLE_ADMIN)
    def admin_dashboard(request): ...

Superuser selalu lolos. Pengunjung anonim maupun user login tanpa role yang
cocok mendapat HTTP 404 (identik dengan halaman tidak ada untuk mencegah
route enumeration), dan percobaan user login tetap dicatat sebagai ACCESS_DENIED.
"""

from functools import wraps

from django.http import Http404
from django.views.decorators.cache import never_cache

from .models import SecurityEvent
from .roles import has_role, primary_role
from .security import log_event


def role_required(*roles):
    def decorator(view_func):
        @wraps(view_func)
        @never_cache
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                raise Http404()

            if has_role(request.user, *roles):
                return view_func(request, *args, **kwargs)

            log_event(
                request,
                SecurityEvent.ACCESS_DENIED,
                SecurityEvent.STATUS_BLOCKED,
                user=request.user,
                description=(
                    f"path={request.path} role={primary_role(request.user) or 'none'} "
                    f"butuh={','.join(roles)}"
                ),
            )
            raise Http404()

        return _wrapped

    return decorator
