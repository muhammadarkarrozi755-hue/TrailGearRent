"""Sumber: tabel `accounts_securityevent` (audit trail aplikasi).

Ini sumber **utama** dan satu-satunya yang `required=True`: kalau tabel ini
tidak terbaca, console harus menyatakan dirinya buta, bukan menampilkan
"tidak ada aktivitas".

Sifat:

- **Baca saja.** Tidak ada `save()`, `update()`, `delete()` di modul ini.
  `.only(...)` dipakai agar kolom besar (`description`) tidak menarik seluruh
  baris yang tidak dibutuhkan.
- Django **tidak** diimpor saat modul dimuat, sehingga paket bisa diuji
  tanpa `DJANGO_SETTINGS_MODULE` dan tanpa database.
- Peran (role) diambil dari grup yang sudah di-prefetch; tidak ada query
  tambahan per baris (menghindari N+1 pada tabel yang bisa berisi puluhan
  ribu baris).
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Iterator

from ..envelope import Actor, Envelope, Network, build, ensure_utc
from .base import STATUS_DOWN, STATUS_OK, Source

DESC_FIELD_RE = re.compile(r"(?<!\w)(?P<key>[A-Za-z_][\w]*)=(?P<val>[^\s]+)")

# Prioritas peran, disalin dari accounts.roles agar modul ini tidak perlu
# mengimpor Django hanya untuk membaca konstanta.
_ROLE_PRIORITY = {"admin": 0, "cashier": 1, "customer": 2}


def _role_of(user) -> str:
    """Peran utama dari grup yang sudah di-prefetch (tanpa query baru)."""
    if user is None:
        return ""
    try:
        groups = [g.name for g in user.groups.all()]
    except Exception:  # pragma: no cover - prefetch tidak tersedia
        return ""
    if not groups:
        return ""
    return sorted(groups, key=lambda n: _ROLE_PRIORITY.get(n.lower(), 9))[0]


def _attrs_from_description(description: str) -> dict[str, str]:
    """`desc=path=/x role=Customer` -> {"path": "/x", "role": "Customer"}.

    Nilai yang mengandung spasi tidak didukung (memang tidak dipakai di
    aplikasi); kelebihannya tetap aman karena regex hanya mengambil token.
    """
    if not description:
        return {}
    return {m.group("key").lower(): m.group("val") for m in DESC_FIELD_RE.finditer(description)}


class DbEventsSource(Source):
    """Pembaca audit trail dari tabel aplikasi."""

    name = "security_event"
    kind = "audit"
    required = True

    def __init__(self, *, limit_default: int = 200) -> None:
        self.limit_default = limit_default

    # ------------------------------------------------------------------ API
    def fetch(
        self,
        *,
        since: datetime | None = None,
        until: datetime | None = None,
        limit: int | None = None,
    ) -> Iterator[Envelope]:
        SecurityEvent = self._model()
        if SecurityEvent is None:
            return

        limit = limit or self.limit_default
        queryset = (
            SecurityEvent.objects.select_related("user")
            .prefetch_related("user__groups")
            .order_by("-timestamp")
            .only(
                "id",
                "timestamp",
                "event_type",
                "status",
                "ip_address",
                "user_agent",
                "description",
                "user__id",
                "user__username",
            )
        )
        if since is not None:
            queryset = queryset.filter(timestamp__gte=ensure_utc(since))
        if until is not None:
            queryset = queryset.filter(timestamp__lte=ensure_utc(until))

        for event in queryset[:limit].iterator(chunk_size=200):
            yield self._to_envelope(event)

    def health(self) -> dict:
        SecurityEvent = self._model()
        if SecurityEvent is None:
            return {
                "source": self.name,
                "kind": self.kind,
                "status": STATUS_DOWN,
                "error": "Django/ORM tidak tersedia (settings belum dikonfigurasi?)",
            }
        try:
            last = SecurityEvent.objects.order_by("-timestamp").values_list("timestamp", flat=True).first()
            total = SecurityEvent.objects.count()
        except Exception as exc:  # pragma: no cover - DB down
            return {
                "source": self.name,
                "kind": self.kind,
                "status": STATUS_DOWN,
                "error": f"{type(exc).__name__}: {exc}",
            }
        age = None
        if last is not None:
            age = round((ensure_utc(datetime.now(last.tzinfo)) - ensure_utc(last)).total_seconds(), 1)
        return {
            "source": self.name,
            "kind": self.kind,
            "status": STATUS_OK,
            "rows_total": total,
            "last_event_s_ago": age,
        }

    # -------------------------------------------------------------- internal
    @staticmethod
    def _model():
        """Impor model secara malas; `None` bila Django belum siap."""
        try:
            from accounts.models import SecurityEvent  # noqa: PLC0415
        except Exception:
            return None
        return SecurityEvent

    def _to_envelope(self, event) -> Envelope:
        attrs = _attrs_from_description(getattr(event, "description", "") or "")
        target: dict[str, str] = {}
        for key in ("path", "order", "jenis", "jalur"):
            if key in attrs:
                target[key] = attrs.pop(key)

        user = getattr(event, "user", None)
        return build(
            uid=f"db:{event.pk}",
            kind="audit",
            ts=ensure_utc(event.timestamp),
            event_type=event.event_type,
            status=event.status,
            actor=Actor(
                user_id=getattr(user, "pk", None),
                username=getattr(user, "username", "") or "",
                role=_role_of(user),
            ),
            network=Network(
                ip=event.ip_address or None,
                user_agent=getattr(event, "user_agent", "") or "",
            ),
            target=target,
            attrs=attrs,
            message=(getattr(event, "description", "") or "")[:500],
        )
