"""Giriş ağzı + ray modülü: ağız gövdesi, giriş kapağı ve iki ray bölümü.

Modül koordinatı (montaj koordinatı): orijin ağız tabanının ön yüzdeki orta noktası; X genişlik,
Y içeri (ön yüz y=0), Z yukarı. Parçalar önce bu koordinatta modellenir (`*_assembled`), baskı
yönüne döndürülmüş halleri `PARTS` kaydındadır (`*_for_print`).

Parçalar:
- `giris_agzi_govde`: ağız plakası (yarık), plakadan içeri uzanan menteşe kulakları ve plakaya
  bağlı iki yan yanak. Yanaklar rayı taşır ve dış yüzlerinde iç iskelete bağlanma noktaları
  (M3 heat-set) vardır. Baskı: ön yüz tablaya, yanaklar yukarı büyür.
- `giris_kapagi`: üstten menteşeli, içe açılan hafif kapak. Ağırlık merkezi menteşe milinin
  arkasında olduğundan kapak kendi ağırlığıyla plakaya doğru asılı kalır (kapanır). Baskı: arka
  yüz tablaya. Ön yüzünde (ağızdan görünen) kabartma yazı vardır (`EntryModule.flap_text_lines`).
- `ray_ust`, `ray_son`: duvarlı U kanallar; kanalın tabanı ray yüzeyidir. Her biri ayrı
  parçadır ve ray yüzeyi tablaya yatay yatacak şekilde basılır: katman çizgileri pilin kayma
  yönüne paraleldir, basamak yoktur. Düz tabanı tabla olduğundan ve eğim montajda oluştuğundan
  ray ayrı parça yapıldı. Son bölüm daha yatıktır (`Rail.end_angle_deg`), iki bölüm eğik
  (gönye) yüzde buluşur; dirsek yok, yalnızca açı kırılması vardır.

Desteksiz baskı: yanak üst yüzleri (ray oturağı) baskıda yukarı bakar (45°/30° rampa), sarkma
yok. İstisnalar (küçük, desteksiz basılır): Ø3.2 menteşe/vida delikleri ve Ø4 heat-set cepleri
baskıda yatay silindirdir (köprü ≤ 4.2 mm); ray bölümünün başlangıç yüzü eğim açısı kadar
(≤ 45°) yatıktır, sarkma sınırında; kapak mafsal silindiri Ø5 yatay yatar (teğet çizgiyle başlar).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from build123d import Align, Axis, FontStyle, Location, Part, Plane, Solid, Text, extrude

from pilmatik_cad.fasteners import (
    CUT_OVERRUN,
    Fastening,
    as_part,
    cylinder,
    joint_cut,
    print_pose,
    prism_x,
    screw_tip_distance,
)
from pilmatik_cad.params import Params

Point = tuple[float, float]  # (y, z) modül koordinatı
# Gövde baskıda ön yüzü (y=0) tablaya yatar: baskıda yukarı = montajda +Y.
PRINT_UP = (0.0, 1.0, 0.0)


@dataclass(frozen=True)
class MountPoint:
    """İç iskelete bağlanma noktası: yanak dış yüzünde M3 bağlantı cebi.

    `position` cebin yüzdeki ağzı (modül koordinatı); `axis_into` yüzeyden malzemeye giren birim
    vektör. İskelet tarafı bu noktaya karşı M3 vida ile bağlanır (#23).
    """

    name: str
    position: tuple[float, float, float]
    axis_into: tuple[float, float, float]


@dataclass(frozen=True)
class RailProfile:
    """Ray yüzeyinin (y, z) kesiti ve ondan türeyen çizgiler."""

    params: Params

    @property
    def plate_t(self) -> float:
        return self.params.entry_module.plate_thickness

    @property
    def angles_deg(self) -> tuple[float, float]:
        return self.params.rail.angle_deg, self.params.rail.end_angle_deg

    @property
    def surface(self) -> tuple[Point, Point, Point]:
        """Ray yüzeyi köşeleri: başlangıç, bölüm geçişi, bitiş."""
        em = self.params.entry_module
        a, b = (math.radians(x) for x in self.angles_deg)
        s0 = (self.plate_t, 0.0)
        s1 = (
            s0[0] + em.rail_upper_length * math.cos(a),
            s0[1] - em.rail_upper_length * math.sin(a),
        )
        s2 = (s1[0] + em.rail_end_length * math.cos(b), s1[1] - em.rail_end_length * math.sin(b))
        return s0, s1, s2

    def direction(self, segment: int) -> Point:
        a = math.radians(self.angles_deg[segment])
        return (math.cos(a), -math.sin(a))

    def normal(self, segment: int) -> Point:
        a = math.radians(self.angles_deg[segment])
        return (math.sin(a), math.cos(a))

    def _cut_normals(self) -> tuple[Point, Point, Point]:
        """Her köşedeki kesme düzleminin normali: baş dikey, orta gönye, son dik."""
        d0, d1 = self.direction(0), self.direction(1)
        mid = _unit((d0[0] + d1[0], d0[1] + d1[1]))
        return (1.0, 0.0), mid, d1

    def offset_line(self, height: float) -> tuple[Point, Point, Point]:
        """Yüzeyin normal yönünde `height` ötelenmiş (negatif: alt) köşeleri; uçlar kesilmiş."""
        s = self.surface
        out = []
        for i, vertex in enumerate(s):
            seg = min(i, 1)
            d, n, m = self.direction(seg), self.normal(seg), self._cut_normals()[i]
            shift = -height * _dot(n, m) / _dot(d, m)
            out.append(
                (
                    vertex[0] + height * n[0] + shift * d[0],
                    vertex[1] + height * n[1] + shift * d[1],
                )
            )
        return out[0], out[1], out[2]

    def seat(self) -> tuple[Point, Point, Point]:
        """Ray tabanının alt çizgisi (yanak oturağı)."""
        return self.offset_line(-self.params.entry_module.rail_floor_thickness)

    def top_of_wall(self) -> tuple[Point, Point, Point]:
        return self.offset_line(self.params.entry_module.rail_wall_height)

    def point_on_surface(self, segment: int, distance: float) -> Point:
        s = self.surface
        d = self.direction(segment)
        return (s[segment][0] + distance * d[0], s[segment][1] + distance * d[1])

    def segment_length(self, segment: int) -> float:
        em = self.params.entry_module
        return em.rail_upper_length if segment == 0 else em.rail_end_length

    @property
    def cheek_bottom_z(self) -> float:
        return self.seat()[2][1] - self.params.entry_module.cheek_depth_below_rail


def _dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1]


def _unit(v: Point) -> Point:
    n = math.hypot(v[0], v[1])
    return (v[0] / n, v[1] / n)


@dataclass(frozen=True)
class HingeLayout:
    """Giriş kapağı mafsalı ve kulakların ölçüleri."""

    params: Params

    @property
    def clear_half(self) -> float:
        """Ray duvarları arasının yarısı; kapak ve menteşe kulakları bu hizadadır."""
        p = self.params
        return p.entry_slot.width / 2 + p.entry_module.rail_side_clearance

    @property
    def axis_y(self) -> float:
        em = self.params.entry_module
        return em.plate_thickness + em.flap_hinge_gap + em.flap_hinge_radius

    @property
    def axis_z(self) -> float:
        return self.params.entry_slot.height + self.params.entry_module.flap_hinge_above_slot

    @property
    def flap_width(self) -> float:
        return 2 * self.clear_half - 2 * self.params.tolerances.fit_clearance

    @property
    def outer_half(self) -> float:
        em = self.params.entry_module
        return self.clear_half + em.rail_wall_thickness + em.rail_flange_width

    @property
    def plate_top_z(self) -> float:
        return self.axis_z + self.params.entry_module.hinge_ear_half_height + 2.0

    @property
    def pin_length(self) -> float:
        """Mil sol kulağın dış yüzünden başlar, sağ kulaktaki bağlantının ucuna kadar uzanır."""
        tip = self.clear_half + screw_tip_distance(self.params, hinge_pocket(self.params))
        return tip - self.pin_start_x

    @property
    def pin_start_x(self) -> float:
        return -(self.clear_half + self.params.entry_module.hinge_ear_thickness)


def _x_axis(sign: float) -> tuple[float, float, float]:
    return (sign, 0.0, 0.0)


def mount_points(params: Params) -> tuple[MountPoint, ...]:
    """İç iskelete bağlanma noktaları: her yanağın dış yüzünde iki M3 bağlantı cebi."""
    em = params.entry_module
    prof = RailProfile(params)
    hinge = HingeLayout(params)
    y0 = prof.plate_t
    y1 = prof.seat()[2][0]
    z = prof.cheek_bottom_z + em.mount_height_above_bottom
    points = []
    for side, sign in (("sol", -1.0), ("sag", 1.0)):
        for i, frac in enumerate(em.mount_fractions, start=1):
            y = y0 + frac * (y1 - y0)
            points.append(
                MountPoint(
                    f"yanak_{side}_{i}",
                    (sign * hinge.outer_half, y, z),
                    _x_axis(-sign),
                )
            )
    return tuple(points)


def rail_screw_points(params: Params) -> tuple[tuple[int, Fastening], ...]:
    """Ray tabanını yanaklara bağlayan bağlantı cepleri: (bölüm, cep). Cep yanak oturağındadır."""
    em = params.entry_module
    prof = RailProfile(params)
    hinge = HingeLayout(params)
    x_mid = hinge.clear_half + em.rail_wall_thickness + em.rail_flange_width / 2
    result = []
    for seg in (0, 1):
        n = prof.normal(seg)
        for side, sign in (("sol", -1.0), ("sag", 1.0)):
            for i, frac in enumerate(em.rail_screw_fractions, start=1):
                sy, sz = prof.point_on_surface(seg, frac * prof.segment_length(seg))
                ft = em.rail_floor_thickness
                position = (sign * x_mid, sy - ft * n[0], sz - ft * n[1])
                result.append(
                    (
                        seg,
                        Fastening(
                            f"ray{seg + 1}_{side}_{i}",
                            position,
                            (0.0, -n[0], -n[1]),
                            em.cheek_depth_below_rail,
                            PRINT_UP,
                            (-sign, 0.0, 0.0),
                            em.rail_flange_width / 2 + CUT_OVERRUN,
                            grip=ft,
                        ),
                    )
                )
    return tuple(result)


def hinge_pocket(params: Params) -> Fastening:
    """Menteşe milinin vidalandığı sağ kulak cebi (kulağın iç yüzünde)."""
    h = HingeLayout(params)
    return Fastening(
        "mentese",
        (h.clear_half, h.axis_y, h.axis_z),
        _x_axis(1.0),
        params.entry_module.hinge_ear_thickness,
        PRINT_UP,
        # Mil sol kulağın dış yüzünden girer, kapak mafsalından geçer, sağ kulağa vidalanır.
        grip=2 * h.clear_half + params.entry_module.hinge_ear_thickness,
    )


def all_fastenings(params: Params) -> tuple[Fastening, ...]:
    """Modüldeki bütün bağlantı cepleri (iskelet, ray, menteşe)."""
    through = params.entry_module.rail_flange_width
    mounts = tuple(
        Fastening(m.name, m.position, m.axis_into, through, PRINT_UP) for m in mount_points(params)
    )
    rail = tuple(f for _, f in rail_screw_points(params))
    return (*mounts, *rail, hinge_pocket(params))


def entry_body_assembled(params: Params) -> Part:
    """Ağız plakası + menteşe kulakları + yanaklar (modül koordinatı)."""
    em, slot = params.entry_module, params.entry_slot
    prof, hinge = RailProfile(params), HingeLayout(params)
    t, hw = em.plate_thickness, hinge.outer_half
    z_bot = prof.cheek_bottom_z

    plate = prism_x(
        [(0.0, z_bot), (t, z_bot), (t, hinge.plate_top_z), (0.0, hinge.plate_top_z)], -hw, hw
    )

    # Yanaklar: üst kenar ray tabanının alt çizgisi, altı düz.
    seat = prof.seat()
    inner = hinge.clear_half + em.rail_wall_thickness
    cheek_poly = [(t, z_bot), (t, seat[0][1]), seat[1], seat[2], (seat[2][0], z_bot)]
    cheeks = [prism_x(cheek_poly, inner, hw), prism_x(cheek_poly, -hw, -inner)]

    # Menteşe kulakları: plakadan içeri, ray duvarlarının üstünde.
    eh = em.hinge_ear_half_height
    ear_poly = [
        (t, hinge.axis_z - eh),
        (hinge.axis_y + eh, hinge.axis_z - eh),
        (hinge.axis_y + eh, hinge.axis_z + eh),
        (t, hinge.axis_z + eh),
    ]
    ears = [
        prism_x(ear_poly, hinge.clear_half, hinge.clear_half + em.hinge_ear_thickness),
        prism_x(ear_poly, -(hinge.clear_half + em.hinge_ear_thickness), -hinge.clear_half),
    ]

    mouth = prism_x(
        [
            (-CUT_OVERRUN, 0.0),
            (t + CUT_OVERRUN, 0.0),
            (t + CUT_OVERRUN, slot.height),
            (-CUT_OVERRUN, slot.height),
        ],
        -slot.width / 2,
        slot.width / 2,
    )
    pin_hole = cylinder(
        (hinge.pin_start_x - CUT_OVERRUN, hinge.axis_y, hinge.axis_z),
        _x_axis(1.0),
        (params.fasteners.m3 + params.tolerances.hole_clearance) / 2,
        em.hinge_ear_thickness + 2 * CUT_OVERRUN,
    )
    cuts = [
        mouth,
        pin_hole,
        *(joint_cut(params, f, em.heat_set_depth_extra) for f in all_fastenings(params)),
    ]
    body = plate.fuse(*cheeks, *ears).cut(*cuts).clean()
    return as_part(body)


@dataclass(frozen=True)
class FlapTextLine:
    """Kapak yazısının bir satırı: metin, uygulanan font boyu ve satır merkezinin yüksekliği (z)."""

    text: str
    size: float
    center_z: float
    width: float
    height: float


@dataclass(frozen=True)
class FlapTextLayout:
    """Giriş kapağının ön yüzündeki kabartma yazının yerleşimi (modül koordinatı).

    Yazı yalnız ağızdan görünen bölgeye yerleşir: yarığın iç kenarlarından `flap_text_margin`
    içeride, kapağın alt kenarının üstünde. Satırlar ortalanır; sığmayan satır küçültülür.
    """

    params: Params

    @property
    def front_y(self) -> float:
        """Kapağın ön (dışa bakan) yüzü."""
        em, hinge = self.params.entry_module, HingeLayout(self.params)
        return hinge.axis_y + em.flap_hinge_radius - em.flap_thickness

    @property
    def window(self) -> tuple[float, float, float, float]:
        """Yazı alanı (x0, x1, z0, z1): ağızdan görünen kapak yüzü, kenar payı düşülmüş."""
        em, slot = self.params.entry_module, self.params.entry_slot
        half = slot.width / 2 - em.flap_text_margin
        z0 = max(0.0, em.flap_floor_clearance) + em.flap_text_margin
        return (-half, half, z0, slot.height - em.flap_text_margin)

    def _sketch(self, text: str, size: float) -> Text:
        return Text(
            text,
            size,
            font=self.params.entry_module.flap_text_font,
            font_style=FontStyle.BOLD,
            align=(Align.CENTER, Align.CENTER),
        )

    @property
    def lines(self) -> tuple[FlapTextLine, ...]:
        em = self.params.entry_module
        if len(em.flap_text_sizes) != len(em.flap_text_lines):
            raise ValueError("flap_text_sizes ve flap_text_lines aynı sayıda olmalı")
        x0, x1, z0, z1 = self.window
        fitted: list[tuple[str, float, float, float]] = []
        for text, size in zip(em.flap_text_lines, em.flap_text_sizes, strict=True):
            bb = self._sketch(text, size).bounding_box()
            if bb.size.X > x1 - x0:
                size *= (x1 - x0) / bb.size.X
                bb = self._sketch(text, size).bounding_box()
            fitted.append((text, size, bb.size.X, bb.size.Y))
        total = sum(h for *_, h in fitted) + em.flap_text_line_gap * (len(fitted) - 1)
        if total > z1 - z0:
            raise ValueError(f"kapak yazısı {total:.1f} mm yüksek, alan {z1 - z0:.1f} mm")
        top = (z0 + z1) / 2 + total / 2
        out = []
        for text, size, w, h in fitted:
            out.append(FlapTextLine(text, size, top - h / 2, w, h))
            top -= h + em.flap_text_line_gap
        return tuple(out)

    def relief(self) -> Part | None:
        """Kabartma harfler: ön yüzden `flap_text_height` dışa (−Y), kapağın içine biraz girer."""
        em = self.params.entry_module
        solids: list[Solid] = []
        for line in self.lines:
            # Plane'in normali dışa (−Y) bakar; yerel +Y dünyada +Z'dir (yazı dik okunur).
            plane = Plane(
                origin=(0.0, self.front_y, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, -1.0, 0.0)
            )
            glyphs = extrude(
                self._sketch(line.text, line.size), amount=em.flap_text_height + CUT_OVERRUN
            )
            # Yazı sketch'inin merkezi bounding box merkezidir; satır merkezine taşınır.
            placed = Location((0.0, line.center_z, -CUT_OVERRUN)) * glyphs
            solids += (plane.location * placed).solids()
        if not solids:
            return None
        first, *rest = solids
        return as_part(first.fuse(*rest) if rest else first)


def entry_flap_assembled(params: Params) -> Part:
    """Giriş kapağı, kapalı konumda (modül koordinatı): plaka + mafsal silindiri."""
    em, hinge = params.entry_module, HingeLayout(params)
    r = em.flap_hinge_radius
    half = hinge.flap_width / 2
    # Plaka arka yüzü mafsal silindirinin arka teğetiyle aynı hizada (baskıda arka yüz tablaya
    # yatar) ve ağırlık merkezi milin arkasında kalır.
    back = hinge.axis_y + r
    z0 = em.flap_floor_clearance
    plate = prism_x(
        [
            (back - em.flap_thickness, z0),
            (back, z0),
            (back, hinge.axis_z),
            (back - em.flap_thickness, hinge.axis_z),
        ],
        -half,
        half,
    )
    barrel = cylinder((-half, hinge.axis_y, hinge.axis_z), _x_axis(1.0), r, 2 * half)
    hole = cylinder(
        (-half - CUT_OVERRUN, hinge.axis_y, hinge.axis_z),
        _x_axis(1.0),
        (params.fasteners.m3 + params.tolerances.hole_clearance) / 2,
        2 * half + 2 * CUT_OVERRUN,
    )
    adds = [barrel]
    text = FlapTextLayout(params).relief()
    if text is not None:
        adds.append(text)
    return as_part(plate.fuse(*adds).cut(hole).clean())


def hinge_pin(params: Params) -> Part:
    """Menteşe mili (referans, basılmaz): sol kulaktan girip sağ kulağın heat-set'ine vidalanır."""
    h = HingeLayout(params)
    return cylinder(
        (h.pin_start_x, h.axis_y, h.axis_z), _x_axis(1.0), params.fasteners.m3 / 2, h.pin_length
    )


def rail_segment_assembled(params: Params, segment: int) -> Part:
    """Ray bölümü (0: üst, 1: son): taban + iki duvar, kanatlar yanaklara oturur."""
    em = params.entry_module
    prof, hinge = RailProfile(params), HingeLayout(params)
    surface, seat, top = prof.surface, prof.seat(), prof.top_of_wall()
    a, b = segment, segment + 1
    floor_poly = [surface[a], surface[b], seat[b], seat[a]]
    wall_poly = [surface[a], surface[b], top[b], top[a]]
    inner = hinge.clear_half
    outer = inner + em.rail_wall_thickness
    pieces = [
        prism_x(floor_poly, -hinge.outer_half, hinge.outer_half),
        prism_x(wall_poly, inner, outer),
        prism_x(wall_poly, -outer, -inner),
    ]
    n = prof.normal(segment)
    holes = []
    for seg, f in rail_screw_points(params):
        if seg != segment:
            continue
        # Delik, ray yüzeyinin biraz üstünden yanak oturağının biraz altına iner (aynı eksen).
        lift = em.rail_floor_thickness + CUT_OVERRUN
        holes.append(
            cylinder(
                (f.position[0], f.position[1] + lift * n[0], f.position[2] + lift * n[1]),
                (0.0, -n[0], -n[1]),
                (params.fasteners.m3 + params.tolerances.hole_clearance) / 2,
                em.rail_floor_thickness + 2 * CUT_OVERRUN,
            )
        )
    first, *rest = pieces
    return as_part(first.fuse(*rest).cut(*holes).clean())


def _print_pose(shape: Part, rotate_x_deg: float) -> Part:
    """X ekseni etrafında döndürüp tabanı z=0'a oturtur (baskı yönü)."""
    return print_pose(shape, Axis.X, rotate_x_deg)


def entry_body(params: Params) -> Part:
    """Gövde, baskı yönünde: ön yüz tablada, yanaklar yukarı büyür."""
    return _print_pose(entry_body_assembled(params), 90.0)


def entry_flap(params: Params) -> Part:
    """Kapak, baskı yönünde: arka yüz tablada."""
    return _print_pose(entry_flap_assembled(params), -90.0)


def rail_upper(params: Params) -> Part:
    """Üst ray bölümü, baskı yönünde: ray yüzeyi yatay, tabanı tablada."""
    return _print_pose(rail_segment_assembled(params, 0), params.rail.angle_deg)


def rail_end(params: Params) -> Part:
    """Son ray bölümü, baskı yönünde: ray yüzeyi yatay, tabanı tablada."""
    return _print_pose(rail_segment_assembled(params, 1), params.rail.end_angle_deg)
