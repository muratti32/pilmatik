"""Laptop stand-ins for the hardware and camera ports (no GPIO, servo or camera needed)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from pilmatik.adapters.kare_arsivi import KARE_SAYISI, KareArsivi
from pilmatik.core.events import ClassificationResult, Etiket, FrameResult, TrayPosition
from pilmatik.core.models import VeriHedefi


class MockHardware:
    def __init__(self) -> None:
        self.tray = TrayPosition.CENTER
        self.shakes = 0
        self.buzzer_on = False

    def move_tray(self, position: TrayPosition) -> None:
        self.tray = position

    def shake_tray(self) -> None:
        self.shakes += 1

    def buzzer(self, on: bool) -> None:
        self.buzzer_on = on


class MockCamera:
    """Answers a capture request with five frames of the label chosen from the keyboard."""

    def __init__(self, arsiv: KareArsivi | None = None) -> None:
        self.next_label = Etiket.PIL
        self._arsiv = arsiv
        self._pending: int | None = None

    def request_capture(self, istek: int, hedef: VeriHedefi | None = None) -> None:
        self._pending = istek
        if hedef is not None and self._arsiv is not None:
            # no real camera on the laptop: placeholder bytes keep the folder layout testable
            self._arsiv.yaz(hedef, [f"mock-{i}".encode() for i in range(KARE_SAYISI)])

    def take_result(self) -> ClassificationResult | None:
        if self._pending is None:
            return None
        istek = self._pending
        self._pending = None
        frames = tuple(FrameResult(self.next_label, 0.95) for _ in range(KARE_SAYISI))
        return ClassificationResult(frames, istek)


class MockSistem:
    """Mock "Kapat": stops the app (the real adapter would shut the Pi down)."""

    def __init__(self, stop_app: Callable[[], None]) -> None:
        self._stop_app = stop_app

    def kapat(self) -> None:
        self._stop_app()


class MockUsb:
    """A laptop directory stands in for the stick; a missing directory means not plugged in."""

    def __init__(self, dizin: Path) -> None:
        self._dizin = dizin

    def takili(self) -> bool:
        return self._dizin.is_dir()

    def yaz(self, dosya_adi: str, icerik: bytes) -> None:
        (self._dizin / dosya_adi).write_bytes(icerik)
