from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from pilmatik.core.events import (
    AdSoyadDuzeltildi,
    AtimlariIptalEt,
    Bitir,
    OgrenciAra,
    YoneticidenCik,
)
from pilmatik.core.models import Ekran, Ogrenci
from test_atim import Rig
from test_oturum import accepted_throw, login
from test_yonetici import enter_admin

MSG_YOK = "Öğrenci bulunamadı"
MSG_GEREKCE = "İptal için gerekçe yaz"
MSG_BOS_AD = "Ad soyad boş olamaz"


@pytest.fixture
def rig(tmp_path: Path) -> Iterator[Rig]:
    r = Rig(tmp_path / "pilmatik.db")
    r.store.kaydet_ogrenci(Ogrenci("101", "Yanlış Kişi", r.clock.now()))
    r.store.kaydet_ogrenci(Ogrenci("102", "Işıl Öztürk", r.clock.now()))
    yield r
    r.store.close()


def throws(rig: Rig, okul_no: str, count: int) -> None:
    login(rig, okul_no)
    for _ in range(count):
        rig.clock.advance(10)
        accepted_throw(rig)
    rig.pilmatik.handle(Bitir())


def ids(rig: Rig, okul_no: str) -> list[int]:
    enter_admin(rig)
    rig.pilmatik.handle(OgrenciAra(okul_no))
    return [a.id for a in rig.pilmatik.screen.secili_atimlar]


def test_search_by_number_shows_student_for_correction(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(OgrenciAra("101"))
    s = rig.pilmatik.screen
    assert (s.ekran, s.secili_ogrenci) == (Ekran.YONETICI, ("101", "Yanlış Kişi"))


def test_unknown_number_says_not_found(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(OgrenciAra("999"))
    s = rig.pilmatik.screen
    assert (s.secili_ogrenci, s.mesaj) == (None, MSG_YOK)


def test_name_correction_is_stored_and_shown_at_next_login(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(OgrenciAra("101"))
    rig.pilmatik.handle(AdSoyadDuzeltildi("  Mehmet   Kaya "))
    assert rig.pilmatik.screen.secili_ogrenci == ("101", "Mehmet Kaya")
    rig.pilmatik.handle(YoneticidenCik())
    login(rig, "101")
    assert rig.pilmatik.screen.ogrenci_ad_soyad == "Mehmet Kaya"


def test_blank_name_is_rejected(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(OgrenciAra("101"))
    rig.pilmatik.handle(AdSoyadDuzeltildi("   "))
    s = rig.pilmatik.screen
    assert (s.secili_ogrenci, s.mesaj) == (("101", "Yanlış Kişi"), MSG_BOS_AD)


def test_correction_without_admin_does_nothing(rig: Rig) -> None:
    rig.pilmatik.handle(OgrenciAra("101"))
    rig.pilmatik.handle(AdSoyadDuzeltildi("Hacker"))
    student = rig.store.ogrenci_bul("101")
    assert student is not None and student.ad_soyad == "Yanlış Kişi"


def test_leaving_admin_clears_selection(rig: Rig) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(OgrenciAra("101"))
    rig.pilmatik.handle(YoneticidenCik())
    enter_admin(rig)
    assert rig.pilmatik.screen.secili_ogrenci is None


def test_selected_student_lists_own_throws(rig: Rig) -> None:
    throws(rig, "101", 2)
    throws(rig, "102", 1)
    assert len(ids(rig, "101")) == 2


def test_cancel_removes_points_but_keeps_the_throw_with_reason_and_time(rig: Rig) -> None:
    throws(rig, "101", 3)
    first, second, _ = ids(rig, "101")
    rig.clock.advance(100)
    rig.pilmatik.handle(AtimlariIptalEt((first, second), "Başkası attı"))
    assert rig.store.donem_puani("101") == 1
    assert rig.store.toplam_puan("101") == 1
    kept = {a.id: a for a in rig.pilmatik.screen.secili_atimlar}
    assert len(kept) == 3
    assert (kept[first].iptal_edildi, kept[first].iptal_gerekce) == (True, "Başkası attı")
    assert kept[first].iptal_zamani == rig.clock.now()
    assert kept[second].iptal_edildi


def test_cancel_needs_a_reason(rig: Rig) -> None:
    throws(rig, "101", 1)
    (one,) = ids(rig, "101")
    rig.pilmatik.handle(AtimlariIptalEt((one,), "   "))
    s = rig.pilmatik.screen
    assert s.mesaj == MSG_GEREKCE
    assert not s.secili_atimlar[0].iptal_edildi
    assert rig.store.donem_puani("101") == 1


def test_second_cancel_keeps_first_reason_and_time(rig: Rig) -> None:
    throws(rig, "101", 1)
    (one,) = ids(rig, "101")
    rig.pilmatik.handle(AtimlariIptalEt((one,), "ilk"))
    first_time = rig.pilmatik.screen.secili_atimlar[0].iptal_zamani
    rig.clock.advance(50)
    rig.pilmatik.handle(AtimlariIptalEt((one,), "ikinci"))
    atim = rig.pilmatik.screen.secili_atimlar[0]
    assert (atim.iptal_gerekce, atim.iptal_zamani) == ("ilk", first_time)


def test_cannot_cancel_another_students_throw(rig: Rig) -> None:
    throws(rig, "101", 1)
    throws(rig, "102", 1)
    (theirs,) = ids(rig, "102")
    rig.pilmatik.handle(OgrenciAra("101"))
    rig.pilmatik.handle(AtimlariIptalEt((theirs,), "yanlış"))
    assert rig.store.toplam_puan("102") == 1


def test_cancel_without_selection_does_nothing(rig: Rig) -> None:
    throws(rig, "101", 1)
    (one,) = ids(rig, "101")
    rig.pilmatik.handle(YoneticidenCik())
    enter_admin(rig)
    rig.pilmatik.handle(AtimlariIptalEt((one,), "x"))
    assert rig.store.toplam_puan("101") == 1


def test_cancelled_throw_still_counts_in_battery_total_but_not_in_scores(rig: Rig) -> None:
    throws(rig, "101", 2)
    (one, _) = ids(rig, "101")
    rig.pilmatik.handle(AtimlariIptalEt((one,), "yanlış"))
    s = rig.pilmatik.screen
    assert s.toplam_pil == 2
    assert rig.store.toplam_puan("101") == 1
    assert [r.toplam_puan for r in rig.store.rapor_satirlari() if r.okul_no == "101"] == [1]


def test_points_cannot_move_to_another_number(rig: Rig) -> None:
    throws(rig, "101", 1)
    (one,) = ids(rig, "101")
    rig.pilmatik.handle(AtimlariIptalEt((one,), "yanlış"))
    assert rig.store.toplam_puan("102") == 0
