"""Oluk + iade kanalı: montaj üzerinde geçiş, IR2 ışını, ışık kesme ve baskı kuralları."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import pytest
from build123d import Axis, Box, Cylinder, GeomType, Location, Part, Plane, Rot, Solid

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
    min_distance,
    overlap_volume,
    rotation_poses,
    sweep,
)
from pilmatik_cad.params import (
    DEFAULT,
    Battery,
    JoiningMethod,
    Params,
    ReturnMouthLightBlock,
    ServoType,
)
from pilmatik_cad.parts import part_spec
from pilmatik_cad.parts.chute import ChuteLayout
from pilmatik_cad.parts.chute import mount_points as chute_mount_points
from pilmatik_cad.parts.ir_sensor import IrSite, ir_sites
from pilmatik_cad.parts.return_channel import ReturnLayout
from pilmatik_cad.parts.return_channel import mount_points as return_mount_points
from pilmatik_cad.parts.tray import TrayLayout
from pilmatik_cad.references import battery_proxy
from pilmatik_cad.travel import channel_poses, chute_path, return_path, tray_slide_poses

ASSEMBLY = "tabla_ray"
TRAY, FLAP = "tabla", "giris_kapagi"
CHUTE, RETURN, LID = "oluk", "iade_kanali", "iade_kanali_tavani"
# Süpürmede kabul edilen en büyük çakışma (mm³): sayısal gürültü, gerçek çarpışma değil.
NOISE = 1.0
# Tabla devrilme açıları: ±45° ve aradaki konumlar.
TILTS = (-45.0, -30.0, -15.0, 0.0, 15.0, 30.0, 45.0)
PROBE_RADIUS = 0.5


@dataclass(frozen=True)
class Setup:
    params: Params
    asm: Assembly

    def tilt(self, deg: float) -> Location:
        """Tabla `deg` devrilmişken konumu (+: +Y ucu aşağı, hazne)."""
        pivot = TrayLayout(self.params).pivot
        axis = Axis((0, pivot[0], pivot[1]), (1, 0, 0))
        return rotation_poses(axis, -deg, -deg, 1)[0]

    def obstacles(self) -> list[Placed]:
        """Tablayla dönmeyen, esnemeyen bütün öğeler (giriş kapağı kapalı konumda dışarıda)."""
        return [
            i
            for i in self.asm.items
            if not moves_with_tray(i.name) and i.name != FLAP and i.name not in FLEXIBLE_REFERENCES
        ]


def _setup(
    joining: JoiningMethod,
    servo: ServoType,
    light: ReturnMouthLightBlock = ReturnMouthLightBlock.BRUSH_SEAL,
) -> Setup:
    params = replace(
        DEFAULT,
        joining=joining,
        tray=replace(DEFAULT.tray, servo=servo),
        return_mouth_light_block=light,
    )
    return Setup(params, build_assembly(ASSEMBLY, params))


COMBOS = [
    (JoiningMethod.HEAT_SET, ServoType.MG90S),
    (JoiningMethod.NUT_TRAP, ServoType.MG90S),
    (JoiningMethod.HEAT_SET, ServoType.MG996R),
    (JoiningMethod.NUT_TRAP, ServoType.MG996R),
]
# Üç ışık kesme seçeneği, iki birleştirme yöntemi ve iki servo tipiyle çaprazlanır.
LIGHT_COMBOS = [
    (light, *combo) for light in ReturnMouthLightBlock for combo in (COMBOS[0], COMBOS[3])
]


@pytest.fixture(scope="module", params=COMBOS, ids=lambda c: f"{c[0].name}-{c[1].name}")
def s(request: pytest.FixtureRequest) -> Setup:
    """Montaj, iki birleştirme yöntemi × iki servo tipiyle üretilir (varsayılan ışık kesme)."""
    joining, servo = request.param
    return _setup(joining, servo)


@pytest.fixture(
    scope="module", params=LIGHT_COMBOS, ids=lambda c: f"{c[0].name}-{c[1].name}-{c[2].name}"
)
def r(request: pytest.FixtureRequest) -> Setup:
    """Montaj, üç ışık kesme seçeneğiyle de üretilir."""
    light, joining, servo = request.param
    return _setup(joining, servo, light)


def _near(a: AnyShape, b: AnyShape, margin: float = 1.0) -> bool:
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


def _sweep_of(battery: Battery, poses: list[Location]) -> AnyShape:
    return sweep(battery_proxy(battery), poses)


def _radius(battery: Battery) -> float:
    if battery.box is not None:
        return battery.box.z / 2
    assert battery.diameter is not None
    return battery.diameter / 2


def _tray_at(s: Setup, deg: float) -> Placed:
    return Placed(TRAY, s.asm.shape(TRAY).moved(s.tilt(deg)), printed=True)


# --- Oluk: giriş, geçiş, IR2 ----------------------------------------------------------------


def test_oluk_girisi_tabla_arti_45_kayma_yolunun_bittigi_yere_hizali(s: Setup) -> None:
    """Tablayı terk eden her pil, oluk tabanının basamak kadar üstünde ve girişinde durur."""
    chute = s.asm.shape(CHUTE)
    step = s.params.channel.floor_drop
    for battery in DEFAULT.batteries.all():
        end = tray_slide_poses(s.params, battery, 45.0)[-1]
        proxy = battery_proxy(battery).moved(end)
        assert min_distance(proxy, chute) == pytest.approx(step, abs=0.1), battery.name
        # Pil, oluk girişinin üstünde: iki duvarın arasında, taban başlangıcı ile ucu arasında.
        box, body = proxy.bounding_box(), chute.bounding_box()
        assert body.min.X < box.min.X and box.max.X < body.max.X
        assert body.min.Y < box.center().Y < body.max.Y


@pytest.mark.parametrize("tilt", [35.0, 45.0])
def test_tabladan_kayan_butun_piller_olugun_boyunca_carpmadan_iner(s: Setup, tilt: float) -> None:
    others = [*s.obstacles(), _tray_at(s, tilt)]
    for battery in DEFAULT.batteries.all():
        swept = _sweep_of(battery, chute_path(s.params, battery, tilt))
        _assert_clear(swept, others, f"{battery.name} @ {tilt}°")


def _site(s: Setup) -> IrSite:
    return next(x for x in ir_sites(s.params) if x.name == "ir2")


def _beam(s: Setup) -> tuple[AnyShape, float]:
    """IR2 algılama çizgisi: iki LED ekseninin ortasında, sol duvarın iç yüzünden karşı duvarın
    iç yüzüne."""
    site = _site(s)
    x1 = ChuteLayout(s.params).widths.inner_half - 0.5
    x0 = -x1
    length = x1 - x0
    probe = Rot(Y=90) * Cylinder(PROBE_RADIUS, length)
    return probe.moved(Location(((x0 + x1) / 2, *site.center))), length


def test_ir2_modulu_sol_duvarin_deliklerinde_mercek_duvarin_icinde(s: Setup) -> None:
    site, chute = _site(s), s.asm.shape(CHUTE)
    module = s.asm.shape("ir2_modul")
    widths = ChuteLayout(s.params).widths
    inner = widths.inner_half
    assert overlap_volume(module, chute) <= NOISE
    # LED'ler kendi deliğinde: yuvanın payı kadar uzak, duvara bitişik.
    assert min_distance(module, chute) == pytest.approx(0, abs=0.2 + 1e-6)
    lens = module.bounding_box().max.X
    assert lens == pytest.approx(site.lens_x(s.params), abs=1e-3)
    # Mercek duvar deliğinin içinde, iç yüzden en az `lens_recess` geride.
    assert -widths.outer_half < lens <= -inner - s.params.ir.lens_recess + 1e-6
    # İki LED kayma yönünde dizili, ikisi de tabandan aynı yükseklikte.
    (y0, z0), (y1, z1) = site.led_centers(s.params)
    frame = ChuteLayout(s.params).frame
    n = frame.normal
    h0 = (y0 - frame.start[0]) * n[0] + (z0 - frame.start[1]) * n[1]
    h1 = (y1 - frame.start[0]) * n[0] + (z1 - frame.start[1]) * n[1]
    assert h0 == pytest.approx(s.params.chute.ir2_beam_height, abs=1e-6)
    assert h1 == pytest.approx(h0, abs=1e-6)


def test_ir2_algilama_cizgisi_olugun_icinden_gecer(s: Setup) -> None:
    probe, length = _beam(s)
    chute = s.asm.shape(CHUTE)
    inner = ChuteLayout(s.params).widths.inner_half
    # Çizgi iki duvarın arasında, tek bir engele değmeden geçer.
    assert length == pytest.approx(2 * inner - 1.0, abs=1e-6)
    box = probe.bounding_box()
    assert box.min.X > -inner - 6.0 and box.max.X < inner + 6.0
    assert overlap_volume(probe, chute) <= NOISE
    for item in s.obstacles():
        if _near(probe, item.shape, 0.0):
            assert overlap_volume(probe, item.shape) <= NOISE, item.name
    # Çizgi oluğun içinden geçer: tabanın hemen üstünde, duvarların arasında.
    floor_gap = min_distance(probe, chute)
    assert 0 < floor_gap <= s.params.chute.ir2_beam_height


def test_isik_yuksekligi_ve_olugun_genisligi_aaa_icin_kesin_kesmeyi_saglar(s: Setup) -> None:
    c, aaa, d = s.params.chute, DEFAULT.batteries.aaa, DEFAULT.batteries.d
    assert aaa.diameter is not None and aaa.length is not None and d.length is not None
    # Işın, yatay yatan AAA'nın çapından (payla) alçakta ve cebin tabandan payı var.
    assert c.ir2_beam_height + PROBE_RADIUS < aaa.diameter
    assert c.ir2_beam_height - (s.params.ir.led_diameter + 0.2) / 2 >= s.params.tray.web_min
    # Oluk D pilin boyunu alır ama dardır: AAA oluk içinde her yönde döner ama kanaldan çıkamaz.
    inner = 2 * ChuteLayout(s.params).widths.inner_half
    assert d.length <= inner <= d.length + 2 * s.params.channel.side_clearance + 1e-6
    assert aaa.length < inner


def test_d_ve_aaa_oluk_boyunca_suprulunce_cakisma_yok_ve_isini_keser(s: Setup) -> None:
    probe, _ = _beam(s)
    others = s.obstacles()
    for battery in (DEFAULT.batteries.aaa, DEFAULT.batteries.d):
        swept = _sweep_of(battery, chute_path(s.params, battery))
        _assert_clear(swept, [*others, _tray_at(s, 45.0)], battery.name)
        assert overlap_volume(probe, swept) > 0, f"{battery.name} ışını kesmiyor"


def test_her_pil_tipi_isini_keser(s: Setup) -> None:
    probe, _ = _beam(s)
    for battery in DEFAULT.batteries.all():
        swept = _sweep_of(battery, chute_path(s.params, battery))
        assert overlap_volume(probe, swept) > 0, f"{battery.name} ışını kesmiyor"


@pytest.mark.parametrize(
    ("x_offset", "yaw"), [(-9.0, 0.0), (9.0, 0.0), (0.0, 45.0), (0.0, 90.0), (-9.0, -45.0)]
)
def test_aaa_olukta_hangi_konumda_ve_yonde_olursa_olsun_isini_keser(
    s: Setup, x_offset: float, yaw: float
) -> None:
    probe, _ = _beam(s)
    aaa = DEFAULT.batteries.aaa
    lay = ChuteLayout(s.params)
    poses = channel_poses(
        lay.frame, aaa, 0.0, s.params.chute.length, x_offset=x_offset, yaw_deg=yaw, max_step=3.0
    )
    swept = _sweep_of(aaa, poses)
    _assert_clear(swept, s.obstacles(), f"AAA x={x_offset} yaw={yaw}")
    assert overlap_volume(probe, swept) > 0


def test_oluk_cikisi_hazne_arayuzu_taban_ucunda(s: Setup) -> None:
    lay = ChuteLayout(s.params)
    out = lay.outlet
    chute = s.asm.shape(CHUTE)
    marker = Box(1.0, 1.0, 1.0).moved(Location((0.0, out.center[1], out.center[2])))
    assert min_distance(marker, chute) == pytest.approx(0, abs=0.9)
    assert out.inner_width == pytest.approx(2 * lay.widths.inner_half)
    # Kayma yönü aşağı ve hazne (+Y) tarafına.
    assert out.direction[0] > 0 > out.direction[1]
    assert out.center[1] == pytest.approx(chute.bounding_box().max.Y, abs=out.wall_height)


# --- İade kanalı ve iade ağzı ----------------------------------------------------------------


def test_iade_kanali_girisi_tabla_eksi_45_kayma_yolunun_bittigi_yere_hizali(s: Setup) -> None:
    body = s.asm.shape(RETURN)
    step = s.params.channel.floor_drop
    for battery in DEFAULT.batteries.all():
        end = tray_slide_poses(s.params, battery, -45.0)[-1]
        proxy = battery_proxy(battery).moved(end)
        assert min_distance(proxy, body) == pytest.approx(step, abs=0.1), battery.name


@pytest.mark.parametrize("tilt", [-35.0, -45.0])
def test_iade_kanalinda_d_pil_ve_9v_ve_dusuk_piller_ucuna_dek_gecer(r: Setup, tilt: float) -> None:
    others = [*r.obstacles(), _tray_at(r, tilt)]
    for battery in DEFAULT.batteries.all():
        swept = _sweep_of(battery, return_path(r.params, battery, tilt))
        _assert_clear(swept, others, f"{battery.name} ({r.params.return_mouth_light_block.name})")


def test_iade_kanali_ve_tavani_sert_kapak_icermez_kesit_bostur(r: Setup) -> None:
    """Tünelin her yerinde tam kesiti kaplayan dilimler basılan parçalara değmez: sert kapak yok.
    Yalnızca esneyen malzeme (fırça kılı, keçe perde) kesiti kaplar."""
    lay = ReturnLayout(r.params)
    rc = r.params.return_channel
    inner, height = lay.widths.inner_half, lay.clear_height
    printed = [i for i in r.asm.printed() if i.name in (RETURN, LID)]
    u = rc.lid_start
    while u <= lay.u_floor_end:
        center = lay.frame.point(u, height / 2)
        slab = Box(2 * inner - 0.2, 0.5, height - 0.2).moved(Location((0.0, *center)))
        slab = slab.rotate(Axis((0, center[0], center[1]), (1, 0, 0)), -lay.frame.angle_deg)
        for item in printed:
            assert overlap_volume(slab, item.shape) <= NOISE, f"u={u:.0f}: {item.name}"
        u += 10.0


def test_isik_kesme_secenegi_kesiti_kapatir_ya_da_siper_olur(r: Setup) -> None:
    lay = ReturnLayout(r.params)
    light = r.params.return_mouth_light_block
    lid, body = r.asm.shape(LID), r.asm.shape(RETURN)
    flexible = [i for i in r.asm.references() if i.name in FLEXIBLE_REFERENCES]
    inner, height = lay.widths.inner_half, lay.clear_height
    if light is ReturnMouthLightBlock.OPEN_HOOD:
        assert flexible == []
        hood = r.params.return_channel.hood_overhang
        assert hood > 0
        for shape in (body, lid):
            assert shape.bounding_box().min.Y == pytest.approx(-hood, abs=1e-6)
        # Siper ağzın üstünü örter: tavan ağız düzleminin dışına uzar, taban ağızda biter.
        assert body.bounding_box().min.Y < lay.params.return_channel.mouth_y
        return
    assert len(flexible) == 1
    ref = flexible[0].shape
    box = ref.bounding_box()
    # Esneyen malzeme iki duvar arasını tam kapatır ve yan/üst yuvasına girer.
    assert box.min.X <= -inner and box.max.X >= inner
    assert overlap_volume(ref, body) <= NOISE and overlap_volume(ref, lid) <= NOISE
    if light is ReturnMouthLightBlock.BRUSH_SEAL:
        assert flexible[0].name == "iade_firca_conta"
        assert min_distance(ref, lid) == pytest.approx(0, abs=1e-6)  # tutucu tavan yuvasında
        # Kıllar tabana `brush_floor_gap` kala biter: tabandan dik çıkan ince çubuk o yüksekliği
        # aşınca kıllara değer.
        gap = r.params.light_block.brush_floor_gap
        origin = lay.frame.point(lay.u_station, 0.0)
        plane = Plane(origin=(0.0, *origin), z_dir=(0.0, *lay.frame.normal))
        under = Part([Solid.make_cylinder(PROBE_RADIUS, gap - 0.1, plane)])
        over = Part([Solid.make_cylinder(PROBE_RADIUS, gap + 0.1, plane)])
        assert overlap_volume(under, ref) == 0.0
        assert overlap_volume(over, ref) > 0
    else:
        assert flexible[0].name == "iade_kece_perde"
        assert min_distance(ref, lid) == pytest.approx(0, abs=1e-6)
        assert min_distance(ref, body) == pytest.approx(0, abs=1e-6)
    # Kanalın ekseni boyunca ağızdan giren düz bir ışık çizgisi malzemeye çarpar.
    direction = lay.frame.direction
    length = lay.u_floor_end - r.params.return_channel.lid_start
    for fraction in (0.25, 0.75):  # keçenin yarığı orta yükseklikte
        origin = lay.frame.point(lay.u_floor_end, fraction * height)
        plane = Plane(origin=(0.0, *origin), z_dir=(0.0, -direction[0], -direction[1]))
        ray = Part([Solid.make_cylinder(PROBE_RADIUS, length, plane)])
        assert overlap_volume(ray, ref) > 0, f"{fraction} yüksekliğinde ışık geçiyor"


def test_iade_agzi_arayuzu_on_panel_icin_acikligi_verir(r: Setup) -> None:
    lay = ReturnLayout(r.params)
    mouth = lay.mouth
    d, nine = DEFAULT.batteries.d, DEFAULT.batteries.nine_volt
    assert d.diameter is not None and d.length is not None and nine.box is not None
    # Ön yüzde (ağız düzlemi), D pilin çapına ve boyuna yetecek açıklık.
    assert mouth.y == r.params.return_channel.mouth_y
    assert mouth.width >= d.length
    assert mouth.height >= d.diameter
    assert mouth.width >= nine.box.x and mouth.height >= nine.box.y
    body = r.asm.shape(RETURN)
    floor_marker = Box(1.0, 1.0, 1.0).moved(Location((0.0, mouth.y, mouth.floor_z)))
    assert min_distance(floor_marker, body) == pytest.approx(0, abs=0.9)
    if r.params.return_mouth_light_block is not ReturnMouthLightBlock.OPEN_HOOD:
        assert body.bounding_box().min.Y == pytest.approx(mouth.y, abs=1e-6)


def test_tavan_duvar_tepelerine_oturur_ve_vidasi_baglantiya_ulasir(r: Setup) -> None:
    body, lid = r.asm.shape(RETURN), r.asm.shape(LID)
    assert overlap_volume(body, lid) <= NOISE
    assert min_distance(body, lid) == pytest.approx(0, abs=1e-6)
    kind = "m3_heat_set_" if r.params.joining is JoiningMethod.HEAT_SET else "m3_somun_"
    lid_refs = [p for p in r.asm.references() if p.name.startswith(f"{kind}iade_tavan_")]
    assert len(lid_refs) == 4
    for ref in lid_refs:
        assert overlap_volume(ref.shape, body) <= NOISE
        assert overlap_volume(ref.shape, lid) <= NOISE
        assert min_distance(ref.shape, body) == pytest.approx(0, abs=1e-6)
    # Vida deliği tavandan duvara kadar boş: tavanda geçiş deliği var.
    hole = lid_refs[0].shape.bounding_box().center()
    probe = Box(0.6, 0.6, 400.0).moved(Location((hole.X, hole.Y, hole.Z)))
    assert overlap_volume(probe, lid) < lid.volume


# --- Tabla boşluğu, çakışma, iskelet bağlantısı ------------------------------------------------


def test_oluk_ve_iade_kanali_tabladan_her_konumda_en_az_5mm_uzak(s: Setup) -> None:
    gap = s.params.tray.wall_gap_min
    for name in (CHUTE, RETURN, LID):
        shape = s.asm.shape(name)
        for deg in TILTS:
            tray = s.asm.shape(TRAY).moved(s.tilt(deg))
            if _near(tray, shape, gap + 1.0):
                assert min_distance(tray, shape) >= gap - 1e-6, f"{name} @ {deg}°"


def test_oluk_ve_iade_kanali_diger_basilan_parcalara_ve_referanslara_carpmaz(r: Setup) -> None:
    mine = {CHUTE, RETURN, LID}
    for item in r.asm.printed():
        if item.name not in mine:
            continue
        for other in r.asm.items:
            if other.name == item.name or (other.name in mine and other.printed):
                continue
            if not _near(item.shape, other.shape, 0.0):
                continue
            assert overlap_volume(item.shape, other.shape) <= NOISE, f"{item.name} / {other.name}"
    printed = [i for i in r.asm.printed() if i.name in mine]
    for i, a in enumerate(printed):
        for b in printed[i + 1 :]:
            assert overlap_volume(a.shape, b.shape) <= NOISE, f"{a.name} / {b.name}"


def _inserts(asm: Assembly, prefix: str) -> list[Placed]:
    return [
        p
        for p in asm.references()
        if p.name.startswith(("m3_heat_set_", "m3_somun_")) and prefix in p.name
    ]


@pytest.mark.parametrize(
    ("name", "points", "prefix"),
    [
        (CHUTE, chute_mount_points, "oluk_"),
        (RETURN, return_mount_points, "iade_kanali_"),
    ],
)
def test_iskelet_baglanti_noktalari_duvarin_dis_yuzunde_ve_cebi_var(
    s: Setup, name: str, points: object, prefix: str
) -> None:
    assert callable(points)
    body = s.asm.shape(name)
    outer = ChuteLayout(s.params).widths.outer_half
    mounts = points(s.params)
    assert len(mounts) == 4
    assert {m.position[0] > 0 for m in mounts} == {True, False}
    inserts = {p.name: p for p in _inserts(s.asm, prefix)}
    for m in mounts:
        assert abs(m.position[0]) == pytest.approx(outer, abs=1e-6)
        reference = next(v for k, v in inserts.items() if k.endswith(m.name))
        assert overlap_volume(reference.shape, body) <= NOISE
        assert min_distance(reference.shape, body) == pytest.approx(0, abs=1e-6)
        # Karşı parçanın vidası dış yüzden girer: dış yüzden içeri vida yolu boş.
        plane = Plane(origin=m.position, z_dir=m.axis_into)
        screw = Part([Solid.make_cylinder(s.params.fasteners.m3 / 2, 5.0, plane)])
        assert overlap_volume(screw, body) <= NOISE


def test_kanal_duvari_heat_set_cebine_yeter(s: Setup) -> None:
    w = ChuteLayout(s.params).widths
    pocket = s.params.fasteners.m3_heat_set_length + s.params.entry_module.heat_set_depth_extra
    assert w.wall_thickness >= pocket + s.params.channel.wall_skin


def test_kanal_duvari_yetmezse_sessiz_kalmaz() -> None:
    params = replace(DEFAULT, channel=replace(DEFAULT.channel, side_clearance=6.0))
    with pytest.raises(ValueError, match="kanal duvarı"):
        ChuteLayout(params).widths  # noqa: B018


# --- Baskı ----------------------------------------------------------------------------------


@pytest.mark.parametrize("light", list(ReturnMouthLightBlock), ids=lambda m: m.name)
@pytest.mark.parametrize("method", list(JoiningMethod), ids=lambda m: m.name)
@pytest.mark.parametrize("servo", list(ServoType), ids=lambda t: t.name)
@pytest.mark.parametrize("name", [CHUTE, RETURN, LID])
def test_parca_baskiya_sigar_ve_destek_gerektiren_duz_yuz_icermez(
    name: str, servo: ServoType, method: JoiningMethod, light: ReturnMouthLightBlock
) -> None:
    """Aşağı bakan düzlemsel yüzler ya sarkma ≤ 45° ya da kısa köprü olmalı."""
    params = replace(
        DEFAULT,
        joining=method,
        tray=replace(DEFAULT.tray, servo=servo),
        return_mouth_light_block=light,
    )
    part: Part = part_spec(name).build(params)
    assert fits_print_bounds(part, params.print_bounds)
    assert len(part.solids()) == 1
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
