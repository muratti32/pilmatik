from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from fakes import FakeCamera, FakeClock, FakeHardware, FakeSistem, frames
from pilmatik.adapters.mock import MockUsb
from pilmatik.adapters.sqlite_store import SqliteStore
from pilmatik.core.events import (
    ClassificationResult,
    Etiket,
    FrameResult,
    PinBelirlendi,
    SaatAyarlandi,
    Sensor,
    SensorEdge,
    Tick,
)
from pilmatik.core.models import Ayarlar
from pilmatik.core.pilmatik import Ekran, Pilmatik

TEST_PIN = "4321"
FAST_HASH = Ayarlar(pin_scrypt_n=16)


class Rig:
    def __init__(self, db_path: Path, kurulum: bool = True) -> None:
        self.hardware = FakeHardware()
        self.camera = FakeCamera()
        self.clock = FakeClock()
        self.sistem = FakeSistem()
        self.store = SqliteStore(db_path)
        self.usb_dir = db_path.parent / "usb"
        self.usb = MockUsb(self.usb_dir)
        self.pilmatik = self.boot()
        if kurulum:
            self.pilmatik.handle(PinBelirlendi(TEST_PIN))
            self.pilmatik.handle(SaatAyarlandi(self.clock.now()))

    def boot(self) -> Pilmatik:
        return Pilmatik(
            self.hardware, self.camera, self.clock, self.store, self.sistem, self.usb, FAST_HASH
        )

    def ir1(self, blocked: bool) -> None:
        self.pilmatik.handle(SensorEdge(Sensor.IR1, blocked))

    def ir2(self) -> None:
        self.pilmatik.handle(SensorEdge(Sensor.IR2, True))

    def classified(self, result: tuple[FrameResult, ...]) -> None:
        self.pilmatik.handle(ClassificationResult(result, self.camera.son_istek))

    def wait(self, seconds: float) -> None:
        self.clock.advance(seconds)
        self.pilmatik.handle(Tick())

    def drop_object(self) -> None:
        self.ir1(True)
        self.wait(2)

    def outcomes(self) -> list[str]:
        return [a.sonuc.value for a in self.store.atimlar()]


@pytest.fixture
def rig(tmp_path: Path) -> Iterator[Rig]:
    r = Rig(tmp_path / "pilmatik.db")
    yield r
    r.store.close()


def test_starts_with_tray_centered(rig: Rig) -> None:
    assert rig.hardware.commands == ["tray:CENTER"]


def test_battery_is_accepted_only_after_ir2(rig: Rig) -> None:
    rig.ir1(True)
    assert rig.camera.capture_requests == 1
    rig.classified(frames(Etiket.PIL))
    assert rig.hardware.commands[-1] == "tray:ACCEPT"
    assert rig.outcomes() == []

    rig.ir2()

    assert rig.outcomes() == ["kabul"]
    assert rig.hardware.commands[-1] == "tray:CENTER"
    atim = rig.store.atimlar()[0]
    assert atim.ogrenci_no is None
    assert atim.puan_yazildi is False
    assert rig.pilmatik.screen.toplam_pil == 1


def test_four_confident_frames_out_of_five_is_battery(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL, count=4) + frames(Etiket.PIL_DEGIL, count=1))
    assert rig.hardware.commands[-1] == "tray:ACCEPT"


def test_low_confidence_battery_frames_are_returned(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL, confidence=0.84))
    assert "tray:ACCEPT" not in rig.hardware.commands
    assert rig.hardware.commands[-1] == "tray:REJECT"
    assert rig.outcomes() == ["iade"]


def test_mixed_result_is_returned_not_retaken(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL, count=3) + frames(Etiket.PIL_DEGIL, count=2))
    assert rig.hardware.commands[-1] == "tray:REJECT"
    assert rig.outcomes() == ["iade"]
    assert rig.camera.capture_requests == 1


def test_empty_majority_of_three_retakes_photo(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.BOS, count=3) + frames(Etiket.PIL_DEGIL, count=2))
    assert rig.camera.capture_requests == 2
    assert rig.outcomes() == []


def test_result_without_five_frames_is_returned(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL, count=4))
    assert rig.hardware.commands[-1] == "tray:REJECT"
    assert rig.outcomes() == ["iade"]


def test_missing_classification_result_is_returned_after_timeout(rig: Rig) -> None:
    rig.ir1(True)
    rig.wait(10)
    assert rig.hardware.commands[-1] == "tray:REJECT"
    assert rig.outcomes() == ["iade"]


def test_late_classification_result_after_timeout_is_ignored(rig: Rig) -> None:
    rig.ir1(True)
    rig.wait(10)
    rig.classified(frames(Etiket.PIL))
    assert "tray:ACCEPT" not in rig.hardware.commands


def test_object_blocking_ir1_while_servo_moved_is_processed_after_settle(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL))
    rig.ir2()
    rig.ir1(True)
    assert rig.camera.capture_requests == 1
    rig.wait(1)
    assert rig.camera.capture_requests == 2


def test_exactly_85_percent_confidence_counts(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL, confidence=0.85))
    assert rig.hardware.commands[-1] == "tray:ACCEPT"


def test_non_battery_is_returned_and_recorded(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL_DEGIL))
    assert rig.hardware.commands[-1] == "tray:REJECT"
    assert rig.outcomes() == ["iade"]
    assert rig.pilmatik.screen.mesaj == "Bu kabul edilmiyor"

    rig.wait(2)

    assert rig.hardware.commands[-1] == "tray:CENTER"
    assert rig.pilmatik.screen.toplam_pil == 0


def test_return_message_disappears_after_a_while(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL_DEGIL))
    rig.wait(2)
    rig.wait(10)
    assert rig.pilmatik.screen.mesaj is None


def test_empty_tray_with_object_still_blocking_retakes_photo(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.BOS))
    assert rig.camera.capture_requests == 2
    rig.classified(frames(Etiket.PIL))
    assert rig.hardware.commands[-1] == "tray:ACCEPT"


def test_still_empty_after_three_attempts_is_returned(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.BOS))
    rig.classified(frames(Etiket.BOS))
    assert rig.hardware.commands[-1] == "tray:CENTER"
    rig.classified(frames(Etiket.BOS))
    assert rig.camera.capture_requests == 3
    assert rig.hardware.commands[-1] == "tray:REJECT"
    assert rig.outcomes() == ["iade"]


def test_empty_tray_with_ir1_clear_does_nothing(rig: Rig) -> None:
    rig.ir1(True)
    rig.ir1(False)
    rig.classified(frames(Etiket.BOS))
    assert rig.hardware.commands == ["tray:CENTER"]
    assert rig.camera.capture_requests == 1
    assert rig.outcomes() == []


def test_ir1_while_servo_is_moving_is_ignored(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL))
    rig.ir2()
    rig.ir1(True)
    assert rig.camera.capture_requests == 1


def test_ir1_after_servo_settles_starts_a_new_throw(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL))
    rig.ir2()
    rig.ir1(False)
    rig.wait(2)
    rig.ir1(True)
    assert rig.camera.capture_requests == 2


def test_ir2_when_no_drop_expected_is_not_a_throw(rig: Rig) -> None:
    rig.ir2()
    assert rig.outcomes() == []
    assert rig.pilmatik.screen.toplam_pil == 0
    assert rig.hardware.commands == ["tray:CENTER"]


def test_ir2_during_decision_is_not_a_throw(rig: Rig) -> None:
    rig.ir1(True)
    rig.ir2()
    assert rig.outcomes() == []


def test_missing_drop_shakes_tray_then_records_jam(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL))
    rig.wait(4)
    assert rig.hardware.commands[-1] == "shake"
    rig.wait(4)
    assert rig.hardware.commands.count("shake") == 2
    assert rig.outcomes() == []
    rig.wait(4)
    assert rig.outcomes() == ["sikisma"]
    assert rig.pilmatik.screen.ekran is Ekran.SIKISMA
    assert rig.pilmatik.screen.toplam_pil == 0


def test_drop_after_shake_is_accepted(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL))
    rig.wait(4)
    rig.ir2()
    assert rig.outcomes() == ["kabul"]


def test_jam_stops_accepting(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL))
    for _ in range(3):
        rig.wait(4)
    rig.ir1(False)
    rig.wait(2)
    rig.ir1(True)
    assert rig.camera.capture_requests == 1


def test_total_counts_every_accepted_throw(rig: Rig) -> None:
    for _ in range(3):
        rig.drop_object()
        rig.classified(frames(Etiket.PIL))
        rig.ir2()
        rig.ir1(False)
        rig.wait(2)
    assert rig.pilmatik.screen.toplam_pil == 3


def test_total_survives_restart(rig: Rig, tmp_path: Path) -> None:
    rig.drop_object()
    rig.classified(frames(Etiket.PIL))
    rig.ir2()
    rig.store.close()
    again = SqliteStore(tmp_path / "pilmatik.db")
    try:
        p = Pilmatik(
            FakeHardware(),
            FakeCamera(),
            FakeClock(),
            again,
            FakeSistem(),
            MockUsb(tmp_path / "usb"),
        )
        assert p.screen.toplam_pil == 1
    finally:
        again.close()
