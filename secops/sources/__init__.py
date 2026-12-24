"""Sumber data. Satu modul per gudang data; tidak saling mengimpor."""

from __future__ import annotations

from .base import Source, STATUS_DEGRADED, STATUS_DOWN, STATUS_OK

__all__ = ["Source", "STATUS_OK", "STATUS_DEGRADED", "STATUS_DOWN"]
