from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from fakes import frames
from pilmatik.core.events import (
    AdSoyadGirildi,
    BenDegilim,
    Bitir,
    Etiket,
    NumaraGirildi,
    Onayla,
    YaziyiDuzelt,
)
from pilmatik.core.models import Ekran, Ogrenci
from test_atim import Rig


@pytest.fixture
def rig(tmp_path: Path) -> Iterator[Rig]:
    r = Rig(tmp_path / "pilmatik.db")
    r.store.kaydet_ogrenci(Ogrenci("101", "Ayşe Yılmaz", r.clock.now()))
    yield r
    r.store.close()


def login(rig: Rig, no: str = "101") -> None:
    rig.pilmatik.handle(NumaraGirildi(no))
    rig.pilmatik.handle(Onayla())


def accepted_throw(rig: Rig) -> None:
    rig.drop_object()
    rig.classified(frames(Etiket.PIL))
    rig.ir2()
    rig.ir1(False)


def test_known_number_shows_name_and_period_score_until_confirmed(rig: Rig) -> None:
    rig.pilmatik.handle(NumaraGirildi("101"))
    s = rig.pilmatik.screen
    assert (s.ekran, s.ogrenci_ad_soyad, s.donem_puani) == (Ekran.KIMLIK_ONAY, "Ayşe Yılmaz", 0)


def test_confirming_opens_session(rig: Rig) -> None:
    login(rig)
    s = rig.pilmatik.screen
    assert (s.ekran, s.ogrenci_ad_soyad) == (Ekran.OTURUM, "Ayşe Yılmaz")


def test_not_me_returns_home_with_teacher_message(rig: Rig) -> None:
    rig.pilmatik.handle(NumaraGirildi("101"))
    rig.pilmatik.handle(BenDegilim())
    s = rig.pilmatik.screen
    assert s.ekran is Ekran.ANA
    assert s.ogrenci_ad_soyad is None
    assert s.mesaj is not None and "öğretmen" in s.mesaj.lower()
    accepted_throw(rig)
    assert rig.store.atimlar()[0].ogrenci_no is None


def test_unknown_number_registers_after_name_and_confirmation(rig: Rig) -> None:
    rig.pilmatik.handle(NumaraGirildi("202"))
    assert rig.pilmatik.screen.ekran is Ekran.AD_GIRIS
    rig.pilmatik.handle(AdSoyadGirildi("  Çağlar Öztürk "))
    s = rig.pilmatik.screen
    assert (s.ekran, s.ogrenci_ad_soyad) == (Ekran.KAYIT_ONAY, "Çağlar Öztürk")
    assert rig.store.ogrenci_bul("202") is None
    rig.pilmatik.handle(Onayla())
    saved = rig.store.ogrenci_bul("202")
    assert saved is not None and saved.ad_soyad == "Çağlar Öztürk"
    assert rig.pilmatik.screen.ekran is Ekran.OTURUM


def test_school_number_is_unique(rig: Rig) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        rig.store.kaydet_ogrenci(Ogrenci("101", "Başka Biri", rig.clock.now()))


def test_blank_name_is_not_accepted(rig: Rig) -> None:
    rig.pilmatik.handle(NumaraGirildi("202"))
    rig.pilmatik.handle(AdSoyadGirildi("   "))
    assert rig.pilmatik.screen.ekran is Ekran.AD_GIRIS


def test_accepted_throw_in_session_writes_point(rig: Rig) -> None:
    login(rig)
    accepted_throw(rig)
    atim = rig.store.atimlar()[0]
    assert (atim.ogrenci_no, atim.puan_yazildi) == ("101", True)
    s = rig.pilmatik.screen
    assert (s.puan_eklendi, s.donem_puani, s.ekran) == (True, 1, Ekran.OTURUM)
    accepted_throw(rig)
    assert rig.pilmatik.screen.donem_puani == 2


def test_rejected_throw_in_session_gives_no_point(rig: Rig) -> None:
    login(rig)
    rig.drop_object()
    rig.classified(frames(Etiket.PIL_DEGIL))
    atim = rig.store.atimlar()[0]
    assert (atim.sonuc.value, atim.puan_yazildi) == ("iade", False)
    assert rig.pilmatik.screen.donem_puani == 0


def test_accepted_throw_without_session_gives_no_point(rig: Rig) -> None:
    accepted_throw(rig)
    atim = rig.store.atimlar()[0]
    assert (atim.ogrenci_no, atim.puan_yazildi) == (None, False)
    assert rig.pilmatik.screen.toplam_pil == 1
    assert rig.store.donem_puani("101") == 0


def test_bitir_closes_session(rig: Rig) -> None:
    login(rig)
    rig.pilmatik.handle(Bitir())
    assert rig.pilmatik.screen.ekran is Ekran.ANA
    accepted_throw(rig)
    assert rig.store.atimlar()[0].puan_yazildi is False


def test_new_number_ignored_while_session_open(rig: Rig) -> None:
    login(rig)
    rig.pilmatik.handle(NumaraGirildi("202"))
    s = rig.pilmatik.screen
    assert (s.ekran, s.ogrenci_ad_soyad) == (Ekran.OTURUM, "Ayşe Yılmaz")


def test_idle_timeout_closes_session(rig: Rig) -> None:
    login(rig)
    rig.wait(44)
    assert rig.pilmatik.screen.ekran is Ekran.OTURUM
    rig.wait(2)
    assert rig.pilmatik.screen.ekran is Ekran.ANA


def test_timer_stops_while_throw_in_progress_and_restarts_after(rig: Rig) -> None:
    login(rig)
    rig.wait(30)
    rig.drop_object()
    rig.classified(frames(Etiket.PIL))
    rig.wait(2.5)  # tray waiting for the drop
    rig.wait(2.5)
    rig.ir2()
    rig.ir1(False)
    rig.wait(44)
    assert rig.pilmatik.screen.ekran is Ekran.OTURUM
    rig.wait(2)
    assert rig.pilmatik.screen.ekran is Ekran.ANA


def test_abandoned_sign_in_times_out(rig: Rig) -> None:
    rig.pilmatik.handle(NumaraGirildi("101"))
    rig.wait(46)
    assert rig.pilmatik.screen.ekran is Ekran.ANA


def test_confirmation_shows_school_number_and_can_go_back_to_name_entry(rig: Rig) -> None:
    rig.pilmatik.handle(NumaraGirildi("202"))
    rig.pilmatik.handle(AdSoyadGirildi("Cagler"))
    s = rig.pilmatik.screen
    assert (s.ekran, s.okul_no) == (Ekran.KAYIT_ONAY, "202")
    rig.pilmatik.handle(YaziyiDuzelt())
    assert rig.pilmatik.screen.ekran is Ekran.AD_GIRIS
    assert rig.pilmatik.screen.okul_no == "202"
    assert rig.store.ogrenci_bul("202") is None
    rig.pilmatik.handle(AdSoyadGirildi("Çağlar"))
    rig.pilmatik.handle(Onayla())
    saved = rig.store.ogrenci_bul("202")
    assert saved is not None and saved.ad_soyad == "Çağlar"
