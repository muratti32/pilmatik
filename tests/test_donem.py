from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from pilmatik.core.events import (
    Bitir,
    NumaraGirildi,
    Onayla,
    RaporAl,
    YeniDonemBaslat,
    YoneticidenCik,
)
from pilmatik.core.models import Ekran, Ogrenci
from test_atim import Rig
from test_oturum import accepted_throw, login
from test_yonetici import enter_admin

BOM = b"\xef\xbb\xbf"
MSG_USB_YOK = "USB bellek takılı değil"
MSG_RAPOR_YAZILDI = "Rapor USB belleğe yazıldı"


@pytest.fixture
def rig(tmp_path: Path) -> Iterator[Rig]:
    r = Rig(tmp_path / "pilmatik.db")
    r.store.kaydet_ogrenci(Ogrenci("101", "Şükrü Ağaoğlu", r.clock.now()))
    r.store.kaydet_ogrenci(Ogrenci("102", "Işıl Öztürk", r.clock.now()))
    yield r
    r.store.close()


def throws(rig: Rig, okul_no: str, count: int) -> None:
    login(rig, okul_no)
    for _ in range(count):
        accepted_throw(rig)
    rig.pilmatik.handle(Bitir())


def yeni_donem(rig: Rig) -> None:
    rig.clock.advance(60)
    enter_admin(rig)
    rig.pilmatik.handle(YeniDonemBaslat())
    rig.pilmatik.handle(YoneticidenCik())
    rig.clock.advance(60)


def test_new_period_zeroes_period_score_and_keeps_total(rig: Rig) -> None:
    throws(rig, "101", 3)
    yeni_donem(rig)
    rig.pilmatik.handle(NumaraGirildi("101"))
    s = rig.pilmatik.screen
    assert (s.ekran, s.donem_puani) == (Ekran.KIMLIK_ONAY, 0)
    rig.pilmatik.handle(Onayla())
    assert rig.store.toplam_puan("101") == 3
    accepted_throw(rig)
    assert rig.pilmatik.screen.donem_puani == 1
    assert rig.store.toplam_puan("101") == 4


def test_new_period_deletes_no_throws(rig: Rig) -> None:
    throws(rig, "101", 2)
    yeni_donem(rig)
    assert len(rig.store.atimlar()) == 2
    assert rig.pilmatik.screen.toplam_pil == 2


def test_second_new_period_starts_again_from_zero(rig: Rig) -> None:
    throws(rig, "101", 2)
    yeni_donem(rig)
    throws(rig, "101", 1)
    yeni_donem(rig)
    assert rig.store.donem_puani("101") == 0
    assert rig.store.toplam_puan("101") == 3


def test_new_period_needs_admin(rig: Rig) -> None:
    throws(rig, "101", 1)
    rig.clock.advance(60)
    rig.pilmatik.handle(YeniDonemBaslat())
    assert rig.store.donem_puani("101") == 1


def test_report_writes_csv_to_usb(rig: Rig) -> None:
    throws(rig, "101", 3)
    yeni_donem(rig)
    throws(rig, "101", 1)
    throws(rig, "102", 2)
    rig.usb_dir.mkdir()
    enter_admin(rig)
    rig.pilmatik.handle(RaporAl())
    assert rig.pilmatik.screen.mesaj == MSG_RAPOR_YAZILDI
    files = list(rig.usb_dir.glob("*.csv"))
    assert len(files) == 1
    raw = files[0].read_bytes()
    assert raw.startswith(BOM)
    assert raw[len(BOM) :].decode("utf-8").splitlines() == [
        "okul no;ad soyad;dönem puanı;toplam puan",
        "101;Şükrü Ağaoğlu;1;4",
        "102;Işıl Öztürk;2;2",
    ]


def test_report_without_usb_shows_error_and_writes_nothing(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(RaporAl())
    s = rig.pilmatik.screen
    assert (s.ekran, s.mesaj) == (Ekran.YONETICI, MSG_USB_YOK)
    assert not rig.usb_dir.exists()


def test_report_write_failure_shows_error(rig: Rig) -> None:
    rig.usb_dir.mkdir()
    rig.usb_dir.chmod(0o500)
    try:
        enter_admin(rig)
        rig.pilmatik.handle(RaporAl())
        mesaj = rig.pilmatik.screen.mesaj
    finally:
        rig.usb_dir.chmod(0o700)
    assert mesaj is not None
    assert mesaj.startswith("Rapor yazılamadı")


def test_report_needs_admin(rig: Rig) -> None:
    rig.usb_dir.mkdir()
    rig.pilmatik.handle(RaporAl())
    assert list(rig.usb_dir.iterdir()) == []


def test_report_includes_students_without_points(rig: Rig) -> None:
    rig.usb_dir.mkdir()
    enter_admin(rig)
    rig.pilmatik.handle(RaporAl())
    text = next(rig.usb_dir.glob("*.csv")).read_bytes()[len(BOM) :].decode("utf-8")
    assert "102;Işıl Öztürk;0;0" in text.splitlines()
