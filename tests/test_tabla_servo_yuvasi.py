"""Tabla + servo yuvası: montaj üzerinde dönüş, boşluk, geçiş, IR1 ve servo kuralları."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import pytest
from build123d import (
    Axis,
    BoundBox,
    Box,
    Compound,
    Cylinder,
    GeomType,
    Location,
    Part,
    Rot,
    ShapeList,
)

from pilmatik_cad.assembly import Assembly, Placed, build_assembly, moves_with_tray
from pilmatik_cad.geometry import AnyShape, min_distance, overlap_volume, rotation_poses, sweep
from pilmatik_cad.params import DEFAULT, Battery, JoiningMethod, Params, ServoType
from pilmatik_cad.parts import part_spec
from pilmatik_cad.parts.ir_sensor import IrSite, ir_sites
from pilmatik_cad.parts.tray import TrayLayout
from pilmatik_cad.references import battery_proxy, long_bar
from pilmatik_cad.travel import (
    tray_entry_poses,
    tray_rest_pose,
    tray_slide_poses,
)

ASSEMBLY = "tabla_ray"
TRAY, CRADLE, CLAMP = "tabla", "tabla_yatagi", "servo_kelepcesi"
FLAP = "giris_kapagi"
# Süpürmede kabul edilen en büyük çakışma (mm³): sayısal gürültü, gerçek çarpışma değil.
NOISE = 1.0
# Tablanın dönüş taraması: −45°'den +45°'ye 7.5° adımlar.
SWEEP_STEPS = 12


@dataclass(frozen=True)
class Setup:
    params: Params
    asm: Assembly
    lay: TrayLayout

    @property
    def axis(self) -> Axis:
        py, pz = self.lay.pivot
        return Axis((0, py, pz), (1, 0, 0))

    def tilt(self, deg: float) -> Location:
        """Tabla `deg` devrilmişken konumu (+: +Y ucu aşağı, hazne)."""
        return rotation_poses(self.axis, -deg, -deg, 1)[0]

    def fixed(self) -> list[Placed]:
        """Tablayla birlikte dönmeyen bütün öğeler (giriş kapağı kapalı konumda dışarıda)."""
        return [i for i in self.asm.items if not moves_with_tray(i.name) and i.name != FLAP]

    def moving(self) -> list[Placed]:
        return [i for i in self.asm.items if moves_with_tray(i.name)]

    def printed_fixed(self) -> list[Placed]:
        return [i for i in self.fixed() if i.printed]


COMBOS = [
    (JoiningMethod.HEAT_SET, ServoType.MG90S),
    (JoiningMethod.NUT_TRAP, ServoType.MG90S),
    (JoiningMethod.HEAT_SET, ServoType.MG996R),
    (JoiningMethod.NUT_TRAP, ServoType.MG996R),
]


def _setup(joining: JoiningMethod, servo: ServoType) -> Setup:
    params = replace(DEFAULT, joining=joining, tray=replace(DEFAULT.tray, servo=servo))
    return Setup(params, build_assembly(ASSEMBLY, params), TrayLayout(params))


@pytest.fixture(scope="module", params=COMBOS, ids=lambda c: f"{c[0].name}-{c[1].name}")
def s(request: pytest.FixtureRequest) -> Setup:
    """Montaj, iki birleştirme yöntemi ve iki servo tipiyle de üretilir."""
    joining, servo = request.param
    return _setup(joining, servo)


@pytest.fixture(scope="module")
def d(s: Setup) -> Setup:
    return s


def _common_box(a: AnyShape, b: AnyShape) -> BoundBox:
    """İki katının ortak hacminin sınır kutusu."""
    common = a.intersect(b)
    assert common is not None
    pieces = list(common) if isinstance(common, ShapeList) else [common]
    assert pieces, "ortak hacim yok"
    return Compound(children=pieces).bounding_box()


def _near(a: AnyShape, b: AnyShape, margin: float = 1.0) -> bool:
    """Sınır kutuları (pay ile) kesişiyor mu: pahalı kesişim hesabına girmeden eleme."""
    ba, bb = a.bounding_box(), b.bounding_box()
    return not (
        ba.max.X + margin < bb.min.X
        or bb.max.X + margin < ba.min.X
        or ba.max.Y + margin < bb.min.Y
        or bb.max.Y + margin < ba.min.Y
        or ba.max.Z + margin < bb.min.Z
        or bb.max.Z + margin < ba.min.Z
    )


def _assert_clear(moving: AnyShape, others: list[Placed], what: str) -> None:
    for item in others:
        if not _near(moving, item.shape):
            continue
        assert overlap_volume(moving, item.shape) <= NOISE, f"{what}: {item.name} ile çakışıyor"


def _open_flap(s: Setup) -> list[Placed]:
    """Sabit öğeler; giriş kapağı ray geçişi için içe açık."""
    pin = s.asm.shape("mentese_mili").bounding_box().center()
    axis = Axis((0, pin.Y, pin.Z), (1, 0, 0))
    pose = rotation_poses(axis, 80.0, 80.0, 1)[0]
    flap = s.asm.shape(FLAP).moved(pose)
    return [*s.fixed(), Placed(FLAP, flap, printed=True)]


# --- Tabla dönüşü ve boşluklar -------------------------------------------------------------


def test_tabla_0_arti_45_eksi_45_ve_aradaki_donuste_cakismaz(s: Setup) -> None:
    angles = [-45.0 + 90.0 * i / SWEEP_STEPS for i in range(SWEEP_STEPS + 1)]
    assert {0.0, 45.0, -45.0} <= set(angles)
    for deg in angles:
        pose = s.tilt(deg)
        for item in s.moving():
            _assert_clear(item.shape.moved(pose), s.fixed(), f"{item.name} @ {deg}°")


def test_tabla_duvar_bosluğu_her_yerde_en_az_5mm(s: Setup) -> None:
    gap = s.params.tray.wall_gap_min
    for deg in (-45.0, -30.0, -15.0, 0.0, 15.0, 30.0, 45.0):
        tray = s.asm.shape(TRAY).moved(s.tilt(deg))
        for item in s.printed_fixed():
            if not _near(tray, item.shape, margin=gap + 1.0):
                continue
            assert min_distance(tray, item.shape) >= gap - 1e-6, f"{item.name} @ {deg}°"


def test_tabla_ucu_ile_yan_plaka_arasi_mil_boyu_kadar(s: Setup) -> None:
    tray = s.asm.shape(TRAY).bounding_box()
    frame = s.asm.shape(CRADLE)
    # Yan plakaların iç yüzleri tablanın uçlarından `wall_gap` uzakta.
    assert tray.max.X == pytest.approx(s.params.tray.length / 2, abs=1e-6)
    assert tray.min.X == pytest.approx(-s.params.tray.length / 2, abs=1e-6)
    assert s.lay.wall_gap >= s.params.tray.wall_gap_min
    probe = Box(0.5, 20, 20).moved(Location((tray.max.X + s.lay.wall_gap - 0.25, *s.lay.pivot)))
    assert overlap_volume(probe, frame) == pytest.approx(0, abs=1e-6)


def test_tabla_yuzeyi_tabla_uzunlugu_70(s: Setup) -> None:
    bb = s.asm.shape(TRAY).bounding_box()
    assert bb.size.X == pytest.approx(70.0, abs=1e-6)


# --- V-beşik -------------------------------------------------------------------------------


def _cradle_valley_z(s: Setup) -> float:
    """V-beşik dibinin (tabla 0°) yüksekliği: orta çizgideki ince dilimin en üst noktası."""
    py, pz = s.lay.pivot
    slab = Box(2.0, 0.2, 100.0).moved(Location((0.0, py, pz)))
    return _common_box(slab, s.asm.shape(TRAY)).max.Z


def test_v_besik_yuvarlak_pilleri_ortada_tutar(s: Setup) -> None:
    py, _ = s.lay.pivot
    tray = s.asm.shape(TRAY)
    for battery in (DEFAULT.batteries.aaa, DEFAULT.batteries.aa, DEFAULT.batteries.c):
        proxy = battery_proxy(battery).moved(tray_rest_pose(s.params, battery))
        assert overlap_volume(proxy, tray) <= NOISE
        assert min_distance(proxy, tray) == pytest.approx(0, abs=1e-3)
        assert proxy.bounding_box().center().Y == pytest.approx(py, abs=1e-6)


def test_v_besik_d_pili_sigdirir(s: Setup) -> None:
    d_cell = DEFAULT.batteries.d
    proxy = battery_proxy(d_cell).moved(tray_rest_pose(s.params, d_cell))
    tray = s.asm.shape(TRAY).bounding_box()
    box = proxy.bounding_box()
    assert box.min.X >= tray.min.X and box.max.X <= tray.max.X
    assert box.min.Y >= tray.min.Y and box.max.Y <= tray.max.Y
    assert overlap_volume(proxy, s.asm.shape(TRAY)) <= NOISE
    assert min_distance(proxy, s.asm.shape(TRAY)) == pytest.approx(0, abs=1e-3)


def test_9v_pil_beşiğin_iki_kenarina_oturur(s: Setup) -> None:
    nine = DEFAULT.batteries.nine_volt
    tray = s.asm.shape(TRAY)
    rest = tray_rest_pose(s.params, nine)
    proxy = battery_proxy(nine).moved(rest)
    assert overlap_volume(proxy, tray) <= NOISE
    assert min_distance(proxy, tray) == pytest.approx(0, abs=1e-3)
    # Kenarlara oturduğu için biraz aşağı itilince tabla ile iki yerden kesişir; ortada hava var:
    # dibin hemen üstündeki ince dilimde pil de tabla da yok.
    py, _ = s.lay.pivot
    pushed = proxy.moved(Location((0, 0, -0.2)))
    assert overlap_volume(pushed, tray) > 0
    valley = _cradle_valley_z(s)
    assert proxy.bounding_box().min.Z > valley + 0.5
    assert proxy.bounding_box().center().Y == pytest.approx(py, abs=1e-6)


@pytest.mark.parametrize("tilt", [45.0, -45.0])
def test_v_besik_arti_eksi_45te_butun_yuzeyler_kayma_egimli(s: Setup, tilt: float) -> None:
    """±45°'de beşiğin yukarı bakan her yüzü alçak uca doğru, kayma eğimini aşan açıda iner."""
    tray = s.asm.shape(TRAY)
    pose = s.tilt(tilt)
    checked = 0
    for face in tray.faces():
        if face.geom_type != GeomType.PLANE or face.normal_at().Z < 0.9 or face.area < 500:
            continue
        checked += 1
        n = face.moved(pose).normal_at()
        slope = math.degrees(math.acos(min(n.Z, 1.0)))
        assert slope >= s.params.tray.slide_start_deg
        assert (n.Y > 0) == (tilt > 0)
    assert checked == 2


def test_v_besik_acisi_ve_kenar_yuksekligi_parametre() -> None:
    params = replace(
        DEFAULT,
        tray=replace(DEFAULT.tray, v_cradle_angle_deg=15.0, cradle_edge_height=5.0),
    )
    lay = TrayLayout(params)
    tray = part_spec(TRAY).build(params)
    assert tray.bounding_box().size.Y == pytest.approx(2 * 5.0 / math.tan(math.radians(15.0)))
    assert lay.half_width == pytest.approx(5.0 / math.tan(math.radians(15.0)))
    # Dibin kenara göre derinliği = kenar yüksekliği.
    asm = build_assembly(ASSEMBLY, params)
    assert asm.shape(TRAY).bounding_box().size.Y == pytest.approx(lay.half_width * 2)
    assert tray.bounding_box().size.Z - params.tray.base_thickness - lay.axis_below_cradle == (
        pytest.approx(5.0)
    )


def test_uzun_cubuk_tablaya_oturamaz(s: Setup) -> None:
    """Kalem gibi uzun nesne, yan plakalar arasına sığmaz; D boyundaki çubuk sığar."""
    py, _ = s.lay.pivot
    pen_length = 2 * s.lay.wall_x + 10.0
    frame = s.asm.shape(CRADLE)
    rest_z = s.asm.shape(TRAY).bounding_box().max.Z + 4.0
    pen = long_bar(pen_length, 8.0).moved(Location((0, py, rest_z)))
    assert overlap_volume(pen, frame) > NOISE
    d_length = DEFAULT.batteries.d.length
    assert d_length is not None
    bar = long_bar(d_length, 8.0).moved(Location((0, py, rest_z)))
    assert overlap_volume(bar, frame) <= NOISE


# --- Pilin ağızdan, raydan, rayın bitişinden tablaya geçişi ve tablayı terk edişi ---------


def _sweep_of(battery: Battery, poses: list[Location]) -> AnyShape:
    return sweep(battery_proxy(battery), poses)


def test_ray_bitisi_d_pilin_tablaya_gecisine_izin_verir(s: Setup) -> None:
    d_cell = DEFAULT.batteries.d
    swept = _sweep_of(d_cell, tray_entry_poses(s.params, d_cell))
    others = [*_open_flap(s), Placed(TRAY, s.asm.shape(TRAY), True)]
    _assert_clear(swept, others, "D pil geçişi")


def test_ray_bitisi_9v_pilin_tablaya_gecisine_izin_verir(s: Setup) -> None:
    nine = DEFAULT.batteries.nine_volt
    swept = _sweep_of(nine, tray_entry_poses(s.params, nine))
    others = [*_open_flap(s), Placed(TRAY, s.asm.shape(TRAY), True)]
    _assert_clear(swept, others, "9V geçişi")


def test_ince_ve_orta_piller_de_tablaya_gecer(s: Setup) -> None:
    for battery in (DEFAULT.batteries.aaa, DEFAULT.batteries.aa, DEFAULT.batteries.c):
        swept = _sweep_of(battery, tray_entry_poses(s.params, battery))
        others = [*_open_flap(s), Placed(TRAY, s.asm.shape(TRAY), True)]
        _assert_clear(swept, others, f"{battery.name} geçişi")


@pytest.mark.parametrize("tilt", [35.0, 45.0, -35.0, -45.0])
def test_devrilen_tablada_piller_kayip_hicbir_yere_carpmadan_ayrilir(s: Setup, tilt: float) -> None:
    tray = Placed(TRAY, s.asm.shape(TRAY).moved(s.tilt(tilt)), True)
    others = [*s.fixed(), tray]
    for battery in DEFAULT.batteries.all():
        swept = _sweep_of(battery, tray_slide_poses(s.params, battery, tilt))
        _assert_clear(swept, others, f"{battery.name} @ {tilt}°")


def test_ped_duvarinin_altindan_d_pil_boslukla_gecer(s: Setup) -> None:
    d_cell = DEFAULT.batteries.d
    frame = s.asm.shape(CRADLE)
    clearance = s.params.tray.pad_clearance
    for tilt in (35.0, 45.0):
        swept = _sweep_of(d_cell, tray_slide_poses(s.params, d_cell, tilt))
        assert min_distance(swept, frame) >= clearance - 0.1, f"@ {tilt}°"


def test_ped_sabit_duvarda_tablada_degil(s: Setup) -> None:
    foam = s.asm.shape("ped")
    frame = s.asm.shape(CRADLE)
    tray = s.asm.shape(TRAY)
    assert overlap_volume(foam, frame) <= NOISE
    assert min_distance(foam, frame) == pytest.approx(0, abs=1e-6)
    # Ped yüzü ile tabla arasında en az boşluk var (ped tablaya değil duvara yapışık).
    for deg in (-45.0, 0.0, 45.0):
        assert min_distance(foam, tray.moved(s.tilt(deg))) >= s.params.tray.wall_gap_min - 1e-6
    # Ped, tablanın karşısındaki +Y duvarındadır.
    assert foam.bounding_box().min.Y > s.lay.pivot[0] + s.lay.radius


def test_ped_altinda_d_pilin_gececegi_bosluk_var(s: Setup) -> None:
    foam = s.asm.shape("ped").bounding_box()
    pz = s.lay.pivot[1]
    d_cell = DEFAULT.batteries.d
    assert d_cell.diameter is not None
    # Pedin altı ile çatı arasındaki düşey boşluk D pilin çapından büyük.
    roof_top = pz + s.lay.roof_top_z(s.lay.pad_face_y)
    assert foam.min.Z - roof_top > d_cell.diameter
    # Pedin altı, beşikteki pilin ekseninden yukarıda: pil ped altından sıyrılabilir.
    rest = tray_rest_pose(s.params, d_cell)
    assert foam.min.Z > rest.position.Z


# --- IR1 -----------------------------------------------------------------------------------


def _site(s: Setup) -> IrSite:
    return next(x for x in ir_sites(s.params) if x.name == "ir1")


def _beam(s: Setup) -> tuple[float, float, float, float]:
    """IR1 algılama çizgisi: LED eksenlerinin ortası (y, z), sol ve sağ plakanın iç yüzü."""
    site = _site(s)
    return site.center[0], site.center[1], -s.lay.wall_x, s.lay.wall_x


def test_ir1_isin_beşik_dibinden_5mm_yukarida(s: Setup) -> None:
    _, beam_z, _, _ = _beam(s)
    height = beam_z - _cradle_valley_z(s)
    assert height == pytest.approx(s.params.tray.ir1_beam_height, abs=0.1)


def test_ir1_modulu_sol_plakanin_deliklerinde(s: Setup) -> None:
    module = s.asm.shape("ir1_modul")
    frame = s.asm.shape(CRADLE)
    # LED'ler kendi deliğinde: yatak plakasıyla çakışmaz, delik LED gövdesini sarar.
    assert overlap_volume(module, frame) <= NOISE
    assert min_distance(module, frame) == pytest.approx(0, abs=0.2 + 1e-6)
    box = module.bounding_box()
    assert box.max.X == pytest.approx(-(s.lay.wall_x + s.params.ir.lens_recess), abs=1e-3)
    # İki LED tablanın ekseni boyunca (Y) dizili, aynı yükseklikte.
    (y0, z0), (y1, z1) = _site(s).led_centers(s.params)
    assert z0 == pytest.approx(z1) and y1 - y0 == pytest.approx(s.params.ir.led_pitch)


def test_ir1_modulu_tablanin_donus_alani_disinda(s: Setup) -> None:
    angles = [-45.0 + 90.0 * i / SWEEP_STEPS for i in range(SWEEP_STEPS + 1)]
    module = s.asm.shape("ir1_modul")
    assert abs(module.bounding_box().max.X) > s.lay.x_end + s.lay.wall_gap
    for deg in angles:
        assert overlap_volume(module, s.asm.shape(TRAY).moved(s.tilt(deg))) == 0.0, deg


def test_ir1_isini_engelsiz_gecer_ve_butun_pilleri_keser(s: Setup) -> None:
    beam_y, beam_z, x_tx, x_rx = _beam(s)
    probe = Rot(Y=90) * Cylinder(0.5, x_rx - x_tx)
    probe = probe.moved(Location(((x_tx + x_rx) / 2, beam_y, beam_z)))
    tray = Placed(TRAY, s.asm.shape(TRAY), True)
    _assert_clear(probe, [*s.fixed(), tray], "IR1 ışını")
    for battery in DEFAULT.batteries.all():
        proxy = battery_proxy(battery).moved(tray_rest_pose(s.params, battery))
        assert overlap_volume(probe, proxy) > 0, f"{battery.name} ışını kesmiyor"


# --- Servo ---------------------------------------------------------------------------------


def test_servo_govdesi_duvarin_disinda_iceri_yalniz_mil_girer(s: Setup) -> None:
    servo = s.asm.shape("servo")
    wall = s.lay.wall_x
    inside = Box(100, 300, 300).moved(Location((wall - 50.0 - 1e-3, *s.lay.pivot)))
    shaft = _common_box(servo, inside)
    assert shaft.size.Y == pytest.approx(s.lay.servo.spline_diameter, abs=1e-3)
    assert shaft.size.Z == pytest.approx(s.lay.servo.spline_diameter, abs=1e-3)
    assert shaft.min.X == pytest.approx(wall - s.lay.servo.shaft_length, abs=1e-3)
    assert servo.bounding_box().max.X > wall + s.lay.servo.top_to_flange


def test_servo_yuvaya_oturur_cakismaz_ve_kelepce_flansa_basar(s: Setup) -> None:
    servo, frame, clamp = s.asm.shape("servo"), s.asm.shape(CRADLE), s.asm.shape(CLAMP)
    for printed in (frame, clamp):
        assert overlap_volume(servo, printed) <= NOISE
    assert min_distance(servo, frame) == pytest.approx(0, abs=1e-6)  # flanş oturakta
    assert min_distance(servo, clamp) == pytest.approx(0, abs=1e-6)  # pabuç flanşta
    assert overlap_volume(clamp, frame) <= NOISE
    assert min_distance(clamp, frame) == pytest.approx(0, abs=1e-6)


def test_servo_pencere_flans_ve_ir_cebi_birbirine_girmez(s: Setup) -> None:
    servo, clamp = s.asm.shape("servo"), s.asm.shape(CLAMP)
    # Sağ oturaktaki ışık tuzağı deliği (eski IR1 alıcı cebi).
    r = (s.params.ir.led_diameter + s.params.tolerances.fit_clearance) / 2
    _, beam_z, _, _ = _beam(s)
    receiver = Rot(Y=90) * Cylinder(r, s.lay.seat_thickness)
    receiver = receiver.moved(
        Location((s.lay.wall_x + s.lay.seat_thickness / 2, s.lay.pivot[0], beam_z))
    )
    assert overlap_volume(receiver, servo) <= NOISE
    assert overlap_volume(receiver, clamp) <= NOISE
    # IR cebi ile servo yuvası arasında et kalır (flanş plakasından daha uzak).
    assert min_distance(receiver, servo) >= s.params.tray.web_min - 1e-6


def test_korna_tabla_ucuna_oturur_ve_milden_gecer(s: Setup) -> None:
    horn, tray, servo = s.asm.shape("servo_korna"), s.asm.shape(TRAY), s.asm.shape("servo")
    assert overlap_volume(horn, tray) <= NOISE
    assert min_distance(horn, tray) == pytest.approx(0, abs=1e-6)
    assert overlap_volume(horn, servo) <= NOISE
    # Korna, tabla ile yan plaka arasındaki boşluğun içinde kalır.
    assert horn.bounding_box().max.X < s.lay.wall_x


def test_servo_tipi_degisince_yuva_buyur() -> None:
    small = _setup(JoiningMethod.HEAT_SET, ServoType.MG90S)
    big = _setup(JoiningMethod.HEAT_SET, ServoType.MG996R)
    assert big.asm.shape("servo").volume > small.asm.shape("servo").volume
    assert (
        big.asm.shape(CRADLE).bounding_box().size.Y > small.asm.shape(CRADLE).bounding_box().size.Y
    )
    assert big.lay.seat_thickness > small.lay.seat_thickness


# --- Bağlantılar ---------------------------------------------------------------------------


def test_baglanti_ceplerine_referans_insert_ya_da_somun_oturur(s: Setup) -> None:
    kind = "m3_heat_set_" if s.params.joining is JoiningMethod.HEAT_SET else "m3_somun_"
    refs = {
        p.name: p
        for p in s.asm.references()
        if p.name.startswith(kind) and ("_tabla_" in p.name or "_kelepce_" in p.name)
    }
    assert len(refs) == 5
    for name, ref in refs.items():
        owner = s.asm.shape(CRADLE if "kelepce" in name else TRAY)
        assert overlap_volume(ref.shape, owner) <= NOISE, name
        assert min_distance(ref.shape, owner) == pytest.approx(0, abs=1e-6), name


def test_mil_vidasi_karsi_plakadaki_delikten_tablaya_ulasir(s: Setup) -> None:
    pin, frame, tray = s.asm.shape("tabla_mili"), s.asm.shape(CRADLE), s.asm.shape(TRAY)
    assert overlap_volume(pin, frame) <= NOISE
    # Vida, tabla ucundaki cebe girer (tabla ucu x=-35'ten içeri).
    assert pin.bounding_box().max.X > -s.lay.x_end
    assert pin.bounding_box().min.X < -s.lay.wall_x
    for deg in (-45.0, 0.0, 45.0):
        moved = pin.moved(s.tilt(deg))
        assert overlap_volume(moved, frame) <= NOISE
    assert overlap_volume(pin, tray) <= NOISE


# --- Montaj bütünlüğü ve baskı ------------------------------------------------------------


def test_basilan_parcalar_birbirine_ve_referanslara_carpmaz(s: Setup) -> None:
    items = s.asm.items
    for i, a in enumerate(items):
        for b in items[i + 1 :]:
            if not (a.printed or b.printed) or not _near(a.shape, b.shape, 0.0):
                continue
            assert overlap_volume(a.shape, b.shape) <= NOISE, f"{a.name} / {b.name}"


@pytest.mark.parametrize("method", list(JoiningMethod), ids=lambda m: m.name)
@pytest.mark.parametrize("servo", list(ServoType), ids=lambda t: t.name)
@pytest.mark.parametrize("name", [TRAY, CRADLE, CLAMP])
def test_parca_baski_yonunde_destek_gerektiren_duz_yuz_icermez(
    name: str, servo: ServoType, method: JoiningMethod
) -> None:
    """Aşağı bakan düzlemsel yüzler ya sarkma ≤ 45° ya da kısa köprü olmalı."""
    params = replace(DEFAULT, joining=method, tray=replace(DEFAULT.tray, servo=servo))
    part: Part = part_spec(name).build(params)
    bed = part.bounding_box(optimal=True).min.Z
    for face in part.faces():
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


def test_huni_tabla_donus_dairesinden_en_az_5mm_uzak(s: Setup) -> None:
    """Çatı yüzeyi, tablanın ±45° dönüşünde de beş milimetreden yakın değil (huni kapalı kalır)."""
    frame = s.asm.shape(CRADLE)
    for deg in (-45.0, 0.0, 45.0):
        tray = s.asm.shape(TRAY).moved(s.tilt(deg))
        assert min_distance(tray, frame) >= s.params.tray.wall_gap_min - 1e-6


def test_huni_butun_aralik_boyunca_kapali(s: Setup) -> None:
    """Tabla uçlarındaki boşluktan düşen küçük bir nesne (vida) yan plakalar ve çatı arasında
    kalır: boşluğun altı çatıyla kapalı, çatı plakalara bitişik."""
    frame = s.asm.shape(CRADLE)
    py, pz = s.lay.pivot
    x_gap = s.lay.x_end + s.lay.wall_gap / 2
    column = Box(1.0, 1.0, 400.0).moved(Location((x_gap, py, pz)))
    hit = _common_box(column, frame)
    # Dikey iğne boşluğun altında çatıya çarpar (çatı zemini var).
    assert hit.max.Z <= pz + s.lay.roof_top_z(0.0) + 1e-3
    for side in (-1.0, 1.0):
        gap_pin = Box(1.0, 1.0, 400.0).moved(Location((side * x_gap, py + 10.0, pz)))
        assert overlap_volume(gap_pin, frame) > 0
