"""Oluk ve iade kanalının ortak yerleşimi: tabla yüzeyinin devamında kayma yolu.

Kanal, tablanın devrik ucundan (`Channel.start_gap` ötede) başlar; tabanı tabla yüzeyinin
devamından `Channel.floor_drop` aşağıdadır. Yerel koordinat: `u` taban boyunca (kayma yönü),
`n` tabana dik (yukarı), `x` modülün X'i. Taban üstü n=0'dadır, alt yüz n=-`floor_thickness`.
Parçalar yan kesitleri (u, n) çokgen olarak X boyunca uzatılarak üretilir; `ChannelFrame`
(u, n) noktalarını modül koordinatına (y, z) taşır.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from build123d import Part

from pilmatik_cad.fasteners import heat_set_depth, prism_x
from pilmatik_cad.params import Params
from pilmatik_cad.parts.tray import TrayLayout

Pt = tuple[float, float]
Vec3 = tuple[float, float, float]
# Kesici katılar kanalın uçlarından bu kadar taşar (yüzeyleri temiz keser).
OVERRUN = 1.0


@dataclass(frozen=True)
class ChannelFrame:
    """Kanal tabanının üst yüzünün (y, z) çizgisi: `start` u=0 noktası, aşağı doğru iner."""

    start: Pt
    angle_deg: float
    toward_plus_y: bool

    @property
    def direction(self) -> Pt:
        a = math.radians(self.angle_deg)
        return (math.cos(a), -math.sin(a)) if self.toward_plus_y else (-math.cos(a), -math.sin(a))

    @property
    def normal(self) -> Pt:
        a = math.radians(self.angle_deg)
        return (math.sin(a), math.cos(a)) if self.toward_plus_y else (-math.sin(a), math.cos(a))

    def point(self, u: float, n: float) -> Pt:
        d, nrm = self.direction, self.normal
        return (self.start[0] + u * d[0] + n * nrm[0], self.start[1] + u * d[1] + n * nrm[1])

    def u_at_y(self, y: float, n: float = 0.0) -> float:
        """Tabana `n` uzaklıktaki paralel çizginin `y` düzlemini kestiği u."""
        d, nrm = self.direction, self.normal
        return (y - self.start[0] - n * nrm[0]) / d[0]

    def normal3(self) -> Vec3:
        return (0.0, *self.normal)


@dataclass(frozen=True)
class ChannelWidths:
    """İç ve dış yarı genişlik, duvar kalınlığı."""

    inner_half: float
    outer_half: float

    @property
    def wall_thickness(self) -> float:
        return self.outer_half - self.inner_half

    @property
    def wall_center(self) -> float:
        return (self.inner_half + self.outer_half) / 2


def channel_widths(params: Params) -> ChannelWidths:
    """İç genişlik D pil boyuna, dış genişlik tabla yatağı plakalarına göre.

    Duvar, heat-set cebine ve IR cebine yetmiyorsa kanal çizilmez (sessiz hata yok).
    """
    ch = params.channel
    d_length = params.batteries.d.length
    assert d_length is not None
    inner = d_length / 2 + ch.side_clearance
    outer = TrayLayout(params).wall_x - ch.plate_gap
    widths = ChannelWidths(inner, outer)
    need = heat_set_depth(params, params.entry_module.heat_set_depth_extra) + ch.wall_skin
    if widths.wall_thickness < need:
        raise ValueError(
            f"kanal duvarı {widths.wall_thickness:.2f} mm, heat-set cebi için en az {need:.2f} mm "
            "gerekir: Channel.side_clearance'ı azalt ya da plakalar arasını (servo) aç"
        )
    return widths


def exit_frame(params: Params, side: int, angle_deg: float) -> ChannelFrame:
    """Tablanın `side` yönündeki (+1 hazne, -1 iade) devrilmiş ucunun devamında kanal çerçevesi."""
    lay = TrayLayout(params)
    ch = params.channel
    tilt = side * max(params.tray.positions_deg)
    valley = lay.tilted_point((0.0, lay.axis_below_cradle), tilt)
    tip = lay.tilted_point((side * lay.half_width, lay.edge_z), tilt)
    length = math.dist(valley, tip)
    d = ((tip[0] - valley[0]) / length, (tip[1] - valley[1]) / length)
    n = (-d[1], d[0]) if side > 0 else (d[1], -d[0])
    start = (
        tip[0] + ch.start_gap * d[0] - ch.floor_drop * n[0],
        tip[1] + ch.start_gap * d[1] - ch.floor_drop * n[1],
    )
    return ChannelFrame(start, angle_deg, toward_plus_y=side > 0)


def face_angle_deg(params: Params) -> float:
    """Tabla +45° devrilmişken beşik yüzünün yatayla açısı."""
    return max(params.tray.positions_deg) - params.tray.v_cradle_angle_deg


def side_prism(frame: ChannelFrame, polygon: Sequence[Pt], x0: float, x1: float) -> Part:
    """(u, n) çokgenini modül koordinatına taşıyıp X boyunca x0'dan x1'e uzatır."""
    return prism_x([frame.point(u, n) for u, n in polygon], x0, x1)


def rect(u0: float, u1: float, n0: float, n1: float) -> list[Pt]:
    return [(u0, n0), (u1, n0), (u1, n1), (u0, n1)]


def half_space_y(y_limit: float, keep_greater: bool, reach: float = 2000.0) -> Part:
    """Büyük bir kutu: kesilirse y_limit'in bir yanı silinir. `keep_greater` ise y < y_limit
    tarafı kesici katıdır (y ≥ y_limit kalır)."""
    lo, hi = (y_limit - reach, y_limit) if keep_greater else (y_limit, y_limit + reach)
    return prism_x([(lo, -reach), (hi, -reach), (hi, reach), (lo, reach)], -reach, reach)
