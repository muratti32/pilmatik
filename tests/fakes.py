from __future__ import annotations

from datetime import UTC, datetime, timedelta

from pilmatik.core.events import Etiket, FrameResult, TrayPosition
from pilmatik.core.models import VeriHedefi


class FakeClock:
    def __init__(self) -> None:
        self._now = datetime(2026, 3, 2, 9, 0, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self._now

    def set_now(self, moment: datetime) -> None:
        self._now = moment

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)


class FakeHardware:
    def __init__(self) -> None:
        self.commands: list[str] = []

    def move_tray(self, position: TrayPosition) -> None:
        self.commands.append(f"tray:{position.name}")

    def shake_tray(self) -> None:
        self.commands.append("shake")

    def buzzer(self, on: bool) -> None:
        self.commands.append("buzzer:on" if on else "buzzer:off")


class FakeCamera:
    def __init__(self) -> None:
        self.capture_requests = 0
        self.hedefler: list[VeriHedefi | None] = []
        self.son_istek = 0

    def request_capture(self, istek: int, hedef: VeriHedefi | None = None) -> None:
        self.capture_requests += 1
        self.son_istek = istek
        self.hedefler.append(hedef)


def frames(label: Etiket, confidence: float = 0.95, count: int = 5) -> tuple[FrameResult, ...]:
    return tuple(FrameResult(label, confidence) for _ in range(count))


class FakeSistem:
    def __init__(self) -> None:
        self.kapat_calls = 0

    def kapat(self) -> None:
        self.kapat_calls += 1
