"""Ekran çerçevesi: ekran modeli, aktif alan, M2.5 vidalar, DSI kablosu, ön panel noktaları,
mekanizmayla çakışma, baskı.

Çerçeve servo tipinden etkilenmez; birleştirme yöntemi (heat-set / somun yuvası) ön panel
bağlantılarını değiştirir: kurallar iki yöntemle sınanır, servo varsayılanda kalır.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from build123d import Axis, Box, GeomType, Location, Part, export_step

from pilmatik_cad.assembly import Assembly, Placed, build_assembly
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
from pilmatik_cad.params import DEFAULT, JoiningMethod, Material, Params
from pilmatik_cad.parts import build_assembled_part, part_spec
from pilmatik_cad.parts.display_frame import (
    DISPLAY_FRAME_PART,
    DISPLAY_ITEM,
    POWER_CABLE_ITEM,
    FrameLayout,
    mount_points,
)
from pilmatik_cad.parts.entry_rail import HingeLayout
from pilmatik_cad.parts.skeleton import SkeletonLayout
from pilmatik_cad.references import DisplaySource, display_model

ASSEMBLY = "ekran_cercevesi"
FRAME = DISPLAY_FRAME_PART
# Kabul edilen en büyük çakışma (mm³): sayısal gürültü, gerçek çarpışma değil.
NOISE = 1.0
# Kablo ile çerçeve arasında en az boşluk (mm).
CABLE_CLEARANCE = 1.0
INSERT_PREFIXES = ("m3_heat_set_", "m3_somun_")


def _params(joining: JoiningMethod) -> Params:
    return replace(DEFAULT, joining=joining)


@dataclass(frozen=True)
class Setup:
    params: Params
    asm: Assembly

    @property
    def layout(self) -> FrameLayout:
        return FrameLayout(self.params)

    @property
    def frame(self) -> AnyShape:
        return self.asm.shape(FRAME)

    @property
    def screen(self) -> AnyShape:
        return self.asm.shape("ekran")

    def refs(self, prefix: str) -> list[Placed]:
        return [i for i in self.asm.references() if i.name.startswith(prefix)]


@pytest.fixture(scope="module", params=list(JoiningMethod), ids=lambda j: j.name)
def s(request: pytest.FixtureRequest) -> Setup:
    params = _params(request.param)
    return Setup(params, build_assembly(ASSEMBLY, params))


@pytest.fixture(scope="module")
def mechanism() -> Assembly:
    return build_assembly("mekanizma_duzenegi", DEFAULT)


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


# --- Ekran modeli ----------------------------------------------------------------------------


def test_ekran_modeli_dosya_yokken_kutu_vekil_varken_step_kullanilir(tmp_path: Path) -> None:
    d = DEFAULT.display
    missing = display_model(replace(d, step_path=str(tmp_path / "yok.step")))
    assert missing.source is DisplaySource.PROXY
    size = missing.shape.bounding_box().size
    assert (size.X, size.Z) == pytest.approx((d.outer_width, d.outer_height))

    # Küçük bir STEP: kalınlığı vekilinkinden farklı, merkezi orijinde değil.
    step = tmp_path / "ekran.step"
    export_step(Box(d.outer_width, 6.5, d.outer_height).moved(Location((10.0, 20.0, 30.0))), step)
    for model in (
        display_model(replace(d, step_path=str(step))),
        display_model(replace(d, step_path="ekran.step"), root=tmp_path),
    ):
        assert model.source is DisplaySource.STEP
        box = model.shape.bounding_box()
        assert box.size.Y == pytest.approx(6.5)
        assert (box.min.Y, box.center().X, box.center().Z) == pytest.approx((0.0, 0.0, 0.0))

    wrong = tmp_path / "yanlis.step"
    export_step(Box(100.0, 6.5, d.outer_height), wrong)
    with pytest.raises(ValueError, match="STEP ölçüsü"):
        display_model(replace(d, step_path=str(wrong)))


# --- Ekran ve aktif alan ---------------------------------------------------------------------


def _view_volume(params: Params) -> Part:
    """Aktif alanın önündeki, ön yüze kadar uzanan görüş hacmi."""
    lay, d = FrameLayout(params), params.display
    depth = params.display_frame.bezel_thickness + 5.0
    cx, cz = d.active_offset_x, lay.center_z + d.active_offset_z
    return Part(
        Box(d.active_width, depth, d.active_height).moved(
            Location((cx, lay.back_y - depth / 2, cz))
        )
    )


def test_cerceve_ekranin_on_yuzunu_tutar_ekranla_cakismaz(s: Setup) -> None:
    box = s.screen.bounding_box()
    assert overlap_volume(s.frame, s.screen) <= NOISE
    assert min_distance(s.frame, s.screen) == pytest.approx(0, abs=1e-6)
    # Ön yüz plakası ekranın ön yüzünün kenar şeridini örter: ekran öne kayamaz.
    strip = Part(Box(10.0, 0.5, 1.5).moved(Location((25.0, box.min.Y - 0.25, box.max.Z - 1.25))))
    assert overlap_volume(s.frame, strip) > NOISE
    # Ekran yuvasında yana da oynamaz: duvar ekranın kenarını `fit_clearance` boşlukla sarar.
    fit = s.params.tolerances.fit_clearance
    c = box.center()
    for x, z, sx, sz in (
        (box.max.X + fit + 0.5, c.Z, 1.0, 20.0),
        (box.min.X - fit - 0.5, c.Z, 1.0, 20.0),
        (c.X, box.max.Z + fit + 0.5, 20.0, 1.0),
        (c.X, box.min.Z - fit - 0.5, 20.0, 1.0),
    ):
        wall = Part(Box(sx, 10.0, sz).moved(Location((x, c.Y, z))))
        assert overlap_volume(s.frame, wall) > NOISE


@pytest.mark.parametrize("offset", [(0.0, 0.0), (3.0, -2.0)], ids=["ortali", "kayik"])
def test_aktif_alan_aciklikla_orutulmez(offset: tuple[float, float]) -> None:
    """Aktif alan (ofsetli de olsa) çerçeve penceresinden tam görünür: önündeki hacim boştur,
    pencere kenarı aktif alana `window_margin` kadar uzaktır."""
    d = replace(DEFAULT.display, active_offset_x=offset[0], active_offset_z=offset[1])
    params = replace(DEFAULT, display=d)
    frame = build_assembled_part(FRAME, params)
    view = _view_volume(params)
    assert overlap_volume(frame, view) <= NOISE
    assert min_distance(frame, view) >= params.display_frame.window_margin - 1e-3


# --- M2.5 vidalar ----------------------------------------------------------------------------


def test_sekiz_m2_5_vida_ekranin_deliginden_gecip_somuna_ulasir(s: Setup) -> None:
    screws, nuts = s.refs("m2_5_vida_ekran_"), s.refs("m2_5_somun_ekran_")
    assert len(screws) == len(nuts) == s.params.display.screw_count == 8
    assert len({(round(i.shape.center().X), round(i.shape.center().Z)) for i in screws}) == 8
    screen_box = s.screen.bounding_box()
    for screw, nut in zip(screws, nuts, strict=True):
        # Vida ekran deliğinden geçer (çakışma yok), başı arka yüzde, ucu somunda.
        assert overlap_volume(screw.shape, s.screen) <= NOISE, screw.name
        assert min_distance(screw.shape, s.screen) == pytest.approx(0, abs=1e-6), screw.name
        assert screw.shape.bounding_box().min.Y < screen_box.min.Y + 4.0
        assert overlap_volume(screw.shape, s.frame) <= NOISE, screw.name
        assert min_distance(screw.shape, nut.shape) == pytest.approx(0, abs=1e-6), screw.name
        # Somun yuvasında oturur, çerçeveyle çakışmaz.
        assert overlap_volume(nut.shape, s.frame) <= NOISE, nut.name
        assert min_distance(nut.shape, s.frame) == pytest.approx(0, abs=1e-6), nut.name
    # Tornavida arkadan erişir: vida başlarının arkası (+Y) çerçeveden boş.
    for screw in screws:
        c = screw.shape.bounding_box()
        access = cylinder((c.center().X, c.max.Y, c.center().Z), (0.0, 1.0, 0.0), 2.0, 15.0)
        assert overlap_volume(access, s.frame) <= NOISE, screw.name


# --- DSI ve besleme kablosu ------------------------------------------------------------------


@pytest.mark.parametrize("cable", ["dsi", "power"])
def test_kablo_yan_kenardan_keskin_katlanmadan_cerceveye_degmeden_doner(
    s: Setup, cable: str
) -> None:
    lay, f = s.layout, s.params.display_frame
    power = cable == "power"
    path = lay.power_path if power else lay.dsi_path
    exit_ = lay.power_exit if power else lay.dsi_exit
    shape = s.asm.shape("ekran_besleme_kablosu" if power else "dsi_kablosu")
    minimum = f.power_min_bend_radius if power else f.dsi_min_bend_radius
    sign = s.params.display.connector_side.sign

    # Keskin katlanma yok: örneklenen eğrinin her noktasındaki yarıçap en küçük bükülmeden büyük.
    pts = path.points()
    for a, b, c in zip(pts, pts[1:], pts[2:], strict=False):
        area2 = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
        if area2 < 1e-9:
            continue
        assert math.dist(a, b) * math.dist(b, c) * math.dist(a, c) / (2 * area2) >= minimum - 1e-6
    assert path.min_radius >= minimum

    # Süpürme: kablo hacmi konnektör yanındaki kenardan çıkar, kasanın içine (+Y) döner, çerçeveye
    # ve hiçbir öğeye değmez.
    assert len(shape.solids()) == 1
    box, frame_box = shape.bounding_box(), s.frame.bounding_box()
    assert max(sign * box.min.X, sign * box.max.X) > lay.outer_half_w
    assert box.max.Y >= exit_.position[1] + (f.power_exit_length if power else f.dsi_exit_length)
    assert min_distance(shape, s.frame) >= CABLE_CLEARANCE
    others = [i for i in s.asm.items if i.name not in {"dsi_kablosu", "ekran_besleme_kablosu"}]
    _assert_clear(shape, others, "kablo")
    # Çıkış noktası çerçevenin dışında, kablo yönünde (+Y) önü boş.
    assert exit_.direction == (0.0, 1.0, 0.0)
    assert sign * exit_.position[0] > lay.outer_half_w
    assert frame_box.max.Y < exit_.position[1] + (
        f.power_exit_length if power else f.dsi_exit_length
    )


def test_konnektorler_ayni_yan_kenarda_kablolar_birbirine_degmez(s: Setup) -> None:
    dsi, power = s.asm.shape("dsi_kablosu"), s.asm.shape("ekran_besleme_kablosu")
    assert min_distance(dsi, power) >= CABLE_CLEARANCE
    # Kablolar ekranın dış kenarını geçmeden (kenarın içinde) başlar: konnektörlere dayanır.
    for cable in (dsi, power):
        assert min_distance(cable, s.screen) == pytest.approx(0, abs=1e-6)


# --- Ön panele bağlanma ----------------------------------------------------------------------


def test_on_panel_baglanti_noktalari_adli_ve_onu_bos(s: Setup) -> None:
    points = mount_points(s.params)
    assert len(points) >= 4
    assert len({m.name for m in points}) == len(points)
    assert {m.name.split("_")[-2] for m in points} == {"sol", "sag"}
    inserts = [i for i in s.asm.references() if i.name.startswith(INSERT_PREFIXES)]
    assert len(inserts) == len(points)
    for m in points:
        assert m.name.startswith("ekran_on_panel_")
        # Ön panelin arka yüzünde (çerçevenin ön yüzünde), vida içeri (+Y) girer.
        assert m.position[1] == pytest.approx(s.params.display_frame.front_y)
        assert m.axis_into == (0.0, 1.0, 0.0)
        insert = next(i for i in inserts if i.name.endswith(m.name))
        assert insert.hardware is not None and insert.hardware.host == FRAME
        assert min_distance(insert.shape, s.frame) == pytest.approx(0, abs=1e-6)
        # Karşı parça (ön panel + vida) önden gelir: cebin önü bütün öğelerden boş.
        probe = cylinder(
            (m.position[0], m.position[1] - 8.0, m.position[2]), (0.0, 1.0, 0.0), 1.5, 7.8
        )
        _assert_clear(probe, s.asm.items, f"{m.name} önü")


# --- Montaj: mekanizma ve yükseklik ----------------------------------------------------------


def test_cerceve_giris_agzinin_ustunde_mekanizmayla_cakismaz(s: Setup, mechanism: Assembly) -> None:
    group = s.asm.items
    gap = s.params.display_frame.gap_above_entry
    lo = min(i.shape.bounding_box().min.Z for i in group)
    # Mekanizmanın çerçeveye yakın (altında en çok iki boşluk kadar) öğeleri: giriş ağzı gövdesi.
    near = [i for i in mechanism.items if i.shape.bounding_box().max.Z >= lo - 2 * gap]
    assert any(i.name == "giris_agzi_govde" for i in near)
    for item in group:
        _assert_clear(item.shape, near, item.name)
    # Giriş ağzı gövdesinin üstünde `gap_above_entry` boşluk; ön panel düzlemi iskeletin ön yüzü.
    body = mechanism.shape("giris_agzi_govde")
    assert min_distance(s.frame, body) >= gap - 1e-3
    assert s.frame.bounding_box().min.Z >= HingeLayout(s.params).plate_top_z + gap - 1e-3
    assert s.frame.bounding_box().min.Y == pytest.approx(0.0, abs=1e-6)
    # Açık giriş kapağının süpürme hacmi çerçeveye ve ekrana değmez.
    hinge = HingeLayout(s.params)
    axis = Axis((0, hinge.axis_y, hinge.axis_z), (1, 0, 0))
    swept = sweep(
        mechanism.shape("giris_kapagi"),
        rotation_poses(axis, 0.0, s.params.entry_module.flap_open_angle_deg, 6),
    )
    for item in group:
        if _near(swept, item.shape):
            assert overlap_volume(swept, item.shape) <= NOISE, f"giriş kapağı / {item.name}"


def test_ekran_cercevesi_toplam_yuksekligi_sinira_sigar(s: Setup) -> None:
    """Çerçevenin üst kenarı, iskeletin masaya basan tabanından en çok `total_height_max`."""
    base = SkeletonLayout(s.params).base_z
    height = s.frame.bounding_box().max.Z - base
    assert height <= s.params.total_height_max, height


# --- Baskı -----------------------------------------------------------------------------------


def test_cerceve_tek_parca_baskiya_sigar_ve_desteksiz_basilir(s: Setup) -> None:
    """Tek katı, baskı sınırına sığar, ön yüzü tablada; aşağı bakan yüz yok ya da kısa köprü."""
    part: Part = part_spec(FRAME).build(s.params)
    assert part.is_valid
    assert len(part.solids()) == 1
    assert fits_print_bounds(part, s.params.print_bounds)
    bed = part.bounding_box(optimal=True).min.Z
    assert bed == pytest.approx(0, abs=1e-6)
    flat = sum(
        f.area
        for f in part.faces()
        if f.geom_type == GeomType.PLANE
        and f.normal_at().Z < -0.999
        and f.bounding_box().min.Z < bed + 1e-6
    )
    assert flat > 5000.0, "düz taban yok"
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


# --- Baskı ve montaj listesi -----------------------------------------------------------------


def test_listede_cerceve_ekran_m2_5_vida_somun_ve_besleme_kablosu_var(s: Setup) -> None:
    bom = bill_of_materials(s.asm)
    printed = {row.name: row for row in bom.printed}
    frame = printed[FRAME]
    assert frame.count == 1 and frame.material is Material.PLA
    assert frame.inserts == len(mount_points(s.params))
    bought = {row.item: row.count for row in bom.purchased}
    assert bought[DISPLAY_ITEM] == 1
    assert bought[POWER_CABLE_ITEM] == 1
    assert sum(c for i, c in bought.items() if i.startswith("M2.5") and "vida" in i) == 8
    assert sum(c for i, c in bought.items() if i.startswith("M2.5") and "somun" in i) == 8
