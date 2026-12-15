"""İç iskelet ve mekanizma düzeneği: montaj üzerinde bağlantı, çakışma, masada durma, kablo
erişimi, boş hacimler ve baskı kuralları.

İskelet kuralları iki temsilî kombinasyonla sınanır (heat-set + MG90S, somun yuvası + MG996R):
biri en küçük servo ve heat-set, öbürü en büyük servo ve somun yuvası; ara kombinasyonlar bu
ikisinin arasında kalır.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, replace

import pytest
from build123d import Axis, Box, GeomType, Location, Part, Plane, Solid

from pilmatik_cad.assembly import (
    FLEXIBLE_REFERENCES,
    Assembly,
    Placed,
    build_assembly,
    moves_with_tray,
)
from pilmatik_cad.geometry import (
    AnyShape,
    fits_print_bounds,
    linear_poses,
    min_distance,
    overlap_volume,
    rotation_poses,
    sweep,
)
from pilmatik_cad.params import DEFAULT, JoiningMethod, Params, ServoType
from pilmatik_cad.parts import part_spec
from pilmatik_cad.parts.chute import ChuteLayout
from pilmatik_cad.parts.entry_rail import HingeLayout
from pilmatik_cad.parts.entry_rail import mount_points as entry_mount_points
from pilmatik_cad.parts.ir_sensor import IR_HOLDER_PART
from pilmatik_cad.parts.return_channel import ReturnLayout
from pilmatik_cad.parts.skeleton import (
    SKELETON_PARTS,
    mount_points,
    reserved_volumes,
)
from pilmatik_cad.parts.tray import TrayLayout
from pilmatik_cad.references import battery_proxy
from pilmatik_cad.travel import chute_path, return_path, rolling_poses

ASSEMBLY = "mekanizma_duzenegi"
TRAY, FLAP = "tabla", "giris_kapagi"
# Kabul edilen en büyük çakışma (mm³): sayısal gürültü, gerçek çarpışma değil.
NOISE = 1.0
SCREW_PREFIX = "m3_vida_"
INSERT_PREFIXES = ("m3_heat_set_", "m3_somun_")
# Esnek ışık kesme malzemesi ve deliksiz çizilen servo kornası vekili, vidalarla çakışma
# sınamasından muaf (korna vidaları kornadaki deliklerden geçer; vekilde delik yok).
HORN = "servo_korna"

COMBOS = [
    (JoiningMethod.HEAT_SET, ServoType.MG90S),
    (JoiningMethod.NUT_TRAP, ServoType.MG996R),
]


@dataclass(frozen=True)
class Setup:
    params: Params
    asm: Assembly

    def tilt(self, deg: float) -> Location:
        pivot = TrayLayout(self.params).pivot
        axis = Axis((0, pivot[0], pivot[1]), (1, 0, 0))
        return rotation_poses(axis, -deg, -deg, 1)[0]

    def skeleton(self) -> list[Placed]:
        return [i for i in self.asm.printed() if i.part in SKELETON_PARTS]

    def screws(self) -> list[Placed]:
        return [i for i in self.asm.references() if i.name.startswith(SCREW_PREFIX)]

    def new_items(self) -> list[Placed]:
        """Bu işin eklediği öğeler: iskelet parçaları, vidalar ve iskeletteki cepler."""
        hosts = {*SKELETON_PARTS, IR_HOLDER_PART}
        return [
            i
            for i in self.asm.items
            if i.part in hosts
            or i.name.startswith(SCREW_PREFIX)
            or (i.hardware is not None and i.hardware.host in hosts)
        ]


def _fastening_of(name: str) -> str:
    """Vida ya da cep referansının bağlantı adı (`m3_vida_oluk_sol_1` → `oluk_sol_1`)."""
    for prefix in (SCREW_PREFIX, *INSERT_PREFIXES):
        if name.startswith(prefix):
            return name.removeprefix(prefix)
    raise ValueError(name)


def _params(joining: JoiningMethod, servo: ServoType) -> Params:
    return replace(DEFAULT, joining=joining, tray=replace(DEFAULT.tray, servo=servo))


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


def _board_screw_in_module(a: str, b: str) -> bool:
    """Kart vidası FC-51 kartının deliğinden geçer; modül vekilinde delik yok."""
    return any({a, b} == {f"m3_vida_{site}_kart", f"{site}_modul"} for site in ("ir1", "ir2"))


def _assert_clear(shape: AnyShape, others: Iterable[Placed], what: str) -> None:
    for item in others:
        if _near(shape, item.shape):
            assert overlap_volume(shape, item.shape) <= NOISE, f"{what}: {item.name} ile çakışıyor"


# --- Montaj: çakışma ve bağlantı --------------------------------------------------------------


def test_duzenek_montajinda_cakisma_yok(s: Setup) -> None:
    """Yeni öğeler (iskelet, vidalar, iskeletteki cepler) hiçbir öğeyle çakışmaz; giriş kapağı
    kapalı, tabla 0°'de."""
    new = s.new_items()
    new_names = {i.name for i in new}
    checked = 0
    for a in new:
        for b in s.asm.items:
            if b.name == a.name or (b.name in new_names and b.name < a.name):
                continue
            if b.name in FLEXIBLE_REFERENCES or HORN in (a.name, b.name):
                continue
            if _board_screw_in_module(a.name, b.name):
                continue
            if not _near(a.shape, b.shape):
                continue
            checked += 1
            assert overlap_volume(a.shape, b.shape) <= NOISE, f"{a.name} / {b.name}"
    assert checked > 0


def test_tabla_donerken_iskelete_ve_vidalara_carpmaz(s: Setup) -> None:
    moving = [i for i in s.asm.items if moves_with_tray(i.name) and i.name != HORN]
    fixed = [i for i in s.new_items() if not moves_with_tray(i.name)]
    for deg in (-45.0, -22.5, 0.0, 22.5, 45.0):
        pose = s.tilt(deg)
        for item in moving:
            _assert_clear(item.shape.moved(pose), fixed, f"{item.name} @ {deg}°")


def test_pil_yollari_iskelete_ve_vidalara_carpmaz(s: Setup) -> None:
    """Ray, oluk ve iade kanalı boyunca en büyük piller vidalara (somun yuvasında taşan uçlar
    dahil) ve iskelete değmez."""
    obstacles = [i for i in s.new_items() if not moves_with_tray(i.name)]
    d, nine = DEFAULT.batteries.d, DEFAULT.batteries.nine_volt
    assert d.diameter is not None
    paths = [
        ("D ray", d, rolling_poses(s.params, d.diameter / 2)),
        ("D oluk", d, chute_path(s.params, d)),
        ("9V oluk", nine, chute_path(s.params, nine)),
        ("D iade", d, return_path(s.params, d)),
        ("9V iade", nine, return_path(s.params, nine)),
    ]
    for what, battery, poses in paths:
        _assert_clear(sweep(battery_proxy(battery), poses), obstacles, what)


def _module_mounts(params: Params) -> list[tuple[str, tuple[float, float, float]]]:
    mounts = [
        *entry_mount_points(params),
        *TrayLayout(params).mount_points(),
        *ChuteLayout(params).mount_points(),
        *ReturnLayout(params).mount_points(),
    ]
    return [(m.name, m.position) for m in mounts]


def test_butun_moduller_iskelete_m3_ile_baglanir(s: Setup) -> None:
    """Her modül bağlantı noktasına dış yüzden giren bir M3 vida var: vida ucu modülün cebine
    (insert ya da somun) ulaşır, başı iskeletin dış yüzünde kalır; iskelet modül yüzüne oturur."""
    mounts = _module_mounts(s.params)
    assert len(mounts) == 4 + 6 + 4 + 4
    screws = {i.name: i for i in s.screws()}
    inserts = {
        _fastening_of(i.name): i for i in s.asm.references() if i.name.startswith(INSERT_PREFIXES)
    }
    skeleton = s.skeleton()
    outer = max(abs(i.shape.bounding_box().min.X) for i in skeleton)
    for name, position in mounts:
        screw = screws[f"{SCREW_PREFIX}{name}"].shape
        insert = inserts[name].shape
        assert overlap_volume(screw, insert) <= NOISE, name
        assert min_distance(screw, insert) == pytest.approx(0, abs=1e-6), name
        # Vida başı iskeletin dışında; gövde iskeletin içinden geçer.
        box = screw.bounding_box()
        assert max(abs(box.min.X), abs(box.max.X)) <= outer + DEFAULT.fasteners.m3_head_height
        marker = Box(1.0, 1.0, 1.0).moved(Location(position))
        assert any(min_distance(marker, p.shape) <= 1.0 for p in skeleton), f"{name}: iskelet yok"


def test_on_ve_arka_cerceve_ek_levhasi_ile_birlesir_kirisler_iki_yani_baglar(s: Setup) -> None:
    by_name = {i.name: i.shape for i in s.skeleton()}
    for side in ("sol", "sag"):
        front, rear = by_name[f"iskelet_{side}_on"], by_name[f"iskelet_{side}_arka"]
        splice = by_name[f"iskelet_ek_levhasi_{side}"]
        assert min_distance(front, rear) == pytest.approx(0, abs=1e-6)
        assert min_distance(splice, front) == pytest.approx(0, abs=1e-6)
        assert min_distance(splice, rear) == pytest.approx(0, abs=1e-6)
        splice_screws = [
            i.shape for i in s.screws() if i.name.startswith(f"{SCREW_PREFIX}ek_{side}_")
        ]
        assert len(splice_screws) == 4
        for frame in (front, rear):
            assert (
                sum(_near(sc, frame) and min_distance(sc, frame) < 0.5 for sc in splice_screws) >= 2
            )
    for beam in ("iskelet_kirisi_on", "iskelet_kirisi_arka"):
        shape = by_name[beam]
        touching = [
            n for n, other in by_name.items() if n != beam and min_distance(shape, other) < 1e-6
        ]
        assert any(n.startswith("iskelet_sol_") for n in touching), beam
        assert any(n.startswith("iskelet_sag_") for n in touching), beam


# --- Masada kendi başına durma ----------------------------------------------------------------


def _hull(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    pts = sorted(set(points))

    def cross(o: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: list[tuple[float, float]] = []
    upper: list[tuple[float, float]] = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _inside_with_margin(point: tuple[float, float], hull: list[tuple[float, float]]) -> float:
    """Noktanın dışbükey çokgenin kenarlarına en kısa uzaklığı (içerideyse pozitif)."""
    best = math.inf
    for i, a in enumerate(hull):
        b = hull[(i + 1) % len(hull)]
        ex, ey = b[0] - a[0], b[1] - a[1]
        signed = (ex * (point[1] - a[1]) - ey * (point[0] - a[0])) / math.hypot(ex, ey)
        best = min(best, signed)
    return best


def test_duzenek_duz_tabaninda_masada_durur_agirlik_merkezi_ayak_izinde(s: Setup) -> None:
    """En alçak nokta iskeletin düz tabanı; ağırlık merkezi (PLA yoğunluğu + servo kütlesi)
    ayak izinin en az `Skeleton.com_margin` içinde."""
    base = min(i.shape.bounding_box().min.Z for i in s.asm.items)
    feet: list[tuple[float, float]] = []
    for item in s.skeleton():
        for face in item.shape.faces():
            if face.geom_type != GeomType.PLANE:
                continue
            box = face.bounding_box()
            if box.max.Z - box.min.Z < 1e-6 and abs(box.min.Z - base) < 1e-6:
                assert face.normal_at().Z < 0
                feet += [(v.X, v.Y) for v in face.vertices()]
    for item in s.asm.items:
        if item.part not in SKELETON_PARTS:
            assert item.shape.bounding_box().min.Z > base + 1.0, f"{item.name} tabana değiyor"
    hull = _hull(feet)
    assert len(hull) >= 3

    density = s.params.pla_density / 1000.0  # g/mm³
    servo_mass = s.params.servos.spec(s.params.tray.servo).mass
    total, mx, my = 0.0, 0.0, 0.0
    for item in s.asm.items:
        if item.printed:
            mass = item.shape.volume * density
        elif item.name == "servo":
            mass = servo_mass
        else:
            continue
        c = item.shape.center()
        total += mass
        mx += mass * c.X
        my += mass * c.Y
    com = (mx / total, my / total)
    assert _inside_with_margin(com, hull) >= s.params.skeleton.com_margin, com


# --- Kablo ve servo erişimi -------------------------------------------------------------------


def test_servo_ve_kablosu_iskeletteki_pencereden_disari_cikar(s: Setup) -> None:
    """Servo ve kelepçesi yan çerçeveye takılmadan dışarı (+X) çekilebilir; kablosu da bu
    pencereden çıkar. Kelepçe vidaları önce sökülür, kelepçeyle birlikte çıkar."""
    travel = s.params.skeleton.servo_access_travel
    poses = linear_poses((0, 0, 0), (travel, 0, 0), 6)
    obstacles = [
        i
        for i in s.new_items()
        if not moves_with_tray(i.name) and not i.name.startswith(f"{SCREW_PREFIX}kelepce_")
    ]
    for name in ("servo", "servo_kelepcesi"):
        _assert_clear(sweep(s.asm.shape(name), poses), obstacles, name)
    skeleton_outer = max(i.shape.bounding_box().max.X for i in s.skeleton())
    assert s.asm.shape("servo").bounding_box().min.X + travel > skeleton_outer - 50


@pytest.mark.parametrize("site", ["ir1", "ir2"])
def test_ir_modulu_tutucuda_iskeletin_penceresinden_gecer(s: Setup, site: str) -> None:
    """FC-51 kartı ve jumper başlığı hiçbir basılan parçaya değmez (LED'ler kendi deliğinde);
    tutucu iskeletin dış yüzüne yaslanır, kart yatağın raylarına oturur, başlık iskelet dışında."""
    module = s.asm.shape(f"{site}_modul")
    connector = s.asm.shape(f"{site}_konnektor")
    holder = s.asm.shape(f"{IR_HOLDER_PART}_{site}")
    for item in s.asm.printed():
        for shape, what in ((module, "modül"), (connector, "başlık")):
            if _near(shape, item.shape):
                assert overlap_volume(shape, item.shape) <= NOISE, f"{site} {what} / {item.name}"
    assert min_distance(module, holder) == pytest.approx(0, abs=1e-3)
    frames = [i.shape for i in s.skeleton() if i.name.startswith("iskelet_sol")]
    assert min(min_distance(holder, f) for f in frames) == pytest.approx(0, abs=1e-3)
    outer = max(abs(i.shape.bounding_box().min.X) for i in s.skeleton())
    assert connector.bounding_box().max.X < -outer
    # Kart vidası kartın deliğinden yatağın yarığına girer; somun kanalda.
    screw, nut = s.asm.shape(f"m3_vida_{site}_kart"), s.asm.shape(f"m3_somun_{site}_kart")
    assert overlap_volume(screw, holder) <= NOISE
    assert overlap_volume(nut, holder) <= NOISE
    assert overlap_volume(screw, nut) <= NOISE


# --- Kasaya bağlanma noktaları ------------------------------------------------------------


@pytest.mark.parametrize("consumer", ["kubbe", "hazne", "elektronik", "on_panel", "yan_panel"])
def test_kasa_baglanti_noktalari_her_iki_yanda_tanimli(s: Setup, consumer: str) -> None:
    points = [m for m in mount_points(s.params) if m.name.startswith(f"{consumer}_")]
    assert {m.name.split("_")[-2] for m in points} == {"sol", "sag"}
    assert len(points) >= 4
    inserts = {
        _fastening_of(i.name): i for i in s.asm.references() if i.name.startswith(INSERT_PREFIXES)
    }
    skeleton = s.skeleton()
    for m in points:
        ref = inserts[m.name]
        assert ref.hardware is not None and ref.hardware.host in SKELETON_PARTS
        assert any(min_distance(ref.shape, p.shape) < 1e-6 for p in skeleton), m.name
        if consumer == "kubbe":
            continue  # kubbe (#24) bu noktalara oturur; vidası ve kubbesi cebin önündedir.
        # Karşı parça dışarıdan gelir: cebin önü (ekseninin tersine) bütün öğelerden boş.
        start = tuple(m.position[k] - m.axis_into[k] * 0.2 for k in range(3))
        plane = Plane(origin=start, z_dir=tuple(-a for a in m.axis_into))
        probe = Part([Solid.make_cylinder(1.5, 8.0, plane)])
        _assert_clear(probe, s.asm.items, f"{m.name} önü")


def test_iskelet_ceplerinin_ve_vidalarinin_birbirine_girmez(s: Setup) -> None:
    hardware = [
        i
        for i in s.new_items()
        if not i.printed and (i.name.startswith(SCREW_PREFIX) or i.name.startswith(INSERT_PREFIXES))
    ]
    for k, a in enumerate(hardware):
        for b in hardware[k + 1 :]:
            if not _near(a.shape, b.shape):
                continue
            if _fastening_of(a.name) == _fastening_of(b.name):
                continue  # vida ve kendi cebi
            assert overlap_volume(a.shape, b.shape) <= NOISE, f"{a.name} / {b.name}"


# --- Boş hacimler -----------------------------------------------------------------------------


def test_iskelet_kubbe_kova_ve_giris_kapagi_hacimlerine_girmez(s: Setup) -> None:
    reserves = reserved_volumes(s.params)
    assert set(reserves) == {"kubbe", "kova", "kova_cikis_yolu"}
    # Kubbe vidaları (#24) kubbe hacmine girer: kubbeye aittirler.
    occupants = [i for i in s.new_items() if not i.name.startswith(f"{SCREW_PREFIX}kubbe_")]
    for name, volume in reserves.items():
        _assert_clear(volume, occupants, f"{name} hacmi")
    # Açık giriş kapağının süpürme hacmi.
    hinge = HingeLayout(s.params)
    axis = Axis((0, hinge.axis_y, hinge.axis_z), (1, 0, 0))
    angle = s.params.entry_module.flap_open_angle_deg
    swept = sweep(s.asm.shape(FLAP), rotation_poses(axis, 0.0, angle, 8))
    _assert_clear(swept, occupants, "açık giriş kapağı")


def test_kubbe_hacmi_lens_tabla_araligini_ve_kova_hacmi_oluk_cikisini_kapsar(s: Setup) -> None:
    reserves = reserved_volumes(s.params)
    lay = TrayLayout(s.params)
    py, pz = lay.pivot
    floor_z = pz + lay.axis_below_cradle
    dome = reserves["kubbe"].bounding_box()
    assert dome.max.Z >= floor_z + s.params.camera.lens_to_tray_range.high
    assert dome.min.Y <= py <= dome.max.Y
    bucket = reserves["kova"].bounding_box()
    out = ChuteLayout(s.params).outlet
    # Oluk çıkışı kova ağzının üstünde ve içinde: pil kovaya düşer.
    assert bucket.max.Z < out.center[2]
    radius = s.params.bucket.diameter / 2
    axis_y = bucket.center().Y
    assert abs(out.center[1] - axis_y) < radius
    assert bucket.size.X >= s.params.bucket.diameter
    assert bucket.size.Z >= s.params.bucket.height
    # Kova hacmi mekanizma modüllerine de girmez.
    modules = [i for i in s.asm.printed() if i.part not in SKELETON_PARTS]
    _assert_clear(reserves["kova"], modules, "kova")
    _assert_clear(reserves["kova_cikis_yolu"], modules, "kova çıkış yolu")


# --- Baskı ------------------------------------------------------------------------------------


@pytest.mark.parametrize("combo", COMBOS, ids=lambda c: f"{c[0].name}-{c[1].name}")
@pytest.mark.parametrize("name", SKELETON_PARTS)
def test_iskelet_parcasi_baskiya_sigar_ve_desteksiz_basilir(
    name: str, combo: tuple[JoiningMethod, ServoType]
) -> None:
    """Tek katı, baskı sınırına sığar, tablada düz durur; aşağı bakan yüzler sarkma ≤ 45° ya
    da kısa köprü."""
    params = _params(*combo)
    part: Part = part_spec(name).build(params)
    assert part.is_valid
    assert len(part.solids()) == 1
    assert fits_print_bounds(part, params.print_bounds)
    bed = part.bounding_box(optimal=True).min.Z
    assert bed == pytest.approx(0, abs=1e-6)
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
