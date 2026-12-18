"""Sumber: tabel `secops_requestevent` (telemetri HTTP, L2).

Baris di sini **bukan** peristiwa keamanan — ia fakta request. Barulah rule
engine (F5) yang menaikkannya menjadi kandidat serangan. Karena itu tipe
event-nya netral (`HTTP_2XX`, `HTTP_4XX`, ...), bukan tuduhan seperti
`SQL_INJECTION`.

`signals` sengaja diteruskan apa adanya, dengan tiga keadaan yang berbeda:
`None` = belum diperiksa, `[]` = sudah dipindai dan bersih, `[...]` = ada pola.
Frontend wajib membedakan ketiganya; menampilkan `None` sebagai "aman" adalah
kebohongan yang paling berbahaya di console ini.
"""

from __future__ import annotations

from datetime import datetime
from typing import Iterator

from ..envelope import Actor, Envelope, Network, build, ensure_utc
from .base import STATUS_DOWN, STATUS_OK, Source


class HttpEventsSource(Source):
    kind = "http"
    required = False
    name = "request_event"

    def __init__(self, *, limit_default: int = 200) -> None:
        self.limit_default = limit_default

    def fetch(
        self,
        *,
        since: datetime | None = None,
        until: datetime | None = None,
        limit: int | None = None,
    ) -> Iterator[Envelope]:
        model = self._model()
        if model is None:
            return

        limit = limit or self.limit_default
        queryset = model.objects.order_by("-ts").only(
            "id", "ts", "method", "path", "route", "status", "duration_ms",
            "resp_bytes", "query_keys", "body_keys", "signals", "user_id",
            "role", "ip", "session_hash", "ua_hash", "payload_snip",
        )
        if since is not None:
            queryset = queryset.filter(ts__gte=ensure_utc(since))
        if until is not None:
            queryset = queryset.filter(ts__lte=ensure_utc(until))

        for row in queryset[:limit].iterator(chunk_size=200):
            yield self._to_envelope(row)

    # ------------------------------------------------------------- internal
    @staticmethod
    def _model():
        try:
            from secops.models import RequestEvent  # noqa: PLC0415

            return RequestEvent
        except Exception:  # pragma: no cover - migrasi belum dijalankan
            return None

    @staticmethod
    def _event_type(status: int) -> str:
        bucket = int(status) // 100 if status else 0
        return {2: "HTTP_2XX", 3: "HTTP_3XX", 4: "HTTP_4XX", 5: "HTTP_5XX"}.get(bucket, "HTTP_OTHER")

    def _to_envelope(self, row) -> Envelope:
        return build(
            uid=f"http:{row.pk}",
            kind="http",
            ts=ensure_utc(row.ts),
            event_type=self._event_type(row.status),
            status=str(row.status),
            actor=Actor(user_id=row.user_id, role=row.role or ""),
            network=Network(ip=row.ip or None, session_hash=row.session_hash or ""),
            target={"path": row.path, "status": row.status},
            attrs={
                "method": row.method,
                "duration_ms": row.duration_ms,
                "resp_bytes": row.resp_bytes,
                "route": row.route,
                # Diteruskan apa adanya: None = belum diperiksa, [] = bersih.
                "signals": row.signals,
                "query_keys": row.query_keys or [],
                "body_keys": row.body_keys or [],
                "ua_hash": row.ua_hash,
                "snip": row.payload_snip,
            },
            message=f"{row.method} {row.path} → {row.status}",
        )

    def health(self) -> dict:
        model = self._model()
        if model is None:
            return {"source": self.name, "kind": self.kind, "status": STATUS_DOWN,
                    "error": "tabel belum ada (jalankan: python manage.py migrate secops)"}
        try:
            last = model.objects.order_by("-ts").values_list("ts", flat=True).first()
            total = model.objects.count()
        except Exception as exc:  # pragma: no cover - DB down
            return {"source": self.name, "kind": self.kind, "status": STATUS_DOWN,
                    "error": f"{type(exc).__name__}: {exc}"}

        age = None
        if last is not None:
            age = round((datetime.now(ensure_utc(last).tzinfo) - ensure_utc(last)).total_seconds(), 1)
        return {
            "source": self.name,
            "kind": self.kind,
            "status": STATUS_OK,
            "rows_total": total,
            "last_event_s_ago": age,
        }
