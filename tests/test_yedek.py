from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from pilmatik.core.events import Bitir, Tick, YedekAl, YoneticidenCik
from pilmatik.core.models import Ekran, Ogrenci, ScreenState
from test_atim import Rig
from test_oturum import accepted_throw, login
from test_yonetici import enter_admin

MSG_YEDEK_YAZILDI = "Yedek USB belleğe yazıldı"
MSG_USB_YOK = "USB bellek takılı değil"
MSG_YEDEK_HATA = "Yedek yazılamadı"


@pytest.fixture
def rig(tmp_path: Path) -> Iterator[Rig]:
    r = Rig(tmp_path / "pilmatik.db")
    r.store.kaydet_ogrenci(Ogrenci("101", "Şükrü Ağaoğlu", r.clock.now()))
    yield r
    r.store.close()


def at(rig: Rig, day: int, hour: int, minute: int = 0) -> None:
    """Jump the fake clock to March `day`, then tick once."""
    rig.clock.set_now(datetime(2026, 3, day, hour, minute, tzinfo=UTC))
    rig.pilmatik.handle(Tick())


def backups(rig: Rig) -> list[Path]:
    return sorted(rig.usb_dir.glob("*.db")) if rig.usb_dir.exists() else []


def throws(rig: Rig, count: int) -> None:
    login(rig)
    for _ in range(count):
        accepted_throw(rig)
    rig.pilmatik.handle(Bitir())


def admin_screen(rig: Rig) -> ScreenState:
    enter_admin(rig)
    s = rig.pilmatik.screen
    assert s.ekran is Ekran.YONETICI
    return s


# --- nightly backup -----------------------------------------------------------------------


def test_nightly_backup_is_a_consistent_openable_copy_with_all_data(rig: Rig) -> None:
    throws(rig, 3)
    rig.usb_dir.mkdir()
    at(rig, 2, 9)
    [kopya] = backups(rig)
    db = sqlite3.connect(kopya)
    try:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("SELECT COUNT(*) FROM atim WHERE puan_yazildi = 1").fetchone() == (3,)
        assert db.execute("SELECT ad_soyad FROM ogrenci WHERE okul_no = '101'").fetchone() == (
            "Şükrü Ağaoğlu",
        )
    finally:
        db.close()


def test_nightly_backup_fires_once_per_night_at_scheduled_hour(rig: Rig) -> None:
    rig.usb_dir.mkdir()
    at(rig, 2, 9)
    assert len(backups(rig)) == 1
    at(rig, 2, 12)
    at(rig, 3, 1, 30)  # before tonight's 02:00
    assert len(backups(rig)) == 1
    at(rig, 3, 2, 5)
    assert len(backups(rig)) == 2
    at(rig, 3, 2, 6)
    at(rig, 3, 23)
    assert len(backups(rig)) == 2


def test_device_off_at_night_catches_up_once_on_next_tick(rig: Rig) -> None:
    rig.usb_dir.mkdir()
    at(rig, 2, 9)
    at(rig, 6, 15)  # four nights missed
    assert len(backups(rig)) == 2
    at(rig, 6, 15, 1)
    at(rig, 6, 16)
    assert len(backups(rig)) == 2


def test_backup_runs_during_a_session_without_disturbing_it(rig: Rig) -> None:
    rig.usb_dir.mkdir()
    login(rig)
    rig.clock.advance(1)
    rig.pilmatik.handle(Tick())
    assert len(backups(rig)) == 1
    assert rig.pilmatik.screen.ekran is Ekran.OTURUM


# --- warnings -----------------------------------------------------------------------------


def test_admin_screen_warns_when_stick_missing(rig: Rig) -> None:
    s = admin_screen(rig)
    assert s.usb_takili is False
    rig.usb_dir.mkdir()
    rig.pilmatik.handle(YoneticidenCik())
    assert admin_screen(rig).usb_takili is True


def test_skipped_nightly_backup_keeps_warning_until_a_later_success(rig: Rig) -> None:
    at(rig, 2, 9)  # no stick
    assert backups(rig) == []
    assert admin_screen(rig).yedek_uyari is not None
    rig.pilmatik.handle(YoneticidenCik())
    at(rig, 2, 9, 30)  # still no stick
    assert admin_screen(rig).yedek_uyari is not None
    rig.pilmatik.handle(YoneticidenCik())
    rig.usb_dir.mkdir()
    at(rig, 2, 22)  # stick plugged in later the same day: retried
    assert len(backups(rig)) == 1
    s = admin_screen(rig)
    assert s.yedek_uyari is None
    assert s.son_yedek == datetime(2026, 3, 2, 22, 0, tzinfo=UTC)


def test_warning_survives_restart(rig: Rig) -> None:
    at(rig, 2, 9)
    rig.pilmatik = rig.boot()
    assert admin_screen(rig).yedek_uyari is not None


def test_failed_attempts_are_not_retried_on_every_tick(rig: Rig) -> None:
    at(rig, 2, 9)
    rig.usb_dir.mkdir()
    at(rig, 2, 9, 0)  # same instant: too soon to retry
    assert backups(rig) == []


# --- manual backup ------------------------------------------------------------------------


def test_manual_backup_writes_copy_and_confirms(rig: Rig) -> None:
    throws(rig, 2)
    rig.usb_dir.mkdir()
    rig.clock.advance(60)
    enter_admin(rig)
    rig.pilmatik.handle(YedekAl())
    s = rig.pilmatik.screen
    assert (s.ekran, s.mesaj) == (Ekran.YONETICI, MSG_YEDEK_YAZILDI)
    [kopya] = backups(rig)
    db = sqlite3.connect(kopya)
    try:
        assert db.execute("SELECT COUNT(*) FROM atim").fetchone() == (2,)
    finally:
        db.close()


def test_manual_backup_without_stick_shows_error(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(YedekAl())
    s = rig.pilmatik.screen
    assert (s.ekran, s.mesaj) == (Ekran.YONETICI, MSG_USB_YOK)
    assert backups(rig) == []


def test_manual_backup_write_failure_is_reported(rig: Rig) -> None:
    rig.usb_dir.mkdir()
    rig.usb_dir.chmod(0o500)
    try:
        enter_admin(rig)
        rig.pilmatik.handle(YedekAl())
        mesaj = rig.pilmatik.screen.mesaj
    finally:
        rig.usb_dir.chmod(0o700)
    assert mesaj is not None
    assert mesaj.startswith(MSG_YEDEK_HATA)


def test_manual_backup_needs_admin(rig: Rig) -> None:
    rig.usb_dir.mkdir()
    rig.pilmatik.handle(YedekAl())
    assert backups(rig) == []


def test_manual_backup_clears_warning(rig: Rig) -> None:
    at(rig, 2, 9)
    rig.usb_dir.mkdir()
    enter_admin(rig)
    rig.pilmatik.handle(YedekAl())
    assert rig.pilmatik.screen.yedek_uyari is None
