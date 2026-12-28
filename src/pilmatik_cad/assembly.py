"""Montaj: parçaları ve referans modelleri birbirine göre yerleştirir.

Geometrik testlerin seam'i montajdır: testler parametre kaynağından montajı üretir ve kuralları
onun üzerinde doğrular. Basılan parçalar `printed=True`, referans modeller (somun, Pi 5, ekran,
pil vekilleri...) `printed=False` taşır; referanslar basılmaz, yalnız montajda ve testlerde
kullanılır.

Her montaj `ASSEMBLIES`'te adıyla kayıtlıdır; üretim komutu her birini STEP olarak yazar.

Satın alınan her referans öğe `Hardware` etiketi taşır (listedeki adı ve cepse bulunduğu basılan
parça); baskı ve montaj listesi (`bom`) montajdan bu etiketlerle üretilir.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from build123d import Compound, Location, Plane

from pilmatik_cad.fasteners import (
    Fastening,
    Screw,
    choose_screw,
    cylinder,
    hex_prism,
    insert_label,
    joint_reference,
    reference_name,
    screw_label,
    screw_name,
    screw_reference,
    screw_tip_distance,
)
from pilmatik_cad.geometry import AnyShape
from pilmatik_cad.params import JoiningMethod, Params, ReturnMouthLightBlock
from pilmatik_cad.parts import build_assembled_part, build_part
from pilmatik_cad.parts.chute import ChuteLayout
from pilmatik_cad.parts.coupon import GROOVE_BLOCK_LENGTH, CouponLayout, m3_nut
from pilmatik_cad.parts.display_frame import (
    DISPLAY_FRAME_PART,
    DISPLAY_ITEM,
    HDMI_CABLE_ITEM,
    M2_5_NUT_LABEL,
    TOUCH_CABLE_ITEM,
    FrameLayout,
    m2_5_nut_reference,
    m2_5_screw_label,
    m2_5_screw_reference,
)
from pilmatik_cad.parts.dome import (
    DIFFUSER_PART,
    DOME_PART,
    M2_NUT_LABEL,
    DomeLayout,
    diffuser_assembled,
    dome_assembled,
    m2_nut_reference,
    m2_screw_label,
    m2_screw_reference,
)
from pilmatik_cad.parts.electronics import (
    ELECTRONICS_PART,
    ElectronicsLayout,
    pi_screw_label,
    pi_screw_reference,
    plate_screw_reference,
    spacer_label,
    spacer_reference,
)
from pilmatik_cad.parts.entry_rail import all_fastenings, hinge_pin
from pilmatik_cad.parts.front_panel import (
    CLIP_PART,
    LOWER_PART,
    UPPER_PART,
    PanelLayout,
    clip_assembled,
)
from pilmatik_cad.parts.front_panel import SPLICE_PART as PANEL_SPLICE_PART
from pilmatik_cad.parts.front_panel import splice_assembled as panel_splice_assembled
from pilmatik_cad.parts.ir_sensor import (
    IR_BOARD_SCREW_LENGTH,
    IR_HOLDER_PART,
    IR_MODULE_ITEM,
    IrSite,
    board_screw_axis,
    holder_assembled,
    ir_sites,
)
from pilmatik_cad.parts.return_channel import (
    ReturnLayout,
    brush_seal_reference,
    felt_curtain_reference,
)
from pilmatik_cad.parts.skeleton import (
    BEAM_PART,
    SIDES,
    SPLICE_PART,
    SkeletonLayout,
    beam_assembled,
    frame_assembled,
    frame_name,
    splice_assembled,
)
from pilmatik_cad.parts.tray import TrayLayout
from pilmatik_cad.references import (
    active_cooler_proxy,
    breakout_proxy,
    camera_proxy,
    capacitor_proxy,
    display_model,
    foam_pad_proxy,
    fuse_holder_proxy,
    ir_connector_proxy,
    ir_module_proxy,
    pi5_model,
    servo_horn_proxy,
    servo_proxy,
)

CAMERA_ITEM = "Raspberry Pi Camera Module 3 (standart)"
CAMERA_CABLE_ITEM = "Raspberry Pi 5 kamera kablosu (Standard–Mini, 22→15 pin, 300 mm)"
PI5_ITEM = "Raspberry Pi 5"
COOLER_ITEM = "Raspberry Pi Active Cooler"
BREAKOUT_ITEM = (
    "GPIO klemens kartı: 3×7 cm delikli plaket (63.5×30 mm kesilir, 4 köşe Ø3.2 delinir) + "
    "2×20 erkek pin başlık + 5.08 mm vidalı klemens (~10 kutup)"
)
FUSE_ITEM = "sigorta yuvası (3–4 A, 5×20 mm) ve sigorta"
CAPACITOR_ITEM = "elektrolitik kapasitör (470–1000 µF, ≥10 V, Ø10×20 mm)"


@dataclass(frozen=True)
class Hardware:
    """Satın alınan referans öğe: listedeki adı ve (bağlantı cebiyse) cebin bulunduğu parça.

    `item` `None` ise öğe başka bir satın alınan öğeyle gelir (servo kornası servoyla) ve listeye
    ayrıca yazılmaz.
    """

    item: str | None
    host: str | None = None


@dataclass(frozen=True)
class Placed:
    """Montaj koordinatlarına yerleştirilmiş bir katı.

    `part`: basılan öğenin parça kaydındaki adı (`parts.PARTS`); aynı parça montajda birden çok
    kez yer alabilir (iki kiriş). Boş verilirse `name`.
    """

    name: str
    shape: AnyShape
    printed: bool
    part: str = ""
    hardware: Hardware | None = None

    def __post_init__(self) -> None:
        if not self.part:
            object.__setattr__(self, "part", self.name)


@dataclass(frozen=True)
class Assembly:
    name: str
    items: tuple[Placed, ...]

    def shape(self, name: str) -> AnyShape:
        for item in self.items:
            if item.name == name:
                return item.shape
        raise KeyError(f"{self.name} montajında yok: {name}")

    def printed(self) -> tuple[Placed, ...]:
        return tuple(i for i in self.items if i.printed)

    def references(self) -> tuple[Placed, ...]:
        return tuple(i for i in self.items if not i.printed)

    def to_compound(self) -> Compound:
        children = []
        for item in self.items:
            child = item.shape.moved(Location())
            child.label = item.name
            children.append(child)
        compound = Compound(children=children)
        compound.label = self.name
        return compound


def tolerance_coupon_assembly(params: Params) -> Assembly:
    """Kupon plakası; geçme dili seçilen paydaki yuvada, M3 somun seçilen paydaki yuvada."""
    layout = CouponLayout(params)
    tol, trials = params.tolerances, params.coupon

    groove_x, _ = layout.groove_center(tol.fit_clearance)
    # Dilin arka ucu yuva bloğunun arka yüzüyle aynı hizada; ön ucu plakanın dışına taşar.
    tongue_y = GROOVE_BLOCK_LENGTH - trials.tongue_length / 2
    tongue = build_part("tolerans_kuponu_dil", params).moved(
        Location((groove_x, tongue_y, layout.groove_floor_z))
    )

    nut_x, nut_y = layout.nut_center(tol.nut_clearance)
    nut = m3_nut(params).moved(Location((nut_x, nut_y, layout.nut_pocket_floor_z)))

    return Assembly(
        "tolerans_kuponu",
        (
            Placed("tolerans_kuponu", build_part("tolerans_kuponu", params), printed=True),
            Placed("tolerans_kuponu_dil", tongue, printed=True),
            Placed("m3_somun", nut, printed=False, hardware=Hardware("M3 somun (DIN 934)")),
        ),
    )


def pocket_item(params: Params, f: Fastening, host: str) -> Placed:
    """Bağlantı cebindeki heat-set ya da somun (referans), cebin bulunduğu parça etiketiyle."""
    return Placed(
        reference_name(params, f),
        joint_reference(params, f),
        printed=False,
        hardware=Hardware(insert_label(params), host),
    )


def screw_item(params: Params, screw: Screw, host: str) -> Placed:
    """Bağlantıya giren M3 vida (referans), vidalandığı cebin parçası etiketiyle."""
    return Placed(
        screw_name(screw.fastening),
        screw_reference(params, screw),
        printed=False,
        hardware=Hardware(screw_label(screw), host),
    )


def entry_rail_items(params: Params) -> tuple[Placed, ...]:
    """Giriş ağzı + ray modülünün öğeleri, modül koordinatında (giriş kapağı kapalı).

    Mekanizma düzeneği (#23) modülü kendi montajına bu öğelerle alır; modülün iskelete
    bağlanma noktaları `parts.entry_rail.mount_points` ile verilir.
    """
    printed = tuple(
        Placed(name, build_assembled_part(name, params), printed=True)
        for name in ("giris_agzi_govde", "giris_kapagi", "ray_ust", "ray_son")
    )
    pin = Placed("mentese_mili", hinge_pin(params), printed=False, hardware=Hardware(None))
    pockets = (pocket_item(params, f, host) for host, f in entry_rail_joints(params))
    return (*printed, pin, *pockets)


def entry_rail_joints(params: Params) -> tuple[tuple[str, Fastening], ...]:
    """Modülün bağlantı cepleri ve bulundukları parça: hepsi gövdede (yanak, oturak, kulak)."""
    return tuple(("giris_agzi_govde", f) for f in all_fastenings(params))


def entry_rail_assembly(params: Params) -> Assembly:
    """Giriş ağzı + ray modülü tek başına."""
    return Assembly("giris_agzi_ray", entry_rail_items(params))


def tray_items(params: Params) -> tuple[Placed, ...]:
    """Tabla + servo yuvası modülünün öğeleri, modül koordinatında (tabla 0°'de).

    Tabla, horn, mil vidası ve bağlantı referansları tablayla birlikte döner
    (`MOVING_WITH_TRAY`); yatak, servo, IR1 ve ped sabittir.
    """
    lay = TrayLayout(params)
    py, pz = lay.pivot
    tp = params.tray.plate_thickness
    servo = lay.servo
    wx = lay.wall_x
    foam_t = params.tray.pad_foam_thickness
    foam_h = lay.pad_top_z - lay.pad_bottom_z - 2 * foam_t

    printed = tuple(
        Placed(name, build_assembled_part(name, params), printed=True)
        for name in ("tabla", "tabla_yatagi", "servo_kelepcesi")
    )
    axle = next(f for f in lay.tray_fastenings() if f.name == "tabla_mil")
    axle_start = -(wx + tp)
    axle_length = -lay.x_end + screw_tip_distance(params, axle) - axle_start
    references = [
        Placed(
            "servo",
            servo_proxy(servo).moved(Location((wx, py, pz))),
            printed=False,
            hardware=Hardware(f"{params.tray.servo.value} servo"),
        ),
        Placed(
            "servo_korna",
            servo_horn_proxy(servo).moved(Location((lay.x_end, py, pz))),
            printed=False,
            hardware=Hardware(None),
        ),
        Placed(
            "ped",
            foam_pad_proxy(params.tray.pad_foam_width, foam_h, foam_t).moved(
                Location(
                    (
                        0.0,
                        py + lay.pad_face_y + foam_t / 2,
                        pz + (lay.pad_top_z + lay.pad_bottom_z) / 2,
                    )
                )
            ),
            printed=False,
            hardware=Hardware(
                f"köpük ped (EVA, {params.tray.pad_foam_width:g}×{foam_h:.0f}×{foam_t:g} mm)"
            ),
        ),
        Placed(
            "tabla_mili",
            cylinder((axle_start, py, pz), (1.0, 0.0, 0.0), params.fasteners.m3 / 2, axle_length),
            printed=False,
            hardware=Hardware(None),
        ),
    ]
    references += ir_module_items(params, _site(params, "ir1"))
    pockets = (pocket_item(params, f, host) for host, f in tray_joints(params))
    return (*printed, *references, *pockets)


def _site(params: Params, name: str) -> IrSite:
    return next(s for s in ir_sites(params) if s.name == name)


def ir_module_items(params: Params, site: IrSite) -> list[Placed]:
    """FC-51 modülü (LED'leri sol duvarın deliklerinde) ve arka kenarındaki pin + jumper başlığı."""
    loc = site.module_location(params)
    return [
        Placed(
            f"{site.name}_modul",
            ir_module_proxy(params.ir).moved(loc),
            printed=False,
            hardware=Hardware(IR_MODULE_ITEM),
        ),
        Placed(
            f"{site.name}_konnektor",
            ir_connector_proxy(params.ir).moved(loc),
            printed=False,
            hardware=Hardware(None),
        ),
    ]


def tray_joints(params: Params) -> tuple[tuple[str, Fastening], ...]:
    """Modülün bağlantı cepleri ve bulundukları parça (tabla uçları, yatak)."""
    lay = TrayLayout(params)
    return (
        *(("tabla", f) for f in lay.tray_fastenings()),
        *(("tabla_yatagi", f) for f in lay.cradle_fastenings()),
    )


# Tablayla birlikte dönen öğeler (tabla ekseninde): tabla, korna, mil vidası ve tabla cepleri.
MOVING_WITH_TRAY = ("tabla", "servo_korna", "tabla_mili")


def moves_with_tray(item_name: str) -> bool:
    """Öğe tablayla birlikte mi döner (tabla ucundaki bağlantı referansları dahil)."""
    return item_name in MOVING_WITH_TRAY or item_name.endswith(
        ("_tabla_korna_1", "_tabla_korna_2", "_tabla_mil")
    )


# Esneyen ışık kesme malzemeleri (fırça kılı, keçe/EVA perde): pil geçerken iter, çarpışma
# testlerinde katı sayılmaz.
FLEXIBLE_REFERENCES = ("iade_firca_conta", "iade_kece_perde")


def chute_items(params: Params) -> tuple[Placed, ...]:
    """Oluk modülünün öğeleri (modül koordinatı): oluk, IR2 modülü, bağlantı referansları."""
    lay = ChuteLayout(params)
    items = [
        Placed("oluk", build_assembled_part("oluk", params), printed=True),
        *ir_module_items(params, _site(params, "ir2")),
    ]
    items += [pocket_item(params, f, "oluk") for f in lay.fastenings()]
    return tuple(items)


def return_channel_items(params: Params) -> tuple[Placed, ...]:
    """İade kanalı modülünün öğeleri: kanal, tavan, ışık kesme malzemesi, bağlantı referansları."""
    lay = ReturnLayout(params)
    items = [
        Placed("iade_kanali", build_assembled_part("iade_kanali", params), printed=True),
        Placed("iade_kanali_tavani", build_assembled_part("iade_kanali_tavani", params), True),
    ]
    match params.return_mouth_light_block:
        case ReturnMouthLightBlock.BRUSH_SEAL:
            items.append(
                Placed(
                    "iade_firca_conta",
                    brush_seal_reference(params),
                    printed=False,
                    hardware=Hardware("fırça conta şeridi (iade ağzı, boyuna kesilir)"),
                )
            )
        case ReturnMouthLightBlock.FELT_CURTAIN:
            items.append(
                Placed(
                    "iade_kece_perde",
                    felt_curtain_reference(params),
                    printed=False,
                    hardware=Hardware("keçe / EVA perde (iade ağzı, ölçüsüne kesilir)"),
                )
            )
        case ReturnMouthLightBlock.OPEN_HOOD:
            pass
    items += [pocket_item(params, f, "iade_kanali") for f in lay.fastenings()]
    return tuple(items)


def mechanism_assembly(params: Params) -> Assembly:
    """Giriş ağzı + ray + tabla + servo yuvası + oluk + iade kanalı (modül koordinatı, kasasız
    çekirdek)."""
    return Assembly(
        "tabla_ray",
        (
            *entry_rail_items(params),
            *tray_items(params),
            *chute_items(params),
            *return_channel_items(params),
        ),
    )


def module_joints(params: Params) -> tuple[tuple[str, Fastening], ...]:
    """Modüllerin bütün bağlantı cepleri ve bulundukları parça (modül koordinatı)."""
    return (
        *entry_rail_joints(params),
        *tray_joints(params),
        *(("oluk", f) for f in ChuteLayout(params).fastenings()),
        *(("iade_kanali", f) for f in ReturnLayout(params).fastenings()),
    )


# Çekirdek montajdaki mil vekilleri; mekanizma düzeneğinde yerlerini vidalar alır.
PIN_PROXIES = ("mentese_mili", "tabla_mili")


def skeleton_items(params: Params) -> tuple[Placed, ...]:
    """İç iskelet: çerçeveler, kirişler, ek levhaları, iskelet vidaları ve iskeletteki cepler."""
    lay = SkeletonLayout(params)
    printed = [
        Placed(frame_name(side, piece), frame_assembled(params, side, piece), printed=True)
        for piece in ("on", "arka")
        for side, _ in SIDES
    ]
    printed += [
        Placed(f"{BEAM_PART}_{b.name}", beam_assembled(params, b), True, part=BEAM_PART)
        for b in lay.beams
    ]
    printed += [
        Placed(f"{SPLICE_PART}_{side}", splice_assembled(params, side), True, part=SPLICE_PART)
        for side, _ in SIDES
    ]
    hosts = {*(i.part for i in printed)}
    screws = [screw_item(params, j.screw, j.host) for j in lay.joints]
    pockets = [pocket_item(params, j.fastening, j.host) for j in lay.joints if j.host in hosts]
    pockets += [pocket_item(params, f, host) for host, f in lay.case_fastenings()]
    return (*printed, *screws, *pockets, *ir_holder_items(params, lay))


def ir_holder_items(params: Params, lay: SkeletonLayout) -> list[Placed]:
    """IR tutucuları (iskeletin sol dış yüzünde), flanş vidaları + çerçevedeki cepleri, kart
    vidası ve yatağın altındaki somun."""
    items: list[Placed] = []
    fs = params.fasteners
    for site in ir_sites(params):
        items.append(
            Placed(
                f"{IR_HOLDER_PART}_{site.name}",
                holder_assembled(params, site, lay.outer_x),
                True,
                part=IR_HOLDER_PART,
            )
        )
        start, axis = board_screw_axis(params, site, lay.outer_x)
        head = cylinder(
            tuple(start[k] - axis[k] * fs.m3_head_height for k in range(3)),  # type: ignore[arg-type]
            axis,
            fs.m3_head_diameter / 2,
            fs.m3_head_height,
        )
        shank = cylinder(start, axis, fs.m3 / 2, IR_BOARD_SCREW_LENGTH)
        items.append(
            Placed(
                f"m3_vida_{site.name}_kart",
                head.fuse(shank),
                printed=False,
                hardware=Hardware(f"M3×{IR_BOARD_SCREW_LENGTH:g} vida (DIN 912)", IR_HOLDER_PART),
            )
        )
        items.append(
            Placed(
                f"m3_somun_{site.name}_kart",
                _board_nut(params, start, axis),
                printed=False,
                hardware=Hardware(
                    insert_label(params)
                    if params.joining is JoiningMethod.NUT_TRAP
                    else "IR kartı için M3 somun (DIN 934)",
                    IR_HOLDER_PART,
                ),
            )
        )
    for host, f in lay.ir_holder_fastenings:
        items.append(screw_item(params, choose_screw(params, f, f.grip or 0.0), host))
        items.append(pocket_item(params, f, host))
    return items


def _board_nut(
    params: Params, start: tuple[float, float, float], axis: tuple[float, float, float]
) -> AnyShape:
    """Kart vidasının somunu: yatağın altındaki kanalın tavanına dayanır."""
    ir, h, fs = params.ir, params.ir_holder, params.fasteners
    # Vida başı kartın üstünde; somunun üst yüzü yatağın altından kanal derinliği kadar yukarıda.
    depth = ir.board_thickness + h.rail_height + h.bed_thickness - (fs.m3_nut_thickness + 0.4)
    f = Fastening("kart", start, axis, depth + fs.m3_nut_thickness)
    nut = hex_prism(f, depth, fs.m3_nut_thickness, fs.m3_nut_across_flats)
    hole = cylinder(start, axis, fs.m3 / 2, depth + fs.m3_nut_thickness + 1.0)
    return nut.cut(hole)


def dome_items(params: Params) -> tuple[Placed, ...]:
    """Kamera ve LED kubbesi (#24): kubbe, iki difüzör, kamera, M2 vida + somun, LED şeritleri,
    kamera kablosu ve kubbeyi iskelete bağlayan M3 vidalar (iskelet cepleri iskelet öğelerinde).

    Kubbe iskeletin `kubbe_*` bağlantı noktalarına oturur; mekanizma düzeneğine ve kasaya aynı
    biçimde takılır.
    """
    lay = DomeLayout(params)
    items = [
        Placed(DOME_PART, dome_assembled(params), printed=True),
        *(
            Placed(
                f"{DIFFUSER_PART}_{side}",
                shape,
                printed=True,
                part=DIFFUSER_PART,
            )
            for side, shape in (
                ("sag", diffuser_assembled(params)),
                ("sol", diffuser_assembled(params).mirror(Plane.YZ)),
            )
        ),
    ]
    strip = lay.strip_slab()
    items += [
        Placed(
            f"led_serit_{side}",
            shape,
            printed=False,
            hardware=Hardware(
                f"5 V LED şerit ({params.dome.led_strip_width:g} mm geniş, "
                f"{params.dome.led_strip_length:g} mm'ye kesilir)"
            ),
        )
        for side, shape in (("sag", strip), ("sol", strip.mirror(Plane.YZ)))
    ]
    items.append(
        Placed(
            "kamera",
            camera_proxy(params.camera).moved(Location(lay.camera_origin)),
            printed=False,
            hardware=Hardware(CAMERA_ITEM),
        )
    )
    for x, y in lay.camera_holes():
        name = lay.m2_fastening(x, y).name.removeprefix("kamera_m2_")
        items.append(
            Placed(
                f"m2_vida_kamera_{name}",
                m2_screw_reference(params, lay, x, y),
                printed=False,
                hardware=Hardware(m2_screw_label(lay), DOME_PART),
            )
        )
        items.append(
            Placed(
                f"m2_somun_kamera_{name}",
                m2_nut_reference(params, lay, x, y),
                printed=False,
                hardware=Hardware(M2_NUT_LABEL, DOME_PART),
            )
        )
    items.append(
        Placed(
            "kamera_kablosu",
            lay.cable_corridor(),
            printed=False,
            hardware=Hardware(CAMERA_CABLE_ITEM),
        )
    )
    items += [screw_item(params, lay.mount_screw(f), host) for host, f in lay.mounts]
    return tuple(items)


def electronics_items(params: Params) -> tuple[Placed, ...]:
    """Elektronik tablası (#26) ve taşıdıkları: Pi 5 + Active Cooler, M2.5 aralayıcılar ve
    vidalar, klemens kartı + M3 cepleri ve vidaları, IDC şerit kablo, sigorta yuvası, kapasitör,
    kamera kablosunun kubbe çıkışından Pi'ye giden bölümü ve tablayı iskelete bağlayan M3 vidalar
    (iskelet cepleri iskelet öğelerinde).

    Tabla iskeletin `elektronik_*` bağlantı noktalarına oturur; kasa montajında mekanizma
    düzeneğiyle birlikte durur (`kasa_ic`).
    """
    lay = ElectronicsLayout(params)
    e = params.electronics
    items = [Placed(ELECTRONICS_PART, build_assembled_part(ELECTRONICS_PART, params), True)]

    pi_loc = lay.pi_location
    items.append(
        Placed(
            "pi5",
            pi5_model(params.pi5).moved(pi_loc),
            printed=False,
            hardware=Hardware(PI5_ITEM),
        )
    )
    items.append(
        Placed(
            "active_cooler",
            active_cooler_proxy(params.pi5).moved(pi_loc),
            printed=False,
            hardware=Hardware(COOLER_ITEM),
        )
    )
    for k, (x, z) in enumerate(lay.pi_holes(), start=1):
        items += [
            Placed(
                f"pi_aralayici_{k}",
                spacer_reference(params, lay, x, z),
                printed=False,
                hardware=Hardware(spacer_label(params), ELECTRONICS_PART),
            ),
            Placed(
                f"m2_5_vida_tabla_{k}",
                plate_screw_reference(params, lay, x, z),
                printed=False,
                hardware=Hardware(pi_screw_label(params), ELECTRONICS_PART),
            ),
            Placed(
                f"m2_5_vida_pi_{k}",
                pi_screw_reference(params, lay, x, z),
                printed=False,
                hardware=Hardware(pi_screw_label(params), ELECTRONICS_PART),
            ),
        ]

    items.append(
        Placed(
            "klemens_karti",
            breakout_proxy(params.breakout).moved(lay.breakout_location),
            printed=False,
            hardware=Hardware(BREAKOUT_ITEM),
        )
    )
    for f in lay.breakout_fastenings:
        items.append(pocket_item(params, f, ELECTRONICS_PART))
        items.append(screw_item(params, lay.breakout_screw(f), ELECTRONICS_PART))

    ribbon_item = f"40 pin IDC şerit kablo, dişi–dişi ({e.idc_cable_length / 10:g} cm)"
    items += [
        Placed("idc_soket_pi", lay.idc_socket(lay.pi_socket_z), False, hardware=Hardware(None)),
        Placed(
            "idc_soket_klemens",
            lay.idc_socket(lay.breakout_socket_z),
            False,
            hardware=Hardware(None),
        ),
        Placed(
            "idc_serit_kablo", lay.idc_corridor(), printed=False, hardware=Hardware(ribbon_item)
        ),
    ]
    for s in lay.saddles:
        cx, cy, cz = lay.saddle_component_center(s)
        if s.round_section:
            shape = capacitor_proxy(params.capacitor).moved(Location((cx, cy, cz)))
            item = CAPACITOR_ITEM
        else:
            shape = fuse_holder_proxy(params.fuse_holder).moved(Location((cx, cy, cz)))
            item = FUSE_ITEM
        items.append(Placed(s.name, shape, printed=False, hardware=Hardware(item)))

    items.append(
        Placed("kamera_kablosu_pi", lay.csi_corridor(), printed=False, hardware=Hardware(None))
    )
    items += [screw_item(params, lay.mount_screw(f), host) for host, f in lay.mounts]
    return tuple(items)


def mechanism_frame_assembly(params: Params) -> Assembly:
    """Mekanizma düzeneği: çekirdek modüller iç iskelete M3 ile bağlı, bütün vidalarıyla
    (modül koordinatı), üstünde kamera ve LED kubbesi. Menteşe ve tabla mili de M3 vidadır."""
    core = [i for i in mechanism_assembly(params).items if i.name not in PIN_PROXIES]
    module_screws = [
        screw_item(params, choose_screw(params, f, f.grip), host)
        for host, f in module_joints(params)
        if f.grip is not None
    ]
    return Assembly(
        "mekanizma_duzenegi",
        (*core, *module_screws, *skeleton_items(params), *dome_items(params)),
    )


def display_frame_items(params: Params) -> tuple[Placed, ...]:
    """Ekran çerçevesi (#27): çerçeve, ekran (STEP ya da kutu vekil), 4 M2.5 vida + somun, ön
    panele bağlanan M3 cepleri, HDMI fişi ve kablosu, dokunmatik / besleme jumper demeti.

    Çerçeve ön yüzde, giriş ağzının üstünde durur (`DisplayFrame.front_y`, `gap_above_entry`);
    modül koordinatındadır, mekanizma düzeneğiyle aynı koordinatta olduğundan onunla birlikte
    gösterilebilir.
    """
    lay = FrameLayout(params)
    d = params.display
    screen = display_model(d).shape.moved(Location((0.0, lay.screen_front_y, lay.center_z)))
    items = [
        Placed(DISPLAY_FRAME_PART, build_assembled_part(DISPLAY_FRAME_PART, params), printed=True),
        Placed("ekran", screen, printed=False, hardware=Hardware(DISPLAY_ITEM)),
    ]
    for k, (x, z) in enumerate(lay.holes, start=1):
        items.append(
            Placed(
                f"m2_5_vida_ekran_{k}",
                m2_5_screw_reference(params, lay, x, z),
                printed=False,
                hardware=Hardware(m2_5_screw_label(lay), DISPLAY_FRAME_PART),
            )
        )
        items.append(
            Placed(
                f"m2_5_somun_ekran_{k}",
                m2_5_nut_reference(params, lay, k, x, z),
                printed=False,
                hardware=Hardware(M2_5_NUT_LABEL, DISPLAY_FRAME_PART),
            )
        )
    items += [pocket_item(params, f, DISPLAY_FRAME_PART) for f in lay.mount_fastenings]
    items += [
        Placed("hdmi_kablosu", lay.hdmi_cable(), printed=False, hardware=Hardware(HDMI_CABLE_ITEM)),
        Placed(
            "dokunmatik_kablosu",
            lay.touch_bundle(),
            printed=False,
            hardware=Hardware(TOUCH_CABLE_ITEM),
        ),
    ]
    return tuple(items)


def display_frame_assembly(params: Params) -> Assembly:
    """Ekran çerçevesi ve ekran, ön yüzde (modül koordinatı)."""
    return Assembly("ekran_cercevesi", display_frame_items(params))


def front_panel_items(params: Params) -> tuple[Placed, ...]:
    """Ön panel: iki panel parçası, ek levhaları, kancalar ve panelden geçen bütün M3 vidalar.

    İskeletteki ve ekran çerçevesindeki cepler (somunlar) kendi montajlarında durur; burada yalnız
    ek levhası ve kancanın somunları vardır.
    """
    lay = PanelLayout(params)
    items = [
        Placed(name, build_assembled_part(name, params), True) for name in (LOWER_PART, UPPER_PART)
    ]
    for side in ("sol", "sag"):
        items += [
            Placed(
                f"{PANEL_SPLICE_PART}_{side}",
                panel_splice_assembled(params, side),
                True,
                part=PANEL_SPLICE_PART,
            ),
            Placed(f"{CLIP_PART}_{side}", clip_assembled(params, side), True, part=CLIP_PART),
        ]
    for j in lay.joints:
        if j.host in (PANEL_SPLICE_PART, CLIP_PART):
            items.append(pocket_item(params, j.fastening, j.host))
        items.append(screw_item(params, lay.screw(j), j.host))
    return tuple(items)


def front_panel_assembly(params: Params) -> Assembly:
    """Ön panel, üzerinde ekran çerçevesi ve ekranla (modül koordinatı)."""
    return Assembly("on_panel", (*front_panel_items(params), *display_frame_items(params)))


def case_interior_assembly(params: Params) -> Assembly:
    """Kasa iç montajı: mekanizma düzeneği (iskelet, modüller, kubbe) + elektronik tablası ve
    kartları. Sonraki işler (hazne, ekran, paneller) buraya eklenir."""
    return Assembly(
        "kasa_ic",
        (*mechanism_frame_assembly(params).items, *electronics_items(params)),
    )


ASSEMBLIES: dict[str, Callable[[Params], Assembly]] = {
    "tolerans_kuponu": tolerance_coupon_assembly,
    "giris_agzi_ray": entry_rail_assembly,
    "tabla_ray": mechanism_assembly,
    "mekanizma_duzenegi": mechanism_frame_assembly,
    "ekran_cercevesi": display_frame_assembly,
    "on_panel": front_panel_assembly,
    "kasa_ic": case_interior_assembly,
}


def build_assembly(name: str, params: Params) -> Assembly:
    try:
        factory = ASSEMBLIES[name]
    except KeyError:
        raise KeyError(f"kayıtlı montaj yok: {name}; kayıtlı olanlar: {list(ASSEMBLIES)}") from None
    return factory(params)
