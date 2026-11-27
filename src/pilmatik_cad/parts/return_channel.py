"""İade kanalı ve iade ağzı: −45° devrilen tablanın kayma yolunun devamı, ön yüze iner.

Koordinat: giriş ağzı + ray modülüyle aynı modül koordinatı (ön yüz y=0). Kanal tabla yatağının
plakaları arasında, tablanın −Y ucunda başlar (`parts.channel.exit_frame`) ve ağız düzlemine
(`ReturnChannel.mouth_y`) kadar iner; tabanı tabla beşiğinin yüzünün devamıdır.

Parçalar:
- `iade_kanali`: düz taban + iki duvar. Tabla tarafı açık oluktur (duvar `trough_wall_height`);
  `lid_start`'tan sonra duvarlar tünel yüksekliğine (D çapı + pay) çıkar ve tavanı taşır. Duvarlarda
  iç iskelete M3 bağlanma noktaları (#23), tepelerinde tavan vidası cepleri vardır.
- `iade_kanali_tavani`: düz levha, tünelin tavanı. Ayrı parçadır çünkü geniş tavan duvarlarla tek
  parça basılsaydı uzun köprü olurdu. İç yüzü yukarı basılır; ışık kesme yuvaları o yüzde açılır.

Işık kesme (`Params.return_mouth_light_block`), sert PLA kapak yok:
- `BRUSH_SEAL`: tavanda fırça şeridi tutucu yuvası; kıllar kanalı tabana kadar kapatır, pil
  geçerken kılları iter (`iade_firca_conta`, basılmaz, esner).
- `FELT_CURTAIN`: tavan, duvarlar ve tabanda ince yuva; keçe/EVA perde yatay yarıklı takılır
  (`iade_kece_perde`, basılmaz, esner).
- `OPEN_HOOD`: kapaksız siper; duvarlar ve tavan ağız düzleminin `hood_overhang` dışına uzar,
  taban ağızda biter, pil siperin altından aşağı çıkar.

Hazne yok: iade ağzının ön panelle (#28) eşleşen konumu `ReturnLayout.mouth` arayüzüdür.

Desteksiz baskı: kanal taban tablada, duvarlar dik; ağız düzleminin kestiği yüzler yukarı bakar.
Tavan düz yatar. Yuvalar baskıda dik ya da yukarı açıktır; Ø3.2 vida delikleri, Ø4 heat-set ve
Ø5.2 cepleri kısa köprüdür. Hood seçeneğinde duvar uzantıları tabansız ama tablaya oturur (duvarın
alt yüzü taban hizasındadır). İstisna yok.
"""

from __future__ import annotations

from dataclasses import dataclass

from build123d import Axis, Part

from pilmatik_cad.fasteners import Fastening, as_part, cylinder, joint_cut, print_pose
from pilmatik_cad.params import Params, ReturnMouthLightBlock
from pilmatik_cad.parts.channel import (
    OVERRUN,
    ChannelFrame,
    ChannelWidths,
    channel_widths,
    exit_frame,
    half_space_y,
    rect,
    side_prism,
)
from pilmatik_cad.parts.entry_rail import MountPoint

Pt = tuple[float, float]
# Kanal gövdesinin tavan vidası deliği: tavan levhasında geçiş deliği, duvarda cep.
LID_HOLE_OVERRUN = OVERRUN


@dataclass(frozen=True)
class ReturnMouth:
    """Ön panel arayüzü (#28): ağız düzlemindeki açıklık. Orta nokta X=0."""

    y: float
    width: float
    floor_z: float
    ceiling_z: float

    @property
    def height(self) -> float:
        return self.ceiling_z - self.floor_z


@dataclass(frozen=True)
class ReturnLayout:
    params: Params

    @property
    def frame(self) -> ChannelFrame:
        return exit_frame(self.params, side=-1, angle_deg=self.params.return_channel.angle_deg)

    @property
    def widths(self) -> ChannelWidths:
        return channel_widths(self.params)

    @property
    def hood(self) -> bool:
        return self.params.return_mouth_light_block is ReturnMouthLightBlock.OPEN_HOOD

    @property
    def clear_height(self) -> float:
        d = self.params.batteries.d.diameter
        assert d is not None
        return d + 2 * self.params.return_channel.clear_clearance

    @property
    def wall_cut_y(self) -> float:
        """Duvarların ve tavanın dış ucunun düzlemi: siperde ağzın dışında."""
        rc = self.params.return_channel
        return rc.mouth_y - rc.hood_overhang if self.hood else rc.mouth_y

    @property
    def u_floor_end(self) -> float:
        return self.frame.u_at_y(self.params.return_channel.mouth_y, 0.0)

    @property
    def u_ceiling_end(self) -> float:
        """Tavanın iç yüzünün ağız düzlemine eriştiği u."""
        return self.frame.u_at_y(self.params.return_channel.mouth_y, self.clear_height)

    @property
    def u_end(self) -> float:
        """Kanal gövdesinin kesiciden önceki uzunluğu: en uzak alt köşeyi de kapsar."""
        return self.frame.u_at_y(self.wall_cut_y, -self.params.channel.floor_thickness) + 5.0

    @property
    def u_station(self) -> float:
        """Fırça şeridi / keçe perdenin yüzey boyunca yeri."""
        return self.u_ceiling_end - self.params.light_block.station_from_mouth

    @property
    def mouth(self) -> ReturnMouth:
        rc = self.params.return_channel
        floor_z = self.frame.point(self.u_floor_end, 0.0)[1]
        ceiling_z = self.frame.point(self.u_ceiling_end, self.clear_height)[1]
        return ReturnMouth(rc.mouth_y, 2 * self.widths.inner_half, floor_z, ceiling_z)

    def mount_points(self) -> tuple[MountPoint, ...]:
        """İç iskelete bağlanma noktaları: her duvarın dış yüzünde iki M3 bağlantı cebi."""
        rc, w = self.params.return_channel, self.widths
        points = []
        for side, sign in (("sol", -1.0), ("sag", 1.0)):
            for i, u in enumerate(rc.mount_distances, start=1):
                y, z = self.frame.point(u, rc.mount_height)
                points.append(
                    MountPoint(
                        f"iade_kanali_{side}_{i}", (sign * w.outer_half, y, z), (-sign, 0.0, 0.0)
                    )
                )
        return tuple(points)

    def lid_screw_distances(self) -> tuple[float, ...]:
        rc = self.params.return_channel
        length = self.u_ceiling_end - rc.lid_start
        return tuple(rc.lid_start + f * length for f in rc.lid_screw_fractions)

    def mount_fastenings(self) -> tuple[Fastening, ...]:
        up = self.frame.normal3()
        through = self.widths.wall_thickness
        return tuple(
            Fastening(m.name, m.position, m.axis_into, through, up) for m in self.mount_points()
        )

    def lid_fastenings(self) -> tuple[Fastening, ...]:
        """Tavan vidaları: duvar tepesinde cep, vida tavandan girer (aşağı)."""
        frame, w = self.frame, self.widths
        n = frame.normal
        down = (0.0, -n[0], -n[1])
        through = self.clear_height + self.params.channel.floor_thickness
        result = []
        for side, sign in (("sol", -1.0), ("sag", 1.0)):
            for i, u in enumerate(self.lid_screw_distances(), start=1):
                y, z = frame.point(u, self.clear_height)
                result.append(
                    Fastening(
                        f"iade_tavan_{side}_{i}",
                        (sign * w.wall_center, y, z),
                        down,
                        through,
                        frame.normal3(),
                        grip=self.params.return_channel.lid_thickness,
                    )
                )
        return tuple(result)

    def fastenings(self) -> tuple[Fastening, ...]:
        return (*self.mount_fastenings(), *self.lid_fastenings())

    # --- Işık kesme ölçüleri ------------------------------------------------------------------

    @property
    def felt_slot_thickness(self) -> float:
        return self.params.light_block.felt_thickness + self.params.tolerances.fit_clearance

    @property
    def felt_half_width(self) -> float:
        return self.widths.inner_half + self.params.light_block.felt_wall_depth


def mount_points(params: Params) -> tuple[MountPoint, ...]:
    return ReturnLayout(params).mount_points()


def _felt_slot(lay: ReturnLayout, n0: float, n1: float) -> Part:
    u, t = lay.u_station, lay.felt_slot_thickness
    return side_prism(
        lay.frame, rect(u - t / 2, u + t / 2, n0, n1), -lay.felt_half_width, lay.felt_half_width
    )


def return_channel_assembled(params: Params) -> Part:
    """İade kanalı gövdesi (modül koordinatı)."""
    lay = ReturnLayout(params)
    rc, w, frame = params.return_channel, lay.widths, lay.frame
    ft = params.channel.floor_thickness
    h, h_trough, u_end = lay.clear_height, rc.trough_wall_height, lay.u_end
    floor = side_prism(frame, rect(0.0, u_end, -ft, 0.0), -w.outer_half, w.outer_half)
    floor = floor.cut(half_space_y(rc.mouth_y, keep_greater=True))
    wall_profile = [
        (0.0, -ft),
        (u_end, -ft),
        (u_end, h),
        (rc.lid_start, h),
        (rc.lid_start, h_trough),
        (0.0, h_trough),
    ]
    walls = [
        side_prism(frame, wall_profile, w.inner_half, w.outer_half),
        side_prism(frame, wall_profile, -w.outer_half, -w.inner_half),
    ]
    walls = [wall.cut(half_space_y(lay.wall_cut_y, keep_greater=True)) for wall in walls]
    body = floor.fuse(*walls)
    cuts = [
        joint_cut(params, f, params.entry_module.heat_set_depth_extra) for f in lay.fastenings()
    ]
    if params.return_mouth_light_block is ReturnMouthLightBlock.FELT_CURTAIN:
        cuts.append(_felt_slot(lay, -params.light_block.felt_floor_depth, h + OVERRUN))
    return as_part(body.cut(*cuts).clean())


def return_channel(params: Params) -> Part:
    """İade kanalı, baskı yönünde: taban tablada, duvarlar dik."""
    return print_pose(return_channel_assembled(params), Axis.X, -params.return_channel.angle_deg)


def return_lid_assembled(params: Params) -> Part:
    """İade kanalı tavanı (modül koordinatı): duvar tepelerine oturur."""
    lay = ReturnLayout(params)
    rc, w, frame, lb = params.return_channel, lay.widths, lay.frame, params.light_block
    h, t = lay.clear_height, rc.lid_thickness
    plate = side_prism(frame, rect(rc.lid_start, lay.u_end, h, h + t), -w.outer_half, w.outer_half)
    plate = plate.cut(half_space_y(lay.wall_cut_y, keep_greater=True))
    hole_r = (params.fasteners.m3 + params.tolerances.hole_clearance) / 2
    cuts: list[Part] = []
    for f in lay.lid_fastenings():
        y, z = f.position[1], f.position[2]
        low = (y - frame.normal[0] * LID_HOLE_OVERRUN, z - frame.normal[1] * LID_HOLE_OVERRUN)
        cuts.append(
            cylinder((f.position[0], *low), frame.normal3(), hole_r, t + 2 * LID_HOLE_OVERRUN)
        )
    u, fit = lay.u_station, params.tolerances.fit_clearance
    match params.return_mouth_light_block:
        case ReturnMouthLightBlock.BRUSH_SEAL:
            half = lb.brush_holder_width / 2 + fit
            cuts.append(
                side_prism(
                    frame,
                    rect(u - half, u + half, h - OVERRUN, h + lb.brush_holder_depth),
                    -w.inner_half,
                    w.inner_half,
                )
            )
        case ReturnMouthLightBlock.FELT_CURTAIN:
            cuts.append(_felt_slot(lay, h - OVERRUN, h + lb.felt_lid_depth))
        case ReturnMouthLightBlock.OPEN_HOOD:
            pass
    return as_part(plate.cut(*cuts).clean())


def return_lid(params: Params) -> Part:
    """Tavan, baskı yönünde: iç yüz yukarı (yuvalar yukarı açık), dış yüz tablada."""
    return print_pose(return_lid_assembled(params), Axis.X, 180.0 - params.return_channel.angle_deg)


def brush_seal_reference(params: Params) -> Part:
    """Fırça şeridi: tavan yuvasında tutucu + kanalı tabana kadar kapatan kıllar (esner)."""
    lay = ReturnLayout(params)
    w, frame, lb = lay.widths, lay.frame, params.light_block
    h, u = lay.clear_height, lay.u_station
    hw = lb.brush_holder_width / 2
    holder = side_prism(
        frame, rect(u - hw, u + hw, h, h + lb.brush_holder_depth), -w.inner_half, w.inner_half
    )
    bt = lb.brush_bristle_thickness / 2
    bristles = side_prism(
        frame, rect(u - bt, u + bt, lb.brush_floor_gap, h), -w.inner_half, w.inner_half
    )
    return as_part(holder.fuse(bristles))


def felt_curtain_reference(params: Params) -> Part:
    """Keçe/EVA perde: tavan, duvar ve taban yuvalarına girer; ortasında yatay yarık (esner)."""
    lay = ReturnLayout(params)
    lb, frame = params.light_block, lay.frame
    h, u, t = lay.clear_height, lay.u_station, lb.felt_thickness / 2
    half = lay.felt_half_width
    sheet = side_prism(
        frame, rect(u - t, u + t, -lb.felt_floor_depth, h + lb.felt_lid_depth), -half, half
    )
    mid = h / 2
    slit = side_prism(
        frame,
        rect(u - 1.0, u + 1.0, mid - lb.felt_slit_height / 2, mid + lb.felt_slit_height / 2),
        -(lay.widths.inner_half - lb.felt_slit_margin),
        lay.widths.inner_half - lb.felt_slit_margin,
    )
    return as_part(sheet.cut(slit))
