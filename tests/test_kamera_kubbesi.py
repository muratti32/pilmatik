"""Kamera ve LED kubbesi: montaj üzerinde mesafe, eksen, çakışma, boş hacim, kablo yolu, baskı.

Kurallar iki temsilî kombinasyonla sınanır (heat-set + MG90S, somun yuvası + MG996R): biri en
küçük servo ve heat-set, öbürü en büyük servo ve somun yuvası; ara kombinasyonlar bu ikisinin
arasında kalır.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterable
from dataclasses import dataclass, replace

import pytest
from build123d import Axis, Box, GeomType, Location, Part, Plane, ShapeList

from pilmatik_cad.assembly import (
    CAMERA_CABLE_ITEM,
    CAMERA_ITEM,
    FLEXIBLE_REFERENCES,
    Assembly,
    Placed,
    build_assembly,
    moves_with_tray,
)
from pilmatik_cad.bom import bill_of_materials
from pilmatik_cad.fasteners import cylinder
from pilmatik_cad.geometry import (
    AnyShape,
    fits_print_bounds,
    min_distance,
    overlap_volume,
    rotation_poses,
    sweep,
)
from pilmatik_cad.params import DEFAULT, Finish, JoiningMethod, Material, Params, ServoType
from pilmatik_cad.parts import part_spec
from pilmatik_cad.parts.dome import DIFFUSER_PART, DOME_PART, PATH_STEP, DomeLayout
from pilmatik_cad.parts.entry_rail import HingeLayout
from pilmatik_cad.parts.skeleton import SKELETON_PARTS, mount_points, reserved_volumes
from pilmatik_cad.parts.tray import TrayLayout
from pilmatik_cad.references import battery_proxy
from pilmatik_cad.travel import chute_path, return_path, rolling_poses, tray_entry_poses

ASSEMBLY = "mekanizma_duzenegi"
# Kabul edilen en büyük çakışma (mm³): sayısal gürültü, gerçek çarpışma değil.
NOISE = 1.0
COMBOS = [
    (JoiningMethod.HEAT_SET, ServoType.MG90S),
    (JoiningMethod.NUT_TRAP, ServoType.MG996R),
]
DOME_ITEM_PREFIXES = ("kamera", "kubbe_difuzoru", "led_serit", "m2_", "m3_vida_kubbe_")
# Görüş konisi örneklemesi: kenar çizgilerinin yarıçapı (mm).
SIGHT_RADIUS = 0.5


def _params(joining: JoiningMethod, servo: ServoType) -> Params:
    return replace(DEFAULT, joining=joining, tray=replace(DEFAULT.tray, servo=servo))


@dataclass(frozen=True)
class Setup:
    params: Params
    asm: Assembly

    @property
    def layout(self) -> DomeLayout:
        return DomeLayout(self.params)

    @property
    def dome(self) -> AnyShape:
        return self.asm.shape(DOME_PART)

    def dome_items(self) -> list[Placed]:
        """Kubbe ve ona bağlı öğeler: kubbe, difüzörler, kamera, M2/M3 vidalar, LED, kablo."""
        return [
            i
            for i in self.asm.items
            if i.name == DOME_PART
            or i.name.startswith(DOME_ITEM_PREFIXES)
            or i.name == "kamera_kablosu"
        ]

    def others(self) -> list[Placed]:
        names = {i.name for i in self.dome_items()}
        return [i for i in self.asm.items if i.name not in names]


@pytest.fixture(scope="module", params=COMBOS, ids=lambda c: f"{c[0].name}-{c[1].name}")
def s(request: pytest.FixtureRequest) -> Setup:
    params = _params(*request.param)
    return Setup(params, build_assembly(ASSEMBLY, params))


def _near(a: AnyShape, b: AnyShape, margin: float = 0.0) -> bool:
    ba, bb = a.bounding_box(), b.bounding_box()
    return not (
        ba.max.X + margin < bb.min.X
        or bb.max.X + margin < ba.min.X
        or ba.max.Y + margin < bb.min.Y
        or bb.max.Y + margin < ba.min.Y
        or ba.max.Z + margin < bb.min.Z
        or bb.max.Z + margin < ba.min.Z
    )


def _assert_clear(shape: AnyShape, others: Iterable[Placed], what: str) -> None:
    for item in others:
        if _near(shape, item.shape):
            assert overlap_volume(shape, item.shape) <= NOISE, f"{what}: {item.name} ile çakışıyor"


def _tray_center(s: Setup) -> tuple[float, float]:
    """Tablanın merkezi (X, Y): tabla katısının sınır kutusunun ortası."""
    box = s.asm.shape("tabla").bounding_box()
    return box.center().X, box.center().Y


def _lens(s: Setup) -> tuple[float, float, float]:
    """Lens ön yüzünün merkezi (kamera katısının en alçak düz yüzü)."""
    camera = s.asm.shape("kamera")
    low = camera.bounding_box().min.Z
    faces = [
        f
        for f in camera.faces()
        if abs(f.bounding_box().min.Z - low) < 1e-6 and f.bounding_box().size.Z < 1e-6
    ]
    assert len(faces) == 1, "en alçak düz yüz tek değil"
    face = faces[0]
    assert face.normal_at().Z == pytest.approx(-1.0, abs=1e-6), "lens ekseni düşey değil"
    c = face.center()
    return c.X, c.Y, c.Z


def _tray_floor_z(s: Setup) -> float:
    """Tabla tabanı (V-beşik dibi): tablanın merkez çizgisindeki en yüksek yüzey."""
    x, y = _tray_center(s)
    probe = Part(Box(1.0, 1.0, 1000.0).moved(Location((x, y, 0.0))))
    hit = s.asm.shape("tabla").intersect(probe)
    assert hit is not None
    pieces = list(hit) if isinstance(hit, ShapeList) else [hit]
    return float(max(piece.bounding_box().max.Z for piece in pieces))


# --- Kamera ve konum --------------------------------------------------------------------------


def test_lens_ile_tabla_tabani_arasi_14_15_cm(s: Setup) -> None:
    _, _, lens_z = _lens(s)
    distance = lens_z - _tray_floor_z(s)
    assert 140.0 <= distance <= 150.0, distance


def test_lens_ekseni_tablanin_tam_ortasindan_gecer(s: Setup) -> None:
    lx, ly, _ = _lens(s)
    tx, ty = _tray_center(s)
    assert lx == pytest.approx(tx, abs=0.5)
    assert ly == pytest.approx(ty, abs=0.5)


def test_kamera_karti_plakaya_oturur_vidalar_somuna_ulasir(s: Setup) -> None:
    dome, camera = s.dome, s.asm.shape("kamera")
    # Kartın arka yüzü plakanın alt yüzüne değer; konnektör plakadaki cebe girer.
    assert min_distance(camera, dome) == pytest.approx(0, abs=1e-6)
    screws = [i for i in s.asm.items if i.name.startswith("m2_vida_kamera_")]
    nuts = {
        i.name.removeprefix("m2_somun_kamera_"): i for i in s.asm.items if "m2_somun_" in i.name
    }
    assert len(screws) == len(nuts) == 4
    for screw in screws:
        nut = nuts[screw.name.removeprefix("m2_vida_kamera_")]
        assert overlap_volume(screw.shape, nut.shape) <= NOISE
        assert min_distance(screw.shape, nut.shape) == pytest.approx(0, abs=1e-6)
        # Vida karttaki delikten geçer: gövdesi kartla çakışmaz, başı kartın ön yüzüne oturur.
        assert overlap_volume(screw.shape, camera) <= NOISE
        assert min_distance(screw.shape, camera) <= 1e-3
        # Uç, plakanın üst yüzünden taşmaz.
        assert screw.shape.bounding_box().max.Z <= dome.bounding_box().max.Z + 1e-6


@pytest.mark.parametrize("spacing", [(21.0, 12.5), (22.0, 14.0)])
def test_kamera_delik_araligi_parametre_kubbe_uyar(spacing: tuple[float, float]) -> None:
    """Delik aralığı kumpasla düzeltilirse kubbe yeniden üretilir; vidalar kartın ve plakanın
    deliklerinden çakışmadan geçer."""
    cam = replace(DEFAULT.camera, hole_spacing_x=spacing[0], hole_spacing_y=spacing[1])
    params = replace(_params(JoiningMethod.HEAT_SET, ServoType.MG90S), camera=cam)
    asm = build_assembly(ASSEMBLY, params)
    dome, camera = asm.shape(DOME_PART), asm.shape("kamera")
    screws = [i for i in asm.items if i.name.startswith("m2_vida_kamera_")]
    xs = sorted({round(i.shape.center().X, 3) for i in screws})
    ys = sorted({round(i.shape.center().Y, 3) for i in screws})
    assert xs[-1] - xs[0] == pytest.approx(spacing[0], abs=0.01)
    assert ys[-1] - ys[0] == pytest.approx(spacing[1], abs=0.01)
    for screw in screws:
        assert overlap_volume(screw.shape, dome) <= NOISE
        assert overlap_volume(screw.shape, camera) <= NOISE
    assert overlap_volume(camera, dome) <= NOISE


# --- İskelete bağlantı ------------------------------------------------------------------------


def test_kubbe_ayri_parca_iskelete_kasa_arayuzunun_kubbe_noktalarindan_baglanir(s: Setup) -> None:
    spec = part_spec(DOME_PART)
    assert DOME_PART not in SKELETON_PARTS
    assert spec.count == 1
    points = [m for m in mount_points(s.params) if m.name.startswith("kubbe_")]
    assert len(points) == 4
    frames = [i for i in s.asm.printed() if i.part in SKELETON_PARTS]
    assert min(min_distance(s.dome, f.shape) for f in frames) == pytest.approx(0, abs=1e-6)
    inserts = {
        i.name.removeprefix(prefix): i
        for i in s.asm.references()
        for prefix in ("m3_heat_set_", "m3_somun_")
        if i.name.startswith(prefix)
    }
    for m in points:
        screw = s.asm.shape(f"m3_vida_{m.name}")
        insert = inserts[m.name]
        # Vida kubbenin deliğinden iner, başı kubbenin baş yuvasına oturur, ucu iskelet cebine
        # ulaşır.
        assert overlap_volume(screw, s.dome) <= NOISE, m.name
        assert min_distance(screw, s.dome) <= 1e-3, m.name
        assert overlap_volume(screw, insert.shape) <= NOISE, m.name
        assert min_distance(screw, insert.shape) == pytest.approx(0, abs=1e-6), m.name
        box = screw.bounding_box()
        assert box.center().X == pytest.approx(m.position[0], abs=0.01)
        assert box.center().Y == pytest.approx(m.position[1], abs=0.01)
        # Baş yuvası yandan ve üstten açık: vidanın üstü ve dışı kubbeyle örtülü değil.
        head_top = box.min.Z - m.axis_into[2] * 0  # box.min.Z: vida ucu; üst baş
        probe = cylinder(
            (m.position[0], m.position[1], box.max.Z + 0.2), (0.0, 0.0, 1.0), 1.5, 10.0
        )
        assert overlap_volume(probe, s.dome) <= NOISE, f"{m.name}: baş yuvası üstten kapalı"
        assert head_top < box.max.Z


def test_kubbe_dome_reserve_hacminin_icinde_kalir(s: Setup) -> None:
    reserve = reserved_volumes(s.params)["kubbe"].bounding_box()
    box = s.dome.bounding_box()
    eps = 1e-6
    assert box.min.X >= reserve.min.X - eps and box.max.X <= reserve.max.X + eps
    assert box.min.Y >= reserve.min.Y - eps and box.max.Y <= reserve.max.Y + eps
    assert box.min.Z >= reserve.min.Z - eps and box.max.Z <= reserve.max.Z + eps
    for item in s.dome_items():
        if item.name in ("kamera_kablosu",) or item.name.startswith("m3_vida_kubbe_"):
            continue
        inside = item.shape.bounding_box()
        assert inside.max.Z <= reserve.max.Z + eps, item.name


# --- Çakışma, tabla dönüşü, pil yolları -------------------------------------------------------


def test_kubbe_ve_ogeleri_montajda_hicbir_seyle_cakismaz(s: Setup) -> None:
    dome_items = s.dome_items()
    checked = 0
    for a in dome_items:
        for b in s.asm.items:
            if b.name == a.name or b.name in FLEXIBLE_REFERENCES:
                continue
            if b.name in {i.name for i in dome_items} and b.name < a.name:
                continue
            if not _near(a.shape, b.shape):
                continue
            checked += 1
            assert overlap_volume(a.shape, b.shape) <= NOISE, f"{a.name} / {b.name}"
    assert checked > 0


def test_tabla_donerken_kubbeye_carpmaz(s: Setup) -> None:
    """Tabla (ve üstündeki D pil) -45°..+45° arasında dönerken kubbeye, kameraya ve kabloya
    değmez; tabla ile kubbe arası boşluk bırakılır."""
    lay = TrayLayout(s.params)
    py, pz = lay.pivot
    d = s.params.batteries.d
    assert d.diameter is not None
    battery = battery_proxy(d).moved(
        Location((0.0, py, pz + lay.rest_center_rel(d.diameter / 2)[1]))
    )
    moving = [i.shape for i in s.asm.items if moves_with_tray(i.name) and i.name != "servo_korna"]
    moving.append(battery)
    axis = Axis((0, py, pz), (1, 0, 0))
    obstacles = s.dome_items()
    for pose in rotation_poses(axis, -45.0, 45.0, 6):
        for shape in moving:
            _assert_clear(shape.moved(pose), obstacles, "tabla")
    # En yakın nokta: tabla dönerken kubbeye en az birkaç mm.
    gap = min(
        min_distance(shape.moved(pose), s.dome)
        for pose in rotation_poses(axis, -45.0, 45.0, 2)
        for shape in moving
    )
    assert gap >= 5.0, gap


def test_pil_yollari_ve_giris_kapagi_kubbeye_carpmaz(s: Setup) -> None:
    d, nine = s.params.batteries.d, s.params.batteries.nine_volt
    assert d.diameter is not None
    paths = [
        ("D ray", d, rolling_poses(s.params, d.diameter / 2)),
        ("D tabla girişi", d, tray_entry_poses(s.params, d)),
        ("D oluk", d, chute_path(s.params, d)),
        ("9V oluk", nine, chute_path(s.params, nine)),
        ("D iade", d, return_path(s.params, d)),
        ("9V iade", nine, return_path(s.params, nine)),
    ]
    obstacles = [i for i in s.dome_items() if i.name != "kamera_kablosu"]
    for what, battery, poses in paths:
        _assert_clear(sweep(battery_proxy(battery), poses), obstacles, what)
    hinge = HingeLayout(s.params)
    axis = Axis((0, hinge.axis_y, hinge.axis_z), (1, 0, 0))
    angle = s.params.entry_module.flap_open_angle_deg
    flap = sweep(s.asm.shape("giris_kapagi"), rotation_poses(axis, 0.0, angle, 8))
    _assert_clear(flap, obstacles, "açık giriş kapağı")


def test_kamera_tabla_yuzeyini_kubbeye_takilmadan_gorur(s: Setup) -> None:
    """Lensten tabla tabanının dört köşesine ve merkezine çizilen görüş çizgileri kubbeye
    değmez: tabla bütünüyle görünür."""
    lens = _lens(s)
    lay = TrayLayout(s.params)
    py, _ = lay.pivot
    floor = _tray_floor_z(s)
    targets = [
        (sx * lay.x_end, py + sy * lay.half_width, floor)
        for sx in (-1.0, 0.0, 1.0)
        for sy in (-1.0, 0.0, 1.0)
    ]
    for target in targets:
        vec = tuple(t - o for t, o in zip(target, lens, strict=True))
        length = math.sqrt(sum(c * c for c in vec))
        line = cylinder(lens, vec, SIGHT_RADIUS, length)
        assert overlap_volume(line, s.dome) == pytest.approx(0, abs=1e-6), target


# --- LED ve difüzör ---------------------------------------------------------------------------


def test_led_serit_yuvada_difuzor_onunde_ve_serit_boyunu_orter(s: Setup) -> None:
    for side in ("sag", "sol"):
        strip = s.asm.shape(f"led_serit_{side}")
        diffuser = s.asm.shape(f"{DIFFUSER_PART}_{side}")
        # Şerit kubbenin içinde (yuvada), difüzör şeridin iç boşluk tarafındadır.
        assert overlap_volume(strip, s.dome) <= NOISE
        assert overlap_volume(diffuser, s.dome) <= NOISE
        assert min_distance(diffuser, s.dome) <= 1e-3
        sb, db = strip.bounding_box(), diffuser.bounding_box()
        sign = 1.0 if side == "sag" else -1.0
        assert sign * db.center().X < sign * sb.center().X
        assert db.min.Y <= sb.min.Y and db.max.Y >= sb.max.Y
        assert db.min.Z <= sb.min.Z and db.max.Z >= sb.max.Z
        # Şeridin ışığı iç boşluğa difüzörden geçer: şerit ile boşluk arası yalnızca difüzör.
        probe_start = (sb.center().X, sb.center().Y, sb.center().Z)
        toward_cavity = (-sign, 0.0, -0.33)
        ray = cylinder(probe_start, toward_cavity, 1.0, 30.0)
        assert overlap_volume(ray, diffuser) > 0
        assert overlap_volume(ray, s.dome) <= 2 * 30.0, "ışık yolu duvara çarpıyor"


def test_led_cebinin_arkasi_kapali_ve_tel_deligi_acik(s: Setup) -> None:
    """Cep yan duvarı delmez: şeridin bütün arkası kubbe etidir (şerit yapışır, dış ışık girmez)."""
    lay, d = s.layout, s.params.dome
    floor = lay.led_pocket_floor
    back = lay.slab(floor, floor + d.led_back_thickness, d.led_strip_length, d.led_strip_width)
    hole = lay.led_wire_hole()
    for solid, open_ in ((back, hole), (back.mirror(Plane.YZ), hole.mirror(Plane.YZ))):
        missing = solid.volume - overlap_volume(solid, s.dome)
        assert missing <= overlap_volume(solid, open_) + NOISE, "LED cebi duvarı deliyor"
        assert overlap_volume(open_, s.dome) <= NOISE, "LED tel deliği kapalı"


# --- Kablo yolu -------------------------------------------------------------------------------


def test_kamera_kablosu_keskin_katlanmadan_kubbe_ve_iskeletten_kesintisiz_gecer(s: Setup) -> None:
    lay, cam = s.layout, s.params.camera
    path = lay.cable_path
    pts = path.points()
    # Kesintisiz: ardışık örnekler arası adım örnekleme adımını aşmaz; yol kartın kenarından
    # başlar ve kubbenin dışında biter.
    assert all(math.dist(a, b) <= PATH_STEP + 1e-6 for a, b in itertools.pairwise(pts))
    assert pts[0][0] == pytest.approx(lay.board_edge_y)
    assert pts[-1][0] > lay.y_range[1]
    # Keskin katlanma yok: örneklenen eğrinin her noktasındaki yarıçap `min_bend_radius`'tan büyük.
    for a, b, c in zip(pts, pts[1:], pts[2:], strict=False):
        area2 = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
        if area2 < 1e-9:
            continue
        radius = math.dist(a, b) * math.dist(b, c) * math.dist(a, c) / (2 * area2)
        assert radius >= cam.min_bend_radius - 1e-6, radius
    assert path.min_radius >= cam.min_bend_radius
    # 300 mm kablo, kubbe çıkışından Pi'ye giden gerçek yolun (#26) tamamını taşır.
    assert path.length <= cam.cable_length

    # Süpürme: kablo hacmi kubbeye, iskelete, kameraya, LED'e, vidalara ve difüzöre değmez.
    cable = s.asm.shape("kamera_kablosu")
    assert len(cable.solids()) == 1
    for item in s.asm.items:
        if item.name == "kamera_kablosu":
            continue
        if _near(cable, item.shape):
            assert overlap_volume(cable, item.shape) <= NOISE, f"kablo / {item.name}"
    box = cable.bounding_box()
    assert box.min.Y <= lay.board_edge_y + 1.0
    assert box.max.Y >= lay.cable_exit.position[1] + s.params.dome.cable_exit_stub - 1e-6
    # Kablo iskelet çerçevelerinin arasından geçer: iki çerçeve arasında, dışarı çıkmadan.
    frames = [i.shape for i in s.asm.printed() if i.part in SKELETON_PARTS]
    left = min(f.bounding_box().min.X for f in frames)
    right = max(f.bounding_box().max.X for f in frames)
    assert left < box.min.X and box.max.X < right


def test_kamera_kablosu_gorus_konisinin_disinda(s: Setup) -> None:
    """Kablo görüş konisinin kenar çizgilerinden en az 10 mm uzakta: kamera kabloyu görmez."""
    lens = _lens(s)
    lay = TrayLayout(s.params)
    py, _ = lay.pivot
    floor = _tray_floor_z(s)
    cable = s.asm.shape("kamera_kablosu")
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            target = (sx * lay.x_end, py + sy * lay.half_width, floor)
            vec = tuple(t - o for t, o in zip(target, lens, strict=True))
            line = cylinder(lens, vec, SIGHT_RADIUS, math.sqrt(sum(c * c for c in vec)))
            assert min_distance(line, cable) >= 10.0


def test_kablo_cikis_noktasi_kubbenin_arka_yuzunde_arayuz_olarak_verilir(s: Setup) -> None:
    exit_ = s.layout.cable_exit
    assert exit_.direction == (0.0, 1.0, 0.0)
    assert exit_.position[1] == pytest.approx(s.dome.bounding_box().max.Y)
    assert exit_.inside_length <= s.params.camera.cable_length
    # Çıkış noktasının önü (kablo yönünde) boş: dışarıya devam eden şerit için çentik açık.
    probe = Part(
        Box(s.params.camera.ribbon_width, 20.0, s.params.camera.corridor_thickness).moved(
            Location((0.0, exit_.position[1] + 10.0 + 0.5, exit_.position[2]))
        )
    )
    _assert_clear(probe, [i for i in s.asm.items if i.name != "kamera_kablosu"], "kablo çıkışı")


# --- Baskı ------------------------------------------------------------------------------------


@pytest.mark.parametrize("combo", COMBOS, ids=lambda c: f"{c[0].name}-{c[1].name}")
@pytest.mark.parametrize("name", [DOME_PART, DIFFUSER_PART])
def test_kubbe_parcalari_baskiya_sigar_ve_desteksiz_basilir(
    name: str, combo: tuple[JoiningMethod, ServoType]
) -> None:
    """Tek katı, baskı sınırına sığar (kubbe 220 mm yüksekliğin çok altında), tablada düz durur;
    aşağı bakan yüzler sarkma ≤ 45° ya da kısa köprü. Kubbe ters basılır: kamera plakası tablada."""
    params = _params(*combo)
    part: Part = part_spec(name).build(params)
    assert part.is_valid
    assert len(part.solids()) == 1
    assert fits_print_bounds(part, params.print_bounds)
    size = part.bounding_box(optimal=True).size
    assert size.Z <= params.print_bounds.part_limit.z
    bed = part.bounding_box(optimal=True).min.Z
    assert bed == pytest.approx(0, abs=1e-6)
    flat = sum(
        f.area
        for f in part.faces()
        if f.geom_type == GeomType.PLANE
        and f.normal_at().Z < -0.999
        and f.bounding_box().min.Z < bed + 1e-6
    )
    assert flat > 200.0, "düz taban yok"
    for face in part.faces():
        if face.geom_type != GeomType.PLANE:
            continue
        n = face.normal_at()
        if n.Z >= -1e-6 or face.bounding_box().min.Z <= bed + 1e-6:
            continue
        if n.Z >= -math.sin(math.radians(45)) - 1e-6:
            continue
        box = face.bounding_box().size
        assert n.Z <= -math.cos(math.radians(30)) + 1e-6, f"eğimli sarkma: normal.Z={n.Z:.3f}"
        assert min(box.X, box.Y, box.Z) <= 6.5, f"uzun köprü: {box}"
        # Uzun basamak köprü sayılmaz: duvardan en çok 1.2 mm taşabilir.
        # Ortalama genişlik alınır; sınır kutusu köşedeki küçük çıkıntıyı da sayar.
        length = max(box.X, box.Y)
        if length > 10.0:
            assert face.area / length <= 1.2, f"uzun ve derin sarkma: {box}"


def test_kubbe_yuksekligi_220_mm_baski_yuksekliginin_altinda() -> None:
    height = part_spec(DOME_PART).build(DEFAULT).bounding_box(optimal=True).size.Z
    assert height <= DEFAULT.print_bounds.part_limit.z <= 210.0


# --- Baskı ve montaj listesi ------------------------------------------------------------------


def test_listede_kubbe_mat_siyah_difuzor_beyaz_ve_satin_alinanlar_var(s: Setup) -> None:
    bom = bill_of_materials(s.asm)
    printed = {row.name: row for row in bom.printed}
    dome, diffuser = printed[DOME_PART], printed[DIFFUSER_PART]
    assert dome.finish is Finish.MATTE_BLACK and dome.count == 1
    assert dome.material is Material.PLA
    assert diffuser.finish is Finish.WHITE and diffuser.count == 2
    bought = {row.item: row.count for row in bom.purchased}
    assert bought[CAMERA_ITEM] == 1
    assert bought[CAMERA_CABLE_ITEM] == 1
    assert sum(c for i, c in bought.items() if i.startswith("M2") and "vida" in i) == 4
    assert sum(c for i, c in bought.items() if i.startswith("M2") and "somun" in i) == 4
    assert sum(c for i, c in bought.items() if "LED şerit" in i) == 2
    csv_text = bom.to_csv()
    assert "mat siyah" in csv_text and "beyaz" in csv_text
