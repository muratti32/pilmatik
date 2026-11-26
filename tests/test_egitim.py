from __future__ import annotations

from pathlib import Path

import pytest

from pilmatik.egitim import (
    ayir,
    dogruluk_raporu,
    siniflandirma_agaci_kur,
    tara,
)

SINIFLAR = ("pil", "pil_degil", "bos")


def _veri(kok: Path, nesneler: dict[str, list[str]], atim_sayisi: int = 2) -> None:
    for sinif, ids in nesneler.items():
        for nesne in ids:
            for a in range(atim_sayisi):
                klasor = kok / sinif / nesne / f"20260101-000000-{a + 1}"
                klasor.mkdir(parents=True)
                for k in range(1, 6):
                    (klasor / f"kare-{k}.jpg").write_bytes(f"{sinif}{nesne}{a}{k}".encode())


def _sentetik(kok: Path) -> None:
    _veri(
        kok,
        {
            "pil": ["p1", "p2", "p3", "p4", "p5"],
            "pil_degil": ["d1", "d2", "d3", "d4"],
            "bos": ["b1", "b2", "b3"],
        },
    )


def test_tara_her_kareyi_sinif_ve_nesneyle_bulur(tmp_path: Path) -> None:
    _veri(tmp_path, {"pil": ["p1"], "bos": ["b1"]}, atim_sayisi=2)
    (tmp_path / "pil" / "p1" / "not.txt").write_text("x")  # ignored
    kareler = tara(tmp_path)
    assert len(kareler) == 2 * (2 * 5)
    assert {(k.sinif, k.nesne_id) for k in kareler} == {("pil", "p1"), ("bos", "b1")}
    assert all(k.yol.suffix == ".jpg" for k in kareler)


def test_tara_bilinmeyen_sinifi_reddeder(tmp_path: Path) -> None:
    (tmp_path / "kedi" / "k1" / "a").mkdir(parents=True)
    with pytest.raises(ValueError, match="kedi"):
        tara(tmp_path)


def test_tara_eksik_dizin_hata_verir(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        tara(tmp_path / "yok")


def test_ayirma_nesne_bazli_hicbir_nesne_iki_tarafta_degil(tmp_path: Path) -> None:
    _sentetik(tmp_path)
    kareler = tara(tmp_path)
    egitim, dogrulama = ayir(kareler, val_orani=0.25, tohum=7)
    e = {(k.sinif, k.nesne_id) for k in egitim}
    d = {(k.sinif, k.nesne_id) for k in dogrulama}
    assert e and d
    assert e.isdisjoint(d)
    assert len(egitim) + len(dogrulama) == len(kareler)


def test_ayirma_her_sinifta_iki_tarafa_nesne_koyar(tmp_path: Path) -> None:
    _sentetik(tmp_path)
    egitim, dogrulama = ayir(tara(tmp_path), val_orani=0.25, tohum=1)
    for sinif in SINIFLAR:
        assert any(k.sinif == sinif for k in egitim)
        assert any(k.sinif == sinif for k in dogrulama)


def test_ayirma_ayni_tohumla_ayni_sonuc(tmp_path: Path) -> None:
    _sentetik(tmp_path)
    kareler = tara(tmp_path)
    assert ayir(kareler, 0.25, 3) == ayir(kareler, 0.25, 3)


def test_ayirma_tek_nesneli_sinifta_hata(tmp_path: Path) -> None:
    _veri(tmp_path, {"pil": ["p1"], "pil_degil": ["d1", "d2"], "bos": ["b1", "b2"]})
    with pytest.raises(ValueError, match="pil"):
        ayir(tara(tmp_path), 0.25, 1)


def test_agac_egitim_ve_val_klasorlerini_kurar(tmp_path: Path) -> None:
    veri = tmp_path / "veri"
    _sentetik(veri)
    egitim, dogrulama = ayir(tara(veri), 0.25, 1)
    cikti = tmp_path / "ds"
    siniflandirma_agaci_kur(egitim, dogrulama, cikti)
    for bolum, kareler in (("train", egitim), ("val", dogrulama)):
        dosyalar = list((cikti / bolum).glob("*/*.jpg"))
        assert len(dosyalar) == len(kareler)
        assert {d.parent.name for d in dosyalar} <= set(SINIFLAR)
    # content is the original frame
    ornek = next(iter((cikti / "val").glob("*/*.jpg")))
    assert ornek.read_bytes().startswith((b"pil", b"bos"))


def test_agac_dosya_adlari_carpismaz(tmp_path: Path) -> None:
    veri = tmp_path / "veri"
    _sentetik(veri)
    egitim, dogrulama = ayir(tara(veri), 0.25, 1)
    cikti = tmp_path / "ds"
    siniflandirma_agaci_kur(egitim, dogrulama, cikti)
    assert len(list(cikti.glob("*/*/*.jpg"))) == len(egitim) + len(dogrulama)


def test_agac_dolu_cikti_dizinini_reddeder(tmp_path: Path) -> None:
    cikti = tmp_path / "ds"
    (cikti / "train").mkdir(parents=True)
    with pytest.raises(FileExistsError):
        siniflandirma_agaci_kur([], [], cikti)


def test_dogruluk_raporu_sinif_ve_nesne_bazli(tmp_path: Path) -> None:
    _veri(tmp_path, {"pil": ["p1", "p2"], "bos": ["b1"]}, atim_sayisi=1)
    kareler = tara(tmp_path)
    tahmin: dict[Path, str] = {}
    for k in kareler:
        tahmin[k.yol] = k.sinif
    # p2: break 2 of its 5 frames
    p2 = sorted(k.yol for k in kareler if k.nesne_id == "p2")
    tahmin[p2[0]] = "bos"
    tahmin[p2[1]] = "bos"
    rapor = dogruluk_raporu(kareler, tahmin)
    assert rapor.sinif_dogrulugu["pil"] == pytest.approx(8 / 10)
    assert rapor.sinif_dogrulugu["bos"] == pytest.approx(1.0)
    assert rapor.nesne_dogrulugu[("pil", "p1")] == pytest.approx(1.0)
    assert rapor.nesne_dogrulugu[("pil", "p2")] == pytest.approx(3 / 5)
    assert rapor.genel_dogruluk == pytest.approx(13 / 15)
    metin = rapor.metin()
    assert "pil" in metin
    assert "p2" in metin
    assert "60.0%" in metin


def test_dogruluk_raporu_tahmini_eksik_kareyi_reddeder(tmp_path: Path) -> None:
    _veri(tmp_path, {"pil": ["p1"]}, atim_sayisi=1)
    with pytest.raises(KeyError):
        dogruluk_raporu(tara(tmp_path), {})
