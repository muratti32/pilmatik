"""Elektronik tablası (#26): Pi 5, klemens kartı, sigorta yuvası ve servo kapasitörünü taşıyan
havalandırmalı PETG levha; iskeletin arka kenarına M3 vidalarla bağlanır.

Koordinat: iskeletle aynı (modül koordinatı; orijin ağız tabanının ön yüzdeki orta noktası, X
genişlik, Y içeri, Z yukarı). Levha X'e ve Z'ye paralel dikey bir plaka: arka yüzü iskeletin arka
kenar çubuklarına (`SkeletonLayout.rear_y`) yaslanır, öne (+Y) bakan yüzünde kartlar durur. Kasa
yüksekliğini ve genişliğini büyütmez: levha iskeletin arka bölümünün (kova hacminin üstü, kubbe
tabanının altı) X ve Z aralığındadır; en uzak nokta (Active Cooler girişinin önü) kova hacminin
arka yüzünden içeridedir.

Yerleşim (levhaya önden bakış, +X sağda):
- Pi 5 yatay durur, bağlantı kenarı (USB-C, micro-HDMI, CSI/DSI) yukarıda. Kamera CSI'ya, ekran
  DSI'ya takılır; kablolar kartın üstünden yukarı çıkar, 40 pin başlığı aşağıdadır. Kart, CSI
  konnektörü kamera kablosunun kubbeden çıktığı X'te (x = 0) olacak biçimde kayar: yassı kablo
  yan yana bükülmez, yalnız X eksenli bükülür (`Camera.min_bend_radius`).
- Kamera kablosu kubbeden (`DomeLayout.cable_exit`, +Y) çıkıp levhanın üstünden geçer,
  `Camera.bend_radius` yarıçaplı yayla aşağı döner ve CSI konnektörüne düz girer. Levha kablonun
  altında kalır.
- 40 pin başlığın altında `Pi5.gpio_edge_clearance` (2 cm) boşluk: IDC şerit kablo başlıktan
  aşağı, dışa çıkar ve klemens kartının erkek başlığına iner. Kablo Active Cooler'ın ve CSI/DSI
  kablolarının üstünden geçmez (CSI/DSI yukarı, IDC aşağı).
- Active Cooler'ın hava girişi (kartın üst yüzünün karşısı) `Pi5.cooler_inlet_clearance` kadar
  açık kalır (`ElectronicsLayout.reserved_volumes`); arka panel (#28) buna uyar.
- Klemens kartı (breakout) Pi'nin altında, kartın alt yüzü Pi ile aynı seviyede, dört M3 taşıyıcıya
  (heat-set ya da somun yuvası) vidalanır. Servo kapasitörü kartın yanındadır (servo klemensine
  yakın), sigorta yuvası Pi'nin sağ altında; ikisi X boyunca yatar ve kablo bağıyla bağlanır.
  5 V DC jak arka panelde olur (#28/#29): burada yalnız jak kablosunun sigorta yuvasına geldiği
  nokta (`ElectronicsLayout.dc_jack_lead`) arayüzdür.
- Havalandırma: altta giriş yarıkları (Pi'nin altında ve sağ altta); çıkış üstte arka panelde
  (#28).
- Ekran DSI kablosu: Pi'nin DSI konnektöründen yukarı çıkar (`ElectronicsLayout.dsi_exit`),
  öbür ucu ekran çerçevesinde (#27).

Pi 5, M2.5 dişi–dişi altıgen aralayıcılara (levhada altıgen oturma yuvası) oturur; aralayıcılar
levhaya arkadan havşaya gömülen M2.5 vidayla, Pi aralayıcılara üstten M2.5 vidayla bağlanır.
Levhanın arka yüzünde hiçbir şey taşmaz (vida başları havşada).

Baskı yönü ve desteksiz baskı: levha arka yüzüyle tablaya yatar (düz taban), bütün özellikler
yukarı büyür: taşıyıcılar, aralayıcı yuvaları, klemens heat-set cepleri ve eyerler yukarıdan açılır;
yarıklar ve delikler baskı yönünde düz geçer. Tek sarkma, arka yüzdeki havşa (Ø5, kısa köprü) ve
somun yuvası seçeneğinde klemens somun cebi (tabladan açılır, altıgen tavanı 6.6 mm kısa köprü).
İstisna: yok.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

from build123d import Axis, Box, Location, Part

from pilmatik_cad.fasteners import (
    CUT_OVERRUN,
    Fastening,
    Screw,
    as_part,
    choose_screw,
    cylinder,
    hex_prism,
    joint_cut,
    print_pose,
)
from pilmatik_cad.params import Params
from pilmatik_cad.parts.dome import Arc, CablePath, DomeLayout, Line
from pilmatik_cad.parts.skeleton import SkeletonLayout
from pilmatik_cad.references import board_location

Vec3 = tuple[float, float, float]
Rect = tuple[float, float, float, float]  # x0, x1, z0, z1

ELECTRONICS_PART = "elektronik_tablasi"
BOARD_NORMAL = (0.0, 1.0, 0.0)
INTO_PLATE = (0.0, -1.0, 0.0)


@dataclass(frozen=True)
class PortExit:
    """Kablonun bir konnektörden çıkışı (öbür uç başka işte): `position` kablo orta çizgisinin
    konnektör ağzındaki noktası, `direction` kablonun gittiği yön, `free_stub` çıkıştan sonra boş
    kalması gereken boy."""

    position: Vec3
    direction: Vec3
    free_stub: float


@dataclass(frozen=True)
class Saddle:
    """X boyunca yatan bir bileşenin (sigorta yuvası, kapasitör) levhadaki eyeri: iki uçta
    oluklu blok, yanlarda kablo bağı yarıkları."""

    name: str
    x: float
    z: float
    length: float
    width: float
    # Bileşenin Y'deki ortası, levha önünden.
    rest_height: float
    round_section: bool

    @property
    def block_top(self) -> float:
        """Blok üstü (= bileşenin orta yüksekliği), levha önünden."""
        return self.rest_height


def _box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part:
    center = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    return as_part(Box(x1 - x0, y1 - y0, z1 - z0).moved(Location(center)))


@dataclass(frozen=True)
class ElectronicsLayout:
    """Elektronik tablasının bütün ölçüleri: iskelet ve kubbe yerleşiminden türetilir."""

    params: Params

    @cached_property
    def skeleton(self) -> SkeletonLayout:
        return SkeletonLayout(self.params)

    @cached_property
    def dome(self) -> DomeLayout:
        return DomeLayout(self.params)

    # --- Levha -----------------------------------------------------------------------------

    @property
    def y_back(self) -> float:
        """Levhanın arka yüzü: iskeletin arka kenarı."""
        return self.skeleton.rear_y

    @property
    def y_front(self) -> float:
        return self.y_back + self.params.electronics.plate_thickness

    @property
    def x_half(self) -> float:
        return self.skeleton.outer_x

    @property
    def z_bottom(self) -> float:
        return self.skeleton.rear_bottom_z + self.params.electronics.plate_floor_gap

    @property
    def z_top(self) -> float:
        return self.skeleton.rear_top_z

    @cached_property
    def mounts(self) -> tuple[tuple[str, Fastening], ...]:
        """İskelet cebinin (host çerçeve, bağlantı) karşılığı olan levha vida noktaları."""
        return tuple(
            (host, f)
            for host, f in self.skeleton.case_fastenings()
            if f.name.startswith("elektronik_")
        )

    def mount_screw(self, f: Fastening) -> Screw:
        """Vida levhanın önünden girer, levhayı (kalınlık = geçiş boyu) geçip iskelet cebine."""
        return choose_screw(self.params, f, self.params.electronics.plate_thickness)

    # --- Kartların seviyesi ----------------------------------------------------------------

    @property
    def board_level(self) -> float:
        """Kart alt yüzünün levha önünden yüksekliği: aralayıcı boyu − oturma derinliği."""
        e = self.params.electronics
        return e.spacer_length - e.spacer_seat_depth

    @property
    def board_bottom_y(self) -> float:
        return self.y_front + self.board_level

    @property
    def board_top_y(self) -> float:
        return self.board_bottom_y + self.params.pi5.board_thickness

    @property
    def cable_y(self) -> float:
        """CSI/DSI kablo düzleminin Y'si."""
        return self.board_top_y + self.params.pi5.fpc_cable_height

    # --- Pi 5 ------------------------------------------------------------------------------

    @property
    def pi_x0(self) -> float:
        """Kartın sol kenarı: CSI konnektörü kamera kablosunun çıkış X'inde."""
        return self.dome.cable_exit.position[0] - self.params.pi5.csi_u

    @cached_property
    def pi_top_z(self) -> float:
        """Kartın bağlantı kenarı (v = 0): kablo yayı bittikten sonra `csi_lead` düz girer."""
        z_out = self.dome.cable_exit.position[2]
        return z_out - self.params.camera.bend_radius - self.params.electronics.csi_lead

    @property
    def pi_bottom_z(self) -> float:
        """Kartın 40 pin kenarı (v = 56)."""
        return self.pi_top_z - self.params.pi5.board_width

    @cached_property
    def pi_location(self) -> Location:
        return board_location(self.pi_x0, self.board_bottom_y, self.pi_top_z)

    def pi_holes(self) -> tuple[tuple[float, float], ...]:
        """Pi montaj deliklerinin (x, z) noktaları: Ø2.7, 58×49 mm."""
        pi = self.params.pi5
        return tuple(
            (self.pi_x0 + pi.hole_u0 + du, self.pi_top_z - (pi.hole_v0 + dv))
            for du in (0.0, pi.hole_spacing_x)
            for dv in (0.0, pi.hole_spacing_y)
        )

    @property
    def header_x(self) -> float:
        """40 pin başlığın orta X'i (IDC kablonun ve klemens başlığının da ortası)."""
        pi = self.params.pi5
        return self.pi_x0 + pi.header_u0 + pi.header_length / 2

    def port_x(self, u: float) -> float:
        return self.pi_x0 + u

    @property
    def csi_exit(self) -> PortExit:
        """Kamera kablosunun Pi'deki ağzı (kablo kartın kenarından konnektöre aşağı girer)."""
        return PortExit(
            (self.port_x(self.params.pi5.csi_u), self.cable_y, self.pi_top_z),
            (0.0, 0.0, -1.0),
            0.0,
        )

    @property
    def dsi_exit(self) -> PortExit:
        """Ekran DSI kablosunun Pi'den çıkışı (#27 buna bağlanır): kartın üstünden yukarı."""
        return PortExit(
            (self.port_x(self.params.pi5.dsi_u), self.cable_y, self.pi_top_z),
            (0.0, 0.0, 1.0),
            self.params.electronics.dsi_stub_length,
        )

    # --- Kamera kablosu (kubbe çıkışından Pi CSI'ya) -------------------------------------------

    @cached_property
    def csi_path(self) -> CablePath:
        """Kubbe çıkışından (`DomeLayout.cable_path` sonu) Pi CSI ağzına: düz, `bend_radius`
        yarıçaplı yay, düz iniş; son `pi_end_length` dar uçtur."""
        cam = self.params.camera
        radius = cam.bend_radius
        y0, z0 = self.dome.cable_path.end
        y_c = self.cable_y
        arc_y = y_c - radius
        if arc_y < y0:
            raise ValueError("kamera kablosunun Pi yayı kubbe çıkışından önce başlıyor")
        z_mouth = self.pi_top_z
        z_arc_end = z0 - radius
        z_narrow = z_mouth + cam.pi_end_length
        if z_arc_end < z_narrow:
            raise ValueError("kablo yayından sonra dar uç ve düz iniş için yer yok")
        pieces: list[Line | Arc] = []
        if arc_y - y0 > 1e-9:
            pieces.append(Line((y0, z0), (arc_y, z0)))
        pieces.append(Arc((arc_y, z0 - radius), radius, 90.0, -90.0))
        if z_arc_end - z_narrow > 1e-9:
            pieces.append(Line((y_c, z_arc_end), (y_c, z_narrow)))
        pieces.append(Line((y_c, z_narrow), (y_c, z_mouth)))
        return CablePath(tuple(pieces))

    def csi_corridor(self) -> Part:
        """Kablonun kapladığı hacim: kubbe çıkışından Pi'ye (son `pi_end_length` dar uç)."""
        cam = self.params.camera
        pieces = self.csi_path.pieces
        wide = CablePath(pieces[:-1]).corridor(cam.corridor_thickness, cam.ribbon_width + 1.0)
        narrow = CablePath(pieces[-1:]).corridor(cam.corridor_thickness, cam.pi_ribbon_width + 1.0)
        return as_part(wide.fuse(narrow))

    @property
    def camera_cable_length(self) -> float:
        """Kameranın kart kenarından Pi konnektörüne kablo yolu + iki uçta konnektöre giren boy."""
        cam = self.params.camera
        return self.dome.cable_path.length + self.csi_path.length + 2 * cam.connector_insertion

    # --- Klemens kartı ---------------------------------------------------------------------

    @property
    def breakout_x_left(self) -> float:
        """Klemens kartının sol kenarı: erkek IDC başlığı Pi başlığıyla aynı X'te ortalı."""
        return self.header_x - self.params.breakout.header_u_center

    @property
    def breakout_top_z(self) -> float:
        """Klemens kartının üst kenarı: Pi'nin 40 pin kenarının `gpio_edge_clearance` altı."""
        return self.pi_bottom_z - self.params.pi5.gpio_edge_clearance

    @cached_property
    def breakout_location(self) -> Location:
        return board_location(self.breakout_x_left, self.board_bottom_y, self.breakout_top_z)

    @cached_property
    def breakout_fastenings(self) -> tuple[Fastening, ...]:
        """Klemens kartını levhaya bağlayan M3 cepleri (taşıyıcıların üstünde)."""
        b = self.params.breakout
        top = self.y_front + self.board_level
        through = self.board_level + self.params.electronics.plate_thickness
        points = [
            (self.breakout_x_left + u, self.breakout_top_z - v)
            for u in (b.hole_inset, b.length - b.hole_inset)
            for v in (b.hole_inset, b.height - b.hole_inset)
        ]
        return tuple(
            Fastening(f"klemens_{k}", (x, top, z), INTO_PLATE, through, (0.0, 0.0, 1.0))
            for k, (x, z) in enumerate(points, start=1)
        )

    def breakout_screw(self, f: Fastening) -> Screw:
        return choose_screw(self.params, f, self.params.breakout.thickness)

    # --- IDC şerit kablo -------------------------------------------------------------------

    @property
    def idc_y(self) -> float:
        """Şerit düzleminin Y'si: soketlerin yüksekliğinin ortası (iki kart aynı seviyede)."""
        pi, e = self.params.pi5, self.params.electronics
        base = self.board_bottom_y + pi.board_thickness + pi.header_base_height
        return base + e.idc_socket_height / 2

    @property
    def pi_socket_z(self) -> tuple[float, float]:
        pi, e = self.params.pi5, self.params.electronics
        return (
            self.pi_top_z - (pi.header_v + e.idc_socket_depth / 2),
            self.pi_top_z - (pi.header_v - e.idc_socket_depth / 2),
        )

    @property
    def breakout_socket_z(self) -> tuple[float, float]:
        b, e = self.params.breakout, self.params.electronics
        return (
            self.breakout_top_z - (b.header_from_edge + e.idc_socket_depth / 2),
            self.breakout_top_z - (b.header_from_edge - e.idc_socket_depth / 2),
        )

    @cached_property
    def idc_path(self) -> CablePath:
        """Şerit, Pi soketinin alt yüzünden (dışa, aşağı) klemens soketinin üst yüzüne iner."""
        start = self.pi_socket_z[0]
        end = self.breakout_socket_z[1]
        if start - end < 1e-6:
            raise ValueError("IDC şeridinin inecek yeri yok: klemens kartı Pi'nin altında değil")
        return CablePath((Line((self.idc_y, start), (self.idc_y, end)),))

    def idc_corridor(self) -> Part:
        e = self.params.electronics
        ribbon = self.idc_path.corridor(e.idc_ribbon_thickness, e.idc_ribbon_width)
        return as_part(ribbon.moved(Location((self.header_x, 0.0, 0.0))))

    def idc_socket(self, z: tuple[float, float]) -> Part:
        """Dişi IDC soketi (kutu): erkek başlığın siyah tabanının üstüne oturur."""
        pi, e = self.params.pi5, self.params.electronics
        y0 = self.board_bottom_y + pi.board_thickness + pi.header_base_height
        half = e.idc_socket_length / 2
        return _box(
            self.header_x - half, self.header_x + half, y0, y0 + e.idc_socket_height, z[0], z[1]
        )

    # --- Sigorta yuvası ve kapasitör -------------------------------------------------------

    @cached_property
    def saddles(self) -> tuple[Saddle, ...]:
        e, fuse, cap = self.params.electronics, self.params.fuse_holder, self.params.capacitor
        return (
            Saddle(
                "sigorta_yuvasi",
                *e.fuse_center,
                fuse.length,
                fuse.width,
                e.saddle_floor + fuse.height / 2,
                round_section=False,
            ),
            Saddle(
                "servo_kapasitoru",
                *e.capacitor_center,
                cap.length,
                cap.diameter,
                e.saddle_floor + cap.diameter / 2,
                round_section=True,
            ),
        )

    def saddle(self, name: str) -> Saddle:
        for s in self.saddles:
            if s.name == name:
                return s
        raise KeyError(name)

    def saddle_component_center(self, s: Saddle) -> Vec3:
        """Bileşenin orta noktası: yuvarlak kesitte (kapasitör) ekseni, dikdörtgende (sigorta
        yuvası) gövde ortası; ikisi de blok üstü hizasında."""
        return (s.x, self.y_front + s.rest_height, s.z)

    @property
    def dc_jack_lead(self) -> PortExit:
        """5 V DC jak (arka panelde, #28/#29) kablosunun sigorta yuvasına geldiği uç: yuvanın +X
        ucu, kablo +X'ten gelir."""
        s = self.saddle("sigorta_yuvasi")
        x, y, z = self.saddle_component_center(s)
        return PortExit((x + s.length / 2, y, z), (1.0, 0.0, 0.0), 0.0)

    # --- Oluk penceresi --------------------------------------------------------------------

    @cached_property
    def chute_notches(self) -> tuple[Rect, ...]:
        """Oluğun iskeletin arka kenarını aşan duvar uçlarının levhadaki pencereleri (x0, x1, z0,
        z1), `chute_clearance` paylı: her duvar için bir pencere (sol, sağ)."""
        from pilmatik_cad.parts import build_assembled_part

        e = self.params.electronics
        chute = build_assembled_part("oluk", self.params)
        slab_y0, slab_y1 = self.y_back, self.y_front
        notches: list[Rect] = []
        for sign in (-1.0, 1.0):
            half = Box(self.x_half, slab_y1 - slab_y0, self.z_top - self.z_bottom)
            cx = sign * self.x_half / 2
            box = as_part(
                half.moved(
                    Location((cx, (slab_y0 + slab_y1) / 2, (self.z_top + self.z_bottom) / 2))
                )
            )
            for piece in chute.intersect(box) or ():
                bb = piece.bounding_box()
                notches.append(
                    (
                        bb.min.X - e.chute_clearance,
                        bb.max.X + e.chute_clearance,
                        bb.min.Z - e.chute_clearance,
                        bb.max.Z + e.chute_clearance,
                    )
                )
        return tuple(notches)

    # --- Havalandırma ----------------------------------------------------------------------

    @cached_property
    def vent_slots(self) -> tuple[Rect, ...]:
        """Alt giriş yarıkları (x0, x1, z0, z1): Pi'nin 40 pin kenarının altında, 40 pin başlığının
        ortasında; IDC şeridi plakanın önünden bu yarıkların önünden geçer (hava şeridi geçer)."""
        e = self.params.electronics
        z1 = self.pi_bottom_z - e.vent_edge_margin
        z0 = z1 - e.vent_height
        mid = (e.vent_count - 1) / 2
        return tuple(
            (x - e.vent_width / 2, x + e.vent_width / 2, z0, z1)
            for x in (self.header_x + (k - mid) * e.vent_pitch for k in range(e.vent_count))
        )

    @property
    def vent_area(self) -> float:
        return sum((x1 - x0) * (z1 - z0) for x0, x1, z0, z1 in self.vent_slots)

    # --- Boş hacimler ----------------------------------------------------------------------

    def reserved_volumes(self) -> dict[str, Part]:
        """Elektronik tablasının boş tutulan hacimleri: Active Cooler hava girişinin önü, 40 pin
        kenarının altındaki 2 cm (kart seviyesinden yukarısı; yalnız IDC şeridi geçer) ve DSI
        kablosunun çıkış boyu."""
        pi, e, cam = self.params.pi5, self.params.electronics, self.params.camera
        top_w = pi.board_thickness + pi.cooler_height
        inlet = _box(
            self.pi_x0 + pi.cooler_u0,
            self.pi_x0 + pi.cooler_u0 + pi.cooler_length,
            self.board_bottom_y + top_w,
            self.board_bottom_y + top_w + pi.cooler_inlet_clearance,
            self.pi_top_z - (pi.cooler_v0 + pi.cooler_width),
            self.pi_top_z - pi.cooler_v0,
        )
        half = e.idc_socket_length / 2
        top_y = self.idc_y + e.idc_socket_height / 2
        gpio = _box(
            self.header_x - half,
            self.header_x + half,
            self.board_bottom_y,
            top_y,
            self.pi_bottom_z - pi.gpio_edge_clearance,
            self.pi_bottom_z,
        )
        dx, dy, dz = self.dsi_exit.position
        half_w = (cam.pi_ribbon_width + 1.0) / 2
        dsi = _box(
            dx - half_w,
            dx + half_w,
            dy - cam.corridor_thickness / 2,
            dy + cam.corridor_thickness / 2,
            dz,
            dz + e.dsi_stub_length,
        )
        return {"active_cooler_girisi": inlet, "gpio_kenari_boslugu": gpio, "dsi_kablo_cikisi": dsi}


# --- Geometri ------------------------------------------------------------------------------------


def _saddle_solids(lay: ElectronicsLayout, s: Saddle) -> list[Part]:
    """İki uçta oluklu blok (levha önünden `block_top` yüksekliğinde)."""
    e = lay.params.electronics
    y0, y1 = lay.y_front - 0.5, lay.y_front + s.block_top
    half_z = s.width / 2 + e.saddle_wall
    blocks = []
    for x0 in (s.x - s.length / 2, s.x + s.length / 2 - e.saddle_block):
        blocks.append(_box(x0, x0 + e.saddle_block, y0, y1, s.z - half_z, s.z + half_z))
    return blocks


def _saddle_cuts(lay: ElectronicsLayout, s: Saddle) -> list[Part]:
    e = lay.params.electronics
    cuts = []
    if s.round_section:
        radius = s.width / 2 + e.saddle_clearance / 2
        cuts.append(
            cylinder(
                (s.x - s.length / 2 - CUT_OVERRUN, lay.y_front + s.block_top, s.z),
                (1.0, 0.0, 0.0),
                radius,
                s.length + 2 * CUT_OVERRUN,
            )
        )
    else:
        half = s.width / 2 + e.saddle_clearance / 2
        cuts.append(
            _box(
                s.x - s.length / 2 - CUT_OVERRUN,
                s.x + s.length / 2 + CUT_OVERRUN,
                lay.y_front + e.saddle_floor,
                lay.y_front + s.block_top + CUT_OVERRUN,
                s.z - half,
                s.z + half,
            )
        )
    # Kablo bağı yarıkları: bileşenin iki yanında, levhayı baştan başa geçer.
    for sign in (-1.0, 1.0):
        zc = s.z + sign * (s.width / 2 + e.tie_slot_offset + e.saddle_wall)
        cuts.append(
            _box(
                s.x - e.tie_slot_width / 2,
                s.x + e.tie_slot_width / 2,
                lay.y_back - CUT_OVERRUN,
                lay.y_front + CUT_OVERRUN,
                zc - e.tie_slot_height / 2,
                zc + e.tie_slot_height / 2,
            )
        )
    return cuts


def _spacer_seat(lay: ElectronicsLayout, x: float, z: float) -> Fastening:
    return Fastening(
        "aralayici",
        (x, lay.y_front, z),
        INTO_PLATE,
        lay.params.electronics.plate_thickness,
        (0.0, 0.0, 1.0),
    )


def counterbore_depth(params: Params) -> float:
    e = params.electronics
    return params.fasteners.m2_5_head_height + e.counterbore_extra_depth


def electronics_tray_assembled(params: Params) -> Part:
    """Elektronik tablası, montaj koordinatında (arka yüz iskelete bakar)."""
    lay = ElectronicsLayout(params)
    e, fs, tol = params.electronics, params.fasteners, params.tolerances
    t = e.plate_thickness
    body: Part = _box(-lay.x_half, lay.x_half, lay.y_back, lay.y_front, lay.z_bottom, lay.z_top)
    cuts: list[Part] = []

    def through(x: float, z: float, diameter: float) -> Part:
        return cylinder(
            (x, lay.y_back - CUT_OVERRUN, z), BOARD_NORMAL, diameter / 2, t + 2 * CUT_OVERRUN
        )

    # İskelet vidaları: levhayı baştan başa geçen delikler.
    for _, f in lay.mounts:
        cuts.append(through(f.position[0], f.position[2], fs.m3 + tol.hole_clearance))

    # Pi aralayıcıları: önde altıgen oturma yuvası, arkadan vida deliği ve havşa.
    flats = e.spacer_across_flats + tol.nut_clearance
    cb_d = fs.m2_5_head_diameter + e.counterbore_clearance
    for x, z in lay.pi_holes():
        cuts.append(through(x, z, fs.m2_5 + tol.hole_clearance))
        cuts.append(
            hex_prism(
                _spacer_seat(lay, x, z),
                -CUT_OVERRUN,
                e.spacer_seat_depth + CUT_OVERRUN,
                flats,
            )
        )
        cuts.append(
            cylinder(
                (x, lay.y_back - CUT_OVERRUN, z),
                BOARD_NORMAL,
                cb_d / 2,
                counterbore_depth(params) + CUT_OVERRUN,
            )
        )

    # Havalandırma yarıkları ve oluk pencereleri.
    for x0, x1, z0, z1 in (*lay.vent_slots, *lay.chute_notches):
        cuts.append(_box(x0, x1, lay.y_back - CUT_OVERRUN, lay.y_front + CUT_OVERRUN, z0, z1))

    additions: list[Part] = []
    # Klemens kartı taşıyıcıları ve M3 cepleri.
    for f in lay.breakout_fastenings:
        x, _, z = f.position
        additions.append(
            cylinder(
                (x, lay.y_front - 0.5, z), BOARD_NORMAL, e.boss_diameter / 2, lay.board_level + 0.5
            )
        )
    for s in lay.saddles:
        additions += _saddle_solids(lay, s)

    body = as_part(body.fuse(*additions))
    for f in lay.breakout_fastenings:
        cuts.append(joint_cut(params, f, params.entry_module.heat_set_depth_extra))
    for s in lay.saddles:
        cuts += _saddle_cuts(lay, s)
    for cut in cuts:
        body = body - cut
    return as_part(body)


def electronics_tray(params: Params) -> Part:
    """Elektronik tablası, baskı yönünde: arka yüz tablada, kartlar yukarı."""
    return print_pose(electronics_tray_assembled(params), Axis.X, 90.0)


# --- Satın alınan öğeler -----------------------------------------------------------------------


def spacer_reference(params: Params, lay: ElectronicsLayout, x: float, z: float) -> Part:
    """M2.5 dişi–dişi altıgen aralayıcı (referans): alt ucu levhadaki yuvada, vida boşluğu delik."""
    e = params.electronics
    seat = _spacer_seat(lay, x, z)
    hexagon = hex_prism(
        seat, -(e.spacer_length - e.spacer_seat_depth), e.spacer_length, e.spacer_across_flats
    )
    bore = cylinder(
        (x, lay.y_front - e.spacer_seat_depth - CUT_OVERRUN, z),
        BOARD_NORMAL,
        params.fasteners.m2_5 / 2,
        e.spacer_length + 2 * CUT_OVERRUN,
    )
    return as_part(hexagon - bore)


def plate_screw_reference(params: Params, lay: ElectronicsLayout, x: float, z: float) -> Part:
    """Aralayıcıyı levhaya bağlayan M2.5 vida (referans): başı arka yüzdeki havşada, gövdesi
    levhadan geçip aralayıcıya girer."""
    fs = params.fasteners
    seat = lay.y_back + counterbore_depth(params)
    shank = cylinder((x, seat, z), BOARD_NORMAL, fs.m2_5 / 2, fs.m2_5_screw_length)
    head = cylinder(
        (x, seat - fs.m2_5_head_height, z),
        BOARD_NORMAL,
        fs.m2_5_head_diameter / 2,
        fs.m2_5_head_height,
    )
    return as_part(shank.fuse(head))


def pi_screw_reference(params: Params, lay: ElectronicsLayout, x: float, z: float) -> Part:
    """Pi'yi aralayıcıya bağlayan M2.5 vida (referans): başı kartın üst yüzünde, gövdesi kartı
    geçip aralayıcıya girer."""
    fs = params.fasteners
    seat = lay.board_top_y
    shank = cylinder((x, seat, z), (0.0, -1.0, 0.0), fs.m2_5 / 2, fs.m2_5_screw_length)
    head = cylinder((x, seat, z), BOARD_NORMAL, fs.m2_5_head_diameter / 2, fs.m2_5_head_height)
    return as_part(shank.fuse(head))


def m2_5_screw_label(params: Params) -> str:
    return f"M2.5×{params.fasteners.m2_5_screw_length:g} vida (DIN 912)"


def spacer_label(params: Params) -> str:
    e = params.electronics
    return f"M2.5 altıgen aralayıcı (dişi–dişi, {e.spacer_length:g} mm)"


def ribbon_slack(lay: ElectronicsLayout) -> float:
    """IDC şerit kabloda yoldan artan boy (mm): kablo satın alınan boydan kısa yolda katlanır."""
    return lay.params.electronics.idc_cable_length - lay.idc_path.length


__all__ = [
    "ELECTRONICS_PART",
    "ElectronicsLayout",
    "PortExit",
    "Saddle",
    "electronics_tray",
    "electronics_tray_assembled",
    "m2_5_screw_label",
    "pi_screw_reference",
    "plate_screw_reference",
    "ribbon_slack",
    "spacer_label",
    "spacer_reference",
]
