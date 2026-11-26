"""Ports: the only way the core touches hardware, camera, clock and storage.

Sensor edges and classification results flow back in as events.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from pilmatik.core.events import TrayPosition
from pilmatik.core.models import Atim, Ogrenci


class Hardware(Protocol):
    def move_tray(self, position: TrayPosition) -> None: ...

    def shake_tray(self) -> None: ...


class Camera(Protocol):
    def request_capture(self) -> None:
        """Start capturing and classifying 5 frames; the result arrives as an event."""
        ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class Store(Protocol):
    def kaydet_atim(self, atim: Atim) -> None: ...

    def toplam_pil_sayisi(self) -> int: ...

    def kaydet_ogrenci(self, ogrenci: Ogrenci) -> None: ...

    def ogrenci_bul(self, okul_no: str) -> Ogrenci | None: ...

    def donem_puani(self, okul_no: str) -> int: ...
