"""Referans modeller: basılmayan, yalnızca montajda ve testlerde kullanılan vekil katılar."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from build123d import Box, Cylinder, Location, Part, Rot, import_step

from pilmatik_cad.fasteners import as_part, cylinder
from pilmatik_cad.params import Battery, Camera, Display, IRBreakBeam, ServoSpec

# Depo kökü: `Display.step_path` göreli ise buna göre çözülür.
REPO_ROOT = Path(__file__).resolve().parents[2]

# Silindirik pil ve çubuk eksenleri X'tir (ağızdan yan yatık girerler).


def battery_proxy(battery: Battery) -> Part:
    """Pil vekili, orijinde ortalı. Silindir piller: ekseni X. 9V: X=uzun kenar, Y=geniş yüz,
    Z=kalınlık; düz yüzü (X×Y) aşağı bakar."""
    if battery.box is not None:
        b = battery.box
        return Box(b.x, b.y, b.z)
    assert battery.diameter is not None and battery.length is not None
    return Rot(Y=90) * Cylinder(battery.diameter / 2, battery.length)


def long_bar(length: float, thickness: float) -> Part:
    """Ağız genişliğini sınamak için ince uzun çubuk; ekseni X, orijinde ortalı."""
    return Box(length, thickness, thickness)


def _box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part:
    """[x0,x1]×[y0,y1]×[z0,z1] kutusu."""
    center = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    return Box(x1 - x0, y1 - y0, z1 - z0).moved(Location(center))


def servo_proxy(spec: ServoSpec) -> Part:
    """Servo vekili (MG90S / MG996R), mil ekseninde ve üst yüzde ortalı.

    Mil ekseni X; üst yüz x=0'da, gövde +X'e uzar, mil -X'e `shaft_length` çıkar. Uzun kenar Y
    (mil eksenine yakın kısa kenar y=-shaft_offset'te), genişlik Z. Flanş üst yüzden
    `top_to_flange` ötede, gövde genişliğinde.
    """
    y0, y1 = -spec.shaft_offset, spec.body_length - spec.shaft_offset
    half_w = spec.body_width / 2
    body = _box(0.0, spec.body_height, y0, y1, -half_w, half_w)
    center = (y0 + y1) / 2
    f0 = spec.top_to_flange
    flange = _box(
        f0,
        f0 + spec.flange_thickness,
        center - spec.flange_length / 2,
        center + spec.flange_length / 2,
        -half_w,
        half_w,
    )
    spline = cylinder(
        (0.0, 0.0, 0.0), (-1.0, 0.0, 0.0), spec.spline_diameter / 2, spec.shaft_length
    )
    return as_part(body.fuse(flange, spline))


def servo_horn_proxy(spec: ServoSpec) -> Part:
    """Çift kollu korna vekili: x=0..kalınlık, kollar Y boyunca, ortasında mil deliği."""
    t = spec.horn_thickness
    arms = _box(
        0.0,
        t,
        -spec.horn_arm_length / 2,
        spec.horn_arm_length / 2,
        *(
            -spec.horn_arm_width / 2,
            spec.horn_arm_width / 2,
        ),
    )
    hub = cylinder((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), spec.horn_hub_diameter / 2, t)
    spline = cylinder(
        (-1.0, 0.0, 0.0), (1.0, 0.0, 0.0), spec.spline_diameter / 2, t + 2.0
    )  # milin geçtiği delik
    return as_part(arms.fuse(hub).cut(spline))


def ir_led_proxy(ir: IRBreakBeam) -> Part:
    """Break-beam LED vekili: uç (lens) x=0'da, gövde +X'e, flanş gövdenin sonunda."""
    barrel = cylinder((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), ir.led_diameter / 2, ir.barrel_length)
    flange = cylinder(
        (ir.barrel_length, 0.0, 0.0),
        (1.0, 0.0, 0.0),
        ir.flange_diameter / 2,
        ir.flange_thickness,
    )
    return as_part(barrel.fuse(flange))


def foam_pad_proxy(width: float, height: float, thickness: float) -> Part:
    """Köpük/lastik ped: X genişlik, Y kalınlık, Z yükseklik; orijinde ortalı."""
    return Box(width, thickness, height)


def camera_proxy(cam: Camera) -> Part:
    """Camera Module 3 vekili: orijin lens ekseninin kartın arka yüzündeki noktası, lens -Z'ye
    bakar, +Y kablo konnektörüne doğru. Kart montaj delikli; lens bloğu karenin gövdesi;
    konnektör arka yüzdedir (⚠ ölçüler kumpasla doğrulanacak)."""
    t = cam.board_thickness
    y0 = -cam.lens_from_edge
    y1 = y0 + cam.board_height
    hw = cam.board_width / 2
    board = _box(-hw, hw, y0, y1, -t, 0.0)
    row0 = y0 + cam.hole_row_from_edge
    for k in (0, 1):
        for sx in (-1.0, 1.0):
            hole = cylinder(
                (sx * cam.hole_spacing_x / 2, row0 + k * cam.hole_spacing_y, -t - 1.0),
                (0.0, 0.0, 1.0),
                cam.hole_diameter / 2,
                t + 2.0,
            )
            board = as_part(board.cut(hole))
    half = cam.lens_block_size / 2
    lens = _box(-half, half, -half, half, -t - cam.lens_block_height, -t)
    cw = cam.connector_width / 2
    conn = _box(-cw, cw, y1 - cam.connector_depth, y1, 0.0, cam.connector_height)
    return as_part(board.fuse(lens, conn))


# --- Touch Display 2 (5") ------------------------------------------------------------------------


class DisplaySource(Enum):
    """Montaja giren ekran modelinin kaynağı."""

    PROXY = "kutu vekil model"
    STEP = "resmi STEP"


@dataclass(frozen=True)
class DisplayModel:
    shape: Part
    source: DisplaySource


def display_hole_offsets(display: Display) -> tuple[tuple[float, float], ...]:
    """8 M2.5 vida deliğinin (x, z) yeri, ekran merkezine göre: dört köşe, iki uzun kenar ortası,
    iki kısa kenar ortası."""
    hx = display.outer_width / 2 - display.hole_inset
    hz = display.outer_height / 2 - display.hole_inset
    corners = tuple((sx * hx, sz * hz) for sx in (-1.0, 1.0) for sz in (-1.0, 1.0))
    long_mid = tuple((0.0, sz * hz) for sz in (-1.0, 1.0))
    short_mid = tuple((sx * hx, 0.0) for sx in (-1.0, 1.0))
    return (*corners, *long_mid, *short_mid)


def display_connector_box(
    display: Display, z: float, width: float, depth: float, height: float, edge_inset: float
) -> tuple[float, float, float, float, float, float]:
    """Arka yüzdeki konnektör kutusu (x0, x1, y0, y1, z0, z1), ekran yerel koordinatında."""
    sign = display.connector_side.sign
    outer = sign * (display.outer_width / 2 - edge_inset)
    inner = sign * (display.outer_width / 2 - edge_inset - depth)
    return (
        min(inner, outer),
        max(inner, outer),
        display.thickness,
        display.thickness + height,
        z - width / 2,
        z + width / 2,
    )


def display_proxy(display: Display) -> Part:
    """Kutu vekil model: dış ölçülü kutu, 8 vida deliği, arka yüzde DSI ve besleme konnektörü."""
    body = _box(
        -display.outer_width / 2,
        display.outer_width / 2,
        0.0,
        display.thickness,
        -display.outer_height / 2,
        display.outer_height / 2,
    )
    for x, z in display_hole_offsets(display):
        body = as_part(
            body.cut(
                cylinder(
                    (x, -1.0, z), (0.0, 1.0, 0.0), display.hole_diameter / 2, display.thickness + 2
                )
            )
        )
    dsi = _box(
        *display_connector_box(
            display,
            display.dsi_z,
            display.dsi_connector_width,
            display.dsi_connector_depth,
            display.dsi_connector_height,
            display.dsi_edge_inset,
        )
    )
    power = _box(
        *display_connector_box(
            display,
            display.power_z,
            display.power_connector_width,
            display.power_connector_depth,
            display.power_connector_height,
            display.power_edge_inset,
        )
    )
    return as_part(body.fuse(dsi, power))


def load_display_step(display: Display, path: Path) -> Part:
    """Resmi STEP'i ekran yerel koordinatına yerleştirir (X ve Z'de ortalı, ön yüz y=0).

    Ölçüsü `outer_*`'dan `step_size_tolerance`'tan fazla saparsa `ValueError`: yanlış yönde ya da
    yanlış ekranın dosyası sessizce montaja girmez. Kalınlık denetlenmez (konnektörler dahil
    olabilir); `Display.thickness` elle güncellenir.
    """
    shape = import_step(path)
    box = shape.bounding_box()
    tol = display.step_size_tolerance
    if abs(box.size.X - display.outer_width) > tol or abs(box.size.Z - display.outer_height) > tol:
        raise ValueError(
            f"{path}: STEP ölçüsü {box.size.X:.1f}×{box.size.Z:.1f} mm (X×Z), beklenen "
            f"{display.outer_width}×{display.outer_height} mm; ön yüz -Y'ye bakacak biçimde "
            "yatay hazırlanmalı"
        )
    center = box.center()
    return as_part(shape.moved(Location((-center.X, -box.min.Y, -center.Z))))


def display_model(display: Display, root: Path = REPO_ROOT) -> DisplayModel:
    """Ekran modeli: `Display.step_path`'te dosya varsa resmi STEP, yoksa kutu vekil."""
    path = Path(display.step_path)
    if not path.is_absolute():
        path = root / path
    if path.is_file():
        return DisplayModel(load_display_step(display, path), DisplaySource.STEP)
    return DisplayModel(display_proxy(display), DisplaySource.PROXY)
