"""Ekran çerçevesi: ekran modeli (Waveshare 5inch HDMI LCD), aktif alan ve rezistif film, M2.5
vidalar, HDMI ve dokunmatik kabloları, ön panel noktaları, mekanizmayla çakışma, baskı.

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
    HDMI_CABLE_ITEM,
    TOUCH_CABLE_ITEM,
    FrameLayout,
    mount_points,
)
from pilmatik_cad.parts.entry_rail import HingeLayout
from pilmatik_cad.parts.skeleton import SkeletonLayout
from pilmatik_cad.references import DisplaySource, display_model, display_proxy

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
    assert size.X == pytest.approx(d.board_width / 2 + d.side_x1)
    assert size.Z == pytest.approx(d.board_height)
    assert size.Y == pytest.approx(d.thickness + d.header_height)

    # Waveshare yönünde küçük bir STEP: ön yüz +Z, üst kenar +Y, camın ön merkezi orijinde değil.
    cx, cy, cz = d.step_front_center
    step = tmp_path / "ekran.step"
    export_step(Box(d.board_width, d.board_height, 6.5).moved(Location((cx, cy, cz - 3.25))), step)
    for model in (
        display_model(replace(d, step_path=str(step))),
        display_model(replace(d, step_path="ekran.step"), root=tmp_path),
    ):
        assert model.source is DisplaySource.STEP
        box = model.shape.bounding_box()
        assert box.size.Y == pytest.approx(6.5)
        assert (box.min.Y, box.center().X, box.center().Z) == pytest.approx((0.0, 0.0, 0.0))

    wrong = tmp_path / "yanlis.step"
    export_step(Box(d.board_width, 6.5, d.board_height), wrong)  # yatırılmış: Z ölçüsü tutmaz
    with pytest.raises(ValueError, match="STEP ölçüsü"):
        display_model(replace(d, step_path=str(wrong)))


def test_vekil_model_waveshare_cizimiyle_uyusur() -> None:
    """Kart 121.11×89.37, delik aralığı 115.11×83.92 Ø3 (ürün sayfası çizimi); cam 120.70×75.80,
    aktif alan 108.00×64.80 (panel çizimi)."""
    d = DEFAULT.display
    assert (d.board_width, d.board_height) == (121.11, 89.37)
    assert (d.hole_spacing_x, d.hole_spacing_z, d.hole_diameter) == (115.11, 83.92, 3.0)
    assert (d.glass_width, d.glass_height) == (120.70, 75.80)
    assert (d.active_width, d.active_height) == (108.0, 64.8)
    proxy = display_proxy(d)
    assert proxy.is_valid and len(proxy.solids()) == 1
    # Delikler açık: delik ekseni boyunca kartta malzeme yok.
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            x, z = sx * d.hole_spacing_x / 2, sz * d.hole_spacing_z / 2
            probe = cylinder((x, d.front_stack - 0.1, z), (0.0, 1.0, 0.0), 1.4, 1.8)
            assert overlap_volume(proxy, probe) <= 1e-6


# --- Ekran ve aktif alan ---------------------------------------------------------------------


def _view_volume(params: Params) -> Part:
    """Aktif alanın önündeki, ön yüze kadar uzanan görüş hacmi."""
    lay, d = FrameLayout(params), params.display
    depth = params.display_frame.bezel_thickness + 5.0
    cx, cz = d.active_offset_x, lay.center_z + d.active_offset_z
    return Part(
        Box(d.active_width, depth, d.active_height).moved(
            Location((cx, lay.screen_front_y - depth / 2, cz))
        )
    )


def test_cerceve_karti_tutar_ekranla_cakismaz_filme_basmaz(s: Setup) -> None:
    lay, d = s.layout, s.params.display
    box = s.screen.bounding_box()
    assert overlap_volume(s.frame, s.screen) <= NOISE
    # Kart köşe bloklarına oturur.
    assert min_distance(s.frame, s.screen) == pytest.approx(0, abs=1e-6)
    # Plaka camın kenar şeridini önden örter (ekran öne düşemez) ama ön yüze `touch_relief` uzak.
    relief = s.params.display_frame.touch_relief
    strip = Part(
        Box(10.0, relief + 0.5, 1.5).moved(
            Location((25.0, lay.screen_front_y - (relief + 0.5) / 2, lay.center_z + 37.0))
        )
    )
    assert overlap_volume(s.frame, strip) > NOISE
    front_layer = Part(
        Box(d.glass_width, 0.5, d.glass_height).moved(
            Location((0.0, lay.screen_front_y + 0.25, lay.center_z))
        )
    )
    assert min_distance(s.frame, front_layer) == pytest.approx(relief, abs=1e-3)
    # Yuvada yana oynamaz: duvar kartın kenarını `fit_clearance` boşlukla sarar.
    fit = s.params.tolerances.fit_clearance
    c = box.center()
    y = (lay.board_front_y + lay.rear_y) / 2
    for x, z, sx, sz in (
        (lay.pocket_half_w + 0.5, c.Z + 20.0, 1.0, 10.0),
        (-lay.pocket_half_w - 0.5, c.Z, 1.0, 20.0),
        (c.X, lay.center_z + lay.pocket_half_h + 0.5, 10.0, 1.0),
        (c.X, lay.center_z - lay.pocket_half_h - 0.5, 20.0, 1.0),
    ):
        wall = Part(Box(sx, 1.0, sz).moved(Location((x, y, z))))
        assert overlap_volume(s.frame, wall) > 0.5
    assert lay.pocket_half_w == pytest.approx(d.board_width / 2 + fit)


def test_pencere_gorus_alanini_tam_acar() -> None:
    """Rezistif film görüş alanında basınca dokunma sayar: pencere V.A'dan dar olamaz."""
    lay = FrameLayout(DEFAULT)
    x0, x1, z0, z1 = lay.window
    d = DEFAULT.display
    assert x1 - x0 >= d.view_width and z1 - z0 >= d.view_height
    narrow = replace(DEFAULT, display_frame=replace(DEFAULT.display_frame, window_margin=0.5))
    with pytest.raises(ValueError, match="rezistif"):
        build_assembled_part(FRAME, narrow)


@pytest.mark.parametrize(
    "offset", [(0.0, 0.0), (0.0, 2.14), (3.0, -2.0)], ids=["ortali", "varsayilan", "kayik"]
)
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


def test_dort_m2_5_vida_kartin_deliginden_gecip_bloktaki_somuna_ulasir(s: Setup) -> None:
    screws, nuts = s.refs("m2_5_vida_ekran_"), s.refs("m2_5_somun_ekran_")
    assert len(screws) == len(nuts) == s.params.display.screw_count == 4
    assert len({(round(i.shape.center().X), round(i.shape.center().Z)) for i in screws}) == 4
    lay = s.layout
    for screw, nut in zip(screws, nuts, strict=True):
        # Vida kartın deliğinden geçer (çakışma yok), başı kartın arka yüzünde, ucu somunda.
        assert overlap_volume(screw.shape, s.screen) <= NOISE, screw.name
        assert min_distance(screw.shape, s.screen) == pytest.approx(0, abs=1e-6), screw.name
        assert overlap_volume(screw.shape, s.frame) <= NOISE, screw.name
        assert min_distance(screw.shape, nut.shape) == pytest.approx(0, abs=1e-6), screw.name
        # Somun bloğun yuvasında oturur, çerçeveyle çakışmaz; yuva kartın ön yüzüne açılır.
        assert overlap_volume(nut.shape, s.frame) <= NOISE, nut.name
        assert min_distance(nut.shape, s.frame) == pytest.approx(0, abs=1e-6), nut.name
        assert nut.shape.bounding_box().max.Y <= lay.board_front_y + 1e-6
        # Somun camın önünde değil, kartın cam dışındaki şeridinde.
        nz = nut.shape.bounding_box()
        assert min(abs(nz.min.Z - lay.center_z), abs(nz.max.Z - lay.center_z)) > (
            s.params.display.glass_height / 2
        )
    # Tornavida arkadan erişir: vida başlarının arkası (+Y) çerçeveden boş.
    for screw in screws:
        c = screw.shape.bounding_box()
        access = cylinder((c.center().X, c.max.Y, c.center().Z), (0.0, 1.0, 0.0), 2.0, 15.0)
        assert overlap_volume(access, s.frame) <= NOISE, screw.name


# --- HDMI ve dokunmatik kabloları ------------------------------------------------------------


def test_hdmi_fisi_soketin_agzindan_cikar_cerceveye_degmeden_arkaya_doner(s: Setup) -> None:
    lay, f = s.layout, s.params.display_frame
    cable = s.asm.shape("hdmi_kablosu")
    assert len(cable.solids()) == 1
    # Fiş soketin ağzına dayanır (ekrana değer, girmez).
    assert overlap_volume(cable, s.screen) <= NOISE
    assert min_distance(cable, s.screen) == pytest.approx(0, abs=1e-6)
    box = cable.bounding_box()
    assert box.min.Z == pytest.approx(lay.hdmi_mouth_z)
    assert lay.hdmi_exit.direction == (0.0, 1.0, 0.0)
    assert box.max.Y == pytest.approx(lay.hdmi_exit.position[1] + f.hdmi_exit_length)
    # Üst duvardaki çentikten geçer: çerçeveye değmez.
    assert min_distance(cable, s.frame) >= CABLE_CLEARANCE
    others = [i for i in s.asm.items if i.name != "hdmi_kablosu"]
    _assert_clear(cable, others, "HDMI kablosu")


def test_dokunmatik_demeti_basliktan_duz_arkaya_gider(s: Setup) -> None:
    lay = s.layout
    bundle = s.asm.shape("dokunmatik_kablosu")
    assert min_distance(bundle, s.screen) == pytest.approx(0, abs=1e-6)
    assert overlap_volume(bundle, s.screen) <= NOISE
    assert bundle.bounding_box().min.Y == pytest.approx(lay.rear_y + s.params.display.header_height)
    assert min_distance(bundle, s.frame) >= CABLE_CLEARANCE
    others = [i for i in s.asm.items if i.name != "dokunmatik_kablosu"]
    _assert_clear(bundle, others, "dokunmatik kablosu")
    assert min_distance(bundle, s.asm.shape("hdmi_kablosu")) >= CABLE_CLEARANCE
    assert lay.touch_exit.direction == (0.0, 1.0, 0.0)


def test_arka_isik_anahtari_cerceve_takiliyken_erisilebilir(s: Setup) -> None:
    """Sağ kenardaki anahtar ve micro USB kart kenarından taşar: duvar çentiği hem yer açar hem
    anahtarın arkasını boş bırakır."""
    lay, d = s.layout, s.params.display
    reach = Part(
        Box(d.side_x1 - d.side_x0 + 4.0, 15.0, d.side_z1 - d.side_z0).moved(
            Location(
                (
                    (d.side_x0 + d.side_x1) / 2 + 2.0,
                    lay.rear_y + 7.5,
                    lay.center_z + (d.side_z0 + d.side_z1) / 2,
                )
            )
        )
    )
    assert overlap_volume(reach, s.frame) <= NOISE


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


def test_listede_cerceve_ekran_m2_5_vida_somun_ve_kablolar_var(s: Setup) -> None:
    bom = bill_of_materials(s.asm)
    printed = {row.name: row for row in bom.printed}
    frame = printed[FRAME]
    assert frame.count == 1 and frame.material is Material.PLA
    assert frame.inserts == len(mount_points(s.params))
    bought = {row.item: row.count for row in bom.purchased}
    assert bought[DISPLAY_ITEM] == 1
    assert bought[HDMI_CABLE_ITEM] == 1
    assert bought[TOUCH_CABLE_ITEM] == 1
    assert sum(c for i, c in bought.items() if i.startswith("M2.5") and "vida" in i) == 4
    assert sum(c for i, c in bought.items() if i.startswith("M2.5") and "somun" in i) == 4
