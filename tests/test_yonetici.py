from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from pilmatik.core.events import (
    Kapat,
    NumaraGirildi,
    PinBelirlendi,
    PinDegistirildi,
    SaatAyarlandi,
    YoneticidenCik,
    YoneticiGirisi,
)
from pilmatik.core.models import Ekran
from test_atim import TEST_PIN, Rig

NEW_TIME = datetime(2026, 9, 14, 8, 30, 0, tzinfo=UTC)


@pytest.fixture
def rig(tmp_path: Path) -> Iterator[Rig]:
    r = Rig(tmp_path / "pilmatik.db")
    yield r
    r.store.close()


@pytest.fixture
def fresh(tmp_path: Path) -> Iterator[Rig]:
    r = Rig(tmp_path / "pilmatik.db", kurulum=False)
    yield r
    r.store.close()


def enter_admin(rig: Rig, pin: str = TEST_PIN) -> None:
    rig.pilmatik.handle(YoneticiGirisi(pin))


# --- first boot ---------------------------------------------------------------------------


def test_first_boot_asks_for_pin(fresh: Rig) -> None:
    assert fresh.pilmatik.screen.ekran is Ekran.KURULUM_PIN


def test_setting_pin_moves_to_clock_step(fresh: Rig) -> None:
    fresh.pilmatik.handle(PinBelirlendi("4321"))
    assert fresh.pilmatik.screen.ekran is Ekran.KURULUM_SAAT


def test_setting_clock_finishes_setup(fresh: Rig) -> None:
    fresh.pilmatik.handle(PinBelirlendi("4321"))
    fresh.pilmatik.handle(SaatAyarlandi(NEW_TIME))
    assert fresh.pilmatik.screen.ekran is Ekran.ANA


def test_clock_step_cannot_be_skipped_to_pin_step_events(fresh: Rig) -> None:
    fresh.pilmatik.handle(SaatAyarlandi(NEW_TIME))
    assert fresh.pilmatik.screen.ekran is Ekran.KURULUM_PIN


def test_no_normal_use_before_setup_is_done(fresh: Rig) -> None:
    fresh.pilmatik.handle(NumaraGirildi("101"))
    assert fresh.pilmatik.screen.ekran is Ekran.KURULUM_PIN
    fresh.drop_object()
    assert fresh.camera.capture_requests == 0
    fresh.pilmatik.handle(PinBelirlendi("4321"))
    fresh.drop_object()
    assert fresh.camera.capture_requests == 0


def test_object_waiting_at_ir1_is_processed_once_setup_finishes(fresh: Rig) -> None:
    fresh.ir1(True)
    fresh.pilmatik.handle(PinBelirlendi("4321"))
    fresh.pilmatik.handle(SaatAyarlandi(NEW_TIME))
    fresh.wait(1)
    assert fresh.camera.capture_requests == 1


@pytest.mark.parametrize("pin", ["", "12", "123456789", "12a4", " 1234"])
def test_malformed_pin_is_refused_with_message(fresh: Rig, pin: str) -> None:
    fresh.pilmatik.handle(PinBelirlendi(pin))
    s = fresh.pilmatik.screen
    assert s.ekran is Ekran.KURULUM_PIN
    assert s.mesaj == "PIN 4-8 haneli rakam olmalı"


def test_setup_progress_survives_restart(fresh: Rig) -> None:
    fresh.pilmatik.handle(PinBelirlendi("4321"))
    assert fresh.boot().screen.ekran is Ekran.KURULUM_SAAT
    fresh.pilmatik.handle(SaatAyarlandi(NEW_TIME))
    assert fresh.boot().screen.ekran is Ekran.ANA


# --- the clock goes through the port ---------------------------------------------------------


def test_setup_clock_is_sent_to_clock_port(fresh: Rig) -> None:
    fresh.pilmatik.handle(PinBelirlendi("4321"))
    fresh.pilmatik.handle(SaatAyarlandi(NEW_TIME))
    assert fresh.clock.now() == NEW_TIME


def test_admin_clock_correction_is_sent_to_clock_port(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(SaatAyarlandi(NEW_TIME))
    assert rig.clock.now() == NEW_TIME
    assert rig.pilmatik.screen.ekran is Ekran.YONETICI


def test_clock_without_timezone_is_refused(rig: Rig) -> None:
    enter_admin(rig)
    before = rig.clock.now()
    rig.pilmatik.handle(SaatAyarlandi(datetime(2026, 9, 14, 8, 30)))
    assert rig.clock.now() == before
    assert rig.pilmatik.screen.mesaj == "Geçersiz tarih/saat"


def test_clock_event_outside_admin_is_ignored(rig: Rig) -> None:
    before = rig.clock.now()
    rig.pilmatik.handle(SaatAyarlandi(NEW_TIME))
    assert rig.clock.now() == before


def test_admin_screen_shows_current_time(rig: Rig) -> None:
    enter_admin(rig)
    assert rig.pilmatik.screen.simdi == rig.clock.now()


# --- PIN storage and login --------------------------------------------------------------------


def test_pin_is_stored_as_salted_hash_not_plain_text(rig: Rig) -> None:
    stored = rig.store.ayar_oku("pin_ozeti")
    assert stored is not None
    assert TEST_PIN not in stored


def test_same_pin_gets_different_hash_per_install(tmp_path: Path) -> None:
    a = Rig(tmp_path / "a.db")
    b = Rig(tmp_path / "b.db")
    try:
        assert a.store.ayar_oku("pin_ozeti") != b.store.ayar_oku("pin_ozeti")
    finally:
        a.store.close()
        b.store.close()


def test_correct_pin_opens_admin_screen(rig: Rig) -> None:
    enter_admin(rig)
    assert rig.pilmatik.screen.ekran is Ekran.YONETICI


def test_wrong_pin_is_refused(rig: Rig) -> None:
    enter_admin(rig, "0000")
    s = rig.pilmatik.screen
    assert s.ekran is Ekran.ANA
    assert s.mesaj == "Yanlış PIN"


def test_pin_hash_survives_restart(rig: Rig) -> None:
    core = rig.boot()
    core.handle(YoneticiGirisi(TEST_PIN))
    assert core.screen.ekran is Ekran.YONETICI


def test_admin_cannot_be_entered_during_sign_in(rig: Rig) -> None:
    rig.pilmatik.handle(NumaraGirildi("555"))
    enter_admin(rig)
    assert rig.pilmatik.screen.ekran is not Ekran.YONETICI


def test_leaving_admin_returns_to_home(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(YoneticidenCik())
    assert rig.pilmatik.screen.ekran is Ekran.ANA


def test_admin_closes_itself_after_idle(rig: Rig) -> None:
    enter_admin(rig)
    rig.wait(121)
    assert rig.pilmatik.screen.ekran is Ekran.ANA


def test_no_throw_is_processed_while_admin_is_open(rig: Rig) -> None:
    enter_admin(rig)
    rig.drop_object()
    assert rig.camera.capture_requests == 0
    rig.pilmatik.handle(YoneticidenCik())
    rig.wait(1)
    assert rig.camera.capture_requests == 1


# --- changing the PIN -------------------------------------------------------------------------


def test_changed_pin_replaces_old_one(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(PinDegistirildi("8765"))
    rig.pilmatik.handle(YoneticidenCik())

    enter_admin(rig, TEST_PIN)
    assert rig.pilmatik.screen.ekran is Ekran.ANA
    enter_admin(rig, "8765")
    assert rig.pilmatik.screen.ekran is Ekran.YONETICI


def test_malformed_new_pin_is_refused_and_old_pin_still_works(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(PinDegistirildi("12"))
    assert rig.pilmatik.screen.mesaj == "PIN 4-8 haneli rakam olmalı"
    rig.pilmatik.handle(YoneticidenCik())
    enter_admin(rig)
    assert rig.pilmatik.screen.ekran is Ekran.YONETICI


def test_pin_change_outside_admin_is_ignored(rig: Rig) -> None:
    rig.pilmatik.handle(PinDegistirildi("8765"))
    enter_admin(rig, "8765")
    assert rig.pilmatik.screen.ekran is Ekran.ANA


# --- shutdown ---------------------------------------------------------------------------------


def test_kapat_from_admin_shuts_the_system_down(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(Kapat())
    assert rig.sistem.kapat_calls == 1


def test_kapat_outside_admin_does_nothing(rig: Rig) -> None:
    rig.pilmatik.handle(Kapat())
    assert rig.sistem.kapat_calls == 0


def test_pin_event_after_setup_does_not_overwrite_pin(rig: Rig) -> None:
    rig.pilmatik.handle(PinBelirlendi("9999"))
    enter_admin(rig, "9999")
    assert rig.pilmatik.screen.ekran is Ekran.ANA
