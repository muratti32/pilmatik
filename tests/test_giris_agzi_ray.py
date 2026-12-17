"""Giriş ağzı + ray modülü: montaj üzerinde geçiş, açı, kapak ve bağlanma kuralları."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest
from build123d import Axis, CenterOf, GeomType, Location, Part, Plane, Solid, Vector

from pilmatik_cad.assembly import Assembly, Placed, build_assembly
from pilmatik_cad.geometry import AnyShape, min_distance, overlap_volume, rotation_poses, sweep
from pilmatik_cad.params import DEFAULT, Box3, JoiningMethod
from pilmatik_cad.parts import part_spec
from pilmatik_cad.parts.entry_rail import FlapTextLayout, entry_flap_assembled, mount_points
from pilmatik_cad.references import battery_proxy, long_bar
from pilmatik_cad.travel import rolling_poses, sliding_poses

ASSEMBLY = "giris_agzi_ray"
BODY, FLAP, RAIL_UPPER, RAIL_END = "giris_agzi_govde", "giris_kapagi", "ray_ust", "ray_son"
PIN = "mentese_mili"
# Süpürmede kabul edilen en büyük çakışma (mm³): sayısal gürültü, gerçek çarpışma değil.
NOISE = 1.0


@pytest.fixture(scope="module", params=list(JoiningMethod), ids=lambda m: m.name)
def asm(request: pytest.FixtureRequest) -> Assembly:
    """Montaj, iki birleştirme yöntemiyle de üretilir; kurallar ikisinde de geçerlidir."""
    return build_assembly(ASSEMBLY, replace(DEFAULT, joining=request.param))


def _hinge_axis(asm: Assembly) -> Axis:
    center = asm.shape(PIN).bounding_box().center()
    return Axis((0, center.Y, center.Z), (1, 0, 0))


def _printed_with_flap_open(asm: Assembly, angle_deg: float) -> list[tuple[str, AnyShape]]:
    """Basılan parçalar; giriş kapağı `angle_deg` kadar içe açık."""
    axis = _hinge_axis(asm)
    pose = rotation_poses(axis, angle_deg, angle_deg, 1)[0]
    return [
        (item.name, item.shape.moved(pose) if item.name == FLAP else item.shape)
        for item in asm.printed()
    ]


def _assert_clear(swept: AnyShape, parts: list[tuple[str, AnyShape]]) -> None:
    for name, shape in parts:
        assert overlap_volume(swept, shape) <= NOISE, f"{name} ile çakışıyor"


def _upward_face_angle_deg(shape: AnyShape) -> float:
    """En büyük yukarı bakan düzlemsel yüzün yatayla açısı (derece)."""
    best_area, best_angle = 0.0, math.nan
    for face in shape.faces():
        if face.geom_type != GeomType.PLANE:
            continue
        n = face.normal_at()
        if n.Z <= 0.2 or abs(n.X) > 1e-6:
            continue
        if face.area > best_area:
            best_area, best_angle = face.area, math.degrees(math.acos(min(n.Z, 1.0)))
    return best_angle


# --- Pilin ağızdan ve raydan geçişi --------------------------------------------------------


def test_d_pil_agizdan_ve_ray_boyunca_cakismadan_gecer(asm: Assembly) -> None:
    d = DEFAULT.batteries.d
    assert d.diameter is not None
    poses = rolling_poses(DEFAULT, d.diameter / 2)
    swept = sweep(battery_proxy(d), poses)
    _assert_clear(swept, _printed_with_flap_open(asm, DEFAULT.entry_module.flap_open_angle_deg))


@pytest.mark.parametrize("long_edge_along_x", [True, False], ids=["boy_X", "boy_kayma_yonu"])
def test_9v_pil_duz_yuzuyle_agizdan_ve_ray_boyunca_gecer(
    asm: Assembly, long_edge_along_x: bool
) -> None:
    box = DEFAULT.batteries.nine_volt.box
    assert box is not None
    size = Box3(box.x, box.y, box.z) if long_edge_along_x else Box3(box.y, box.x, box.z)
    proxy = battery_proxy(replace(DEFAULT.batteries.nine_volt, box=size))
    swept = sweep(proxy, sliding_poses(DEFAULT, size))
    _assert_clear(swept, _printed_with_flap_open(asm, DEFAULT.entry_module.flap_open_angle_deg))


def test_ince_pil_aaa_ve_aa_da_ray_boyunca_gecer(asm: Assembly) -> None:
    for battery in (DEFAULT.batteries.aaa, DEFAULT.batteries.aa, DEFAULT.batteries.c):
        assert battery.diameter is not None
        swept = sweep(battery_proxy(battery), rolling_poses(DEFAULT, battery.diameter / 2))
        _assert_clear(swept, _printed_with_flap_open(asm, DEFAULT.entry_module.flap_open_angle_deg))


def test_agiz_70_mm_cubugu_tutar(asm: Assembly) -> None:
    # Ağız genişliğinden (66) uzun, ağız boyunca X'e yatan çubuk plakaya takılır.
    bar = long_bar(70.0, 10.0).moved(Location((0, 0, DEFAULT.entry_slot.height / 2)))
    plate = asm.shape(BODY)
    assert overlap_volume(bar, plate) > NOISE


def test_agiz_pil_boyundaki_cubugu_birakir(asm: Assembly) -> None:
    length = DEFAULT.batteries.d.length
    assert length is not None
    bar = long_bar(length, 10.0).moved(Location((0, 0, DEFAULT.entry_slot.height / 2)))
    assert overlap_volume(bar, asm.shape(BODY)) <= NOISE


def test_agiz_yuksekligini_asan_silindir_tutar(asm: Assembly) -> None:
    radius = DEFAULT.entry_slot.height / 2 + 2
    swept = sweep(
        battery_proxy(replace(DEFAULT.batteries.d, diameter=2 * radius)),
        rolling_poses(DEFAULT, radius),
    )
    assert overlap_volume(swept, asm.shape(BODY)) > NOISE


# --- Ray açıları ve baskı yönü -------------------------------------------------------------


def test_ust_ray_acisi_40_45_arasinda(asm: Assembly) -> None:
    angle = _upward_face_angle_deg(asm.shape(RAIL_UPPER))
    assert DEFAULT.rail.angle_range.contains(angle)


def test_son_bolum_30_dereceden_az_yatik_degil_ve_ustten_yatik(asm: Assembly) -> None:
    upper = _upward_face_angle_deg(asm.shape(RAIL_UPPER))
    end = _upward_face_angle_deg(asm.shape(RAIL_END))
    assert end >= DEFAULT.rail.end_angle_min_deg - 1e-6
    assert end <= upper + 1e-6


def test_ray_acilari_parametreyle_degisir_ve_yeniden_uretilir() -> None:
    params = replace(DEFAULT, rail=replace(DEFAULT.rail, angle_deg=40.0, end_angle_deg=32.0))
    asm = build_assembly(ASSEMBLY, params)
    assert _upward_face_angle_deg(asm.shape(RAIL_UPPER)) == pytest.approx(40.0, abs=1e-6)
    assert _upward_face_angle_deg(asm.shape(RAIL_END)) == pytest.approx(32.0, abs=1e-6)


@pytest.mark.parametrize("name", [RAIL_UPPER, RAIL_END])
def test_ray_yuzeyi_baski_yonunde_yatay(name: str) -> None:
    printed = part_spec(name).build(DEFAULT)
    assert _upward_face_angle_deg(printed) == pytest.approx(0.0, abs=1e-6)


def test_ray_bolumleri_kesintisiz_birlesir(asm: Assembly) -> None:
    upper, end = asm.shape(RAIL_UPPER), asm.shape(RAIL_END)
    assert overlap_volume(upper, end) <= NOISE
    assert min_distance(upper, end) == pytest.approx(0, abs=1e-6)


def test_ray_yanaklara_oturur_cakismaz(asm: Assembly) -> None:
    body = asm.shape(BODY)
    for name in (RAIL_UPPER, RAIL_END):
        rail = asm.shape(name)
        assert overlap_volume(rail, body) <= NOISE
        assert min_distance(rail, body) == pytest.approx(0, abs=1e-6)


# --- Giriş kapağı --------------------------------------------------------------------------


def test_giris_kapagi_ayri_parca_ve_agzi_kapatir(asm: Assembly) -> None:
    assert FLAP in {p.name for p in asm.printed()}
    bb = asm.shape(FLAP).bounding_box()
    slot = DEFAULT.entry_slot
    assert bb.min.X <= -slot.width / 2 and bb.max.X >= slot.width / 2
    assert bb.min.Z <= 1.5 and bb.max.Z >= slot.height


def test_giris_kapagi_ice_dogru_acilir(asm: Assembly) -> None:
    axis = _hinge_axis(asm)
    others = [s for n, s in _printed_with_flap_open(asm, 0.0) if n != FLAP]
    open_angle = DEFAULT.entry_module.flap_open_angle_deg
    swept = sweep(asm.shape(FLAP), rotation_poses(axis, 0.0, open_angle, 8))
    for shape in others:
        assert overlap_volume(swept, shape) <= NOISE


def test_giris_kapagi_disa_dogru_acilmaz(asm: Assembly) -> None:
    axis = _hinge_axis(asm)
    outward = asm.shape(FLAP).moved(rotation_poses(axis, -5.0, -5.0, 1)[0])
    assert overlap_volume(outward, asm.shape(BODY)) > NOISE


def test_giris_kapagi_kendi_agirligiyla_kapanir(asm: Assembly) -> None:
    axis = _hinge_axis(asm)
    com = asm.shape(FLAP).center(CenterOf.MASS)
    rel = Vector(com) - Vector(axis.position)
    # Ağırlık merkezi milin altında ve arkasında: yerçekimi kapağı ağız plakasına doğru çeker.
    assert rel.Z < 0
    assert rel.Y > 0


def test_giris_kapagi_mile_vidalanmadan_serbest_doner(asm: Assembly) -> None:
    flap, pin = asm.shape(FLAP), asm.shape(PIN)
    assert overlap_volume(flap, pin) <= NOISE
    assert min_distance(flap, pin) > 0  # delik mil çapından büyük: kapak mil etrafında dönebilir


# --- Montaj bütünlüğü ve iskelet bağlantısı ------------------------------------------------


def test_basilan_parcalar_birbirine_ve_referanslara_carpmaz(asm: Assembly) -> None:
    items = asm.printed() + asm.references()
    for i, a in enumerate(items):
        for b in items[i + 1 :]:
            if not (a.printed or b.printed):
                continue
            assert overlap_volume(a.shape, b.shape) <= NOISE, f"{a.name} / {b.name}"


def _reference_inserts(asm: Assembly) -> list[Placed]:
    return [p for p in asm.references() if p.name.startswith(("m3_heat_set_", "m3_somun_"))]


def test_baglanti_ceplerine_referans_insert_ya_da_somun_oturur(asm: Assembly) -> None:
    body = asm.shape(BODY)
    inserts = _reference_inserts(asm)
    assert len(inserts) >= 13
    for insert in inserts:
        # Referans cebe tam oturur: duvara ya da taban yüzüne değer, çakışmaz.
        assert overlap_volume(insert.shape, body) <= NOISE, insert.name
        assert min_distance(insert.shape, body) == pytest.approx(0, abs=1e-6), insert.name


def test_iskelet_baglanti_noktalari_yanak_dis_yuzunde_ve_cebi_var(asm: Assembly) -> None:
    body = asm.shape(BODY)
    outer = body.bounding_box(optimal=True)
    points = mount_points(DEFAULT)
    assert len(points) >= 4
    assert {p.position[0] > 0 for p in points} == {True, False}
    by_name = {p.name: p for p in _reference_inserts(asm)}
    probe_length = DEFAULT.fasteners.m3_heat_set_length
    for p in points:
        assert abs(p.position[0]) == pytest.approx(outer.max.X, abs=1e-6)
        reference = next(v for k, v in by_name.items() if k.endswith(p.name))
        assert overlap_volume(reference.shape, body) <= NOISE
        assert min_distance(reference.shape, body) == pytest.approx(0, abs=1e-6)
        # Karşı parçanın vidası dış yüzden girer: dış yüzden içeri vida deliği boş olmalı.
        screw = _screw_probe(p.position, p.axis_into, probe_length)
        assert overlap_volume(screw, body) <= NOISE


def _screw_probe(
    position: tuple[float, float, float], axis: tuple[float, float, float], length: float
) -> AnyShape:
    """Karşı parçadan giren M3 vida gövdesi (dış yüzden `length` kadar)."""
    plane = Plane(origin=position, z_dir=axis)
    return Part([Solid.make_cylinder(DEFAULT.fasteners.m3 / 2, length, plane)])


@pytest.mark.parametrize("method", list(JoiningMethod), ids=lambda m: m.name)
def test_mentese_mili_her_birlestirme_yonteminde_baglantiya_ulasir(
    method: JoiningMethod,
) -> None:
    params = replace(DEFAULT, joining=method)
    asm = build_assembly(ASSEMBLY, params)
    body = asm.shape(BODY)
    pin = asm.shape(PIN)
    kind = "m3_heat_set_" if method is JoiningMethod.HEAT_SET else "m3_somun_"
    assert all(p.name.startswith(kind) for p in _reference_inserts(asm))
    # Menteşe mili her iki yöntemde de gövdeye çarpmadan sağ kulaktaki bağlantıya ulaşır.
    assert overlap_volume(pin, body) <= NOISE
    ear_x = DEFAULT.entry_slot.width / 2 + DEFAULT.entry_module.rail_side_clearance
    assert pin.bounding_box().max.X > ear_x


@pytest.mark.parametrize("method", list(JoiningMethod), ids=lambda m: m.name)
def test_govde_baski_yonunde_destek_gerektiren_duz_yuz_icermez(method: JoiningMethod) -> None:
    """Aşağı bakan düzlemsel yüzler ya sarkma ≤ 45° ya da kısa köprü olmalı.

    Köprü: yataya ≤ 30° eğimli ve dar kenarı ≤ 6.5 mm (altıgen somun yuvasının tavanı).
    Altıgenin sivri köşesi yukarı gelseydi 60° eğimli tavan bu testi kırardı.
    """
    body = part_spec(BODY).build(replace(DEFAULT, joining=method))
    bed = body.bounding_box(optimal=True).min.Z
    for face in body.faces():
        if face.geom_type != GeomType.PLANE:
            continue
        n = face.normal_at()
        if n.Z >= -1e-6 or face.bounding_box().min.Z <= bed + 1e-6:
            continue
        if n.Z >= -math.sin(math.radians(45)) - 1e-6:
            continue
        size = face.bounding_box().size
        narrow = min(size.X, size.Y, size.Z)
        assert n.Z <= -math.cos(math.radians(30)) + 1e-6, f"eğimli sarkma: normal.Z={n.Z:.3f}"
        assert narrow <= 6.5, f"uzun köprü: {size}"


# --- Giriş kapağı yazısı ---------------------------------------------------------------------


def test_giris_kapagi_yazisi_uc_satir_buyuk_harf_ve_agizdan_gorunur() -> None:
    lay = FlapTextLayout(DEFAULT)
    lines = lay.lines
    assert [line.text for line in lines] == [
        "ISPARTA BIST MTAL",
        "BİLİŞİM TEKNOLOJİLERİ ALANI",
        "MURAT ULUG",
    ]
    x0, x1, z0, z1 = lay.window
    for line in lines:
        assert line.text == line.text.upper()
        assert line.width <= x1 - x0 + 1e-6
        assert z0 - 1e-6 <= line.center_z - line.height / 2
        assert line.center_z + line.height / 2 <= z1 + 1e-6
        # FDM'de okunur kalsın: en küçük satır bile ≥ 4 mm font boyu.
        assert line.size >= 4.0


def test_giris_kapagi_yazisi_on_yuzde_kabartma(asm: Assembly) -> None:
    em = DEFAULT.entry_module
    plain = replace(DEFAULT, entry_module=replace(em, flap_text_lines=(), flap_text_sizes=()))
    flap, bare = entry_flap_assembled(DEFAULT), entry_flap_assembled(plain)
    assert flap.is_valid and len(flap.solids()) == 1
    assert flap.volume > bare.volume + 50.0
    a, b = flap.bounding_box(), bare.bounding_box()
    assert (a.min - b.min).length < 1e-3 and (a.max - b.max).length < 1e-3
    lay = FlapTextLayout(DEFAULT)
    relief = lay.relief()
    assert relief is not None
    # Harfler ön yüzden `flap_text_height` kadar dışa çıkar.
    assert abs(relief.bounding_box().min.Y - (lay.front_y - em.flap_text_height)) < 1e-3
    # Kapalı kapağın kabartması ağız plakasına değmez.
    assert min_distance(relief, asm.shape(BODY)) > 1.0
