from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from fakes import frames
from pilmatik.core.events import (
    ClassificationResult,
    Etiket,
    KapakDegisti,
    Sensor,
    SensorEdge,
    SikismaOnayla,
    Tick,
    YoneticidenCik,
)
from pilmatik.core.models import Ayarlar, Ekran, Ogrenci
from pilmatik.core.pilmatik import Pilmatik
from test_atim import FAST_HASH, Rig
from test_oturum import login
from test_yonetici import enter_admin


@pytest.fixture
def rig(tmp_path: Path) -> Iterator[Rig]:
    r = Rig(tmp_path / "pilmatik.db")
    r.store.kaydet_ogrenci(Ogrenci("101", "Ayşe Yılmaz", r.clock.now()))
    yield r
    r.store.close()


def jam(rig: Rig) -> None:
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL))
    for _ in range(3):
        rig.wait(4)


def clear_jam_by_cover(rig: Rig) -> None:
    rig.pilmatik.handle(KapakDegisti(acik=True))
    rig.pilmatik.handle(KapakDegisti(acik=False))
    rig.ir1(False)


def jam_ids(rig: Rig) -> list[int]:
    return [a.id for a in rig.pilmatik.screen.sikisma_atimlari]


def test_jam_writes_no_point_to_session_student(rig: Rig) -> None:
    login(rig)
    jam(rig)
    assert rig.outcomes() == ["sikisma"]
    assert rig.store.donem_puani("101") == 0


def test_admin_screen_lists_jam_throws(rig: Rig) -> None:
    login(rig)
    jam(rig)
    clear_jam_by_cover(rig)
    enter_admin(rig)
    s = rig.pilmatik.screen
    assert s.ekran is Ekran.YONETICI
    assert [a.ogrenci_no for a in s.sikisma_atimlari] == ["101"]


def test_admin_screen_lists_nothing_without_jams(rig: Rig) -> None:
    enter_admin(rig)
    assert rig.pilmatik.screen.sikisma_atimlari == ()


def test_confirming_jam_turns_it_into_accept_and_writes_point(rig: Rig) -> None:
    login(rig)
    jam(rig)
    clear_jam_by_cover(rig)
    enter_admin(rig)
    rig.pilmatik.handle(SikismaOnayla(jam_ids(rig)[0]))
    assert rig.outcomes() == ["kabul"]
    assert rig.store.donem_puani("101") == 1
    assert rig.pilmatik.screen.toplam_pil == 1
    assert rig.pilmatik.screen.sikisma_atimlari == ()


def test_confirming_anonymous_jam_accepts_without_point(rig: Rig) -> None:
    jam(rig)
    clear_jam_by_cover(rig)
    enter_admin(rig)
    rig.pilmatik.handle(SikismaOnayla(jam_ids(rig)[0]))
    assert rig.outcomes() == ["kabul"]
    assert rig.store.atimlar()[0].puan_yazildi is False


def test_confirm_outside_admin_screen_is_ignored(rig: Rig) -> None:
    login(rig)
    jam(rig)
    clear_jam_by_cover(rig)
    enter_admin(rig)
    jam_id = jam_ids(rig)[0]
    rig.pilmatik.handle(YoneticidenCik())
    rig.pilmatik.handle(SikismaOnayla(jam_id))
    assert rig.outcomes() == ["sikisma"]


def test_confirming_twice_writes_one_point(rig: Rig) -> None:
    login(rig)
    jam(rig)
    clear_jam_by_cover(rig)
    enter_admin(rig)
    jam_id = jam_ids(rig)[0]
    rig.pilmatik.handle(SikismaOnayla(jam_id))
    rig.pilmatik.handle(SikismaOnayla(jam_id))
    assert rig.store.donem_puani("101") == 1


def test_confirming_an_unknown_id_changes_nothing(rig: Rig) -> None:
    login(rig)
    jam(rig)
    clear_jam_by_cover(rig)
    enter_admin(rig)
    rig.pilmatik.handle(SikismaOnayla(9999))
    assert rig.outcomes() == ["sikisma"]


def test_confirming_cannot_confirm_a_plain_accept(rig: Rig) -> None:
    login(rig)
    rig.drop_object()
    rig.classified(frames(Etiket.PIL))
    rig.ir2()
    rig.ir1(False)
    rig.wait(2)
    accept_id = rig.store.atimlar()[0].id
    rig.pilmatik.handle(KapakDegisti(acik=True))
    rig.pilmatik.handle(KapakDegisti(acik=False))
    enter_admin(rig)
    rig.pilmatik.handle(SikismaOnayla(accept_id))
    assert rig.store.donem_puani("101") == 1


def test_shake_count_and_drop_wait_are_settings(rig: Rig) -> None:
    custom = Ayarlar(pin_scrypt_n=FAST_HASH.pin_scrypt_n, shake_count=1, drop_wait_s=10.0)
    p = Pilmatik(rig.hardware, rig.camera, rig.clock, rig.store, rig.sistem, rig.usb, custom)
    p.handle(SensorEdge(Sensor.IR1, True))
    p.handle(ClassificationResult(frames(Etiket.PIL), rig.camera.son_istek))
    rig.clock.advance(5)
    p.handle(Tick())
    assert "shake" not in rig.hardware.commands
    rig.clock.advance(6)
    p.handle(Tick())
    assert rig.hardware.commands.count("shake") == 1
    rig.clock.advance(11)
    p.handle(Tick())
    assert rig.hardware.commands.count("shake") == 1
    assert rig.outcomes() == ["sikisma"]
