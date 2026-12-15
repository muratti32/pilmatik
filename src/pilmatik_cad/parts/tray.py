"""Tabla + servo yuvası: V-beşikli devrilen tabla, onu taşıyan yatak (yan plakalar, ped duvarı,
kapalı huni) ve servo flanş plakası.

Koordinat: giriş ağzı + ray modülüyle aynı modül koordinatı (orijin ağız tabanının ön yüzdeki
orta noktası; X genişlik, Y içeri, Z yukarı). Tablanın mafsal ekseni X'e paraleldir ve `TrayLayout`
ray bitişine göre yerleştirir: tabla rayın son bölümünün altına, ray ucundan `Tray.rail_gap`
ötede ve `Tray.entry_drop` aşağıda durur. +45° tablanın +Y ucunu aşağı indirir (hazne),
−45° −Y ucunu (iade).

Parçalar:
- `tabla`: V-beşikli blok. Düz tabanlı, beşik yukarı bakar; baskı yönü montajdaki duruşuyla aynı.
  Uçlarındaki M3 cepleri: bir uçta servo kornasının iki vidası (korna, tablanın ucuna yüz yüze
  oturur; mil ucundaki merkez vida başı için uç yüzde cep var), öbür uçta mafsal mili (M3 vida
  karşı plakadaki deliğe oturur, tabla etrafında döner). Mil çözümü: korna + 2 vida, tablanın
  mil ucu yüzü korna yüzüyle aynı düzlemde; milin ucu tablanın yüzüyle aynı hizada biter.
- `tabla_yatagi`: iki yan plaka + ped duvarı + kapalı huni (çatı) + servo oturağı tek parça.
  Baskı yönü: ters (montajın üstü tablaya), plakalar dik durur. Servo gövdesi sağ plakanın
  dışındadır, içeri yalnızca mil girer (üst yüz iç yüzle aynı düzlemde). IR1: sol plakada FC-51
  modülünün iki LED deliği, sağ oturakta ışık tuzağı deliği; tabla dönüş alanının dışındadır.
  Huni, tabla dönüş dairesinden `Tray.roof_clearance` uzakta, iki yana inen çatıdır: tabla
  uçlarından düşen para/vida çatıda ±Y'ye kayar (hazne/iade tarafı). Yan etek işlevini yan
  plakalar ve çatı birlikte görür; tablaya ayrı etek eklenmedi (tablanın altına sarkan etek,
  düz tabanlı baskıda yatay köprü olurdu).
- `servo_kelepcesi`: servo flanşına bastıran plaka (2 × M3). Servo flanş delikleri
  kullanılmaz; flanş yuvada kıstırılır.

İç iskelete bağlantı (#23): her yan plakanın dış yüzünde üç ped (`Tray.mount_*`), her pedde bir
M3 cebi. Üst iki ped plakanın üst kenarına (baskıda tablaya) dayanır; alt pedin üst yüzü 45°
eğimlidir (baskıda sarkma ≤ 45°). Pedin yüzü `TrayLayout.mount_points` arayüzüdür.

Desteksiz baskı: çatı ve gerekli bütün eğik yüzler ≤ 45° sarkar; servo penceresinin tavanı
45° eğimli bir alınlıktır (pencerenin altında kalan boş üçgen, servo kasasının altında açık
kalır); servo oturağı ve plakalar dikme duvar gibi basılır; boss'un üst/alt yüzleri 45° eğimlidir.
Yatay eksenli delikler (Ø3.2, Ø4 heat-set, Ø5.2 IR cebi) kısa köprüdür. Ped köpüğünün cebi
3 mm derinliğinde kısa köprüdür. İstisna yok.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from build123d import Axis, Face, Part, Solid, Vector, Wire

from pilmatik_cad.fasteners import (
    CUT_OVERRUN,
    Fastening,
    as_part,
    cylinder,
    heat_set_depth,
    joint_cut,
    print_pose,
    prism_x,
)
from pilmatik_cad.params import Params, ServoSpec
from pilmatik_cad.parts.entry_rail import MountPoint, RailProfile

Pt = tuple[float, float]
# Tabla baskı yönünde montajdaki duruşuyla aynıdır (beşik yukarı); yatağın baskı yönü ters.
UP_TRAY = (0.0, 0.0, 1.0)
UP_CRADLE = (0.0, 0.0, -1.0)
# Servo oturağında cep ağzını çevreleyen et (heat-set deliği yarıçapına eklenir).
POST_WALL = 1.6
# Heat-set cebinin dibinde bırakılan et.
POCKET_SKIN = 1.5
# Tabla ucunda merkez vida başı için cep derinliği.
CENTER_RECESS_DEPTH = 3.0
# Plaka-pabuç yüzeyleri arasında yapışma/kesişme gürültüsünü önlemek için kenet payı.
FUSE_OVERLAP = 0.5


@dataclass(frozen=True)
class TrayLayout:
    """Tabla yerleşimi ve türetilen bütün ölçüler (modül koordinatı, mm).

    `rel` ile biten değerler mafsal eksenine göre (y, z), diğerleri modül koordinatındadır.
    """

    params: Params

    @property
    def servo(self) -> ServoSpec:
        return self.params.servos.spec(self.params.tray.servo)

    # --- Tabla ------------------------------------------------------------------------------

    @property
    def cradle_angle_rad(self) -> float:
        return math.radians(self.params.tray.v_cradle_angle_deg)

    @property
    def half_width(self) -> float:
        """Beşik yarı genişliği (Y)."""
        return self.params.tray.cradle_edge_height / math.tan(self.cradle_angle_rad)

    @property
    def axis_below_cradle(self) -> float:
        """Mil ekseni, beşik dibinin bu kadar altındadır.

        IR1 cebi servo yuvasının ve flanş plakasının üstünde kalmalı: ışın eksenin
        `axis_below_cradle + ir1_beam_height` üstündedir; büyük servoda eksen aşağı iner.
        """
        p, servo = self.params.tray, self.servo
        fit = self.params.tolerances.fit_clearance
        pocket_r = (self.params.ir.led_diameter + fit) / 2
        from_window = servo.body_width / 2 + fit + p.web_min + pocket_r
        from_clamp = servo.body_width / 2 + p.clamp_margin + 0.3 + self.params.ir.led_diameter / 2
        return max(p.axis_below_cradle_min, max(from_window, from_clamp) - p.ir1_beam_height)

    @property
    def edge_z(self) -> float:
        return self.axis_below_cradle + self.params.tray.cradle_edge_height

    @property
    def radius(self) -> float:
        """Tablanın mil ekseni etrafındaki dönüş dairesi yarıçapı."""
        base = self.params.tray.base_thickness
        return max(math.hypot(self.half_width, self.edge_z), math.hypot(self.half_width, base))

    @property
    def x_end(self) -> float:
        return self.params.tray.length / 2

    @property
    def wall_gap(self) -> float:
        """Tabla ucu ile yan plaka (ve tabla ile ped duvarı) arası: mil boyu belirler."""
        return self.servo.shaft_length

    @property
    def wall_x(self) -> float:
        """Yan plakaların iç yüzü (|x|)."""
        return self.x_end + self.wall_gap

    @property
    def pivot(self) -> tuple[float, float]:
        """Mil ekseninin (y, z) modül koordinatı: ray bitişine göre."""
        tip = RailProfile(self.params).surface[2]
        p = self.params.tray
        return (tip[0] + p.rail_gap + self.half_width, tip[1] - p.entry_drop - self.edge_z)

    @property
    def beam_z_rel(self) -> float:
        return self.axis_below_cradle + self.params.tray.ir1_beam_height

    def cradle_profile_rel(self) -> list[Pt]:
        hw, p = self.half_width, self.params.tray
        return [
            (-hw, self.edge_z),
            (0.0, self.axis_below_cradle),
            (hw, self.edge_z),
            (hw, -p.base_thickness),
            (-hw, -p.base_thickness),
        ]

    def tilted_point(self, local: Pt, tilt_deg: float) -> Pt:
        """Tabla yerelindeki (y, z) noktasının, tabla `tilt_deg` devrilmişken modül koordinatı."""
        tilt = math.radians(tilt_deg)
        y, z = local
        py, pz = self.pivot
        return (
            py + y * math.cos(tilt) + z * math.sin(tilt),
            pz - y * math.sin(tilt) + z * math.cos(tilt),
        )

    def rest_center_rel(self, radius: float) -> Pt:
        """V-beşikte yatan Ø2·radius silindirin eksen konumu (mafsal eksenine göre)."""
        return (0.0, self.axis_below_cradle + radius / math.cos(self.cradle_angle_rad))

    # --- Ped duvarı ---------------------------------------------------------------------------

    @property
    def pad_face_y(self) -> float:
        """Ped duvarının tabla tarafındaki yüzü (rel)."""
        return self.radius + self.wall_gap

    @property
    def pad_bottom_z(self) -> float:
        """Ped duvarının alt kenarı (rel): en büyük pil (D) devrilen tablada kayarken altından
        `pad_clearance` boşlukla geçer. Kayma, yüzey eğimi `slide_start_deg`'e ulaştığı
        devrilmeden +45°'ye kadar her açıda sınanır."""
        p = self.params.tray
        d = self.params.batteries.d
        assert d.diameter is not None
        r = d.diameter / 2
        a = self.cradle_angle_rad
        zc = self.rest_center_rel(r)[1]
        first = p.slide_start_deg + math.degrees(a)
        last = max(p.positions_deg)
        worst = -math.inf
        for i in range(6):
            tilt = math.radians(first + (last - first) * i / 5)
            slope = tilt - a
            cy, cz = zc * math.sin(tilt), zc * math.cos(tilt)
            need = cz + ((r + p.pad_clearance) - (self.pad_face_y - cy) * math.sin(slope)) / (
                math.cos(slope)
            )
            worst = max(worst, need)
        return worst

    @property
    def pad_top_z(self) -> float:
        return self.pad_bottom_z + self.params.tray.pad_height

    # --- Huni (çatı) --------------------------------------------------------------------------

    @property
    def roof_slope(self) -> float:
        return math.tan(math.radians(self.params.tray.roof_angle_deg))

    @property
    def roof_ridge_z(self) -> float:
        """Çatı sırtının üst yüzü (rel, negatif): tabla dönüş dairesinden `roof_clearance` uzak."""
        k = math.hypot(1.0, self.roof_slope)
        return -(self.radius + self.params.tray.roof_clearance) * k

    def roof_top_z(self, y: float) -> float:
        return self.roof_ridge_z - self.roof_slope * abs(y)

    @property
    def roof_vertical_thickness(self) -> float:
        return self.params.tray.roof_thickness * math.hypot(1.0, self.roof_slope)

    def roof_bottom_z(self, y: float) -> float:
        return self.roof_top_z(y) - self.roof_vertical_thickness

    # --- Servo oturağı ------------------------------------------------------------------------

    @property
    def servo_center_y(self) -> float:
        """Servo gövdesinin Y merkezi (rel); gövde mil ekseninden +Y'ye uzar."""
        return -self.servo.shaft_offset + self.servo.body_length / 2

    @property
    def screw_y_rel(self) -> tuple[float, float]:
        s, p = self.servo, self.params.tray
        half = s.flange_length / 2 + p.clamp_screw_offset
        return (self.servo_center_y - half, self.servo_center_y + half)

    @property
    def seat_thickness(self) -> float:
        """Servo tarafında plaka + oturak kalınlığı: heat-set cebi ve flanş pabucu sığar."""
        p, s, params = self.params.tray, self.servo, self.params
        pocket = heat_set_depth(params, 0.8) + POCKET_SKIN
        flange = s.top_to_flange + s.flange_thickness + p.clamp_pad
        return max(p.plate_thickness, pocket, flange)

    @property
    def clamp_pad_thickness(self) -> float:
        s = self.servo
        return self.seat_thickness - s.top_to_flange - s.flange_thickness

    @property
    def post_radius(self) -> float:
        return self.params.tolerances.heat_set_hole_diameter / 2 + POST_WALL

    @property
    def seat_half_y(self) -> float:
        return self.params.tray.clamp_screw_offset + self.servo.flange_length / 2 + self.post_radius

    @property
    def seat_half_z(self) -> float:
        return self.servo.body_width / 2 + self.params.tray.clamp_margin + 1.0

    @property
    def y_range_rel(self) -> tuple[float, float]:
        """Yan plakaların Y aralığı (rel)."""
        p = self.params.tray
        front = -(self.radius + self.wall_gap)
        back = max(self.pad_face_y + p.pad_wall_thickness, self.servo_center_y + self.seat_half_y)
        return front, back

    # --- Bağlantılar --------------------------------------------------------------------------

    def fastenings(self) -> tuple[Fastening, ...]:
        """Tablanın ve yatağın bağlantı cepleri (modül koordinatı)."""
        py, pz = self.pivot
        s, p = self.servo, self.params.tray
        slot = self.half_width + CUT_OVERRUN
        horn = tuple(
            Fastening(
                f"tabla_korna_{i}",
                (self.x_end, py + sign * s.horn_screw_offset, pz),
                (-1.0, 0.0, 0.0),
                p.end_pocket_depth,
                UP_TRAY,
                slot_dir=(0.0, sign, 0.0),
                slot_length=slot,
                grip=s.horn_thickness,
            )
            for i, sign in enumerate((1.0, -1.0), start=1)
        )
        axle = Fastening(
            "tabla_mil",
            (-self.x_end, py, pz),
            (1.0, 0.0, 0.0),
            p.end_pocket_depth,
            UP_TRAY,
            slot_dir=(0.0, 1.0, 0.0),
            slot_length=slot,
            # Mil vidası sol plakanın dış yüzünden girer, plakadan ve boşluktan geçer.
            grip=self.wall_gap + p.plate_thickness,
        )
        clamp = tuple(
            Fastening(
                f"kelepce_{i}",
                (self.wall_x + self.seat_thickness, py + y, pz),
                (-1.0, 0.0, 0.0),
                self.seat_thickness,
                UP_CRADLE,
                grip=p.clamp_thickness,
            )
            for i, y in enumerate(self.screw_y_rel, start=1)
        )
        return (*horn, axle, *clamp, *self.mount_fastenings())

    def tray_fastenings(self) -> tuple[Fastening, ...]:
        return tuple(f for f in self.fastenings() if f.name.startswith("tabla_"))

    def cradle_fastenings(self) -> tuple[Fastening, ...]:
        return tuple(f for f in self.fastenings() if f.name.startswith(("kelepce_", "yatak_")))

    # --- İç iskelete bağlantı ---------------------------------------------------------------

    @property
    def mount_pad_thickness(self) -> float:
        """Ped kalınlığı: plaka + ped, heat-set cebine ve dibindeki ete yeter."""
        p = self.params.tray
        need = heat_set_depth(self.params, self.params.entry_module.heat_set_depth_extra)
        return max(0.0, need + p.mount_skin - p.plate_thickness)

    @property
    def mount_face_x(self) -> float:
        """Ped yüzlerinin |x|'i (iskelet bu yüze oturur)."""
        return self.wall_x + self.params.tray.plate_thickness + self.mount_pad_thickness

    def mount_centers_rel(self) -> tuple[tuple[str, Pt], ...]:
        """Ped merkezleri (rel): üstte iki köşe, altta mil ekseninin altında."""
        p = self.params.tray
        y_min, y_max = self.y_range_rel
        top = self.pad_top_z - p.mount_inset
        return (
            ("ust_1", (y_min + p.mount_inset, top)),
            ("ust_2", (y_max - p.mount_inset, top)),
            ("alt", (0.0, -p.mount_low_below_axis)),
        )

    def mount_points(self) -> tuple[MountPoint, ...]:
        """İç iskelete bağlanma noktaları: her yan plakanın dış yüzündeki pedlerde üç M3 cebi."""
        py, pz = self.pivot
        x = self.mount_face_x
        return tuple(
            MountPoint(f"yatak_{side}_{key}", (sign * x, py + y, pz + z), (-sign, 0.0, 0.0))
            for side, sign in (("sol", -1.0), ("sag", 1.0))
            for key, (y, z) in self.mount_centers_rel()
        )

    def mount_fastenings(self) -> tuple[Fastening, ...]:
        through = self.params.tray.plate_thickness + self.mount_pad_thickness
        return tuple(
            Fastening(m.name, m.position, m.axis_into, through, UP_CRADLE)
            for m in self.mount_points()
        )


def _abs(layout: TrayLayout, points: list[Pt]) -> list[Pt]:
    py, pz = layout.pivot
    return [(py + y, pz + z) for y, z in points]


def tray_assembled(params: Params) -> Part:
    """Tabla, 0° konumunda (modül koordinatı)."""
    lay = TrayLayout(params)
    py, pz = lay.pivot
    s = lay.servo
    body = prism_x(_abs(lay, lay.cradle_profile_rel()), -lay.x_end, lay.x_end)
    recess = cylinder(
        (lay.x_end + CUT_OVERRUN, py, pz),
        (-1.0, 0.0, 0.0),
        s.center_screw_recess_diameter / 2,
        CENTER_RECESS_DEPTH + CUT_OVERRUN,
    )
    cuts = [
        recess,
        *(
            joint_cut(params, f, params.entry_module.heat_set_depth_extra)
            for f in lay.tray_fastenings()
        ),
    ]
    return as_part(body.cut(*cuts).clean())


def tray(params: Params) -> Part:
    """Tabla, baskı yönünde: beşik yukarı, düz taban tablada."""
    return print_pose(tray_assembled(params))


def _window_polygon(lay: TrayLayout) -> list[Pt]:
    """Servo penceresi (rel): gövde kesiti + fit payı; tavanı (baskıda) 45° alınlık."""
    s = lay.servo
    c = lay.params.tolerances.fit_clearance
    y0, y1 = -s.shaft_offset - c, s.body_length - s.shaft_offset + c
    z_top, z_bot = s.body_width / 2 + c, -(s.body_width / 2 + c)
    apex = z_bot - (y1 - y0) / 2
    return [(y0, z_top), (y1, z_top), (y1, z_bot), ((y0 + y1) / 2, apex), (y0, z_bot)]


def ir_site_tray(params: Params, lay: TrayLayout) -> Pt:
    """IR1 LED eksenlerinin ortası (y, z): mil ekseninin üstünde, beşik dibinden
    `Tray.ir1_beam_height` yukarıda."""
    py, pz = lay.pivot
    return (py, pz + lay.beam_z_rel)


def cradle_assembled(params: Params) -> Part:
    """Tabla yatağı (modül koordinatı): plakalar + ped duvarı + huni + servo oturağı."""
    lay = TrayLayout(params)
    p, tol = params.tray, params.tolerances
    py, pz = lay.pivot
    s = lay.servo
    wx, tp, seat = lay.wall_x, p.plate_thickness, lay.seat_thickness
    y_min, y_max = lay.y_range_rel
    top = lay.pad_top_z

    plate_poly = _abs(
        lay,
        [
            (y_min, top),
            (y_max, top),
            (y_max, lay.roof_bottom_z(y_max)),
            (0.0, lay.roof_bottom_z(0.0)),
            (y_min, lay.roof_bottom_z(y_min)),
        ],
    )
    roof_poly = _abs(
        lay,
        [
            (y_min, lay.roof_top_z(y_min)),
            (0.0, lay.roof_top_z(0.0)),
            (y_max, lay.roof_top_z(y_max)),
            (y_max, lay.roof_bottom_z(y_max)),
            (0.0, lay.roof_bottom_z(0.0)),
            (y_min, lay.roof_bottom_z(y_min)),
        ],
    )
    inner = wx + FUSE_OVERLAP
    parts = [
        prism_x(plate_poly, wx, wx + tp),
        prism_x(plate_poly, -(wx + tp), -wx),
        prism_x(roof_poly, -inner, inner),
    ]
    pad_y = py + lay.pad_face_y
    parts.append(
        prism_x(
            _abs(
                lay,
                [
                    (lay.pad_face_y, lay.pad_bottom_z),
                    (lay.pad_face_y + p.pad_wall_thickness, lay.pad_bottom_z),
                    (lay.pad_face_y + p.pad_wall_thickness, top),
                    (lay.pad_face_y, top),
                ],
            ),
            -inner,
            inner,
        )
    )

    # Servo oturağı: sağ plakanın dışında, üst/alt yüzleri 45° eğimli (desteksiz) pabuç.
    x0, x1 = wx + tp - FUSE_OVERLAP, wx + seat
    grow = x1 - x0
    half_z = lay.seat_half_z
    seat_y0, seat_y1 = lay.servo_center_y - lay.seat_half_y, lay.servo_center_y + lay.seat_half_y
    parts.append(_seat_block(py + seat_y0, py + seat_y1, pz, x0, x1, half_z, grow))

    parts += _mount_pads(lay)
    body = parts[0].fuse(*parts[1:])

    # Kesimler.
    cuts: list[Part] = []
    window = [(py + y, pz + z) for y, z in _window_polygon(lay)]
    cuts.append(prism_x(window, wx - 1.0, wx + seat + 1.0))
    flange_c = lay.servo_center_y
    fit = tol.fit_clearance
    seat_floor = wx + s.top_to_flange
    cuts.append(
        prism_x(
            [
                (py + flange_c - s.flange_length / 2 - fit, pz + s.body_width / 2 + fit),
                (py + flange_c + s.flange_length / 2 + fit, pz + s.body_width / 2 + fit),
                (py + flange_c + s.flange_length / 2 + fit, pz - s.body_width / 2 - fit),
                (py + flange_c - s.flange_length / 2 - fit, pz - s.body_width / 2 - fit),
            ],
            seat_floor,
            wx + seat + 1.0,
        )
    )
    ir_r = (params.ir.led_diameter + fit) / 2
    beam = pz + lay.beam_z_rel
    cuts.append(cylinder((wx - 1.0, py, beam), (1.0, 0.0, 0.0), ir_r, seat + 2.0))
    # Sol plakada IR1 modülünün iki LED deliği (FC-51); sağ oturaktaki tek delik ışık tuzağı.
    ir1 = ir_site_tray(params, lay)
    for y in (-params.ir.led_pitch / 2, params.ir.led_pitch / 2):
        cuts.append(
            cylinder((-(wx + tp) - 1.0, ir1[0] + y, ir1[1]), (1.0, 0.0, 0.0), ir_r, tp + 2.0)
        )
    axle_r = (params.fasteners.m3 + tol.hole_clearance) / 2
    cuts.append(cylinder((-(wx + tp) - 1.0, py, pz), (1.0, 0.0, 0.0), axle_r, tp + 2.0))
    cuts.append(
        prism_x(
            [
                (pad_y - 1.0, pz + lay.pad_bottom_z + p.pad_foam_thickness),
                (pad_y + p.pad_foam_thickness, pz + lay.pad_bottom_z + p.pad_foam_thickness),
                (pad_y + p.pad_foam_thickness, pz + top - p.pad_foam_thickness),
                (pad_y - 1.0, pz + top - p.pad_foam_thickness),
            ],
            -p.pad_foam_width / 2,
            p.pad_foam_width / 2,
        )
    )
    cuts += [
        joint_cut(params, f, params.entry_module.heat_set_depth_extra)
        for f in lay.cradle_fastenings()
    ]
    return as_part(body.cut(*cuts).clean())


def _mount_pads(lay: TrayLayout) -> list[Part]:
    """İskelet bağlantı pedleri: yan plakaların dış yüzünde, kesiti (x, z) çokgeni Y'de uzatılır.

    Üst pedler plakanın üst kenarına kadar çıkar (baskıda tablaya oturur); alt pedin üst yüzü
    plakadan dışa 45° iner (baskıda sarkma 45°).
    """
    p = lay.params.tray
    py, pz = lay.pivot
    half = p.mount_pad_size / 2
    x0 = lay.wall_x + p.plate_thickness - FUSE_OVERLAP
    x1 = lay.mount_face_x
    grow = x1 - x0
    pads = []
    for key, (y, z) in lay.mount_centers_rel():
        if key.startswith("ust"):
            section = [(x0, z - half), (x1, z - half), (x1, lay.pad_top_z), (x0, lay.pad_top_z)]
        else:
            section = [(x0, z - half), (x1, z - half), (x1, z + half), (x0, z + half + grow)]
        for sign in (-1.0, 1.0):
            pts = [Vector(sign * x, py + y - half, pz + zz) for x, zz in section]
            face = Face(Wire.make_polygon(pts, close=True))
            pads.append(Part([Solid.extrude(face, Vector(0.0, 2 * half, 0.0))]))
    return pads


def _seat_block(
    y0: float, y1: float, z_axis: float, x0: float, x1: float, half_z: float, grow: float
) -> Part:
    """Dış yüzde daralan (X boyunca 45°) kesitli blok: Y aralığı [y0, y1]."""
    pts = [
        Vector(x0, y0, z_axis - half_z - grow),
        Vector(x0, y0, z_axis + half_z + grow),
        Vector(x1, y0, z_axis + half_z),
        Vector(x1, y0, z_axis - half_z),
    ]
    face = Face(Wire.make_polygon(pts, close=True))
    return Part([Solid.extrude(face, Vector(0.0, y1 - y0, 0.0))])


def cradle(params: Params) -> Part:
    """Tabla yatağı, baskı yönünde: ters (üst yüz tablada), plakalar dik."""
    return print_pose(cradle_assembled(params), Axis.X, 180.0)


def servo_clamp_assembled(params: Params) -> Part:
    """Servo flanş plakası (modül koordinatı): seat dış yüzünde, 2 vida deliği, flanş pabuçları."""
    lay = TrayLayout(params)
    py, pz = lay.pivot
    s, p, tol = lay.servo, params.tray, params.tolerances
    x_out = lay.wall_x + lay.seat_thickness
    c = lay.servo_center_y
    half_y = lay.seat_half_y
    half_z = s.body_width / 2 + p.clamp_margin
    plate = prism_x(
        [
            (py + c - half_y, pz + half_z),
            (py + c + half_y, pz + half_z),
            (py + c + half_y, pz - half_z),
            (py + c - half_y, pz - half_z),
        ],
        x_out,
        x_out + p.clamp_thickness,
    )
    pad_t = lay.clamp_pad_thickness
    pad = prism_x(
        [
            (py + c - s.flange_length / 2, pz + s.body_width / 2),
            (py + c + s.flange_length / 2, pz + s.body_width / 2),
            (py + c + s.flange_length / 2, pz - s.body_width / 2),
            (py + c - s.flange_length / 2, pz - s.body_width / 2),
        ],
        x_out - pad_t,
        x_out + FUSE_OVERLAP,
    )
    fit = tol.fit_clearance
    y0, y1 = -s.shaft_offset - fit, s.body_length - s.shaft_offset + fit
    w = s.body_width / 2 + fit
    window = prism_x(
        [(py + y0, pz + w), (py + y1, pz + w), (py + y1, pz - w), (py + y0, pz - w)],
        x_out - pad_t - 1.0,
        x_out + p.clamp_thickness + 1.0,
    )
    hole_r = (params.fasteners.m3 + tol.hole_clearance) / 2
    holes = [
        cylinder(
            (x_out - pad_t - 1.0, py + y, pz),
            (1.0, 0.0, 0.0),
            hole_r,
            pad_t + p.clamp_thickness + 2.0,
        )
        for y in lay.screw_y_rel
    ]
    return as_part(plate.fuse(pad).cut(window, *holes).clean())


def servo_clamp(params: Params) -> Part:
    """Flanş plakası, baskı yönünde: dış yüz tablada, pabuçlar yukarı."""
    return print_pose(servo_clamp_assembled(params), Axis.Y, 90.0)
