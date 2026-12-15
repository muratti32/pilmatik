"""Referans modeller: basılmayan, yalnızca montajda ve testlerde kullanılan vekil katılar."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from build123d import Box, Cylinder, Location, Part, Plane, Rot, import_step

from pilmatik_cad.fasteners import as_part, cylinder
from pilmatik_cad.params import (
    Battery,
    Breakout,
    Camera,
    Capacitor,
    Display,
    FuseHolder,
    IRModule,
    Pi5,
    ServoSpec,
)

# Depo kökü: `Display.step_path` ve `Pi5.vendor_step` göreli ise buna göre çözülür.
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


def ir_module_proxy(ir: IRModule) -> Part:
    """FC-51 modül vekili (modül yerel koordinatı, `IRModule`): kart, iki LED, bileşen bloğu.

    Bileşen bloğu (trimpot + LM393) montaj deliğinin önünde kalır; vida başı ona değmez."""
    a, t, length, w = ir.led_axis_above_board, ir.board_thickness, ir.board_length, ir.board_width
    board = Box(length, w, t).moved(Location((-length / 2, 0.0, -a - t / 2)))
    top = -a - t + ir.height
    comp_x0 = -length + ir.hole_from_back + 4.0
    comp_x1 = -length + ir.hole_from_back + 12.0
    parts = [
        board,
        Box(comp_x1 - comp_x0, w - 1.0, top + a).moved(
            Location(((comp_x0 + comp_x1) / 2, 0.0, (top - a) / 2))
        ),
    ]
    base = 4.0  # LED gövdesinin kartın üstündeki kısmı (ön kenardan geriye)
    for y in (-ir.led_pitch / 2, ir.led_pitch / 2):
        parts.append(
            cylinder((-base, y, 0.0), (1.0, 0.0, 0.0), ir.led_diameter / 2, base + ir.led_reach)
        )
        parts.append(cylinder((-base, y, 0.0), (1.0, 0.0, 0.0), ir.flange_diameter / 2, 1.0))
    first, *rest = parts
    return as_part(first.fuse(*rest).clean())


def ir_connector_proxy(ir: IRModule) -> Part:
    """Modülün arka kenarındaki 3 pin ve dişi jumper başlığının kapladığı hacim (yerel)."""
    a, t = ir.led_axis_above_board, ir.board_thickness
    length = ir.pin_length + ir.connector_length
    z_mid = -a - t / 2
    return Box(length, ir.connector_width, ir.connector_height).moved(
        Location((-ir.board_length - length / 2, 0.0, z_mid))
    )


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


# --- Waveshare 5inch HDMI LCD -------------------------------------------------------------------


class DisplaySource(Enum):
    """Montaja giren ekran modelinin kaynağı."""

    PROXY = "kutu vekil model"
    STEP = "Waveshare STEP"


@dataclass(frozen=True)
class DisplayModel:
    shape: Part
    source: DisplaySource


def display_hole_offsets(display: Display) -> tuple[tuple[float, float], ...]:
    """4 köşe deliğinin (x, z) yeri, ekran merkezine göre."""
    hx, hz = display.hole_spacing_x / 2, display.hole_spacing_z / 2
    return tuple((sx * hx, sz * hz) for sx in (-1.0, 1.0) for sz in (-1.0, 1.0))


def display_rear_boxes(
    display: Display,
) -> dict[str, tuple[float, float, float, float, float, float]]:
    """Kartın arka yüzündeki öğeler (x0, x1, y0, y1, z0, z1), ekran yerel koordinatında."""
    rear = display.thickness
    return {
        "hdmi": (
            display.hdmi_x0,
            display.hdmi_x1,
            rear,
            rear + display.hdmi_height,
            display.hdmi_z0,
            display.hdmi_z1,
        ),
        "header": (
            display.header_x0,
            display.header_x1,
            rear,
            rear + display.header_height,
            display.header_z0,
            display.header_z1,
        ),
        "side": (
            display.side_x0,
            display.side_x1,
            rear,
            rear + display.side_height,
            display.side_z0,
            display.side_z1,
        ),
    }


def display_proxy(display: Display) -> Part:
    """Kutu vekil model: ön katman (cam ölçüsünde), 4 delikli kart, arka yüzde HDMI soketi, 26 pin
    başlık ve yan konnektörler."""
    gw, gh = display.glass_width / 2, display.glass_height / 2
    bw, bh = display.board_width / 2, display.board_height / 2
    stack = _box(-gw, gw, 0.0, display.front_stack, -gh, gh)
    board = _box(-bw, bw, display.front_stack, display.thickness, -bh, bh)
    for x, z in display_hole_offsets(display):
        board = as_part(
            board.cut(
                cylinder(
                    (x, display.front_stack - 1.0, z),
                    (0.0, 1.0, 0.0),
                    display.hole_diameter / 2,
                    display.board_thickness + 2.0,
                )
            )
        )
    rear = [_box(*b) for b in display_rear_boxes(display).values()]
    return as_part(stack.fuse(board, *rear))


def load_display_step(display: Display, path: Path) -> Part:
    """Waveshare STEP'ini ekran yerel koordinatına yerleştirir: camın ön yüzünün merkezi orijine,
    ön yüz -Y'ye, üst kenar +Z'ye.

    Ölçüsü kart ölçüsünden `step_size_tolerance`'tan fazla saparsa `ValueError`: yanlış yönde ya da
    yanlış ekranın dosyası sessizce montaja girmez.
    """
    shape = import_step(path)
    cx, cy, cz = display.step_front_center
    placed = Rot(X=90) * shape.moved(Location((-cx, -cy, -cz)))
    box = placed.bounding_box()
    tol = display.step_size_tolerance
    if abs(box.size.X - display.board_width) > tol or abs(box.size.Z - display.board_height) > tol:
        raise ValueError(
            f"{path}: STEP ölçüsü {box.size.X:.1f}×{box.size.Z:.1f} mm (X×Z), beklenen "
            f"{display.board_width}×{display.board_height} mm; ön yüz +Z'ye, üst kenar +Y'ye "
            "bakmalı"
        )
    return as_part(placed)


def display_model(display: Display, root: Path = REPO_ROOT) -> DisplayModel:
    """Ekran modeli: `Display.step_path`'te dosya varsa Waveshare STEP'i, yoksa kutu vekil."""
    path = Path(display.step_path)
    if not path.is_absolute():
        path = root / path
    if path.is_file():
        return DisplayModel(load_display_step(display, path), DisplaySource.STEP)
    return DisplayModel(display_proxy(display), DisplaySource.PROXY)


# --- Elektronik tablası referansları (#26) ------------------------------------------------------
# Kart koordinatı (Pi 5, klemens kartı): `u` uzun kenar, `v` kısa kenar, `w` kartın alt yüzünden
# yukarı. Montajda `board_location` ile levhanın önüne dönülür (u → +X, v → −Z).


def board_location(x_left: float, y_bottom: float, z_top: float) -> Location:
    """Kart koordinatını (u, v, w) levha önüne yerleştirir: u → +X, v → −Z (v = 0 bağlantı
    kenarı yukarıda), w → +Y (kartın üst yüzü levhadan uzağa bakar). `x_left`: u = 0 kenarının
    X'i, `y_bottom`: kartın alt yüzü, `z_top`: v = 0 kenarının Z'si."""
    plane = Plane(origin=(x_left, y_bottom, z_top), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, 1.0, 0.0))
    return Location(plane)


def pi5_proxy(pi: Pi5) -> Part:
    """Pi 5 vekili (⚠ resmi mekanik çizimden yaklaşık), kart koordinatında: Ø2.7 montaj delikleri,
    40 pin başlığın siyah tabanı, bağlantı kenarı blokları, iki CSI/DSI konnektörü, sağ kenarda USB
    ve Ethernet blokları. Active Cooler ayrıdır (`active_cooler_proxy`)."""
    t = pi.board_thickness
    board = _box(0.0, pi.board_length, 0.0, pi.board_width, 0.0, t)
    for du in (0.0, pi.hole_spacing_x):
        for dv in (0.0, pi.hole_spacing_y):
            hole = cylinder(
                (pi.hole_u0 + du, pi.hole_v0 + dv, -1.0),
                (0.0, 0.0, 1.0),
                pi.hole_diameter / 2,
                t + 2.0,
            )
            board = as_part(board.cut(hole))
    parts = [
        _box(
            pi.header_u0,
            pi.header_u0 + pi.header_length,
            pi.header_v - pi.header_width / 2,
            pi.header_v + pi.header_width / 2,
            t,
            t + pi.header_base_height,
        )
    ]
    for b in pi.blocks:
        parts.append(
            _box(
                b.u - b.size_u / 2,
                b.u + b.size_u / 2,
                b.v - b.size_v / 2,
                b.v + b.size_v / 2,
                t,
                t + b.height,
            )
        )
    for u in (pi.csi_u, pi.dsi_u):
        parts.append(
            _box(
                u - pi.fpc_connector_width / 2,
                u + pi.fpc_connector_width / 2,
                0.0,
                pi.fpc_connector_depth,
                t,
                t + pi.fpc_connector_height,
            )
        )
    return as_part(board.fuse(*parts))


def pi5_model(pi: Pi5, step_path: Path | None = None) -> Part:
    """Pi 5 modeli, kart koordinatında. `step_path` (varsayılan: `Pi5.vendor_step`, depo köküne
    göreli, gitignore'lu) bir dosyaysa vekil yerine o resmi STEP yüklenir (orijin kartın alt
    yüzündeki köşe, u uzun kenar, v kısa kenar varsayılır); dosya yoksa vekil model."""
    path = step_path if step_path is not None else REPO_ROOT / pi.vendor_step
    if not path.is_file():
        return pi5_proxy(pi)
    model = as_part(import_step(path))
    if not model.solids():
        raise ValueError(f"{path}: STEP dosyasında katı yok")
    return model


def active_cooler_proxy(pi: Pi5) -> Part:
    """Active Cooler vekili (⚠), kart koordinatında: kartın üst yüzüne oturan kutu; hava girişi
    üst yüzdedir."""
    t = pi.board_thickness
    return _box(
        pi.cooler_u0,
        pi.cooler_u0 + pi.cooler_length,
        pi.cooler_v0,
        pi.cooler_v0 + pi.cooler_width,
        t,
        t + pi.cooler_height,
    )


def breakout_proxy(b: Breakout) -> Part:
    """Klemens kartı vekili (⚠ ölçü bilinmiyor), kart koordinatında (v = 0 Pi'ye bakan kenar):
    kart, M3 montaj delikleri, o kenara yakın erkek IDC başlığının taban plastiği, karşı uçta
    vidalı klemens sırası."""
    t = b.thickness
    board = _box(0.0, b.length, 0.0, b.height, 0.0, t)
    for u in (b.hole_inset, b.length - b.hole_inset):
        for v in (b.hole_inset, b.height - b.hole_inset):
            board = as_part(board.cut(cylinder((u, v, -1.0), (0.0, 0.0, 1.0), 1.65, t + 2.0)))
    header = _box(
        b.header_u_center - b.header_length / 2,
        b.header_u_center + b.header_length / 2,
        b.header_from_edge - b.header_width / 2,
        b.header_from_edge + b.header_width / 2,
        t,
        t + b.header_base_height,
    )
    terminals = _box(
        (b.length - b.terminal_length) / 2,
        (b.length + b.terminal_length) / 2,
        b.height - b.terminal_from_far_edge - b.terminal_depth,
        b.height - b.terminal_from_far_edge,
        t,
        t + b.terminal_height,
    )
    return as_part(board.fuse(header, terminals))


def fuse_holder_proxy(f: FuseHolder) -> Part:
    """Sigorta yuvası vekili: X boyunca uzun kutu (Y yükseklik, Z genişlik), orijinde ortalı."""
    return Box(f.length, f.height, f.width)


def capacitor_proxy(c: Capacitor) -> Part:
    """Kapasitör vekili: ekseni X, orijinde ortalı silindir."""
    return Rot(Y=90) * Cylinder(c.diameter / 2, c.length)
