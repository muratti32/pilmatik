"""Code-review fixes: stale answers, idle in jam, tunables in the store, one count per object."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from fakes import frames
from pilmatik.core.events import (
    Bitir,
    ClassificationResult,
    Etiket,
    KapakDegisti,
    OgrenciAra,
    VeriToplamaBaslat,
    YeniDonemBaslat,
    YoneticiGirisi,
)
from pilmatik.core.models import Ekran, Ogrenci
from test_atim import TEST_PIN, Rig
from test_hazne import cover_cycle, fill
from test_oturum import accepted_throw, login
from test_yonetici import enter_admin


@pytest.fixture
def rig(tmp_path: Path) -> Iterator[Rig]:
    r = Rig(tmp_path / "pilmatik.db")
    r.store.kaydet_ogrenci(Ogrenci("101", "Ayşe Yılmaz", r.clock.now()))
    yield r
    r.store.close()


def test_answer_to_an_earlier_capture_does_not_affect_the_next_object(rig: Rig) -> None:
    rig.ir1(True)
    old = rig.camera.son_istek
    rig.wait(6)  # decision timeout: the object is returned
    rig.ir1(False)
    rig.wait(2)
    rig.wait(1)
    rig.ir1(True)
    assert rig.camera.son_istek != old
    rig.pilmatik.handle(ClassificationResult(frames(Etiket.PIL), old))
    assert "tray:ACCEPT" not in rig.hardware.commands
    rig.classified(frames(Etiket.PIL))
    assert rig.hardware.commands[-1] == "tray:ACCEPT"


def test_answer_after_a_cover_cycle_is_ignored(rig: Rig) -> None:
    rig.ir1(True)
    old = rig.camera.son_istek
    cover_cycle(rig)
    rig.ir1(False)
    rig.wait(1)
    rig.ir1(True)
    rig.pilmatik.handle(ClassificationResult(frames(Etiket.PIL), old))
    assert "tray:ACCEPT" not in rig.hardware.commands


def test_cover_close_with_ir3_still_cut_sounds_the_buzzer(rig: Rig) -> None:
    fill(rig)
    cover_cycle(rig)
    assert rig.pilmatik.screen.ekran is Ekran.HAZNE_DOLU
    assert rig.hardware.commands.count("buzzer:on") == 2


def test_session_times_out_while_jammed(rig: Rig) -> None:
    login(rig)
    rig.drop_object()
    rig.classified(frames(Etiket.PIL))
    for _ in range(4):
        rig.wait(3.1)
    assert rig.pilmatik.screen.ekran is Ekran.SIKISMA
    rig.pilmatik.handle(YoneticiGirisi(TEST_PIN))
    assert rig.pilmatik.screen.ekran is Ekran.SIKISMA  # the student's session still blocks it
    rig.wait(46)
    rig.pilmatik.handle(YoneticiGirisi(TEST_PIN))
    assert rig.pilmatik.screen.ekran is Ekran.YONETICI


def test_object_held_at_ir1_in_hazne_dolu_is_returned_and_counted_once(rig: Rig) -> None:
    fill(rig)
    rig.ir1(True)
    for _ in range(10):
        rig.wait(1.7)
    assert rig.outcomes() == ["iade"]
    rig.ir1(False)
    rig.wait(2)
    rig.ir1(True)
    assert rig.outcomes() == ["iade", "iade"]
    enter_admin(rig)
    assert rig.pilmatik.screen.hazne_dolu_iade == 2


def test_admin_sees_selected_student_period_and_total_points(rig: Rig) -> None:
    login(rig)
    accepted_throw(rig)
    rig.wait(3)
    accepted_throw(rig)
    rig.pilmatik.handle(Bitir())
    enter_admin(rig)
    rig.pilmatik.handle(OgrenciAra("101"))
    s = rig.pilmatik.screen
    assert (s.secili_donem_puani, s.secili_toplam_puan) == (2, 2)
    rig.wait(1)
    rig.pilmatik.handle(YeniDonemBaslat())
    s = rig.pilmatik.screen
    assert (s.secili_donem_puani, s.secili_toplam_puan) == (0, 2)


def test_no_student_selected_shows_no_scores(rig: Rig) -> None:
    enter_admin(rig)
    s = rig.pilmatik.screen
    assert (s.secili_donem_puani, s.secili_toplam_puan) == (None, None)


def test_data_mode_throws_do_not_count_in_school_total(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(VeriToplamaBaslat(Etiket.PIL, "aa-1"))
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL))
    rig.ir2()
    assert rig.outcomes() == ["kabul"]
    assert rig.pilmatik.screen.toplam_pil == 0
    rig.pilmatik.handle(KapakDegisti(acik=True))
    rig.pilmatik.handle(KapakDegisti(acik=False))
    rig.wait(1)
    rig.ir1(False)
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL))
    rig.ir2()
    assert rig.pilmatik.screen.toplam_pil == 1


def test_timeout_stored_in_ayar_table_changes_behaviour(rig: Rig) -> None:
    rig.store.ayar_yaz("drop_wait_s", "10")
    p = rig.boot()
    rig.pilmatik = p
    rig.ir1(True)
    rig.classified(frames(Etiket.PIL))
    rig.wait(5)
    assert "shake" not in rig.hardware.commands
    rig.wait(6)
    assert "shake" in rig.hardware.commands


def test_unreadable_stored_tunable_keeps_default_and_tells_the_user(rig: Rig) -> None:
    rig.store.ayar_yaz("shake_count", "abc")
    rig.pilmatik = rig.boot()
    assert rig.pilmatik.screen.mesaj is not None
    assert "shake_count" in rig.pilmatik.screen.mesaj


def test_corrupt_stored_pin_digest_is_reported_not_called_a_wrong_pin(rig: Rig) -> None:
    rig.store.ayar_yaz("pin_ozeti", "bozuk")
    rig.pilmatik.handle(YoneticiGirisi(TEST_PIN))
    s = rig.pilmatik.screen
    assert s.ekran is Ekran.ANA
    assert s.mesaj == "PIN kaydı bozuk, kurulumu yeniden yapın"
