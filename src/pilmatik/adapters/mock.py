"""Laptop stand-ins for the hardware and camera ports (no GPIO, servo or camera needed)."""

from __future__ import annotations

from collections.abc import Callable

from pilmatik.core.events import ClassificationResult, Etiket, FrameResult, TrayPosition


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

    def __init__(self) -> None:
        self.next_label = Etiket.PIL
        self._pending = False

    def request_capture(self) -> None:
        self._pending = True

    def take_result(self) -> ClassificationResult | None:
        if not self._pending:
            return None
        self._pending = False
        frames = tuple(FrameResult(self.next_label, 0.95) for _ in range(5))
        return ClassificationResult(frames)


class MockSistem:
    """Mock "Kapat": stops the app (the real adapter would shut the Pi down)."""

    def __init__(self, stop_app: Callable[[], None]) -> None:
        self._stop_app = stop_app

    def kapat(self) -> None:
        self._stop_app()
