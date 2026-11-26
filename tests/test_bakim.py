from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from fakes import frames
from pilmatik.core.events import Etiket, KapakDegisti, NumaraGirildi, Onayla, Sensor, SensorEdge
from pilmatik.core.models import Ekran, Ogrenci
from test_atim import Rig
from test_oturum import login


@pytest.fixture
def rig(tmp_path: Path) -> Iterator[Rig]:
    r = Rig(tmp_path / "pilmatik.db")
    r.store.kaydet_ogrenci(Ogrenci("101", "Ayşe Yılmaz", r.clock.now()))
    yield r
    r.store.close()


def open_cover(rig: Rig) -> None:
    rig.pilmatik.handle(KapakDegisti(acik=True))


def close_cover(rig: Rig) -> None:
    rig.pilmatik.handle(KapakDegisti(acik=False))


def test_open_cover_shows_bakimda_message(rig: Rig) -> None:
    open_cover(rig)
    s = rig.pilmatik.screen
    assert s.ekran is Ekran.BAKIMDA
    assert s.mesaj == "Bakımda"


def test_open_cover_closes_session(rig: Rig) -> None:
    login(rig)
    open_cover(rig)
    close_cover(rig)
    s = rig.pilmatik.screen
    assert s.ekran is Ekran.ANA
    assert s.ogrenci_ad_soyad is None


def test_open_cover_abandons_sign_in(rig: Rig) -> None:
    rig.pilmatik.handle(NumaraGirildi("101"))
    open_cover(rig)
    rig.pilmatik.handle(Onayla())
    close_cover(rig)
    assert rig.pilmatik.screen.ekran is Ekran.ANA


def test_object_at_ir1_is_not_processed_in_bakimda(rig: Rig) -> None:
    open_cover(rig)
    rig.drop_object()
    assert rig.camera.capture_requests == 0
    assert rig.outcomes() == []


def test_number_entry_is_ignored_in_bakimda(rig: Rig) -> None:
    open_cover(rig)
    rig.pilmatik.handle(NumaraGirildi("101"))
    assert rig.pilmatik.screen.ekran is Ekran.BAKIMDA


def test_tray_returns_to_center_and_throw_in_progress_is_dropped(rig: Rig) -> None:
    rig.drop_object()
    rig.classified(frames(Etiket.PIL))
    open_cover(rig)
    assert rig.hardware.commands[-1] == "tray:CENTER"
    rig.ir2()
    rig.wait(30)
    assert rig.outcomes() == []
    assert rig.pilmatik.screen.ekran is Ekran.BAKIMDA


def test_cover_open_from_jam_then_close_returns_to_ready(rig: Rig) -> None:
    rig.drop_object()
    rig.classified(frames(Etiket.PIL))
    for _ in range(3):
        rig.wait(3.1)
    assert rig.pilmatik.screen.ekran is Ekran.SIKISMA
    open_cover(rig)
    close_cover(rig)
    assert rig.pilmatik.screen.ekran is Ekran.ANA


def test_closing_cover_with_empty_hazne_returns_to_ready_and_accepts_throws(rig: Rig) -> None:
    open_cover(rig)
    close_cover(rig)
    rig.wait(1)
    rig.ir1(True)
    assert rig.camera.capture_requests == 1


def test_closing_cover_with_full_hazne_does_not_return_to_ready(rig: Rig) -> None:
    rig.pilmatik.handle(SensorEdge(Sensor.IR3, True))
    open_cover(rig)
    close_cover(rig)
    s = rig.pilmatik.screen
    assert s.ekran is Ekran.HAZNE_DOLU
    rig.ir1(True)
    assert rig.camera.capture_requests == 0


def test_hazne_level_seen_while_open_counts_on_close(rig: Rig) -> None:
    open_cover(rig)
    rig.pilmatik.handle(SensorEdge(Sensor.IR3, True))
    close_cover(rig)
    assert rig.pilmatik.screen.ekran is Ekran.HAZNE_DOLU
