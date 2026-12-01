"""Geometrik test yardımcılarının bilinen kutularla sınanması."""

import pytest
from build123d import Axis, Box, Location

from pilmatik_cad.geometry import (
    fits_print_bounds,
    linear_poses,
    min_distance,
    overlap_volume,
    rotation_poses,
    sweep,
)
from pilmatik_cad.params import Box3, PrintBounds

BOUNDS = PrintBounds(printer_volume=Box3(200, 200, 220), margin=10)


def test_baski_sinirina_tam_oturan_kutu_sigar() -> None:
    assert fits_print_bounds(Box(190, 190, 210), BOUNDS)


@pytest.mark.parametrize("size", [(191, 10, 10), (10, 191, 10), (10, 10, 211)])
def test_bir_ekseni_tasan_kutu_sigmaz(size: tuple[float, float, float]) -> None:
    assert not fits_print_bounds(Box(*size), BOUNDS)


def test_kesisen_kutularin_cakisma_hacmi() -> None:
    a = Box(10, 10, 10)
    b = Box(10, 10, 10).moved(Location((5, 0, 0)))
    assert overlap_volume(a, b) == pytest.approx(500)


def test_ayri_kutularin_cakisma_hacmi_sifir() -> None:
    a = Box(10, 10, 10)
    b = Box(10, 10, 10).moved(Location((20, 0, 0)))
    assert overlap_volume(a, b) == 0


def test_yuzeyleri_degen_kutularin_cakisma_hacmi_sifir() -> None:
    a = Box(10, 10, 10)
    b = Box(10, 10, 10).moved(Location((10, 0, 0)))
    assert overlap_volume(a, b) == pytest.approx(0, abs=1e-6)


def test_ayri_kutular_arasi_en_kisa_mesafe() -> None:
    a = Box(10, 10, 10)
    b = Box(10, 10, 10).moved(Location((13, 0, 0)))
    assert min_distance(a, b) == pytest.approx(3)


def test_capraz_kutular_arasi_en_kisa_mesafe() -> None:
    a = Box(10, 10, 10)
    b = Box(10, 10, 10).moved(Location((13, 14, 0)))
    assert min_distance(a, b) == pytest.approx(5)


def test_kesisen_kutular_arasi_mesafe_sifir() -> None:
    a = Box(10, 10, 10)
    b = Box(10, 10, 10).moved(Location((5, 0, 0)))
    assert min_distance(a, b) == pytest.approx(0)


def test_dogru_boyunca_supurulen_kutu_yolu_kaplar() -> None:
    swept = sweep(Box(10, 10, 10), linear_poses((0, 0, 0), (20, 0, 0), steps=5))
    size = swept.bounding_box(optimal=True).size
    assert (size.X, size.Y, size.Z) == pytest.approx((30, 10, 10))
    assert swept.volume == pytest.approx(3000)


def test_supurulen_kutu_yolun_yanindaki_engele_carpar() -> None:
    obstacle = Box(4, 4, 4).moved(Location((10, 0, 0)))
    start, end = Box(2, 2, 2).moved(Location((-10, 0, 0))), (30, 0, 0)
    assert overlap_volume(start, obstacle) == 0
    swept = sweep(Box(2, 2, 2), linear_poses((-10, 0, 0), end, steps=40))
    assert overlap_volume(swept, obstacle) > 0


def test_eksen_etrafinda_donen_kutu_supurmesi() -> None:
    # 20×2×2 çubuk, Z ekseni etrafında 0..90°: sınır kutusu iki kola uzanır.
    bar = Box(20, 2, 2).moved(Location((10, 0, 0)))
    swept = sweep(bar, rotation_poses(Axis.Z, 0, 90, steps=10))
    bb = swept.bounding_box(optimal=True)
    assert bb.max.X == pytest.approx(20, abs=0.1)
    assert bb.max.Y == pytest.approx(20, abs=0.1)
    # Çubuğun kendisi 45°'deki noktaya değmez ama süpürme değer.
    probe = Box(1, 1, 1).moved(Location((10, 10, 0)))
    assert overlap_volume(bar, probe) == 0
    assert overlap_volume(swept, probe) > 0
