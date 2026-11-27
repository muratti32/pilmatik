"""Montaj: parçaları ve referans modelleri birbirine göre yerleştirir.

Geometrik testlerin seam'i montajdır: testler parametre kaynağından montajı üretir ve kuralları
onun üzerinde doğrular. Basılan parçalar `printed=True`, referans modeller (somun, Pi 5, ekran,
pil vekilleri...) `printed=False` taşır; referanslar basılmaz, yalnız montajda ve testlerde
kullanılır.

Her montaj `ASSEMBLIES`'te adıyla kayıtlıdır; üretim komutu her birini STEP olarak yazar.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from build123d import Compound, Location, Plane

from pilmatik_cad.fasteners import cylinder, joint_reference, reference_name, screw_tip_distance
from pilmatik_cad.geometry import AnyShape
from pilmatik_cad.params import Params, ReturnMouthLightBlock
from pilmatik_cad.parts import build_assembled_part, build_part
from pilmatik_cad.parts.chute import ChuteLayout
from pilmatik_cad.parts.coupon import GROOVE_BLOCK_LENGTH, CouponLayout, m3_nut
from pilmatik_cad.parts.entry_rail import all_fastenings, hinge_pin
from pilmatik_cad.parts.return_channel import (
    ReturnLayout,
    brush_seal_reference,
    felt_curtain_reference,
)
from pilmatik_cad.parts.tray import TrayLayout
from pilmatik_cad.references import foam_pad_proxy, ir_led_proxy, servo_horn_proxy, servo_proxy


@dataclass(frozen=True)
class Placed:
    """Montaj koordinatlarına yerleştirilmiş bir katı."""

    name: str
    shape: AnyShape
    printed: bool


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
            Placed("m3_somun", nut, printed=False),
        ),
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
    references = [Placed("mentese_mili", hinge_pin(params), printed=False)]
    for f in all_fastenings(params):
        references.append(
            Placed(reference_name(params, f), joint_reference(params, f), printed=False)
        )
    return (*printed, *references)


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
    ir = params.ir
    beam_z = pz + lay.beam_z_rel
    foam_t = params.tray.pad_foam_thickness
    foam_h = lay.pad_top_z - lay.pad_bottom_z - 2 * foam_t

    printed = tuple(
        Placed(name, build_assembled_part(name, params), printed=True)
        for name in ("tabla", "tabla_yatagi", "servo_kelepcesi")
    )
    led = ir_led_proxy(ir)
    axle = next(f for f in lay.tray_fastenings() if f.name == "tabla_mil")
    axle_start = -(wx + tp)
    axle_length = -lay.x_end + screw_tip_distance(params, axle) - axle_start
    references = [
        Placed("servo", servo_proxy(servo).moved(Location((wx, py, pz))), printed=False),
        Placed(
            "servo_korna",
            servo_horn_proxy(servo).moved(Location((lay.x_end, py, pz))),
            printed=False,
        ),
        Placed(
            "ir1_alici",
            led.moved(Location((wx + lay.seat_thickness - ir.barrel_length, py, beam_z))),
            printed=False,
        ),
        Placed(
            "ir1_verici",
            led.mirror(Plane.YZ).moved(Location((-(wx + tp) + ir.barrel_length, py, beam_z))),
            printed=False,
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
        ),
        Placed(
            "tabla_mili",
            cylinder((axle_start, py, pz), (1.0, 0.0, 0.0), params.fasteners.m3 / 2, axle_length),
            printed=False,
        ),
    ]
    for f in lay.fastenings():
        references.append(
            Placed(reference_name(params, f), joint_reference(params, f), printed=False)
        )
    return (*printed, *references)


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
    """Oluk modülünün öğeleri (modül koordinatı): oluk, IR2 verici/alıcı, bağlantı referansları."""
    lay = ChuteLayout(params)
    w = lay.widths
    by, bz = lay.beam_point
    ir = params.ir
    led = ir_led_proxy(ir)
    # Flanş dış yüzde, mercek duvar içinde: IR1 ile aynı düzen.
    items = [
        Placed("oluk", build_assembled_part("oluk", params), printed=True),
        Placed(
            "ir2_alici",
            led.moved(Location((w.outer_half - ir.barrel_length, by, bz))),
            printed=False,
        ),
        Placed(
            "ir2_verici",
            led.mirror(Plane.YZ).moved(Location((-w.outer_half + ir.barrel_length, by, bz))),
            printed=False,
        ),
    ]
    for f in lay.fastenings():
        items.append(Placed(reference_name(params, f), joint_reference(params, f), printed=False))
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
            items.append(Placed("iade_firca_conta", brush_seal_reference(params), printed=False))
        case ReturnMouthLightBlock.FELT_CURTAIN:
            items.append(Placed("iade_kece_perde", felt_curtain_reference(params), printed=False))
        case ReturnMouthLightBlock.OPEN_HOOD:
            pass
    for f in lay.fastenings():
        items.append(Placed(reference_name(params, f), joint_reference(params, f), printed=False))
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


ASSEMBLIES: dict[str, Callable[[Params], Assembly]] = {
    "tolerans_kuponu": tolerance_coupon_assembly,
    "giris_agzi_ray": entry_rail_assembly,
    "tabla_ray": mechanism_assembly,
}


def build_assembly(name: str, params: Params) -> Assembly:
    try:
        factory = ASSEMBLIES[name]
    except KeyError:
        raise KeyError(f"kayıtlı montaj yok: {name}; kayıtlı olanlar: {list(ASSEMBLIES)}") from None
    return factory(params)
