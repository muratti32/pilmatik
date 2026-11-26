from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from pilmatik.core.events import (
    Bitir,
    GunlukSinirDegistirildi,
    KapakDegisti,
    OgrenciAra,
    SupheliEsikDegistirildi,
    YoneticidenCik,
)
from pilmatik.core.models import Ekran, Ogrenci, SupheliSebep
from test_atim import Rig
from test_oturum import accepted_throw, login
from test_yonetici import enter_admin


@pytest.fixture
def rig(tmp_path: Path) -> Iterator[Rig]:
    r = Rig(tmp_path / "pilmatik.db")
    r.store.kaydet_ogrenci(Ogrenci("101", "Ayşe Yılmaz", r.clock.now()))
    r.store.kaydet_ogrenci(Ogrenci("102", "Işıl Öztürk", r.clock.now()))
    yield r
    r.store.close()


def liste(rig: Rig) -> list[tuple[str | None, SupheliSebep, int | None]]:
    rig.pilmatik.handle(Bitir())
    enter_admin(rig)
    kayitlar = rig.pilmatik.screen.supheli_kayitlari
    rig.pilmatik.handle(YoneticidenCik())
    return [(k.ogrenci_no, k.sebep, k.atim_id) for k in kayitlar]


def slow_throws(rig: Rig, count: int) -> None:
    for _ in range(count):
        rig.wait(30)
        accepted_throw(rig)


# --- rule 2: unexpected IR2 ---------------------------------------------------------------


def test_unexpected_ir2_with_session_is_suspicious_and_writes_no_point(rig: Rig) -> None:
    login(rig)
    rig.ir2()
    assert liste(rig) == [("101", SupheliSebep.BEKLENMEYEN_IR2, None)]
    assert rig.store.donem_puani("101") == 0
    assert rig.outcomes() == []


def test_unexpected_ir2_without_session_is_recorded_without_number(rig: Rig) -> None:
    rig.ir2()
    assert liste(rig) == [(None, SupheliSebep.BEKLENMEYEN_IR2, None)]


def test_ir2_while_awaiting_drop_is_not_suspicious(rig: Rig) -> None:
    login(rig)
    slow_throws(rig, 1)
    assert [k for k in liste(rig) if k[1] is SupheliSebep.BEKLENMEYEN_IR2] == []


def test_ir2_after_the_accept_is_suspicious(rig: Rig) -> None:
    login(rig)
    accepted_throw(rig)
    rig.ir2()
    assert liste(rig) == [("101", SupheliSebep.BEKLENMEYEN_IR2, None)]


def test_ir2_in_maintenance_is_suspicious(rig: Rig) -> None:
    rig.pilmatik.handle(KapakDegisti(True))
    rig.ir2()
    assert liste(rig) == [(None, SupheliSebep.BEKLENMEYEN_IR2, None)]


# --- rule 1: three accepts in quick succession --------------------------------------------


def test_three_accepts_under_five_seconds_apart_are_suspicious(rig: Rig) -> None:
    login(rig)
    accepted_throw(rig)
    accepted_throw(rig)
    assert rig.store.supheli_kayitlari(10) == []
    accepted_throw(rig)
    ids = [a.id for a in rig.store.ogrenci_atimlari("101")]
    assert liste(rig) == [("101", SupheliSebep.HIZLI_ARDISIK, ids[2])]


def test_slow_accepts_are_not_suspicious(rig: Rig) -> None:
    login(rig)
    slow_throws(rig, 4)
    assert liste(rig) == []


def test_one_slow_gap_breaks_the_run(rig: Rig) -> None:
    login(rig)
    accepted_throw(rig)
    rig.wait(10)
    accepted_throw(rig)
    accepted_throw(rig)
    assert liste(rig) == []


def test_quick_accepts_by_different_students_are_not_suspicious(rig: Rig) -> None:
    login(rig, "101")
    accepted_throw(rig)
    rig.pilmatik.handle(Bitir())
    login(rig, "102")
    accepted_throw(rig)
    rig.pilmatik.handle(Bitir())
    login(rig, "101")
    accepted_throw(rig)
    assert liste(rig) == []


def test_anonymous_quick_accepts_are_not_suspicious(rig: Rig) -> None:
    for _ in range(3):
        accepted_throw(rig)
    assert liste(rig) == []


def test_over_limit_quick_accepts_still_count(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(GunlukSinirDegistirildi(1))
    rig.pilmatik.handle(YoneticidenCik())
    login(rig)
    for _ in range(3):
        accepted_throw(rig)
    assert [k[1] for k in liste(rig)] == [SupheliSebep.HIZLI_ARDISIK]


# --- thresholds ---------------------------------------------------------------------------


def test_default_thresholds_show_on_admin_screen(rig: Rig) -> None:
    enter_admin(rig)
    s = rig.pilmatik.screen
    assert (s.supheli_adet, s.supheli_aralik_s) == (3, 5.0)


def test_threshold_count_change_applies_and_persists(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(SupheliEsikDegistirildi(2, 5.0))
    rig.pilmatik.handle(YoneticidenCik())
    login(rig)
    accepted_throw(rig)
    accepted_throw(rig)
    assert [k[1] for k in liste(rig)] == [SupheliSebep.HIZLI_ARDISIK]
    enter_admin(rig)
    assert rig.pilmatik.screen.supheli_adet == 2
    assert rig.boot().screen.ekran is not Ekran.KURULUM_PIN


def test_threshold_interval_change_applies(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(SupheliEsikDegistirildi(3, 1.0))
    rig.pilmatik.handle(YoneticidenCik())
    login(rig)
    for _ in range(3):
        accepted_throw(rig)  # 2 s apart: no longer quick
    assert liste(rig) == []


@pytest.mark.parametrize(("adet", "aralik"), [(1, 5.0), (0, 5.0), (3, 0.0), (3, -1.0)])
def test_invalid_thresholds_are_rejected_with_a_message(rig: Rig, adet: int, aralik: float) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(SupheliEsikDegistirildi(adet, aralik))
    s = rig.pilmatik.screen
    assert (s.supheli_adet, s.supheli_aralik_s) == (3, 5.0)
    assert s.mesaj == "Şüpheli eşiği: adet en az 2, aralık 0'dan büyük olmalı"


def test_threshold_change_needs_admin(rig: Rig) -> None:
    rig.pilmatik.handle(SupheliEsikDegistirildi(2, 5.0))
    enter_admin(rig)
    assert rig.pilmatik.screen.supheli_adet == 3


# --- list and jump to cancellation --------------------------------------------------------


def test_list_has_time_reason_number_newest_first(rig: Rig) -> None:
    login(rig)
    rig.ir2()
    t1 = rig.clock.now()
    rig.wait(60)
    rig.ir2()
    enter_admin(rig)
    kayitlar = rig.pilmatik.screen.supheli_kayitlari
    assert kayitlar[0].zaman > t1
    assert kayitlar[1].zaman == t1


def test_jump_from_suspicious_list_to_cancellation_screen(rig: Rig) -> None:
    login(rig)
    for _ in range(3):
        accepted_throw(rig)
    rig.pilmatik.handle(Bitir())
    enter_admin(rig)
    kayit = rig.pilmatik.screen.supheli_kayitlari[0]
    assert kayit.ogrenci_no is not None
    rig.pilmatik.handle(OgrenciAra(kayit.ogrenci_no))
    s = rig.pilmatik.screen
    assert s.secili_ogrenci == ("101", "Ayşe Yılmaz")
    assert kayit.atim_id in [a.id for a in s.secili_atimlar]
