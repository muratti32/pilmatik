from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import pytest

from pilmatik.core.events import (
    Bitir,
    GunlukSinirDegistirildi,
    SikismaOnayla,
    YoneticidenCik,
)
from pilmatik.core.models import Atim, AtimSonucu, Ekran, Ogrenci
from test_atim import Rig
from test_oturum import accepted_throw, login
from test_sikisma import clear_jam_by_cover, jam, jam_ids
from test_yonetici import enter_admin

MSG_SINIR = "Bugünkü puan sınırına ulaştın, pilin yine de toplandı"


@pytest.fixture
def rig(tmp_path: Path) -> Iterator[Rig]:
    r = Rig(tmp_path / "pilmatik.db")
    r.store.kaydet_ogrenci(Ogrenci("101", "Ayşe Yılmaz", r.clock.now()))
    yield r
    r.store.close()


def set_limit(rig: Rig, sinir: int) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(GunlukSinirDegistirildi(sinir))
    rig.pilmatik.handle(YoneticidenCik())


def points_today(rig: Rig, count: int) -> None:
    for _ in range(count):
        rig.store.kaydet_atim(Atim(rig.clock.now(), AtimSonucu.KABUL, "101", True))


def test_default_limit_is_30_and_over_limit_accept_has_no_point(rig: Rig) -> None:
    points_today(rig, 30)
    login(rig)
    accepted_throw(rig)
    last = rig.store.atimlar()[-1]
    assert (last.sonuc, last.puan_yazildi, last.ogrenci_no) == (AtimSonucu.KABUL, False, "101")
    s = rig.pilmatik.screen
    assert (s.ekran, s.puan_eklendi, s.mesaj, s.donem_puani) == (Ekran.OTURUM, False, MSG_SINIR, 30)
    assert s.toplam_pil == 31


def test_below_limit_still_writes_point(rig: Rig) -> None:
    points_today(rig, 29)
    login(rig)
    accepted_throw(rig)
    assert rig.store.donem_puani("101") == 30
    assert rig.pilmatik.screen.mesaj is None


def test_limit_message_goes_away_and_is_not_shown_again_on_next_throw_start(rig: Rig) -> None:
    set_limit(rig, 1)
    login(rig)
    accepted_throw(rig)
    accepted_throw(rig)
    assert rig.pilmatik.screen.mesaj == MSG_SINIR
    rig.wait(6)
    assert rig.pilmatik.screen.mesaj is None


def test_counter_resets_on_day_change(rig: Rig) -> None:
    set_limit(rig, 1)
    login(rig)
    accepted_throw(rig)
    accepted_throw(rig)
    assert rig.store.donem_puani("101") == 1
    rig.pilmatik.handle(Bitir())
    rig.clock.advance(timedelta(hours=15).total_seconds())  # 2026-03-03 00:00
    login(rig)
    accepted_throw(rig)
    assert rig.store.donem_puani("101") == 2


def test_same_day_late_evening_still_counts(rig: Rig) -> None:
    set_limit(rig, 1)
    login(rig)
    accepted_throw(rig)
    rig.pilmatik.handle(Bitir())
    rig.clock.advance(timedelta(hours=14, minutes=50).total_seconds())  # 23:50 same day
    login(rig)
    accepted_throw(rig)
    assert rig.store.donem_puani("101") == 1


def test_limit_is_per_student(rig: Rig) -> None:
    rig.store.kaydet_ogrenci(Ogrenci("102", "Can Demir", rig.clock.now()))
    set_limit(rig, 1)
    login(rig)
    accepted_throw(rig)
    rig.pilmatik.handle(Bitir())
    login(rig, "102")
    accepted_throw(rig)
    assert rig.store.donem_puani("102") == 1


def test_admin_changes_limit_and_screen_shows_it(rig: Rig) -> None:
    enter_admin(rig)
    assert rig.pilmatik.screen.gunluk_sinir == 30
    rig.pilmatik.handle(GunlukSinirDegistirildi(2))
    assert rig.pilmatik.screen.gunluk_sinir == 2


def test_changed_limit_applies_to_next_throw_and_survives_restart(rig: Rig) -> None:
    set_limit(rig, 1)
    login(rig)
    accepted_throw(rig)
    accepted_throw(rig)
    assert rig.store.donem_puani("101") == 1
    rig.pilmatik.handle(Bitir())
    set_limit(rig, 3)
    rig.pilmatik = rig.boot()
    login(rig)
    accepted_throw(rig)
    assert rig.store.donem_puani("101") == 2


def test_invalid_limit_is_refused_with_message(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(GunlukSinirDegistirildi(0))
    s = rig.pilmatik.screen
    assert (s.gunluk_sinir, s.mesaj) == (30, "Günlük sınır 1 veya daha büyük olmalı")


def test_limit_cannot_be_changed_outside_admin(rig: Rig) -> None:
    rig.pilmatik.handle(GunlukSinirDegistirildi(1))
    enter_admin(rig)
    assert rig.pilmatik.screen.gunluk_sinir == 30


def test_teacher_jam_confirm_writes_point_even_at_daily_limit(rig: Rig) -> None:
    set_limit(rig, 1)
    login(rig)
    accepted_throw(rig)
    rig.wait(1)
    jam(rig)
    clear_jam_by_cover(rig)
    enter_admin(rig)
    rig.pilmatik.handle(SikismaOnayla(jam_ids(rig)[0]))
    assert rig.store.donem_puani("101") == 2
    assert rig.outcomes() == ["kabul", "kabul"]
