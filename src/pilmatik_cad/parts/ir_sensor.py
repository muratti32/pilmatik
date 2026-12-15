"""IR engel sensörleri (FC-51 / MH-B) ve tutucuları: IR1 tablada, IR2 olukta (#30).

Sensör yansımalıdır: iki LED (şeffaf verici, siyah alıcı) aynı karttadır ve kanalın sol (−X)
duvarındaki iki Ø5.2 delikten içeri bakar; karşı duvar kartı yansıtmasın diye mat siyah
basılır, karşıdaki delik ışık tuzağıdır (açık kalır). İki delik arasında duvar eti kalır: verici
ışığı duvarın içinden doğrudan alıcıya sızmaz.

Kart LED eksenine paraleldir; LED'ler duvara dik bakınca kart duvardan dışarı, iskeletin
penceresinden geçerek uzanır ve iskeletin dış yüzüne iki M3 ile bağlanan tutucuda (`ir_sensor_
tutucu`) durur. Tutucu: flanş (iskelete yaslanır, kartın geçtiği pencere) + yatak (kartın altında,
iki ray ve iki yan dudak). Kart montaj deliğinden M3×8 vida ile yatağa bağlanır; vida yataktaki
yarıktan geçer, somun alttaki altıgen kanalda kayar ama dönmez. Yarık, aynı tutucunun IR1'de ve
IR2'de kartı farklı derinlikte tutmasını sağlar; LED ucu kanal iç yüzünden en az
`IRModule.lens_recess` geride durur.

Yerel koordinat (modül ve tutucu): x' algılama yönü (+X, kanala doğru), y' LED'lerin dizildiği
yön (tablada +Y, olukta kayma yönü), z' kart normali (bileşen yüzü). Modülün orijini kartın ön
kenarı, LED eksenlerinin ortası; tutucunun orijini aynı eksen üstünde iskeletin dış yüzü.

IR3 (hazne dolu) aynı modül ve aynı tutucuyla hazne (#25) modeline bağlanacak; yeri hazne
modellenince belirlenir.

Baskı yönü (tutucu): yatağın alt yüzü tablada, flanş dik. Somun kanalı alttan açık, flanş vida
delikleri yatay Ø3.2 kısa köprü, pencerenin tavanı kısa köprüdür. İstisna yok.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from build123d import Axis, Box, Location, Part, Plane

from pilmatik_cad.fasteners import Fastening, as_part, cylinder, print_pose
from pilmatik_cad.params import Params
from pilmatik_cad.parts.chute import ChuteLayout
from pilmatik_cad.parts.tray import TrayLayout

Vec3 = tuple[float, float, float]
Rect = tuple[float, float, float, float]  # y0, y1, z0, z1

IR_HOLDER_PART = "ir_sensor_tutucu"
IR_MODULE_ITEM = "IR engel sensörü modülü (FC-51 / MH-B, LM393, 3.3–5 V)"
IR_BOARD_SCREW_LENGTH = 8.0


@dataclass(frozen=True)
class IrSite:
    """Bir sensörün yeri: duvarların |x|'i, LED eksenlerinin ortası (y, z), LED dizilim yönü."""

    name: str
    host: str
    wall_inner: float
    wall_outer: float
    center: tuple[float, float]
    pair_dir: tuple[float, float]

    @property
    def x_dir(self) -> Vec3:
        return (1.0, 0.0, 0.0)

    @property
    def y_dir(self) -> Vec3:
        return (0.0, *self.pair_dir)

    @property
    def z_dir(self) -> Vec3:
        dy, dz = self.pair_dir
        return (0.0, -dz, dy)

    def led_centers(self, params: Params) -> tuple[tuple[float, float], ...]:
        """İki LED ekseninin (y, z) noktaları."""
        h = params.ir.led_pitch / 2
        (cy, cz), (dy, dz) = self.center, self.pair_dir
        return ((cy - h * dy, cz - h * dz), (cy + h * dy, cz + h * dz))

    def lens_x(self, params: Params) -> float:
        """LED uçlarının x'i (sol duvar, negatif)."""
        return self.board_front_x(params) + params.ir.led_reach

    def board_front_x(self, params: Params) -> float:
        """Kart ön kenarının x'i: mercek iç yüzden en az `lens_recess` geride, kart duvarın
        dış yüzünden en az `wall_gap` uzakta (kalın duvarda mercek daha geride kalır)."""
        ir = params.ir
        by_lens = self.wall_inner + ir.lens_recess + ir.led_reach
        return -max(by_lens, self.wall_outer + ir.wall_gap)

    def module_location(self, params: Params) -> Location:
        origin = (self.board_front_x(params), *self.center)
        return Plane(origin=origin, x_dir=self.x_dir, z_dir=self.z_dir).location

    def holder_location(self, skeleton_outer_x: float) -> Location:
        origin = (-skeleton_outer_x, *self.center)
        return Plane(origin=origin, x_dir=self.x_dir, z_dir=self.z_dir).location

    def module_offset(self, params: Params, skeleton_outer_x: float) -> float:
        """Kart ön kenarının tutucu yerel x''i (iskeletin dış yüzünden içeri)."""
        return self.board_front_x(params) + skeleton_outer_x

    def check(self, params: Params) -> None:
        if -self.lens_x(params) > self.wall_outer:
            raise ValueError(f"{self.name}: LED'ler duvar deliğine ulaşmıyor")


def ir_sites(params: Params) -> tuple[IrSite, ...]:
    """IR1 (tabla yatağının sol plakası) ve IR2 (oluğun sol duvarı)."""
    tray = TrayLayout(params)
    py, pz = tray.pivot
    chute = ChuteLayout(params)
    w = chute.widths
    d = chute.frame.direction
    norm = math.hypot(*d)
    sites = (
        IrSite(
            "ir1",
            "tabla_yatagi",
            tray.wall_x,
            tray.wall_x + params.tray.plate_thickness,
            (py, pz + tray.beam_z_rel),
            (1.0, 0.0),
        ),
        IrSite(
            "ir2", "oluk", w.inner_half, w.outer_half, chute.beam_point, (d[0] / norm, d[1] / norm)
        ),
    )
    for s in sites:
        s.check(params)
    return sites


@dataclass(frozen=True)
class HolderLayout:
    """Tutucunun yerel ölçüleri (x' ≤ 0 iskeletin dışı)."""

    params: Params

    @property
    def board_bottom(self) -> float:
        ir = self.params.ir
        return -ir.led_axis_above_board - ir.board_thickness

    @property
    def bed_top(self) -> float:
        return self.board_bottom - self.params.ir_holder.rail_height

    @property
    def bed_bottom(self) -> float:
        return self.bed_top - self.params.ir_holder.bed_thickness

    @property
    def window(self) -> Rect:
        """Kartın (LED, bileşen) geçtiği pencere, yerel (y', z')."""
        ir, h = self.params.ir, self.params.ir_holder
        half = ir.board_width / 2 + h.side_clearance + h.window_margin
        top = self.board_bottom + ir.height + h.window_margin
        return (-half, half, self.board_bottom - h.window_margin, top)

    @property
    def lip_inner(self) -> float:
        return self.params.ir.board_width / 2 + self.params.ir_holder.side_clearance

    @property
    def bed_half(self) -> float:
        return self.lip_inner + self.params.ir_holder.lip_thickness

    @property
    def screw_y(self) -> float:
        """Flanş vidalarının |y'|'i: iskeletteki ped pencereye `OPENING_MARGIN` kadar uzak."""
        rim = self.params.skeleton.rim_width
        return self.window[1] + 1.0 + rim / 2

    @property
    def flange_half_y(self) -> float:
        return self.screw_y + self.params.skeleton.rim_width / 2

    @property
    def flange_top(self) -> float:
        return max(self.params.skeleton.rim_width / 2, self.window[3] + 2.0)

    def bed_x_range(self, offsets: tuple[float, ...]) -> tuple[float, float]:
        ir = self.params.ir
        back = min(o - ir.board_length for o in offsets)
        return (back - self.params.ir_holder.bed_overhang, 0.0)

    def slot_x_range(self, offsets: tuple[float, ...]) -> tuple[float, float]:
        ir, h = self.params.ir, self.params.ir_holder
        holes = [o - ir.board_length + ir.hole_from_back for o in offsets]
        r = (self.params.fasteners.m3 + self.params.tolerances.hole_clearance) / 2
        return (min(holes) - r - h.slot_margin, max(holes) + r + h.slot_margin)

    def flange_fastenings_local(self) -> tuple[tuple[float, float], ...]:
        """Flanş vidalarının yerel (y', z') noktaları."""
        return ((-self.screw_y, 0.0), (self.screw_y, 0.0))


def _box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part:
    return Box(x1 - x0, y1 - y0, z1 - z0).moved(
        Location(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    )


def holder_offsets(params: Params, skeleton_outer_x: float) -> tuple[float, ...]:
    return tuple(s.module_offset(params, skeleton_outer_x) for s in ir_sites(params))


def holder_local(params: Params, skeleton_outer_x: float) -> Part:
    """Tutucu, yerel koordinatta (x' = 0 iskeletin dış yüzü)."""
    lay = HolderLayout(params)
    h, fs, tol = params.ir_holder, params.fasteners, params.tolerances
    offsets = holder_offsets(params, skeleton_outer_x)
    ft = h.flange_thickness
    wy0, wy1, wz0, wz1 = lay.window
    flange = _box(-ft, 0.0, -lay.flange_half_y, lay.flange_half_y, lay.bed_bottom, lay.flange_top)
    flange = flange.cut(_box(-ft - 1.0, 1.0, wy0, wy1, wz0, wz1))
    bx0, bx1 = lay.bed_x_range(offsets)
    bed = _box(bx0, bx1, -lay.bed_half, lay.bed_half, lay.bed_bottom, lay.bed_top)
    w = params.ir.board_width / 2
    rails = [
        _box(
            bx0,
            bx1,
            sign * w - (h.rail_width if sign > 0 else 0.0),
            sign * w + (0.0 if sign > 0 else h.rail_width),
            lay.bed_top,
            lay.board_bottom,
        )
        for sign in (-1.0, 1.0)
    ]
    lip_top = lay.board_bottom + params.ir.board_thickness
    lips = [
        _box(bx0, bx1, -lay.bed_half, -lay.lip_inner, lay.bed_top, lip_top),
        _box(bx0, bx1, lay.lip_inner, lay.bed_half, lay.bed_top, lip_top),
    ]
    body = flange.fuse(bed, *rails, *lips)
    # Kart vidası yarığı ve somun kanalı (alttan açık, dönmez).
    sx0, sx1 = lay.slot_x_range(offsets)
    r = (fs.m3 + tol.hole_clearance) / 2
    cuts = [
        _box(sx0 + r, sx1 - r, -r, r, lay.bed_bottom - 1.0, lay.bed_top + 1.0),
        cylinder((sx0 + r, 0.0, lay.bed_bottom - 1.0), (0.0, 0.0, 1.0), r, h.bed_thickness + 2.0),
        cylinder((sx1 - r, 0.0, lay.bed_bottom - 1.0), (0.0, 0.0, 1.0), r, h.bed_thickness + 2.0),
    ]
    af = fs.m3_nut_across_flats + tol.nut_clearance
    nut_depth = fs.m3_nut_thickness + 0.4
    corner = af / 2 / math.cos(math.radians(30))
    cuts.append(
        _box(
            sx0 + r - corner,
            sx1 - r + corner,
            -af / 2,
            af / 2,
            lay.bed_bottom - 1.0,
            lay.bed_bottom + nut_depth,
        )
    )
    # Flanş vida delikleri.
    hole_r = (fs.m3 + tol.hole_clearance) / 2
    for y, z in lay.flange_fastenings_local():
        cuts.append(cylinder((-ft - 1.0, y, z), (1.0, 0.0, 0.0), hole_r, ft + 2.0))
    return as_part(body.cut(*cuts).clean())


def holder_assembled(params: Params, site: IrSite, skeleton_outer_x: float) -> Part:
    return holder_local(params, skeleton_outer_x).moved(site.holder_location(skeleton_outer_x))


def holder_part(params: Params, skeleton_outer_x: float) -> Part:
    """Tutucu, baskı yönünde: yatağın alt yüzü tablada, flanş dik."""
    return print_pose(holder_local(params, skeleton_outer_x), Axis.X, 0.0)


def holder_fastenings(
    params: Params, site: IrSite, skeleton_outer_x: float
) -> tuple[Fastening, ...]:
    """Flanş vidalarının iskelet dış yüzündeki cepleri (çerçeve içine, +X)."""
    lay = HolderLayout(params)
    loc = site.holder_location(skeleton_outer_x)
    out = []
    for k, (y, z) in enumerate(lay.flange_fastenings_local(), start=1):
        p = loc * Location((0.0, y, z))
        pos = p.position
        out.append(
            Fastening(
                f"{site.name}_tutucu_{k}",
                (pos.X, pos.Y, pos.Z),
                (1.0, 0.0, 0.0),
                params.skeleton.frame_thickness,
                (1.0, 0.0, 0.0),
                grip=params.ir_holder.flange_thickness,
            )
        )
    return tuple(out)


def window_rect(params: Params, site: IrSite) -> Rect:
    """İskelet penceresi (y, z): tutucu penceresinin dünya koordinatındaki sınır kutusu."""
    y0, y1, z0, z1 = HolderLayout(params).window
    (cy, cz), (dy, dz) = site.center, site.pair_dir
    ys, zs = [], []
    for a in (y0, y1):
        for b in (z0, z1):
            ys.append(cy + a * dy - b * dz)
            zs.append(cz + a * dz + b * dy)
    return (min(ys), max(ys), min(zs), max(zs))


def board_screw_axis(params: Params, site: IrSite, skeleton_outer_x: float) -> tuple[Vec3, Vec3]:
    """Kart vidasının baş oturduğu nokta (kartın üst yüzü, delik ekseni) ve -z' yönü."""
    ir = params.ir
    off = site.module_offset(params, skeleton_outer_x)
    x = off - ir.board_length + ir.hole_from_back
    loc = site.holder_location(skeleton_outer_x) * Location((x, 0.0, -ir.led_axis_above_board))
    p = loc.position
    dy, dz = site.pair_dir
    return (p.X, p.Y, p.Z), (0.0, dz, -dy)


__all__ = [
    "IR_HOLDER_PART",
    "IR_MODULE_ITEM",
    "HolderLayout",
    "IrSite",
    "holder_assembled",
    "holder_fastenings",
    "holder_part",
    "ir_sites",
    "window_rect",
]
