"""M3 bağlantı cebi: heat-set ya da somun yuvası, birleştirme yöntemi parametresine göre.

Bir `Fastening`, parçadaki tek bir M3 bağlantısını tanımlar: `position` karşı parçayla temas
eden yüzdeki nokta, `axis_into` oradan malzemeye giren birim vektör, `through_length` o
noktadan eksen boyunca malzemenin öbür yüzüne kalınlık.

- Heat-set (`JoiningMethod.HEAT_SET`): temas yüzünde Ø`heat_set_hole_diameter` kör cep, insert
  boyundan `heat_set_depth_extra` derin. Vida karşı parçadan temas yüzünden girer. Referans
  öğe: cep ağzına yüz yüze oturan insert (boru).
- Somun yuvası (`JoiningMethod.NUT_TRAP`): vida deliği (Ø M3 + delik payı) temas yüzünden
  malzemenin öbür yüzüne kadar geçer; orada altıgen somun yuvası açılır (anahtar ağzı + kupon
  somun payı, derinlik somun kalınlığı + `NUT_POCKET_EXTRA_DEPTH`). Vida karşı parçadan girer,
  somun öbür yüzden yuvaya yerleştirilir ve altıgen tarafından tutulur. Referans öğe: yuvanın
  tabanına oturan somun (halka).

Desteksiz baskı: altıgenin düz kenarları `up` (baskıda yukarı yönün montaj koordinatındaki
karşılığı) yönüne bakar. Tavan düz kenardır, sivri köşe tavana gelmez: yatay eksenli yuvada
tavan yatay kısa köprüdür (5.7 mm); eksen yataydan 45° eğikse tavan 45° sarkar, 30° eğikse tavan
yataya 30° eğimli kısa köprüdür. Yandan sürmeli yuvanın yan duvarı dikeydir. Vida deliği Ø3.2
küçük köprüdür.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from build123d import Axis, Face, Location, Part, Plane, Solid, Vector, Wire

from pilmatik_cad.geometry import AnyShape
from pilmatik_cad.params import JoiningMethod, Params

Vec3 = tuple[float, float, float]

# Kesici katılar yüzeyleri temiz delsin diye açık uçlardan bu kadar taşar.
CUT_OVERRUN = 1.0
# Somun yuvası, somun kalınlığından bu kadar derin (kuponla aynı).
NUT_POCKET_EXTRA_DEPTH = 0.4


@dataclass(frozen=True)
class Fastening:
    name: str
    position: Vec3
    axis_into: Vec3
    through_length: float
    # Baskıda yukarı yönün montaj koordinatındaki karşılığı (altıgenin düz kenarları buna bakar).
    up: Vec3 = (0.0, 0.0, 1.0)
    # Somun yuvası, somunun yandan sürüleceği açık yüze doğru bu yönde `slot_length` uzatılır
    # (eksene dik, altıgenin sivri köşe doğrultusunda). Malzeme derinse somun yuvası öbür yüze
    # kadar inmez, yandan sürmeli yuva (captive nut slot) olur.
    slot_dir: Vec3 | None = None
    slot_length: float = 0.0


def as_part(shape: AnyShape) -> Part:
    """Katıları `Part` içinde toplar (hacim ve boolean işlemleri için Compound gerekir)."""
    return Part(list(shape.solids()))


def print_pose(shape: AnyShape, rotation: Axis | None = None, angle_deg: float = 0.0) -> Part:
    """Katıyı `rotation` ekseni etrafında `angle_deg` döndürüp tabanı z=0'a oturtur (baskı yönü)."""
    rotated = shape.rotate(rotation, angle_deg) if rotation is not None else shape
    low = rotated.bounding_box(optimal=True).min.Z
    return as_part(rotated.moved(Location((0.0, 0.0, -low))))


def prism_x(points: Sequence[tuple[float, float]], x0: float, x1: float) -> Part:
    """(y, z) çokgenini X boyunca x0'dan x1'e uzatır."""
    wire = Wire.make_polygon([Vector(x0, y, z) for y, z in points], close=True)
    return Part([Solid.extrude(Face(wire), Vector(x1 - x0, 0.0, 0.0))])


def cylinder(origin: Vec3, axis: Vec3, radius: float, length: float) -> Part:
    """`origin`'den `axis` yönünde `length` uzunlukta silindir."""
    plane = Plane(origin=origin, z_dir=axis)
    return Part([Solid.make_cylinder(radius, length, plane)])


def _along(f: Fastening, distance: float) -> Vec3:
    a = f.axis_into
    p = f.position
    return (p[0] + a[0] * distance, p[1] + a[1] * distance, p[2] + a[2] * distance)


def _hex_prism(
    f: Fastening, start: float, length: float, across_flats: float, with_slot: bool = False
) -> Part:
    """Eksen boyunca `start`'tan `length` uzunlukta altıgen prizma; düz kenarlar `up`'a bakar.

    `with_slot` ise altıgen `slot_dir` yönünde `slot_length` uzatılır (yandan sürmeli yuva).
    """
    axis = Vector(*f.axis_into)
    up = Vector(*f.up)
    flat_up = up - axis * up.dot(axis)
    if flat_up.length < 1e-9:
        flat_up = Vector(0, 1, 0) - axis * axis.Y
    flat_up = flat_up.normalized()
    x_dir = flat_up.cross(axis).normalized()
    origin = Vector(*_along(f, start))
    circum = across_flats / 2 / math.cos(math.radians(30))
    hexagon = [
        origin
        + x_dir * (circum * math.cos(math.radians(60 * k)))
        + flat_up * (circum * math.sin(math.radians(60 * k)))
        for k in range(6)
    ]
    points = hexagon
    if with_slot and f.slot_dir is not None and f.slot_length > 0:
        shift = x_dir * f.slot_length
        if Vector(*f.slot_dir).dot(x_dir) >= 0:
            # 0° köşesi yerine 300° ve 60° köşelerinden uzatılmış kenar.
            points = [*hexagon[1:6], hexagon[5] + shift, hexagon[1] + shift]
        else:
            points = [
                *hexagon[4:6],
                hexagon[0],
                hexagon[1],
                hexagon[2],
                hexagon[2] - shift,
                hexagon[4] - shift,
            ]
    face = Face(Wire.make_polygon(points, close=True))
    return Part([Solid.extrude(face, axis * length)])


def _nut_geometry(params: Params) -> tuple[float, float]:
    """(yuva anahtar ağzı, yuva derinliği)."""
    f, tol = params.fasteners, params.tolerances
    return (
        f.m3_nut_across_flats + tol.nut_clearance,
        f.m3_nut_thickness + NUT_POCKET_EXTRA_DEPTH,
    )


def heat_set_depth(params: Params, extra: float) -> float:
    return params.fasteners.m3_heat_set_length + extra


def joint_cut(params: Params, f: Fastening, heat_set_extra: float) -> Part:
    """Bağlantı cebini açan kesici katı (gövdeden çıkarılır)."""
    if params.joining is JoiningMethod.HEAT_SET:
        return cylinder(
            _along(f, -CUT_OVERRUN),
            f.axis_into,
            params.tolerances.heat_set_hole_diameter / 2,
            heat_set_depth(params, heat_set_extra) + CUT_OVERRUN,
        )
    across_flats, depth = _nut_geometry(params)
    screw = cylinder(
        _along(f, -CUT_OVERRUN),
        f.axis_into,
        (params.fasteners.m3 + params.tolerances.hole_clearance) / 2,
        f.through_length + 2 * CUT_OVERRUN,
    )
    pocket = _hex_prism(
        f, f.through_length - depth, depth + CUT_OVERRUN, across_flats, with_slot=True
    )
    return as_part(screw.fuse(pocket))


def joint_reference(params: Params, f: Fastening) -> Part:
    """Cebe oturan referans öğe (basılmaz): heat-set insert (boru) ya da M3 somun (halka)."""
    inner = params.fasteners.m3 / 2
    if params.joining is JoiningMethod.HEAT_SET:
        outer = params.tolerances.heat_set_hole_diameter / 2
        length = params.fasteners.m3_heat_set_length
        return as_part(
            cylinder(f.position, f.axis_into, outer, length)
            - cylinder(f.position, f.axis_into, inner, length)
        )
    _, depth = _nut_geometry(params)
    thickness = params.fasteners.m3_nut_thickness
    nut = _hex_prism(f, f.through_length - depth, thickness, params.fasteners.m3_nut_across_flats)
    hole = cylinder(
        _along(f, f.through_length - depth - CUT_OVERRUN),
        f.axis_into,
        inner,
        thickness + 2 * CUT_OVERRUN,
    )
    return as_part(nut - hole)


def reference_name(params: Params, f: Fastening) -> str:
    kind = "m3_heat_set" if params.joining is JoiningMethod.HEAT_SET else "m3_somun"
    return f"{kind}_{f.name}"


def screw_tip_distance(params: Params, f: Fastening) -> float:
    """Vidanın uç noktasının temas yüzünden eksen boyunca uzaklığı (heat-set'te insert sonu,
    somunda somunun ortası)."""
    if params.joining is JoiningMethod.HEAT_SET:
        return params.fasteners.m3_heat_set_length
    _, depth = _nut_geometry(params)
    return f.through_length - depth + params.fasteners.m3_nut_thickness / 2
