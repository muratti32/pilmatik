from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from fakes import frames
from pilmatik.adapters.kare_arsivi import KareArsivi
from pilmatik.core.events import (
    Bitir,
    Etiket,
    KapakDegisti,
    NumaraGirildi,
    VeriToplamaBaslat,
    YoneticidenCik,
    YoneticiGirisi,
)
from pilmatik.core.models import Ekran, Ogrenci, VeriHedefi
from test_atim import Rig
from test_oturum import login
from test_yonetici import enter_admin


@pytest.fixture
def rig(tmp_path: Path) -> Iterator[Rig]:
    r = Rig(tmp_path / "pilmatik.db")
    r.store.kaydet_ogrenci(Ogrenci("101", "Ayşe Yılmaz", r.clock.now()))
    yield r
    r.store.close()


def start(rig: Rig, sinif: Etiket, nesne_id: str) -> None:
    enter_admin(rig)
    rig.pilmatik.handle(VeriToplamaBaslat(sinif, nesne_id))


def throw(rig: Rig, label: Etiket = Etiket.PIL) -> None:
    """One object at the entrance; the camera answers with frames of `label`."""
    rig.ir1(True)
    rig.classified(frames(label))
    rig.ir1(False)


def test_mode_shows_its_own_screen_with_class_and_object(rig: Rig) -> None:
    start(rig, Etiket.PIL_DEGIL, "kalem-1")
    s = rig.pilmatik.screen
    assert s.ekran is Ekran.VERI_TOPLAMA
    assert s.veri_sinif is Etiket.PIL_DEGIL
    assert s.veri_nesne_id == "kalem-1"


def test_capture_is_saved_under_class_and_object_id(rig: Rig) -> None:
    start(rig, Etiket.PIL, "aa-duracell-3")
    throw(rig)
    [hedef] = rig.camera.hedefler
    assert hedef is not None
    assert hedef.sinif is Etiket.PIL
    assert hedef.nesne_id == "aa-duracell-3"


def test_each_throw_gets_its_own_folder_name(rig: Rig) -> None:
    start(rig, Etiket.PIL_DEGIL, "kalem-1")
    throw(rig, Etiket.PIL)
    rig.wait(2)
    rig.wait(1)
    throw(rig, Etiket.PIL)
    adlar = {h.atim_adi for h in rig.camera.hedefler if h is not None}
    assert len(adlar) == 2


def test_pil_class_tips_tray_to_bin_whatever_the_ai_says(rig: Rig) -> None:
    start(rig, Etiket.PIL, "aa-1")
    throw(rig, Etiket.PIL_DEGIL)
    assert rig.hardware.commands[-1] == "tray:ACCEPT"


@pytest.mark.parametrize("sinif", [Etiket.PIL_DEGIL, Etiket.BOS])
def test_other_classes_tip_tray_to_return_whatever_the_ai_says(rig: Rig, sinif: Etiket) -> None:
    start(rig, sinif, "nesne-1")
    throw(rig, Etiket.PIL)
    assert rig.hardware.commands[-1] == "tray:REJECT"


def test_no_points_are_written_in_the_mode(rig: Rig) -> None:
    start(rig, Etiket.PIL, "aa-1")
    throw(rig)
    rig.ir2()
    atim = rig.store.atimlar()[0]
    assert atim.sonuc.value == "kabul"
    assert atim.puan_yazildi is False
    assert atim.ogrenci_no is None


def test_no_sign_in_during_the_mode(rig: Rig) -> None:
    start(rig, Etiket.PIL, "aa-1")
    rig.pilmatik.handle(NumaraGirildi("101"))
    assert rig.pilmatik.screen.ekran is Ekran.VERI_TOPLAMA


def test_no_admin_entry_during_the_mode(rig: Rig) -> None:
    start(rig, Etiket.PIL, "aa-1")
    rig.pilmatik.handle(YoneticiGirisi("4321"))
    assert rig.pilmatik.screen.ekran is Ekran.VERI_TOPLAMA


def test_bitir_ends_the_mode_and_returns_to_admin(rig: Rig) -> None:
    start(rig, Etiket.PIL, "aa-1")
    rig.pilmatik.handle(Bitir())
    assert rig.pilmatik.screen.ekran is Ekran.YONETICI


def test_cover_closing_ends_the_mode(rig: Rig) -> None:
    start(rig, Etiket.PIL, "aa-1")
    rig.pilmatik.handle(KapakDegisti(acik=True))
    assert rig.pilmatik.screen.ekran is Ekran.BAKIMDA
    rig.pilmatik.handle(KapakDegisti(acik=False))
    assert rig.pilmatik.screen.ekran is Ekran.ANA


def test_nothing_is_saved_after_the_mode_ends(rig: Rig) -> None:
    start(rig, Etiket.PIL, "aa-1")
    rig.pilmatik.handle(Bitir())
    rig.pilmatik.handle(YoneticidenCik())
    throw(rig)
    assert rig.camera.hedefler == [None]


def test_nothing_is_saved_outside_the_mode(rig: Rig) -> None:
    throw(rig)
    assert rig.camera.hedefler == [None]


def test_points_are_written_again_after_the_mode(rig: Rig) -> None:
    start(rig, Etiket.PIL, "aa-1")
    rig.pilmatik.handle(Bitir())
    rig.pilmatik.handle(YoneticidenCik())
    login(rig)
    throw(rig)
    rig.ir2()
    assert rig.store.donem_puani("101") == 1


@pytest.mark.parametrize("nesne_id", ["", "  ", "../x", "a/b", "a b", "x" * 65])
def test_unsafe_object_id_is_refused_with_message(rig: Rig, nesne_id: str) -> None:
    start(rig, Etiket.PIL, nesne_id)
    s = rig.pilmatik.screen
    assert s.ekran is Ekran.YONETICI
    assert s.mesaj == "Nesne kimliği: harf, rakam, - veya _ (en çok 64)"


def test_mode_cannot_start_outside_admin(rig: Rig) -> None:
    rig.pilmatik.handle(VeriToplamaBaslat(Etiket.PIL, "aa-1"))
    assert rig.pilmatik.screen.ekran is Ekran.ANA


# --- frame archive: the folder layout the training script reads -----------------------------


def test_archive_writes_five_frames_under_class_object_throw(tmp_path: Path) -> None:
    arsiv = KareArsivi(tmp_path / "veri")
    hedef = VeriHedefi(Etiket.PIL_DEGIL, "kalem-1", "20260302-090000-1")
    arsiv.yaz(hedef, [b"a", b"b", b"c", b"d", b"e"])
    klasor = tmp_path / "veri" / "pil_degil" / "kalem-1" / "20260302-090000-1"
    assert sorted(p.name for p in klasor.iterdir()) == [f"kare-{i}.jpg" for i in range(1, 6)]
    assert (klasor / "kare-3.jpg").read_bytes() == b"c"


def test_archive_refuses_to_overwrite_a_throw(tmp_path: Path) -> None:
    arsiv = KareArsivi(tmp_path)
    hedef = VeriHedefi(Etiket.BOS, "tabla", "t1")
    arsiv.yaz(hedef, [b"a"] * 5)
    with pytest.raises(FileExistsError):
        arsiv.yaz(hedef, [b"b"] * 5)


def test_archive_needs_exactly_five_frames(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        KareArsivi(tmp_path).yaz(VeriHedefi(Etiket.PIL, "x", "t"), [b"a"] * 4)
