"""Elektronik tablası (#26): montaj üzerinde yerleşim, çakışma, boşluk, kablo yolları, baskı.

Kurallar iki temsilî kombinasyonla sınanır (heat-set + MG90S, somun yuvası + MG996R): biri en
küçük servo ve heat-set, öbürü en büyük servo ve somun yuvası; ara kombinasyonlar bu ikisinin
arasında kalır. Pi 5 STEP yükleyicisi kombinasyondan bağımsızdır.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from build123d import Box, Location, Part

from pilmatik_cad.assembly import Assembly, Placed, build_assembly
from pilmatik_cad.fasteners import cylinder
from pilmatik_cad.geometry import AnyShape, fits_print_bounds, min_distance, overlap_volume
from pilmatik_cad.params import DEFAULT, JoiningMethod, Material, Params, ServoType
from pilmatik_cad.parts import part_spec
from pilmatik_cad.parts.dome import DomeLayout
from pilmatik_cad.parts.electronics import ELECTRONICS_PART, ElectronicsLayout
from pilmatik_cad.parts.skeleton import SKELETON_PARTS, SkeletonLayout
from pilmatik_cad.references import pi5_model, pi5_proxy

ASSEMBLY = "kasa_ic"
# Kabul edilen en büyük çakışma (mm³): sayısal gürültü, gerçek çarpışma değil.
NOISE = 1.0
# Desteksiz baskıda köprü sayılan en büyük açıklık (mm); daha geniş yatay tavan olmaz.
MAX_BRIDGE = 8.0
# Yukarı bakmayan düzlemsel yüzde 45° kuralı: yüz normalinin z bileşeni bu değerin altına inmez.
MIN_NORMAL_Z = -math.cos(math.radians(45.0))
# Servo kornası vekili deliksiz çizildiğinden korna vidalarıyla çakışır (önceki işten).
KNOWN_OVERLAPS = {
    frozenset({"servo_korna", "m3_vida_tabla_korna_1"}),
    frozenset({"servo_korna", "m3_vida_tabla_korna_2"}),
}

COMBOS = [
    (JoiningMethod.HEAT_SET, ServoType.MG90S),
    (JoiningMethod.NUT_TRAP, ServoType.MG996R),
]


@dataclass(frozen=True)
class Setup:
    params: Params
    asm: Assembly
    lay: ElectronicsLayout

    def shape(self, name: str) -> Part:
        return self.asm.shape(name)

    @property
    def tray(self) -> Part:
        return self.shape(ELECTRONICS_PART)

    def new_items(self) -> list[Placed]:
        """Bu işin eklediği öğeler: tabla, kartlar, aralayıcılar, kablolar ve bunların vidaları."""
        prefixes = (
            ELECTRONICS_PART,
            "pi5",
            "active_cooler",
            "pi_aralayici_",
            "m2_5_vida_",
            "klemens_karti",
            "idc_",
            "sigorta_yuvasi",
            "servo_kapasitoru",
            "kamera_kablosu_pi",
        )
        names = {
            i.name
            for i in self.asm.items
            if i.name.startswith(prefixes)
            or i.name.endswith(tuple(f.name for f in self.lay.breakout_fastenings))
            or i.name.startswith("m3_vida_elektronik_")
        }
        return [i for i in self.asm.items if i.name in names]


def _params(joining: JoiningMethod, servo: ServoType) -> Params:
    return replace(DEFAULT, joining=joining, tray=replace(DEFAULT.tray, servo=servo))


@pytest.fixture(scope="module", params=COMBOS, ids=lambda c: f"{c[0].name}-{c[1].name}")
def s(request: pytest.FixtureRequest) -> Setup:
    params = _params(*request.param)
    return Setup(params, build_assembly(ASSEMBLY, params), ElectronicsLayout(params))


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


# --- Pi 5 ---------------------------------------------------------------------------------------


def test_pi5_montajda_ve_delikleri_58x49_mm_cap_2_7(s: Setup) -> None:
    pi = s.params.pi5
    holes = s.lay.pi_holes()
    xs = sorted({round(x, 6) for x, _ in holes})
    zs = sorted({round(z, 6) for _, z in holes})
    assert len(holes) == 4
    assert xs[1] - xs[0] == pytest.approx(58.0)
    assert zs[1] - zs[0] == pytest.approx(49.0)
    assert pi.hole_diameter == pytest.approx(2.7)
    board = s.shape("pi5")
    for x, z in holes:
        y0 = s.lay.board_bottom_y - 1.0
        # Ø2.6 mil delikten geçer; Ø3.4 değmeden geçemez: delik Ø2.7.
        thin = cylinder((x, y0, z), (0.0, 1.0, 0.0), 1.3, 6.0)
        thick = cylinder((x, y0, z), (0.0, 1.0, 0.0), 1.7, 6.0)
        assert overlap_volume(board, thin) <= NOISE
        assert overlap_volume(board, thick) > NOISE
    # M2.5 vidalar delikten geçer, Pi'ye çarpmaz.
    for k in range(1, 5):
        assert overlap_volume(board, s.shape(f"m2_5_vida_pi_{k}")) <= NOISE


def test_pi5_m2_5_aralayicilara_oturur_aralayicilar_tablada_yuvalidir(s: Setup) -> None:
    board, tray = s.shape("pi5"), s.tray
    for k in range(1, 5):
        spacer = s.shape(f"pi_aralayici_{k}")
        assert min_distance(spacer, board) == pytest.approx(0.0, abs=1e-3)
        assert overlap_volume(spacer, board) <= NOISE
        # Aralayıcının alt ucu levhadaki altıgen yuvadadır: levhaya değer, içine girmez.
        assert min_distance(spacer, tray) <= 0.5
        assert overlap_volume(spacer, tray) <= NOISE
        # Levha vidası aralayıcının ortasından geçer.
        screw = s.shape(f"m2_5_vida_tabla_{k}")
        assert overlap_volume(screw, tray) <= NOISE
        assert min_distance(screw, spacer) <= 0.5


def test_pi5_icin_step_yoksa_vekil_varsa_step_yuklenir(tmp_path: Path) -> None:
    pi = DEFAULT.pi5
    proxy = pi5_proxy(pi)
    # Dosya yok: vekil modele dönülür.
    missing = pi5_model(pi, tmp_path / "yok.step")
    assert missing.bounding_box().size.X == pytest.approx(proxy.bounding_box().size.X)
    # Dosya var: o STEP yüklenir (vekilden farklı ölçülü bir kutu).
    step = tmp_path / "pi.step"
    from build123d import export_step

    export_step(Part(Box(30.0, 20.0, 5.0)), str(step))
    loaded = pi5_model(pi, step)
    size = loaded.bounding_box().size
    assert (size.X, size.Y, size.Z) == pytest.approx((30.0, 20.0, 5.0))
    # Varsayılan yol (gitignore'lu `vendor/`) yoksa montaj vekille kurulur.
    default = pi5_model(pi)
    assert default.volume > 0.0


# --- Çakışma ------------------------------------------------------------------------------------


def test_tabla_ve_kartlar_hicbir_oge_ile_cakismaz(s: Setup) -> None:
    new = s.new_items()
    assert {i.name for i in new} >= {ELECTRONICS_PART, "pi5", "active_cooler", "klemens_karti"}
    for a in new:
        for b in s.asm.items:
            if a.name == b.name or frozenset({a.name, b.name}) in KNOWN_OVERLAPS:
                continue
            if _near(a.shape, b.shape):
                assert overlap_volume(a.shape, b.shape) <= NOISE, f"{a.name} / {b.name}"


def test_tabla_oluk_duvarlarinin_ucundan_pencereyle_kacar(s: Setup) -> None:
    chute = s.shape("oluk")
    assert s.lay.chute_notches  # oluk iskeletin arka kenarını aşıyor: iki pencere
    assert overlap_volume(s.tray, chute) <= NOISE
    assert min_distance(s.tray, chute) >= 0.0


# --- 40 pin kenarı ve IDC yolu ------------------------------------------------------------------


def test_40_pin_kenarinda_en_az_2_cm_bosluk_yalniz_idc_serit_gecer(s: Setup) -> None:
    pi = s.params.pi5
    gap = s.lay.reserved_volumes()["gpio_kenari_boslugu"]
    free_height = gap.bounding_box().size.Z
    assert free_height >= pi.gpio_edge_clearance - 1e-6 >= 20.0 - 1e-6
    ribbon_parts = {"idc_serit_kablo", "idc_soket_pi", "idc_soket_klemens"}
    for item in s.asm.items:
        if item.name in ribbon_parts or item.name == ELECTRONICS_PART:
            continue
        if _near(gap, item.shape):
            assert overlap_volume(gap, item.shape) <= NOISE, f"40 pin boşluğu: {item.name}"
    # Klemens kartı Pi'nin 40 pin kenarından en az 2 cm uzakta.
    assert min_distance(s.shape("pi5"), s.shape("klemens_karti")) >= pi.gpio_edge_clearance - 1e-3


def test_idc_serit_dis_yonde_iner_cooler_ve_fpc_kablolarina_degmez(s: Setup) -> None:
    ribbon = s.shape("idc_serit_kablo")
    pi_bottom = s.lay.pi_bottom_z
    box = ribbon.bounding_box()
    # Şerit Pi'nin 40 pin kenarından aşağı, kartın dışına çıkar ve klemens kartına varır.
    assert box.max.Z > pi_bottom - s.params.electronics.idc_socket_depth
    assert box.min.Z < pi_bottom
    assert box.min.Z >= s.lay.breakout_top_z - s.params.breakout.height
    # Active Cooler hacmi (gövde ve hava girişi), CSI ve DSI kablo yolları kesişmez.
    cooler = s.shape("active_cooler")
    csi = s.shape("kamera_kablosu_pi")
    reserved = s.lay.reserved_volumes()
    assert overlap_volume(ribbon, cooler) <= NOISE
    assert overlap_volume(ribbon, reserved["active_cooler_girisi"]) <= NOISE
    assert overlap_volume(ribbon, reserved["dsi_kablo_cikisi"]) <= NOISE
    assert overlap_volume(ribbon, csi) <= NOISE
    assert min_distance(ribbon, cooler) > 0.0
    assert min_distance(ribbon, csi) >= 10.0
    assert min_distance(ribbon, reserved["dsi_kablo_cikisi"]) >= 10.0
    # Şerit ucu soketlerin içinde biter ve soketlerle çakışmaz.
    for name in ("idc_soket_pi", "idc_soket_klemens"):
        assert min_distance(ribbon, s.shape(name)) <= 0.5
    # Şerit boyu satın alınan kabloyu aşmaz; artan boy katlanır.
    assert s.lay.idc_path.length <= s.params.electronics.idc_cable_length


def test_active_cooler_hava_girisi_acik_ve_dsi_cikisi_arayuz_olarak_verilir(s: Setup) -> None:
    reserved = s.lay.reserved_volumes()
    for name in ("active_cooler_girisi", "dsi_kablo_cikisi"):
        for item in s.asm.items:
            if item.name in {"active_cooler", "pi5"} or _near(reserved[name], item.shape) is False:
                continue
            assert overlap_volume(reserved[name], item.shape) <= NOISE, f"{name}: {item.name}"
    exit_ = s.lay.dsi_exit
    assert exit_.direction == (0.0, 0.0, 1.0)
    assert exit_.free_stub == pytest.approx(s.params.electronics.dsi_stub_length)
    # Çıkış noktası Pi'nin DSI konnektörünün ağzında: kartın bağlantı kenarı, DSI X'inde.
    assert exit_.position[0] == pytest.approx(s.lay.pi_x0 + s.params.pi5.dsi_u)
    assert exit_.position[2] == pytest.approx(s.lay.pi_top_z)
    board = s.shape("pi5").bounding_box()
    assert board.min.X < exit_.position[0] < board.max.X


# --- Kamera kablosu: kubbe çıkışından Pi CSI'ya -------------------------------------------------


def test_kamera_kablosu_kubbe_cikisindan_pi_csi_ya_keskin_donus_olmadan_300_mm_icinde(
    s: Setup,
) -> None:
    cam = s.params.camera
    dome = DomeLayout(s.params)
    path = s.lay.csi_path
    # Yol kubbe çıkışında başlar, Pi CSI ağzında biter.
    assert path.start == pytest.approx(dome.cable_path.end)
    mouth = s.lay.csi_exit
    assert path.end[0] == pytest.approx(mouth.position[1])
    assert path.end[1] == pytest.approx(mouth.position[2])
    assert mouth.position[0] == pytest.approx(dome.cable_exit.position[0])
    assert mouth.direction == (0.0, 0.0, -1.0)
    # Keskin katlanma yok: örneklenen eğrinin her noktasında yarıçap >= minimum.
    pts = path.points()
    for a, b, c in zip(pts, pts[1:], pts[2:], strict=False):
        area2 = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
        if area2 < 1e-9:
            continue
        radius = math.dist(a, b) * math.dist(b, c) * math.dist(a, c) / (2 * area2)
        assert radius >= cam.min_bend_radius - 1e-6, radius
    assert path.min_radius >= cam.min_bend_radius
    # Toplam boy (kubbe içi + dış yol + iki konnektöre giren boy) 300 mm kabloya sığar.
    assert s.lay.camera_cable_length <= cam.cable_length
    assert s.lay.camera_cable_length == pytest.approx(
        dome.cable_path.length + path.length + 2 * cam.connector_insertion
    )


def test_kamera_kablosunun_pi_bolumu_levhaya_iskelete_ve_kartlara_degmez(s: Setup) -> None:
    cable = s.shape("kamera_kablosu_pi")
    assert len(cable.solids()) == 1
    for item in s.asm.items:
        if item.name == "kamera_kablosu_pi":
            continue
        if _near(cable, item.shape):
            assert overlap_volume(cable, item.shape) <= NOISE, f"kablo / {item.name}"
    # Kablo levhanın üstünden geçer: levhanın en üst kenarından yüksekte.
    assert cable.bounding_box().min.Z <= s.lay.pi_top_z + 1e-6
    assert min_distance(cable, s.tray) >= 0.0
    # Kablo iskelet çerçevelerinin arasından, dışarı çıkmadan geçer.
    frames = [i.shape for i in s.asm.printed() if i.part in SKELETON_PARTS]
    left = min(f.bounding_box().min.X for f in frames)
    right = max(f.bounding_box().max.X for f in frames)
    box = cable.bounding_box()
    assert left < box.min.X and box.max.X < right


# --- Klemens kartı, sigorta yuvası, kapasitör, DC jak -------------------------------------------


def test_klemens_karti_tasiyicilara_oturur_vidalarla_baglanir(s: Setup) -> None:
    board, tray = s.shape("klemens_karti"), s.tray
    assert len(s.lay.breakout_fastenings) == 4
    assert min_distance(board, tray) == pytest.approx(0.0, abs=1e-3)
    assert overlap_volume(board, tray) <= NOISE
    for f in s.lay.breakout_fastenings:
        screw = s.shape(f"m3_vida_{f.name}")
        assert overlap_volume(screw, board) <= NOISE
        assert min_distance(screw, board) <= 0.5
        assert min_distance(screw, tray) <= 0.5
        # Vida levhadaki heat-set / somun cebine girer.
        pocket = next(
            i for i in s.asm.items if i.name.endswith(f.name) and not i.name.startswith("m3_vida_")
        )
        assert pocket.hardware is not None and pocket.hardware.host == ELECTRONICS_PART


def test_5v_dc_jak_sigorta_yuvasi_ve_servo_kapasitoru_icin_yer_var(s: Setup) -> None:
    tray_box = s.tray.bounding_box()
    for name in ("sigorta_yuvasi", "servo_kapasitoru"):
        part = s.shape(name)
        box = part.bounding_box()
        assert tray_box.min.X <= box.min.X and box.max.X <= tray_box.max.X
        assert tray_box.min.Z <= box.min.Z and box.max.Z <= tray_box.max.Z
        # Eyere oturur: değer, içine girmez.
        assert min_distance(part, s.tray) <= 0.5
        assert overlap_volume(part, s.tray) <= NOISE
        # Kartlardan en az 3 mm uzakta.
        for other in ("pi5", "klemens_karti", "idc_serit_kablo"):
            assert min_distance(part, s.shape(other)) >= 3.0, f"{name} / {other}"
    # Kablo bağı yarıkları levhayı baştan başa geçer: bileşenin iki yanında açık geçit.
    fuse, cap = s.lay.saddle("sigorta_yuvasi"), s.lay.saddle("servo_kapasitoru")
    for saddle in (fuse, cap):
        for sign in (-1.0, 1.0):
            e = s.params.electronics
            zc = saddle.z + sign * (saddle.width / 2 + e.tie_slot_offset + e.saddle_wall)
            probe = Part(
                Box(1.0, s.params.electronics.plate_thickness, 1.0).moved(
                    Location((saddle.x, s.lay.y_back + e.plate_thickness / 2, zc))
                )
            )
            assert overlap_volume(probe, s.tray) <= NOISE
    # DC jak arayüzü (#28/#29): kablo sigorta yuvasının ucuna +X'ten gelir.
    lead = s.lay.dc_jack_lead
    fuse_box = s.shape("sigorta_yuvasi").bounding_box()
    assert lead.direction == (1.0, 0.0, 0.0)
    assert lead.position[0] == pytest.approx(fuse_box.max.X)
    assert fuse_box.min.Z <= lead.position[2] <= fuse_box.max.Z


# --- İskelete bağlantı ve kasa boyutu -----------------------------------------------------------


def test_tabla_iskeletin_arka_kenarina_m3_ile_baglanir_kasayi_buyutmez(s: Setup) -> None:
    sk = SkeletonLayout(s.params)
    tray_box = s.tray.bounding_box()
    frames = [i for i in s.asm.printed() if i.part in SKELETON_PARTS]
    assert min(min_distance(s.tray, f.shape) for f in frames) == pytest.approx(0.0, abs=1e-3)
    assert tray_box.min.Y == pytest.approx(sk.rear_y)
    # Yükseklik ve genişlik arka bölümde kalır: iskeletin arka bölümünün X ve Z aralığı.
    assert tray_box.min.X >= -sk.outer_x - 1e-6 and tray_box.max.X <= sk.outer_x + 1e-6
    assert tray_box.min.Z >= sk.rear_bottom_z - 1e-6
    assert tray_box.max.Z <= sk.rear_top_z + 1e-6
    # Tüm iskelet vida noktaları için tablada delik, iskelette cep ve vida var.
    screws = {i.name: i for i in s.asm.references() if i.name.startswith("m3_vida_elektronik_")}
    assert len(screws) == len(s.lay.mounts) == 4
    for host, f in s.lay.mounts:
        screw = screws[f"m3_vida_{f.name}"]
        assert overlap_volume(screw.shape, s.tray) <= NOISE
        assert min_distance(screw.shape, s.tray) <= 0.5
        frame = next(i for i in s.asm.printed() if i.part == host)
        assert min_distance(screw.shape, frame.shape) <= 0.5


def test_kartlar_levhanin_onunde_kasa_derinligi_bagimsiz_degerlendirilir(s: Setup) -> None:
    """Kartların en uzak noktası (Active Cooler girişinin önü) ve kablo bükümü: kova hacminin
    (`kova`) içinde kalır, yani kasa arka yüzü iskeletin arkasındaki kova hacmini aşmaz."""
    bucket = SkeletonLayout(s.params).bucket_reserve().bounding_box()
    deepest = max(
        i.shape.bounding_box().max.Y for i in s.new_items() if i.name != "kamera_kablosu_pi"
    )
    reserved = max(v.bounding_box().max.Y for v in s.lay.reserved_volumes().values())
    assert max(deepest, reserved) <= bucket.max.Y


# --- Havalandırma, malzeme, baskı ---------------------------------------------------------------


def test_alt_giris_havalandirma_yariklari_levhayi_gecer_ve_alanı_yeterli(s: Setup) -> None:
    e = s.params.electronics
    assert s.lay.vent_area >= e.vent_area_min
    tray_box = s.tray.bounding_box()
    mid = (tray_box.min.Z + tray_box.max.Z) / 2
    for x0, x1, z0, z1 in s.lay.vent_slots:
        assert tray_box.min.X < x0 < x1 < tray_box.max.X
        assert tray_box.min.Z < z0 < z1 < s.lay.pi_bottom_z
        assert z1 < mid  # alt giriş: levhanın alt yarısında
        # Yarık levhayı baştan başa geçer: yarığın içindeki prob levhaya değmez.
        probe = Part(
            Box(x1 - x0 - 0.2, e.plate_thickness, z1 - z0 - 0.2).moved(
                Location(((x0 + x1) / 2, s.lay.y_back + e.plate_thickness / 2, (z0 + z1) / 2))
            )
        )
        assert overlap_volume(probe, s.tray) <= NOISE
    # Yarıklar levhayı dilimlemez: yarıklar arası levha malzemesi bütündür.
    assert len(s.tray.solids()) == 1


@pytest.mark.parametrize("combo", COMBOS, ids=lambda c: f"{c[0].name}-{c[1].name}")
def test_tabla_petg_tek_parca_baski_sinirinda_ve_desteksiz(
    combo: tuple[JoiningMethod, ServoType],
) -> None:
    params = _params(*combo)
    spec = part_spec(ELECTRONICS_PART)
    assert spec.material is Material.PETG
    assert spec.count == 1
    part: Part = spec.build(params)
    assert part.is_valid
    assert len(part.solids()) == 1
    assert fits_print_bounds(part, params.print_bounds)
    box = part.bounding_box(optimal=True)
    # Düz taban: en alt düzlemde levhanın arka yüzü yatar.
    base = box.min.Z
    flat = [
        f
        for f in part.faces()
        if abs(f.center().Z - base) < 1e-3
        and f.normal_at().Z < -0.99
        and f.geom_type.name == "PLANE"
    ]
    assert sum(f.area for f in flat) >= 0.9 * box.size.X * box.size.Y
    # Sarkma <= 45°: yukarıdan başlayarak, tabanın üstündeki düzlemsel aşağı bakan yüzlerden
    # yalnız kısa köprüler (<= MAX_BRIDGE) vardır; eğimli düzlemsel yüz 45°'den dik değildir.
    for face in part.faces():
        if face.geom_type.name != "PLANE":
            continue
        nz = face.normal_at().Z
        if abs(face.center().Z - base) < 1e-3:
            continue
        if nz < -0.99:
            size = face.bounding_box().size
            assert max(size.X, size.Y) <= MAX_BRIDGE, (face.center(), size)
        else:
            assert nz >= MIN_NORMAL_Z - 1e-6, (face.center(), nz)


def test_pi_x0_ve_levha_olculeri_parametrelerden_turer() -> None:
    lay = ElectronicsLayout(DEFAULT)
    dome = DomeLayout(DEFAULT)
    assert lay.pi_x0 + DEFAULT.pi5.csi_u == pytest.approx(dome.cable_exit.position[0])
    assert lay.csi_path.min_radius >= DEFAULT.camera.min_bend_radius
