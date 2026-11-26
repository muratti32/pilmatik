from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from fakes import frames
from pilmatik.core.events import (
    Etiket,
    KapakDegisti,
    Sensor,
    SensorEdge,
    YoneticiGirisi,
)
from pilmatik.core.models import Ekran, Ogrenci
from test_atim import TEST_PIN, Rig
from test_oturum import login


@pytest.fixture
def rig(tmp_path: Path) -> Iterator[Rig]:
    r = Rig(tmp_path / "pilmatik.db")
    r.store.kaydet_ogrenci(Ogrenci("101", "Ayşe Yılmaz", r.clock.now()))
    yield r
    r.store.close()


def ir3(rig: Rig, blocked: bool) -> None:
    rig.pilmatik.handle(SensorEdge(Sensor.IR3, blocked))


def fill(rig: Rig) -> None:
    ir3(rig, True)
    rig.wait(4.1)


def cover_cycle(rig: Rig) -> None:
    rig.pilmatik.handle(KapakDegisti(acik=True))
    rig.pilmatik.handle(KapakDegisti(acik=False))


def test_ir3_cut_for_debounce_time_enters_hazne_dolu(rig: Rig) -> None:
    fill(rig)
    s = rig.pilmatik.screen
    assert s.ekran is Ekran.HAZNE_DOLU
    assert s.mesaj == "Hazne dolu, öğretmene haber ver"


def test_short_ir3_cut_from_falling_battery_does_not_count(rig: Rig) -> None:
    ir3(rig, True)
    rig.wait(2)
    ir3(rig, False)
    rig.wait(10)
    assert rig.pilmatik.screen.ekran is Ekran.ANA


def test_interrupted_cuts_do_not_add_up(rig: Rig) -> None:
    ir3(rig, True)
    rig.wait(3)
    ir3(rig, False)
    ir3(rig, True)
    rig.wait(3)
    assert rig.pilmatik.screen.ekran is Ekran.ANA


def test_hazne_dolu_closes_session(rig: Rig) -> None:
    login(rig)
    fill(rig)
    assert rig.pilmatik.screen.ogrenci_ad_soyad is None


def test_every_object_is_returned_without_camera_and_buzzer_sounds(rig: Rig) -> None:
    login(rig)
    fill(rig)
    rig.drop_object()
    assert rig.camera.capture_requests == 0
    assert "tray:REJECT" in rig.hardware.commands
    assert rig.hardware.commands.count("buzzer:on") == 2  # on entering and on the returned object
    assert rig.outcomes() == ["iade"]
    assert rig.store.donem_puani("101") == 0
    rig.ir1(False)
    rig.wait(5)
    assert "buzzer:off" in rig.hardware.commands[-2:]
    assert rig.pilmatik.screen.ekran is Ekran.HAZNE_DOLU


def test_battery_like_object_is_returned_too(rig: Rig) -> None:
    fill(rig)
    rig.drop_object()
    rig.classified(frames(Etiket.PIL))
    rig.ir2()
    assert rig.outcomes() == ["iade"]
    assert "tray:ACCEPT" not in rig.hardware.commands


def test_tray_returns_to_center_and_next_object_is_also_returned(rig: Rig) -> None:
    fill(rig)
    rig.drop_object()
    rig.ir1(False)
    rig.wait(2)
    assert rig.hardware.commands.count("tray:CENTER") >= 2
    rig.drop_object()
    assert rig.outcomes() == ["iade", "iade"]


def test_admin_screen_shows_hazne_dolu_status_and_counter(rig: Rig) -> None:
    fill(rig)
    rig.drop_object()
    rig.ir1(False)
    rig.wait(2)
    rig.drop_object()
    rig.pilmatik.handle(YoneticiGirisi(TEST_PIN))
    s = rig.pilmatik.screen
    assert s.ekran is Ekran.YONETICI
    assert s.hazne_dolu is True
    assert s.hazne_dolu_iade == 2


def test_admin_screen_not_hazne_dolu_normally(rig: Rig) -> None:
    rig.pilmatik.handle(YoneticiGirisi(TEST_PIN))
    s = rig.pilmatik.screen
    assert s.hazne_dolu is False
    assert s.hazne_dolu_iade == 0


def test_ir3_clearing_alone_does_not_leave_hazne_dolu(rig: Rig) -> None:
    fill(rig)
    ir3(rig, False)
    rig.wait(60)
    assert rig.pilmatik.screen.ekran is Ekran.HAZNE_DOLU


def test_cover_cycle_with_clear_ir3_leaves_hazne_dolu(rig: Rig) -> None:
    fill(rig)
    ir3(rig, False)
    cover_cycle(rig)
    assert rig.pilmatik.screen.ekran is Ekran.ANA
    rig.wait(1)
    rig.ir1(True)
    assert rig.camera.capture_requests == 1


def test_cover_cycle_with_ir3_still_full_keeps_hazne_dolu_and_counter_restarts(rig: Rig) -> None:
    fill(rig)
    rig.drop_object()
    cover_cycle(rig)
    assert rig.pilmatik.screen.ekran is Ekran.HAZNE_DOLU
    rig.pilmatik.handle(YoneticiGirisi(TEST_PIN))
    assert rig.pilmatik.screen.hazne_dolu_iade == 0


def test_cover_open_silences_buzzer(rig: Rig) -> None:
    fill(rig)
    rig.drop_object()
    rig.pilmatik.handle(KapakDegisti(acik=True))
    assert "buzzer:off" in rig.hardware.commands[-2:]


def test_hazne_dolu_does_not_start_while_throw_in_progress(rig: Rig) -> None:
    rig.drop_object()
    rig.classified(frames(Etiket.PIL))
    ir3(rig, True)
    rig.wait(1)
    rig.ir2()
    assert rig.outcomes() == ["kabul"]
    rig.wait(4.1)
    assert rig.pilmatik.screen.ekran is Ekran.HAZNE_DOLU
