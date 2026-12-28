"""Kamera ve LED kubbesi (#24): Camera Module 3'ü tabla tabanının 14–15 cm üstünde, tablanın tam
ortasına bakacak biçimde tutan, LED'i dağıtık ışıkla yakan ayrı kapak.

Koordinat: iskeletle aynı (modül koordinatı; orijin ağız tabanının ön yüzdeki orta noktası,
X genişlik, Y içeri, Z yukarı). Kubbe iskeletin arka çerçevelerinin üst kenarına (`kubbe_*`
bağlantı noktaları, `SkeletonLayout.case_mounts`) dört M3 vidayla oturur; mekanizma düzeneğinde
ve kasada aynı bağlantıdır, veri toplama kasa basılmadan yapılabilir.

Yapı (montaj yönü; açık yüzü aşağıda):
- Alt flanş: iskelet kenarına oturan dikdörtgen halka; vidalar dikey inip iskeletteki
  heat-set / somun cebine girer. Vida başı flanşın üstündeki yandan açık yarığa oturur
  (`Dome.screw_seat`), tornavida yandan ve üstten erişir.
- Duvarlar: iç boşluk, alt dikdörtgenden (iskelet iç yüzleri arası) kamera plakasının
  altındaki küçük dikdörtgene doğru daralır; dış yüz, flanşın üstünde `Dome.outer_slope_deg` ile
  içe doğru toplanır, sonra iç boşluğu `Dome.wall` kalınlıkla izler.
- Kamera plakası: kart arka yüzüyle plakanın altına oturur, lens aşağı bakar (lens ekseni
  tabla merkezinden geçer, düşey). M2 vidalar kartın ön yüzünden girer, plakanın üstündeki
  altıgen yuvadaki M2 somuna sıkılır (karar: M2 heat-set yerine somun; heat-set M2 için kupon
  verisi yok, somun yuvası kupondaki `nut_clearance` ile aynı payla kalibre olur, sökülüp
  takılınca yalama yok). Plakanın altında kablo konnektörü için cep vardır.
- LED yuvası: iki uzun iç yüzde (±X) birer 5 V LED şerit cebi; önünde difüzör oyuğu.
  Difüzör (`kubbe_difuzoru`, 2 adet) ayrı ince beyaz plakadır: şerit ile pil arasında ışığı
  dağıtır, oyuğa oturur (yapıştırılır). Cep duvardan derindir; duvar cebin arkasında dıştan bir
  kabartmayla kalınlaşır (`Dome.led_back_thickness`), şerit kapalı tabana yapışır, dış ışık
  girmez. LED teli cebin arka ucundaki delikten dışarı çıkar. Karar: ayrı parça, çünkü kubbe mat
  siyah basılır, difüzör ise beyaz ve ince (0.8 mm) olmalıdır.
- Kablo yolu (`CablePath`): CSI şerit kablo kartın konnektöründen +Y'ye çıkar, plakanın
  altındaki oyukta kubbe arka duvarına uzanır, `Camera.bend_radius` yarıçaplı yayla duvar
  boyunca aşağı iner (kamera görüş konisinin dışında), ikinci yayla yatay döner ve duvarın
  alt kenarındaki çentikten kubbenin dışına çıkar. Çıkış noktası `DomeLayout.cable_exit`:
  Pi tarafı (#26) buna bağlanır.

İç yüzeyler mat siyah basılacak (`Finish.MATTE_BLACK`): kubbe parçasının tamamı mat siyah
filamentle basılır; difüzör beyazdır.

Baskı yönü ve desteksiz baskı: kubbe ters basılır (kamera plakası tablada, açık yüz üstte):
plaka tablada düz başlar, duvarlar dışa doğru açılır (dış yüz ≤ 45°, iç yüzler dikeye yakın
rampa), alt flanş son katmanlardır. Altıgen somun yuvaları tablaya açıktır: tavanları Ø ≤ 5 kısa
köprüdür. Vida başı yarığının tabanı 6 mm genişliğinde kısa köprüdür; LED cebinin tablaya bakan
tavanı ve dış kabartmanın altı 45° rampadır; difüzör oyuğunun basamağı 1 mm'dir. Kablo oyuğu ve
çentik açık yüze bakar. İstisna: yok; kubbe eğri değil, düz yüzlerden oluşan kesik piramittir.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cached_property

from build123d import Axis, Box, Edge, Face, Location, Part, Plane, Solid, Vector, Wire

from pilmatik_cad.fasteners import (
    CUT_OVERRUN,
    Fastening,
    Screw,
    as_part,
    choose_screw,
    cylinder,
    hex_prism,
    print_pose,
)
from pilmatik_cad.params import Params
from pilmatik_cad.parts.skeleton import SkeletonLayout

Pt = tuple[float, float]
Vec3 = tuple[float, float, float]
Rect = tuple[float, float, float]  # yarı genişlik (X), y0, y1

DOME_PART = "kamera_kubbesi"
DIFFUSER_PART = "kubbe_difuzoru"
DOME_PARTS = (DOME_PART, DIFFUSER_PART)
# Kablo yolunun oyuğu kablodan bu kadar geniş/kalın kesilir (mm).
CABLE_CUT_CLEARANCE = 0.4
# Kablo yolu örneklemesi (mm).
PATH_STEP = 0.5
# Difüzör plakasının oyuğa oturduğu taban ile plaka arasında bırakılan pay (mm).
DIFFUSER_SEAT_PLAY = 0.2


# --- Kablo yolu ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Line:
    a: Pt
    b: Pt


@dataclass(frozen=True)
class Arc:
    """(y, z) düzleminde yay: `sweep_deg` > 0 saat yönünün tersi."""

    center: Pt
    radius: float
    start_deg: float
    sweep_deg: float

    def at(self, t: float) -> Pt:
        a = math.radians(self.start_deg + self.sweep_deg * t)
        c, r = self.center, self.radius
        return (c[0] + r * math.cos(a), c[1] + r * math.sin(a))


Piece = Line | Arc


def _shift(p: Pt, n: Pt, d: float) -> Pt:
    return (p[0] + n[0] * d, p[1] + n[1] * d)


def _offset(piece: Piece, d: float) -> tuple[Pt, Pt, Pt]:
    """Parçanın `d` kadar sola ötelenmiş kopyası: (başlangıç, orta, bitiş)."""
    if isinstance(piece, Line):
        dy, dz = piece.b[0] - piece.a[0], piece.b[1] - piece.a[1]
        ln = math.hypot(dy, dz)
        n = (-dz / ln, dy / ln)
        a, b = _shift(piece.a, n, d), _shift(piece.b, n, d)
        return a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), b
    # Saat yönünün tersinde merkez solda (sol kenar R - d), saat yönünde sağda (R + d).
    r = piece.radius - d if piece.sweep_deg > 0 else piece.radius + d
    shifted = Arc(piece.center, r, piece.start_deg, piece.sweep_deg)
    return shifted.at(0.0), shifted.at(0.5), shifted.at(1.0)


def _edge(x: float, seg: tuple[Pt, Pt, Pt]) -> Edge:
    a, m, b = (Vector(x, p[0], p[1]) for p in seg)
    if isinstance(seg, tuple) and _is_straight(seg):
        return Edge.make_line(a, b)
    return Edge.make_three_point_arc(a, m, b)


def _is_straight(seg: tuple[Pt, Pt, Pt]) -> bool:
    (ay, az), (my, mz), (by, bz) = seg
    return abs((my - ay) * (bz - az) - (mz - az) * (by - ay)) < 1e-9


@dataclass(frozen=True)
class CablePath:
    """Kablonun (y, z) düzlemindeki orta çizgisi: doğru parçaları ve yaylar; şerit düz yatar
    (genişliği X boyunca), yalnız X eksenli bükülür."""

    pieces: tuple[Piece, ...]

    @property
    def length(self) -> float:
        return sum(
            math.dist(p.a, p.b)
            if isinstance(p, Line)
            else p.radius * math.radians(abs(p.sweep_deg))
            for p in self.pieces
        )

    @property
    def min_radius(self) -> float:
        radii = [p.radius for p in self.pieces if isinstance(p, Arc)]
        return min(radii) if radii else math.inf

    @property
    def start(self) -> Pt:
        first = self.pieces[0]
        return first.a if isinstance(first, Line) else first.at(0.0)

    @property
    def end(self) -> Pt:
        last = self.pieces[-1]
        return last.b if isinstance(last, Line) else last.at(1.0)

    def points(self, step: float = PATH_STEP) -> list[Pt]:
        """Orta çizgiyi en çok `step` aralıkla örnekler; parçalar arasında kesinti olmaz."""
        out: list[Pt] = [self.start]
        for p in self.pieces:
            if isinstance(p, Line):
                n = max(1, math.ceil(math.dist(p.a, p.b) / step))
                out += [
                    (p.a[0] + (p.b[0] - p.a[0]) * i / n, p.a[1] + (p.b[1] - p.a[1]) * i / n)
                    for i in range(1, n + 1)
                ]
            else:
                n = max(1, math.ceil(p.radius * math.radians(abs(p.sweep_deg)) / step))
                out += [p.at(i / n) for i in range(1, n + 1)]
        return out

    def corridor(self, thickness: float, width: float) -> Part:
        """Şeridin kapladığı hacim: orta çizginin iki yanında `thickness / 2`, X'te `width`
        (x = 0 ortalı)."""
        x0, h = -width / 2, thickness / 2
        left = [_offset(p, h) for p in self.pieces]
        right = [_offset(p, -h) for p in self.pieces]
        edges = [
            *(_edge(x0, seg) for seg in left),
            Edge.make_line(Vector(x0, *left[-1][2]), Vector(x0, *right[-1][2])),
            *(_edge(x0, (seg[2], seg[1], seg[0])) for seg in reversed(right)),
            Edge.make_line(Vector(x0, *right[0][0]), Vector(x0, *left[0][0])),
        ]
        return Part([Solid.extrude(Face(Wire(edges)), Vector(width, 0.0, 0.0))])


@dataclass(frozen=True)
class CableExit:
    """Kablonun kubbeden çıkış noktası (Pi tarafı #26 buna bağlanır): `position` kablo orta
    çizgisinin kubbe dış yüzünü deldiği nokta, `direction` kablonun gittiği yön."""

    position: Vec3
    direction: Vec3
    # Çıkıştan sonra kubbe içinden dışa kalan kablo boyu (serbest uç dahil değil).
    inside_length: float


# --- Yerleşim --------------------------------------------------------------------------------


@dataclass(frozen=True)
class DomeLayout:
    """Kubbenin bütün ölçüleri: iskelet yerleşiminden ve kamera parametrelerinden türetilir."""

    params: Params

    @cached_property
    def skeleton(self) -> SkeletonLayout:
        return SkeletonLayout(self.params)

    # --- Dikey yerleşim --------------------------------------------------------------------

    @property
    def cy(self) -> float:
        """Lens ekseninin Y'si: tabla merkezi (X'te lens ekseni x = 0'dadır)."""
        return self.skeleton.tray.pivot[0]

    @property
    def z_base(self) -> float:
        """Kubbenin oturduğu iskelet üst kenarı."""
        return self.skeleton.rear_top_z

    @property
    def lens_z(self) -> float:
        """Lens ön yüzü: tabla tabanından `Camera.lens_to_tray` yukarıda."""
        return self.skeleton.floor_z + self.params.camera.lens_to_tray

    @property
    def board_back_z(self) -> float:
        """Kartın arka yüzü = kamera plakasının alt yüzü."""
        cam = self.params.camera
        return self.lens_z + cam.board_thickness + cam.lens_block_height

    @property
    def top_z(self) -> float:
        return self.board_back_z + self.params.dome.plate_thickness

    @property
    def cavity_height(self) -> float:
        return self.board_back_z - self.z_base

    @property
    def y_range(self) -> tuple[float, float]:
        return self.skeleton.dome_y_range

    @property
    def board_edge_y(self) -> float:
        """Kartın konnektör tarafındaki kenarı (kablo çıkışı)."""
        cam = self.params.camera
        return self.cy + cam.board_height - cam.lens_from_edge

    # --- İç boşluk ve dış yüz -------------------------------------------------------------

    @property
    def sight_front_y(self) -> float:
        """Ön duvarın iç yüzünün tabandaki Y'si: lensten tabla tabanının ön kenarına giden görüş
        çizgisinin kubbe tabanındaki Y'sinin `view_margin` önü."""
        lay = self.skeleton
        reach = lay.tray.half_width * (self.lens_z - self.z_base) / self.params.camera.lens_to_tray
        return self.cy - reach - self.params.dome.view_margin

    @cached_property
    def cavity_bottom(self) -> Rect:
        """Alt dikdörtgen: iskelet iç yüzleri arası, Y'de kubbe aralığı eksi duvar."""
        y0, y1 = self.y_range
        w = self.params.dome.wall
        return (self.skeleton.inner_x, max(y0 + w, self.sight_front_y), y1 - w)

    @cached_property
    def cavity_top(self) -> Rect:
        """Plakanın altındaki dikdörtgen: kart + pay; arkada kablo dönüşü için yer."""
        cam, d = self.params.camera, self.params.dome
        half_x = cam.board_width / 2 + d.board_margin
        front = self.cy - cam.lens_from_edge - d.board_margin
        rear = self.board_edge_y + cam.bend_radius + d.cable_wall_gap + 1.0
        return (half_x, front, rear)

    def cavity(self, z_rel: float) -> Rect:
        t = z_rel / self.cavity_height
        b, top = self.cavity_bottom, self.cavity_top
        return tuple(b[i] + (top[i] - b[i]) * t for i in range(3))  # type: ignore[return-value]

    def outer(self, z_rel: float) -> Rect:
        """Dış yüz: flanş (dik), sonra `outer_slope_deg` ile içe, iç boşluğu `wall` kalınlıkla
        izleyene dek; plakada dik."""
        d = self.params.dome
        c = self.cavity(min(z_rel, self.cavity_height))
        slope = math.tan(math.radians(d.outer_slope_deg))
        flange_x = self.skeleton.outer_x - slope * max(0.0, z_rel - d.flange_height)
        return (max(c[0] + d.wall, flange_x), c[1] - d.wall, c[2] + d.wall)

    @property
    def outer_sections(self) -> tuple[float, ...]:
        """Dış yüzün kırılma yükseklikleri (z, tabana göre)."""
        d, h = self.params.dome, self.cavity_height
        slope = math.tan(math.radians(d.outer_slope_deg))
        b, top = self.cavity_bottom, self.cavity_top
        sx = (b[0] - top[0]) / h
        zs = {0.0, d.flange_height, h, h + d.plate_thickness}
        # 45° çizgi ile iç yüz + duvar çizgisinin kesiştiği yükseklik.
        meet = (self.skeleton.outer_x + slope * d.flange_height - b[0] - d.wall) / (slope - sx)
        if d.flange_height < meet < h:
            zs.add(meet)
        return tuple(sorted(zs))

    # --- Bağlantılar --------------------------------------------------------------------------

    @cached_property
    def mounts(self) -> tuple[tuple[str, Fastening], ...]:
        """İskelet cebinin (host çerçeve, bağlantı) karşılığı olan kubbe vida noktaları."""
        return tuple(
            (host, f) for host, f in self.skeleton.case_fastenings() if f.name.startswith("kubbe_")
        )

    def mount_screw(self, f: Fastening) -> Screw:
        return choose_screw(self.params, f, self.params.dome.screw_seat)

    # --- Kamera ---------------------------------------------------------------------------

    @property
    def camera_origin(self) -> Vec3:
        """Kamera proxy'sinin yerel orijini (lens ekseni, kart arka yüzü) montajda."""
        return (0.0, self.cy, self.board_back_z)

    def camera_holes(self) -> tuple[Pt, ...]:
        """Kart montaj delikleri (x, y), montaj koordinatında."""
        cam = self.params.camera
        row0 = self.cy - cam.lens_from_edge + cam.hole_row_from_edge
        return tuple(
            (sx * cam.hole_spacing_x / 2, row0 + k * cam.hole_spacing_y)
            for k in (0, 1)
            for sx in (-1.0, 1.0)
        )

    @property
    def m2_pocket_depth(self) -> float:
        return self.params.fasteners.m2_nut_thickness + 0.4

    @cached_property
    def m2_screw_length(self) -> float:
        """Kartın ön yüzünden girip somundan tam geçen, plakanın üstünden taşmayan en kısa
        standart M2 boyu."""
        f, cam, d = self.params.fasteners, self.params.camera, self.params.dome
        need = cam.board_thickness + (d.plate_thickness - self.m2_pocket_depth) + f.m2_nut_thickness
        limit = cam.board_thickness + d.plate_thickness
        for length in sorted(f.m2_screw_lengths):
            if need - 1e-9 <= length <= limit + 1e-9:
                return length
        raise ValueError(
            f"{need:.1f}–{limit:.1f} mm arası standart M2 vida boyu yok "
            "(Fasteners.m2_screw_lengths)"
        )

    def m2_fastening(self, x: float, y: float) -> Fastening:
        """Plaka üst yüzündeki M2 somun yuvası (eksen aşağı)."""
        return Fastening(
            f"kamera_m2_{'sol' if x < 0 else 'sag'}_{'on' if y < self.cy + 1 else 'arka'}",
            (x, y, self.top_z),
            (0.0, 0.0, -1.0),
            self.params.dome.plate_thickness,
            (0.0, 1.0, 0.0),
        )

    # --- LED ve difüzör -----------------------------------------------------------------------

    @property
    def wall_tilt_deg(self) -> float:
        """Uzun iç yüzün dikeyden eğimi (derece)."""
        b, top = self.cavity_bottom, self.cavity_top
        return math.degrees(math.atan((b[0] - top[0]) / self.cavity_height))

    @property
    def rabbet_depth(self) -> float:
        return self.params.dome.diffuser_thickness + DIFFUSER_SEAT_PLAY

    @property
    def plate_length(self) -> float:
        d = self.params.dome
        return d.led_strip_length + 2 * d.diffuser_overlap

    @property
    def plate_width(self) -> float:
        d = self.params.dome
        return d.led_strip_width + 2 * d.diffuser_overlap

    @cached_property
    def led_anchor(self) -> Vec3:
        """Şerit merkezinin +X iç yüzdeki noktası (yüzeyde)."""
        z_rel = self.params.dome.led_height_above_base
        c = self.cavity(z_rel)
        return (c[0], (c[1] + c[2]) / 2, self.z_base + z_rel)

    def slab(self, d0: float, d1: float, length: float, width: float) -> Part:
        """+X iç yüzüne paralel levha: yüzeyin dışına doğru `d0`..`d1` derinlikte (negatif = iç
        boşluk tarafı), Y'de `length`, eğim boyunca `width`; şerit merkezinde ortalı."""
        theta = self.wall_tilt_deg
        a = math.radians(theta)
        n = (math.cos(a), 0.0, math.sin(a))
        ax, ay, az = self.led_anchor
        mid = (d0 + d1) / 2
        center = (ax + n[0] * mid, ay, az + n[2] * mid)
        return as_part(Box(d1 - d0, length, width).moved(Location(center, (0.0, -theta, 0.0))))

    def wall_prism(self, points: list[Pt], length: float) -> Part:
        """+X iç yüzüne bağlı prizma: `points` (derinlik, eğim boyunca yükseklik) köşeleri
        `slab` ile aynı eksenlerde, şerit merkezinden ölçülür; Y'de `length`, ortalı."""
        a = math.radians(self.wall_tilt_deg)
        ax, ay, az = self.led_anchor
        corners = [
            Vector(
                ax + p * math.cos(a) - q * math.sin(a),
                ay - length / 2,
                az + p * math.sin(a) + q * math.cos(a),
            )
            for p, q in points
        ]
        face = Face(Wire.make_polygon(corners, close=True))
        return Part([Solid.extrude(face, Vector(0.0, length, 0.0))])

    @property
    def led_pocket_floor(self) -> float:
        """LED cebinin tabanı (şeridin yapıştığı yüz): iç yüzden derinlik."""
        d = self.params.dome
        return self.rabbet_depth + d.led_strip_thickness + d.led_air_gap

    def _ramp(self, run: float) -> float:
        """Duvara dik `run` kadar giden, baskıda 45° duran rampanın duvar boyunca boyu."""
        return run * math.tan(math.radians(45.0 - self.wall_tilt_deg))

    def led_pocket(self) -> Part:
        """+X yüzdeki LED cebi (kesim). Baskıda tavan olan alt kenarı 45° rampadır."""
        d = self.params.dome
        floor, mouth = self.led_pocket_floor, self.rabbet_depth - 0.1
        top = d.led_strip_width / 2 + d.led_pocket_margin
        # Rampa şeridin kenarının hemen dışından başlar: difüzörün oturduğu basamak kalır.
        low = -(d.led_strip_width / 2 + 0.1)
        return self.wall_prism(
            [(mouth, top), (floor, top), (floor, low), (mouth, low - self._ramp(floor - mouth))],
            d.led_strip_length + 2 * d.led_pocket_margin,
        )

    def led_pad(self) -> Part:
        """Cebin arkasındaki dış kabartma, +X duvarında; baskıda alta gelen kenarı 45° rampadır."""
        d = self.params.dome
        face = self.led_pocket_floor + d.led_back_thickness
        # Duvarın içinde başlar (iç yüze taşmaz).
        root = d.wall / 2
        edge = d.led_strip_width / 2 + d.led_pocket_margin + d.led_back_thickness
        run = face - root
        # Duvardan dışa doğru rampa: normalin eğimi yüzünden duvar boyunca `run`dan uzundur.
        rise = run * math.tan(math.radians(45.0 + self.wall_tilt_deg))
        return self.wall_prism(
            [(root, -edge), (face, -edge), (face, edge), (root, edge + rise)],
            self.plate_length + 2 * d.led_pad_margin,
        )

    def led_wire_hole(self) -> Part:
        """LED telinin deliği: cebin arka (+Y) ucunda, difüzörün altından kabartmanın dışına."""
        d = self.params.dome
        a = math.radians(self.wall_tilt_deg)
        n = (math.cos(a), 0.0, math.sin(a))
        ax, ay, az = self.led_anchor
        start = self.rabbet_depth - 0.1
        y = ay + d.led_strip_length / 2 + d.led_pocket_margin
        return cylinder(
            (ax + n[0] * start, y, az + n[2] * start),
            n,
            d.led_wire_hole / 2,
            self.led_pocket_floor + d.led_back_thickness - start + 2 * CUT_OVERRUN,
        )

    def diffuser_slab(self) -> Part:
        """Difüzör plakası, +X yüzde oyuğun tabanına oturmuş (montaj koordinatı)."""
        t = self.params.dome.diffuser_thickness
        return self.slab(
            self.rabbet_depth - t, self.rabbet_depth, self.plate_length, self.plate_width
        )

    def strip_slab(self) -> Part:
        """LED şerit, +X yüzde cebin tabanına oturmuş."""
        d = self.params.dome
        floor = self.led_pocket_floor
        return self.slab(
            floor - d.led_strip_thickness, floor, d.led_strip_length, d.led_strip_width
        )

    # --- Kablo -----------------------------------------------------------------------------

    def _rear_wall_y(self, z: float) -> float:
        """Arka iç duvarın z'deki Y'si (alt/üst dikdörtgenin doğrusal uzantısı)."""
        b, top = self.cavity_bottom, self.cavity_top
        return b[2] + (top[2] - b[2]) * (z - self.z_base) / self.cavity_height

    @cached_property
    def cable_path(self) -> CablePath:
        cam, d = self.params.camera, self.params.dome
        radius = cam.bend_radius
        b, top = self.cavity_bottom, self.cavity_top
        tilt = math.atan((b[2] - top[2]) / self.cavity_height)  # arka duvarın dikeyden eğimi
        offset = d.cable_wall_gap / math.cos(tilt)
        alpha = math.pi / 2 - tilt
        tangent = radius * math.tan(alpha / 2)
        z_top = self.board_back_z + d.cable_slot_height
        z_out = self.z_base + d.cable_notch_height / 2
        v_top = (self._rear_wall_y(z_top) - offset, z_top)
        v_out = (self._rear_wall_y(z_out) - offset, z_out)
        slope = (math.sin(tilt), -math.cos(tilt))  # yolun inen doğrultusu
        start = (self.board_edge_y, z_top)
        a1 = (v_top[0] - tangent, z_top)
        if a1[0] < start[0] - 1e-9:
            raise ValueError("kablo yayı kart kenarından önce başlıyor: kubbe arka duvarı dar")
        arc1 = Arc((a1[0], z_top - radius), radius, 90.0, -math.degrees(alpha))
        b1 = arc1.at(1.0)
        b2 = (v_out[0] - tangent * slope[0], v_out[1] - tangent * slope[1])
        left_normal = (-slope[1], slope[0])
        c2 = (b2[0] + radius * left_normal[0], b2[1] + radius * left_normal[1])
        arc2 = Arc(
            c2, radius, math.degrees(math.atan2(b2[1] - c2[1], b2[0] - c2[0])), math.degrees(alpha)
        )
        exit_y = self.y_range[1] + d.cable_exit_stub
        pieces: list[Piece] = []
        if a1[0] - start[0] > 1e-9:
            pieces.append(Line(start, a1))
        pieces += [arc1, Line(b1, b2), arc2, Line(arc2.at(1.0), (exit_y, z_out))]
        return CablePath(tuple(pieces))

    @cached_property
    def cable_exit(self) -> CableExit:
        d = self.params.dome
        z_out = self.z_base + d.cable_notch_height / 2
        stub = d.cable_exit_stub
        return CableExit(
            (0.0, self.y_range[1], z_out),
            (0.0, 1.0, 0.0),
            self.cable_path.length - stub,
        )

    def cable_corridor(self) -> Part:
        cam = self.params.camera
        return self.cable_path.corridor(cam.corridor_thickness, cam.ribbon_width + 1.0)


# --- Geometri --------------------------------------------------------------------------------


def _rect_wire(z: float, rect: Rect) -> Wire:
    hx, y0, y1 = rect
    return Wire.make_polygon(
        [Vector(-hx, y0, z), Vector(hx, y0, z), Vector(hx, y1, z), Vector(-hx, y1, z)],
        close=True,
    )


def _loft(sections: list[tuple[float, Rect]]) -> Part:
    return Part([Solid.make_loft([_rect_wire(z, r) for z, r in sections], ruled=True)])


def _box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part:
    center = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    return as_part(Box(x1 - x0, y1 - y0, z1 - z0).moved(Location(center)))


def dome_assembled(params: Params) -> Part:
    """Kubbe, montaj koordinatında (açık yüz aşağıda, iskelet üst kenarında)."""
    lay = DomeLayout(params)
    d, tol, fs = params.dome, params.tolerances, params.fasteners
    zb, h = lay.z_base, lay.cavity_height

    outer = _loft([(zb + z, lay.outer(z)) for z in lay.outer_sections])
    cavity = _loft(
        [(zb - CUT_OVERRUN, lay.cavity(0.0)), (zb, lay.cavity(0.0)), (zb + h, lay.cavity(h))]
    )
    led_pad = lay.led_pad()
    body = outer + led_pad + as_part(led_pad.mirror(Plane.YZ)) - cavity
    cuts: list[Part] = []

    # İskelet vidaları: dikey delik + üstte yandan açık baş yuvası.
    head_half = (fs.m3_head_diameter + d.head_slot_clearance) / 2
    for _, f in lay.mounts:
        x, y, _ = f.position
        sign = 1.0 if x > 0 else -1.0
        hole = cylinder(
            (x, y, zb - CUT_OVERRUN),
            (0.0, 0.0, 1.0),
            (fs.m3 + tol.hole_clearance) / 2,
            d.screw_seat + 2 * CUT_OVERRUN,
        )
        inner_x, outer_x = abs(x) - head_half, abs(x) + head_half + 20.0
        slot = _box(
            min(sign * inner_x, sign * outer_x),
            max(sign * inner_x, sign * outer_x),
            y - head_half,
            y + head_half,
            zb + d.screw_seat,
            lay.top_z + CUT_OVERRUN,
        )
        cuts += [hole, slot]

    # Kamera: M2 delikleri, somun yuvaları, konnektör cebi.
    for x, y in lay.camera_holes():
        f = lay.m2_fastening(x, y)
        cuts.append(
            cylinder(
                (x, y, lay.board_back_z - CUT_OVERRUN),
                (0.0, 0.0, 1.0),
                (fs.m2 + tol.hole_clearance) / 2,
                d.plate_thickness + 2 * CUT_OVERRUN,
            )
        )
        cuts.append(
            hex_prism(
                f,
                -CUT_OVERRUN,
                lay.m2_pocket_depth + CUT_OVERRUN,
                fs.m2_nut_across_flats + tol.nut_clearance,
            )
        )
    cam = params.camera
    edge = lay.board_edge_y
    pad = CABLE_CUT_CLEARANCE
    cuts.append(
        _box(
            -cam.connector_width / 2 - pad,
            cam.connector_width / 2 + pad,
            edge - cam.connector_depth - pad,
            edge + pad,
            lay.board_back_z - CUT_OVERRUN,
            lay.board_back_z + cam.connector_height + pad,
        )
    )

    # Kablo yolu: oyuk + duvarın alt kenarında çentik.
    cuts.append(
        lay.cable_path.corridor(cam.corridor_thickness + 2 * pad, cam.ribbon_width + 1.0 + 2 * pad)
    )
    y_out = lay.y_range[1]
    cuts.append(
        _box(
            -d.cable_notch_width / 2,
            d.cable_notch_width / 2,
            lay.cavity_bottom[2] - 1.0,
            y_out + CUT_OVERRUN,
            zb - CUT_OVERRUN,
            zb + d.cable_notch_height,
        )
    )

    # LED şerit cebi ve difüzör oyuğu (her iki uzun iç yüzde).
    fit = tol.fit_clearance
    rabbet = lay.slab(-0.5, lay.rabbet_depth, lay.plate_length + fit, lay.plate_width + fit)
    for shape in (rabbet, lay.led_pocket(), lay.led_wire_hole()):
        cuts += [shape, as_part(shape.mirror(Plane.YZ))]

    for cut in cuts:
        body = body - cut
    return as_part(body)


def dome(params: Params) -> Part:
    """Kubbe, baskı yönünde: kamera plakası tablada, açık yüz yukarıda."""
    return print_pose(dome_assembled(params), Axis.X, 180.0)


def diffuser_assembled(params: Params) -> Part:
    """+X iç yüzdeki difüzör plakası (montajda -X'tekini ayna yansıması verir)."""
    return DomeLayout(params).diffuser_slab()


def diffuser(params: Params) -> Part:
    """Difüzör plakası, baskı yönünde: düz yatar (uzunluk X, genişlik Y, kalınlık Z)."""
    lay = DomeLayout(params)
    t = params.dome.diffuser_thickness
    return as_part(Box(lay.plate_length, lay.plate_width, t).moved(Location((0.0, 0.0, t / 2))))


# --- Satın alınan öğeler -----------------------------------------------------------------------


def m2_screw_reference(params: Params, lay: DomeLayout, x: float, y: float) -> Part:
    """Kartın ön yüzünden (altından) plakaya giren M2 vida (referans)."""
    fs, cam = params.fasteners, params.camera
    seat = lay.board_back_z - cam.board_thickness
    shank = cylinder((x, y, seat), (0.0, 0.0, 1.0), fs.m2 / 2, lay.m2_screw_length)
    head = cylinder(
        (x, y, seat - fs.m2_head_height),
        (0.0, 0.0, 1.0),
        fs.m2_head_diameter / 2,
        fs.m2_head_height,
    )
    return as_part(shank.fuse(head))


def m2_nut_reference(params: Params, lay: DomeLayout, x: float, y: float) -> Part:
    """Plaka üstündeki yuvanın tabanına oturan M2 somun (halka, referans)."""
    fs = params.fasteners
    f = lay.m2_fastening(x, y)
    start = lay.m2_pocket_depth - fs.m2_nut_thickness
    nut = hex_prism(f, start, fs.m2_nut_thickness, fs.m2_nut_across_flats)
    hole = cylinder(
        (x, y, lay.top_z - start + CUT_OVERRUN),
        (0.0, 0.0, -1.0),
        fs.m2 / 2,
        fs.m2_nut_thickness + 2 * CUT_OVERRUN,
    )
    return as_part(nut - hole)


def m2_screw_label(lay: DomeLayout) -> str:
    return f"M2×{lay.m2_screw_length:g} vida (DIN 912)"


M2_NUT_LABEL = "M2 somun (DIN 934)"


__all__ = [
    "DIFFUSER_PART",
    "DOME_PART",
    "DOME_PARTS",
    "CableExit",
    "CablePath",
    "DomeLayout",
    "diffuser",
    "diffuser_assembled",
    "dome",
    "dome_assembled",
    "m2_nut_reference",
    "m2_screw_label",
    "m2_screw_reference",
]
