"""Tolerans kuponu: montaj üzerinde geçme, somun yuvası ve delik kuralları."""

from dataclasses import replace

import pytest
from build123d import GeomType, Location, Shape

from pilmatik_cad.assembly import build_assembly
from pilmatik_cad.geometry import linear_poses, min_distance, overlap_volume, sweep
from pilmatik_cad.params import DEFAULT, Params
from pilmatik_cad.parts import build_part

COUPON = "tolerans_kuponu"
TONGUE = "tolerans_kuponu_dil"
NUT = "m3_somun"


def _with_tolerances(**changes: float) -> Params:
    return replace(DEFAULT, tolerances=replace(DEFAULT.tolerances, **changes))


def _cylinder_diameters(shape: Shape) -> set[float]:
    return {
        round(2 * face.radius, 3) for face in shape.faces() if face.geom_type == GeomType.CYLINDER
    }


@pytest.mark.parametrize(
    "nominal", [DEFAULT.fasteners.m2, DEFAULT.fasteners.m2_5, DEFAULT.fasteners.m3]
)
def test_kupon_her_pay_icin_vida_deligi_icerir(nominal: float) -> None:
    diameters = _cylinder_diameters(build_part(COUPON, DEFAULT))
    for clearance in DEFAULT.coupon.hole_clearances:
        assert round(nominal + clearance, 3) in diameters


def test_kupon_her_heat_set_capi_icin_delik_icerir() -> None:
    diameters = _cylinder_diameters(build_part(COUPON, DEFAULT))
    for diameter in DEFAULT.coupon.heat_set_hole_diameters:
        assert round(diameter, 3) in diameters


def test_heat_set_delikleri_heat_set_boyundan_derin() -> None:
    coupon = build_part(COUPON, DEFAULT)
    insert_length = DEFAULT.fasteners.m3_heat_set_length
    for diameter in DEFAULT.coupon.heat_set_hole_diameters:
        walls = [
            f
            for f in coupon.faces()
            if f.geom_type == GeomType.CYLINDER and round(2 * f.radius, 3) == round(diameter, 3)
        ]
        depth = max(w.bounding_box().size.Z for w in walls)
        assert depth >= insert_length


@pytest.mark.parametrize("clearance", DEFAULT.coupon.fit_clearances)
def test_gecme_dili_her_paydaki_yuvaya_cakismadan_oturur(clearance: float) -> None:
    asm = build_assembly(COUPON, _with_tolerances(fit_clearance=clearance))
    coupon, tongue = asm.shape(COUPON), asm.shape(TONGUE)
    assert overlap_volume(coupon, tongue) == pytest.approx(0, abs=1e-6)
    assert min_distance(coupon, tongue) == pytest.approx(0, abs=1e-6)  # yuva tabanına oturur


def test_gecme_dili_yuvaya_on_kenardan_kayarak_girer() -> None:
    asm = build_assembly(COUPON, DEFAULT)
    coupon, tongue = asm.shape(COUPON), asm.shape(TONGUE)
    travel = DEFAULT.coupon.tongue_length
    # Dil plakanın önünde (−Y) tamamen dışarıdan başlayıp yuvadaki yerine kayar.
    swept = sweep(tongue, linear_poses((0, -travel, 0), (0, 0, 0), steps=12))
    assert overlap_volume(coupon, swept) == pytest.approx(0, abs=1e-6)


def test_gecme_dili_yuvaya_dik_kaydirilinca_carpar() -> None:
    asm = build_assembly(COUPON, DEFAULT)
    coupon, tongue = asm.shape(COUPON), asm.shape(TONGUE)
    assert overlap_volume(coupon, tongue.moved(Location((1.0, 0, 0)))) > 0


@pytest.mark.parametrize("clearance", DEFAULT.coupon.nut_clearances)
def test_m3_somun_her_paydaki_yuvaya_cakismadan_oturur(clearance: float) -> None:
    asm = build_assembly(COUPON, _with_tolerances(nut_clearance=clearance))
    coupon, nut = asm.shape(COUPON), asm.shape(NUT)
    assert overlap_volume(coupon, nut) == pytest.approx(0, abs=1e-6)
    assert min_distance(coupon, nut) == pytest.approx(0, abs=1e-6)  # yuva tabanına oturur
    top = nut.bounding_box(optimal=True).max.Z
    assert top <= coupon.bounding_box(optimal=True).max.Z  # somun yuvadan taşmaz


def test_somun_referanstir_basilmaz() -> None:
    asm = build_assembly(COUPON, DEFAULT)
    assert NUT in {p.name for p in asm.references()}
    assert {p.name for p in asm.printed()} == {COUPON, TONGUE}


def test_secilen_gecme_payi_kuponda_yoksa_montaj_hata_verir() -> None:
    with pytest.raises(ValueError, match="kupon"):
        build_assembly(COUPON, _with_tolerances(fit_clearance=0.25))
