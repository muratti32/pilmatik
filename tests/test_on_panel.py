"""Ön panel: açıklıklar, ekran çerçevesinin ve iskeletin vidaları, giriş ağzı kancası, mekanizmayla
çakışma, yazılar, desteksiz baskı ve malzeme listesi."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import pytest
from build123d import Box, GeomType, Location, Part

from pilmatik_cad.assembly import Assembly, Placed, build_assembly
from pilmatik_cad.bom import bill_of_materials
from pilmatik_cad.geometry import (
    AnyShape,
    fits_print_bounds,
    linear_poses,
    min_distance,
    overlap_volume,
    sweep,
)
from pilmatik_cad.params import DEFAULT, JoiningMethod, Params, ReturnMouthLightBlock
from pilmatik_cad.parts import part_spec
from pilmatik_cad.parts.front_panel import (
    CLIP_PART,
    LOWER_PART,
    SPLICE_PART,
    UPPER_PART,
    PanelLayout,
)
from pilmatik_cad.parts.return_channel import ReturnLayout
from pilmatik_cad.parts.skeleton import SkeletonLayout

PANELS = (LOWER_PART, UPPER_PART)
PRINTED = (*PANELS, SPLICE_PART, CLIP_PART)
NOISE = 1.0


@dataclass(frozen=True)
class Setup:
    params: Params
    asm: Assembly
    case: Assembly

    @property
    def layout(self) -> PanelLayout:
        return PanelLayout(self.params)

    @property
    def everything(self) -> tuple[Placed, ...]:
        return (*self.asm.items, *self.case.items)


@pytest.fixture(scope="module", params=list(JoiningMethod), ids=lambda j: j.name)
def s(request: pytest.FixtureRequest) -> Setup:
    params = replace(DEFAULT, joining=request.param)
    return Setup(params, build_assembly("on_panel", params), build_assembly("kasa_ic", params))


def _near(a: AnyShape, b: AnyShape) -> bool:
    ba, bb = a.bounding_box(), b.bounding_box()
    return all(
        getattr(ba.min, k) <= getattr(bb.max, k) and getattr(bb.min, k) <= getattr(ba.max, k)
        for k in "XYZ"
    )


def _box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part:
    return Part(
        Box(x1 - x0, y1 - y0, z1 - z0).moved(
            Location(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        )
    )


def test_panel_ic_modullerle_ve_ekranla_cakismaz(s: Setup) -> None:
    own = s.asm.items
    for i, a in enumerate(own):
        for b in (*own[i + 1 :], *s.case.items):
            if _near(a.shape, b.shape):
                assert overlap_volume(a.shape, b.shape) <= NOISE, f"{a.name} / {b.name}"


def test_vidalar_panelden_gecip_somuna_ulasir_baslari_gomulu(s: Setup) -> None:
    lay = s.layout
    joints = lay.joints
    hosts = [j.host for j in joints]
    assert sum(h.startswith("iskelet_") for h in hosts) == 4
    assert hosts.count("ekran_cercevesi") == 4
    assert hosts.count(SPLICE_PART) == 8 and hosts.count(CLIP_PART) == 2
    for j in joints:
        f = j.fastening
        screw = s.asm.shape(f"m3_vida_{f.name}")
        panel = s.asm.shape(j.panel)
        # Baş havşanın tabanına oturur, panel yüzünden taşmaz.
        assert screw.bounding_box().min.Y >= lay.front_y - 1e-6, f.name
        assert min_distance(screw, panel) == pytest.approx(0, abs=1e-6), f.name
        # Vida ucu cebin bulunduğu parçanın arkasından taşmaz.
        assert lay.screw(j).tip <= f.through_length + 1e-6, f.name
        pocket = next(
            i for i in s.everything if i.name in (f"m3_somun_{f.name}", f"m3_heat_set_{f.name}")
        )
        assert min_distance(screw, pocket.shape) == pytest.approx(0, abs=1e-6), f.name


def test_ekran_aciktir_ve_cerceve_panele_dayanir(s: Setup) -> None:
    lay, d = s.layout, s.params.display
    upper = s.asm.shape(UPPER_PART)
    assert min_distance(upper, s.asm.shape("ekran_cercevesi")) == pytest.approx(0, abs=1e-6)
    zc = lay.display.center_z + d.active_offset_z
    hw, hh = d.active_width / 2, d.active_height / 2
    view = _box(-hw, hw, lay.front_y - 5, lay.back_y, zc - hh, zc + hh)
    assert overlap_volume(upper, view) <= 1e-3


def test_piller_agizlardan_gecer(s: Setup) -> None:
    lay, slot = s.layout, s.params.entry_slot
    upper, lower = s.asm.shape(UPPER_PART), s.asm.shape(LOWER_PART)
    o = lay.entry_opening
    assert o.x1 - o.x0 >= slot.width
    # Panel tabanı ağız tabanından alçak değil: içeri itilen pilin önünde basamak yok.
    assert o.z0 >= 0.0
    bat = s.params.batteries.d
    assert bat.diameter is not None and bat.length is not None
    dia, half = bat.diameter, bat.length / 2
    entry = _box(-half, half, lay.front_y - 5, 5, o.z0, o.z0 + dia)
    assert overlap_volume(upper, entry) <= 1e-3
    # İade: kanaldan çıkan pil panel kalınlığı boyunca eğimle inerken hiçbir yere değmez.
    mouth = ReturnLayout(s.params).mouth
    start = _box(-half, half, -0.1, 0, mouth.floor_z, mouth.ceiling_z)
    path = sweep(start, linear_poses((0, 0, 0), (0, -8, -6), 6))
    assert overlap_volume(lower, path) <= 1e-3


def test_kanca_giris_agzi_plakasini_arkadan_tutar(s: Setup) -> None:
    """Panel öne çekilince kanca parmağı `fit_clearance` sonra plakaya dayanır."""
    entry = s.case.shape("giris_agzi_govde")
    for side in ("sol", "sag"):
        clip = s.asm.shape(f"{CLIP_PART}_{side}")
        assert min_distance(clip, entry) == pytest.approx(
            s.params.tolerances.fit_clearance, abs=1e-3
        )
        pulled = clip.moved(Location((0, -1.0, 0)))
        assert overlap_volume(pulled, entry) > 20.0


def test_solda_ve_sagda_ayni_parca(s: Setup) -> None:
    """Sol ek levhası ve kanca, sağdakinin Y ekseninde 180° dönmüşüdür: tek STL iki kez basılır."""
    lay = s.layout
    for name, zc in ((SPLICE_PART, lay.seam_z), (CLIP_PART, lay.clip_z)):
        at_zero = s.asm.shape(f"{name}_sag").moved(Location((0, 0, -zc)))
        turned = Location((0, 0, zc)) * Location((0, 0, 0), (0, 180, 0)) * at_zero
        left = s.asm.shape(f"{name}_sol")
        assert overlap_volume(turned, left) == pytest.approx(left.volume, rel=1e-4)


def test_siper_seceneginde_kanal_panelden_gecer() -> None:
    params = replace(DEFAULT, return_mouth_light_block=ReturnMouthLightBlock.OPEN_HOOD)
    lower = build_assembly("on_panel", params).shape(LOWER_PART)
    mech = build_assembly("tabla_ray", params)
    for name in ("iade_kanali", "iade_kanali_tavani"):
        assert mech.shape(name).bounding_box().min.Y < -10.0
        assert overlap_volume(lower, mech.shape(name)) <= NOISE, name


def test_yazilar_kabartma_ve_aciklik_ile_vidalardan_uzak(s: Setup) -> None:
    lay, t = s.layout, s.params.texts
    assert {line.text for line in lay.texts} == {t.brand, t.accepted, t.warning, *t.credits}
    for line in lay.texts:
        panel = s.asm.shape(line.part)
        letters = lay.relief(line)
        assert letters
        # Vida başlarına en az 2 mm boşluk.
        head = s.params.fasteners.m3_head_diameter / 2
        for j in lay.joints:
            x, _, z = j.fastening.position
            for box in (letter.bounding_box() for letter in letters):
                dx = max(box.min.X - x, 0.0, x - box.max.X)
                dz = max(box.min.Z - z, 0.0, z - box.max.Z)
                assert math.hypot(dx, dz) >= head + 2.0, f"{line.text} / {j.fastening.name}"
        # Harfin tamamı panelin parçası: açıklık ya da havşa harfi kesmiyor.
        for letter in letters:
            assert overlap_volume(panel, letter) == pytest.approx(letter.volume, rel=1e-3)
        assert min(x.bounding_box().min.Y for x in letters) == pytest.approx(
            lay.front_y - s.params.front_panel.text_height
        )


def test_toplam_yukseklik_ve_genislik(s: Setup) -> None:
    lay = s.layout
    base = SkeletonLayout(s.params).base_z
    assert base < lay.bottom_z
    assert lay.top_z - base <= s.params.total_height_max
    frame = s.asm.shape("ekran_cercevesi").bounding_box()
    assert frame.max.X <= lay.half_width and frame.max.Z <= lay.top_z


@pytest.mark.parametrize("joining", list(JoiningMethod), ids=lambda j: j.name)
@pytest.mark.parametrize("name", PRINTED)
def test_desteksiz_basilir(name: str, joining: JoiningMethod) -> None:
    """Arka yüz tablada; tabla dışında aşağı bakan tek yüz somun yuvasının kısa tavanıdır."""
    params = replace(DEFAULT, joining=joining)
    part = part_spec(name).build(params)
    assert part.is_valid and len(part.solids()) == 1
    assert fits_print_bounds(part, params.print_bounds)
    for face in part.faces():
        if face.geom_type != GeomType.PLANE:
            continue
        box = face.bounding_box()
        if box.min.Z <= 1e-6 or face.normal_at().Z >= -1e-6:
            continue
        assert name in (SPLICE_PART, CLIP_PART), f"aşağı bakan yüz: {box}"
        assert min(box.size.X, box.size.Y) <= 6.6, f"uzun köprü: {box}"


def test_malzeme_listesi(s: Setup) -> None:
    bom = bill_of_materials(s.asm)
    printed = {row.name: row.count for row in bom.printed}
    assert {n: printed[n] for n in PRINTED} == {
        LOWER_PART: 1,
        UPPER_PART: 1,
        SPLICE_PART: 2,
        CLIP_PART: 2,
    }
    screws = {r.item: r.count for r in bom.purchased if r.item.startswith("M3×")}
    assert sum(screws.values()) == 18
    if s.params.joining is JoiningMethod.NUT_TRAP:
        assert screws == {"M3×12 vida (DIN 912)": 14, "M3×16 vida (DIN 912)": 4}
