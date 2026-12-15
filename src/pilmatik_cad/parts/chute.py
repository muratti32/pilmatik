"""Oluk: +45° devrilen tablanın kayma yolunun devamı, hazneye iner; IR2 ışını oluğun içinden geçer.

Koordinat: giriş ağzı + ray modülüyle aynı modül koordinatı. Oluk tabla yatağının plakaları
arasına girer ve tablanın +Y ucunda başlar (`parts.channel.exit_frame`): tabanı tabla beşiğinin
yüzünün devamıdır, `Channel.floor_drop` aşağıda; pil tablayı terk edince doğrudan oluğa kayar.

`oluk` tek parça: düz taban, iki duvar. Sol duvarda IR2 (FC-51 yansımalı modül) için kayma
yönünde dizili iki LED deliği (tabandan `Chute.ir2_beam_height` yukarıda; sağ duvardaki eşleri
ışık tuzağı) ve dış yüzde iç
iskelete M3 bağlanma noktaları (#23) vardır. Işın yüksekliği AAA çapından (10.5) düşük olduğu için
yatay yatan AAA oluğun neresinde ve nasıl dönmüş olursa olsun ışını keser; D pil (boy 61.5)
oluğa sığar (iç genişlik = D boyu + 2 × `Channel.side_clearance`).

Hazne arayüzü (#25): `ChuteLayout.outlet` taban ucunun üst kenarının orta noktasını, kayma
yönünü ve iç genişliği verir; kova ağzı pilin oluk ucundan düşeceği yere göre yerleştirilir.

Baskı yönü: taban tablada, duvarlar dik. Katman çizgileri pilin kayma yönüne paraleldir. Desteksiz:
bütün yüzler dik ya da yatay; Ø5.2 IR delikleri ve Ø4 heat-set cepleri yatay silindir (kısa köprü).
İstisna yok.
"""

from __future__ import annotations

from dataclasses import dataclass

from build123d import Axis, Part

from pilmatik_cad.fasteners import Fastening, as_part, cylinder, joint_cut, print_pose
from pilmatik_cad.params import Params
from pilmatik_cad.parts.channel import (
    OVERRUN,
    ChannelFrame,
    ChannelWidths,
    channel_widths,
    exit_frame,
    rect,
    side_prism,
)
from pilmatik_cad.parts.entry_rail import MountPoint

Pt = tuple[float, float]


@dataclass(frozen=True)
class ChuteOutlet:
    """Hazne arayüzü: oluk tabanının ucu (üst yüz, orta nokta) ve kayma yönü."""

    center: tuple[float, float, float]
    direction: Pt
    inner_width: float
    wall_height: float


@dataclass(frozen=True)
class ChuteLayout:
    params: Params

    @property
    def frame(self) -> ChannelFrame:
        return exit_frame(self.params, side=1, angle_deg=self.params.chute.angle_deg)

    @property
    def widths(self) -> ChannelWidths:
        return channel_widths(self.params)

    @property
    def beam_point(self) -> Pt:
        """IR2 ışınının (y, z) noktası (ışın X'e paralel)."""
        c = self.params.chute
        return self.frame.point(c.ir2_distance, c.ir2_beam_height)

    @property
    def outlet(self) -> ChuteOutlet:
        c = self.params.chute
        y, z = self.frame.point(c.length, 0.0)
        return ChuteOutlet(
            (0.0, y, z), self.frame.direction, 2 * self.widths.inner_half, c.wall_height
        )

    def mount_points(self) -> tuple[MountPoint, ...]:
        """İç iskelete bağlanma noktaları: her duvarın dış yüzünde iki M3 bağlantı cebi."""
        c, w = self.params.chute, self.widths
        points = []
        for side, sign in (("sol", -1.0), ("sag", 1.0)):
            for i, frac in enumerate(c.mount_fractions, start=1):
                y, z = self.frame.point(frac * c.length, c.mount_height)
                points.append(
                    MountPoint(f"oluk_{side}_{i}", (sign * w.outer_half, y, z), (-sign, 0.0, 0.0))
                )
        return tuple(points)

    def fastenings(self) -> tuple[Fastening, ...]:
        up = self.frame.normal3()
        through = self.widths.wall_thickness
        return tuple(
            Fastening(m.name, m.position, m.axis_into, through, up) for m in self.mount_points()
        )


def mount_points(params: Params) -> tuple[MountPoint, ...]:
    return ChuteLayout(params).mount_points()


def chute_assembled(params: Params) -> Part:
    """Oluk (modül koordinatı)."""
    lay = ChuteLayout(params)
    c, w, frame = params.chute, lay.widths, lay.frame
    ft = params.channel.floor_thickness
    outer = side_prism(frame, rect(0.0, c.length, -ft, c.wall_height), -w.outer_half, w.outer_half)
    hollow = side_prism(
        frame,
        rect(-OVERRUN, c.length + OVERRUN, 0.0, c.wall_height + OVERRUN),
        -w.inner_half,
        w.inner_half,
    )
    # IR2: FC-51 modülünün iki LED deliği sol duvarda; aynı delikler sağ duvarda ışık tuzağı.
    r = (params.ir.led_diameter + params.tolerances.fit_clearance) / 2
    h = params.ir.led_pitch / 2
    (by, bz), (dy, dz) = lay.beam_point, frame.direction
    ir_holes = [
        cylinder(
            (-w.outer_half - OVERRUN, by + k * h * dy, bz + k * h * dz),
            (1.0, 0.0, 0.0),
            r,
            2 * w.outer_half + 2 * OVERRUN,
        )
        for k in (-1.0, 1.0)
    ]
    cuts = [
        *ir_holes,
        *(joint_cut(params, f, params.entry_module.heat_set_depth_extra) for f in lay.fastenings()),
    ]
    return as_part(outer.cut(hollow).cut(*cuts).clean())


def chute(params: Params) -> Part:
    """Oluk, baskı yönünde: taban tablada, duvarlar dik."""
    return print_pose(chute_assembled(params), Axis.X, params.chute.angle_deg)
