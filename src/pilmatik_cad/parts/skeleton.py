"""İç iskelet: mekanizma modüllerinin M3 ile bağlandığı taşıyıcı (mekanizma düzeneği, #23).

Koordinat: modül koordinatı (orijin ağız tabanının ön yüzdeki orta noktası; X genişlik, Y içeri,
Z yukarı). İskelet, modüllerin konumuna uyar; modüller iskelete göre değil, iskelet modüllerin
bağlanma noktalarına (`MountPoint`) göre çizilir.

Yapı:
- Yan çerçeveler (`iskelet_{sol,sag}_{on,arka}`): X'e dik, `Skeleton.frame_thickness`
  kalınlığında düz levhalar; iç yüzleri x = ±`SkeletonLayout.inner_x` (en dıştaki modül bağlantı
  yüzü). Levha dolu değildir: kenar çubuğu + bağlantı noktalarında kare ped + pedi en yakın
  kenara bağlayan çubuk (açıklıklardan kaçar). Aradaki boşluklar hafiflik ve kablo içindir.
  Modül bağlantısında iç yüzden modül yüzüne uzanan silindir taşıyıcı (boss) vardır; M3 vida dış
  yüzden girer, başı gerekirse havşaya (baş yuvası) gömülür: vida ucu ne heat-set cebinin dibine
  değer ne somun yuvasının öbür yüzünden taşar (`fasteners.choose_counterbored_screw`).
- Ön çerçeve: giriş ağzı + ray yanakları ve iade kanalı. Tabanı masaya basar.
- Arka çerçeve: tabla yatağı ve oluk. Ön bölümü (bacak) masaya basar; arka bölümü kova
  hacminin üstünde biter (kova yandaki bakım kapağından çekilir, çıkış yolu boş kalır). Sağ arka
  çerçevede servo penceresi vardır: servo ve kablosu pencereden dışarı çıkar.
- Ek levhası (`iskelet_ek_levhasi`, 2 adet): ön ve arka çerçeveyi birleşim çizgisinde dış
  yüzden birleştirir (her çerçeveye iki vida).
- Kiriş (`iskelet_kirisi`, 2 adet, aynı parça): yatay gövde + iki uçta çerçeve iç yüzüne oturan
  dikey flanş; ön-alt kiriş iade kanalının altında, arka kiriş oluğun üstünde sol ve sağ
  çerçeveyi bağlar. Flanşlarda M3 cepleri, vida çerçevenin dış yüzünden girer.

Kasa arayüzü (`mount_points`): sonraki işler için adlandırılmış M3 cepleri; kubbe (#24) arka
çerçevenin üst kenarında, hazne (#25) arka bölümün alt kenarında, elektronik tablası (#26) arka
kenarda, ön panel (#28) ön kenarda, yan paneller (#28) dış yüzde.

Boş hacimler (`reserved_volumes`): kubbe (tabla yatağının üstü, iskeletin üst kenarından
başlayıp lens–tabla aralığı + kubbe yüksekliğine kadar; Y'de arka kubbe vidasına kadar uzar),
kova (oluk çıkışının altında, tabla yatağının arkasında) ve kovanın yana çıkış yolu.
İskelet bu hacimlere girmez (test edilir).

Baskı yönü ve desteksiz baskı: çerçeveler dış yüzü tablada, pedler ve taşıyıcılar yukarı
büyür; bütün yan yüzler dik. Havşa ve heat-set cepleri tabladan açılır: tavanları Ø ≤ 6 kısa
köprüdür. Kenar ceplerinin eksenleri yataydır (Ø4 kısa köprü). Kiriş gövdesi tablada, flanşlar
dik; flanş cepleri yatay (Ø4). Ek levhası havşalı yüzü yukarı basılır. İstisna yok.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property

from build123d import Axis, Location, Part

from pilmatik_cad.fasteners import (
    CUT_OVERRUN,
    Fastening,
    Screw,
    as_part,
    choose_counterbored_screw,
    cylinder,
    joint_cut,
    print_pose,
    prism_x,
)
from pilmatik_cad.params import Params
from pilmatik_cad.parts.channel import ChannelFrame
from pilmatik_cad.parts.chute import ChuteLayout
from pilmatik_cad.parts.entry_rail import MountPoint, all_fastenings
from pilmatik_cad.parts.ir_sensor import holder_fastenings, holder_part, ir_sites, window_rect
from pilmatik_cad.parts.return_channel import ReturnLayout
from pilmatik_cad.parts.tray import TrayLayout

Pt = tuple[float, float]  # (y, z)
Vec3 = tuple[float, float, float]
Rect = tuple[float, float, float, float]  # y0, y1, z0, z1

SIDES: tuple[tuple[str, float], ...] = (("sol", -1.0), ("sag", 1.0))
FRONT, REAR = "on", "arka"
FRAME_PARTS = tuple(f"iskelet_{side}_{piece}" for piece in (FRONT, REAR) for side, _ in SIDES)
BEAM_PART = "iskelet_kirisi"
SPLICE_PART = "iskelet_ek_levhasi"
SKELETON_PARTS = (*FRAME_PARTS, BEAM_PART, SPLICE_PART)
# Açıklıkların çubuk seçiminde kenarlarından bırakılan pay (mm).
OPENING_MARGIN = 1.0
# Kova çıkış yolunun X'te iki yana uzandığı mesafe (kasanın dışına kadar).
REMOVAL_REACH = 400.0


def frame_name(side: str, piece: str) -> str:
    return f"iskelet_{side}_{piece}"


@dataclass(frozen=True)
class ModuleMount:
    """Bir modülün iskelete bağlanma cebi ve cebi taşıyan basılan parça."""

    host: str
    fastening: Fastening


def module_mounts(params: Params) -> tuple[ModuleMount, ...]:
    """Bütün mekanizma modüllerinin iskelete bağlanma cepleri (modül koordinatı)."""
    entry = tuple(
        ModuleMount("giris_agzi_govde", f)
        for f in all_fastenings(params)
        if f.name.startswith("yanak_")
    )
    cradle = tuple(ModuleMount("tabla_yatagi", f) for f in TrayLayout(params).mount_fastenings())
    chute = tuple(ModuleMount("oluk", f) for f in ChuteLayout(params).fastenings())
    ret = tuple(ModuleMount("iade_kanali", f) for f in ReturnLayout(params).mount_fastenings())
    return (*entry, *cradle, *chute, *ret)


@dataclass(frozen=True)
class SkeletonJoint:
    """İskelet vidası: hangi çerçeveden (ya da ek levhasından) girer, hangi cebe vidalanır."""

    side: str
    piece: str
    screw: Screw
    counterbore: float
    # Vida başının oturduğu parça (çerçeve ya da ek levhası) ve cebin bulunduğu parça.
    head_part: str
    host: str
    # Çerçevenin iç yüzünden modül yüzüne uzanan taşıyıcı boyu (yalnız modül bağlantılarında).
    boss_length: float = 0.0

    @property
    def fastening(self) -> Fastening:
        return self.screw.fastening

    @property
    def yz(self) -> Pt:
        p = self.fastening.position
        return (p[1], p[2])


@dataclass(frozen=True)
class BeamPlacement:
    name: str
    y_center: float
    z_bottom: float


def _rect_poly(r: Rect) -> list[Pt]:
    y0, y1, z0, z1 = r
    return [(y0, z0), (y1, z0), (y1, z1), (y0, z1)]


def _rects_overlap(a: Rect, b: Rect) -> bool:
    return a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]


def _rect_hits_circle(r: Rect, center: Pt, radius: float) -> bool:
    y = min(max(center[0], r[0]), r[1])
    z = min(max(center[1], r[2]), r[3])
    return math.hypot(y - center[0], z - center[1]) < radius


@dataclass(frozen=True)
class Openings:
    """Çerçevedeki açıklıklar: daireler ve dikdörtgenler (servo penceresi, IR kart pencereleri)."""

    circles: tuple[tuple[Pt, float], ...]
    rects: tuple[Rect, ...]

    def blocks(self, r: Rect) -> bool:
        m = OPENING_MARGIN
        if any(_rect_hits_circle(r, c, rad + m) for c, rad in self.circles):
            return True
        return any(_rects_overlap(r, (a - m, b + m, c - m, d + m)) for a, b, c, d in self.rects)


def _lying_height(params: Params) -> float:
    """Yatan pilin tabana dik en büyük yüksekliği: en büyük ikinci ölçü (D'de çap)."""
    heights = []
    for b in params.batteries.all():
        if b.box is not None:
            dims = sorted((b.box.x, b.box.y, b.box.z))
        else:
            assert b.diameter is not None and b.length is not None
            dims = sorted((b.diameter, b.diameter, b.length))
        heights.append(dims[1])
    return max(heights)


def _segment_distance(p: Pt, a: Pt, b: Pt) -> float:
    ay, az = a
    dy, dz = b[0] - ay, b[1] - az
    length2 = dy * dy + dz * dz
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((p[0] - ay) * dy + (p[1] - az) * dz) / length2))
    return math.hypot(p[0] - (ay + t * dy), p[1] - (az + t * dz))


def _edge_spot(
    start: Pt, end: Pt, fraction: float, depth: Pt, avoid: Sequence[Pt], gap: float
) -> Pt:
    """Kenar üstünde `fraction`'a en yakın, cebi (kenardan `depth` vektörü boyunca) `avoid`
    noktalarına en az `gap` uzak kalan nokta; kenar uçlarından `gap`/2 içeride."""
    length = math.hypot(end[0] - start[0], end[1] - start[1])
    target = fraction * length
    for step in range(int(length) + 1):
        for t in (target + step, target - step):
            if not gap / 2 <= t <= length - gap / 2:
                continue
            k = t / length
            spot = (start[0] + k * (end[0] - start[0]), start[1] + k * (end[1] - start[1]))
            tip = (spot[0] + depth[0], spot[1] + depth[1])
            if all(_segment_distance(q, spot, tip) >= gap for q in avoid):
                return spot
    raise ValueError(f"{start}–{end} kenarında kasa bağlantısına yer yok")


def _line_z_at_y(frame: ChannelFrame, n: float, y: float) -> float:
    """Kanal çerçevesinde tabana `n` uzaklıktaki çizginin `y`'deki z'si."""
    return frame.point(frame.u_at_y(y, n), n)[1]


@dataclass(frozen=True)
class SkeletonLayout:
    """İskeletin bütün ölçüleri, modüllerin bağlanma noktalarından türetilir (modül koordinatı)."""

    params: Params

    # --- Modüller ve genel ölçüler -------------------------------------------------------------

    @cached_property
    def mounts(self) -> tuple[ModuleMount, ...]:
        return module_mounts(self.params)

    @cached_property
    def tray(self) -> TrayLayout:
        return TrayLayout(self.params)

    @property
    def ft(self) -> float:
        return self.params.skeleton.frame_thickness

    @property
    def rim(self) -> float:
        return self.params.skeleton.rim_width

    @cached_property
    def inner_x(self) -> float:
        """Çerçeve iç yüzünün |x|'i: en dıştaki modül bağlantı yüzü."""
        return max(abs(m.fastening.position[0]) for m in self.mounts)

    @property
    def outer_x(self) -> float:
        return self.inner_x + self.ft

    @cached_property
    def base_z(self) -> float:
        """Masaya basan taban: mekanizmanın en alçak noktasının `base_clearance` altı."""
        p = self.params
        lay = self.tray
        _, pz = lay.pivot
        y_min, y_max = lay.y_range_rel
        ret = ReturnLayout(p)
        ft = p.channel.floor_thickness
        lowest = min(
            _line_z_at_y(ret.frame, -ft, ret.wall_cut_y),
            pz + lay.roof_bottom_z(y_min),
            pz + lay.roof_bottom_z(y_max),
            ChuteLayout(p).frame.point(p.chute.length, -ft)[1],
            pz - lay.servo.body_width / 2,
        )
        return lowest - p.skeleton.base_clearance

    def _module_yz(self, front: bool) -> list[Pt]:
        seam = self.seam_y
        return [
            (m.fastening.position[1], m.fastening.position[2])
            for m in self.mounts
            if (m.fastening.position[1] < seam) == front
        ]

    @cached_property
    def seam_y(self) -> float:
        """Ön ve arka çerçevenin birleşim çizgisi: ön ve arka modül noktalarının ortası.

        Ön modüller (giriş ağzı + ray, iade kanalı) ve arka modüller (tabla yatağı, oluk) Y'de
        ayrıktır; çizgi aradaki boşluğun ortasındadır.
        """
        front_hosts = ("giris_agzi_govde", "iade_kanali")
        front = max(m.fastening.position[1] for m in self.mounts if m.host in front_hosts)
        rear = min(m.fastening.position[1] for m in self.mounts if m.host not in front_hosts)
        if rear - front < 2 * self.rim:
            raise ValueError(
                f"ön ({front:.1f}) ve arka ({rear:.1f}) modül bağlantıları arasında birleşim "
                "için yer yok"
            )
        return (front + rear) / 2

    @cached_property
    def front_top_z(self) -> float:
        return max(z for _, z in self._module_yz(front=True)) + self.rim / 2

    @cached_property
    def cradle_top_z(self) -> float:
        return self.tray.pivot[1] + self.tray.pad_top_z

    @cached_property
    def rear_top_z(self) -> float:
        nodes = max(z for _, z in self._module_yz(front=False)) + self.rim / 2
        return max(self.cradle_top_z, nodes)

    @cached_property
    def rear_y(self) -> float:
        return max(y for y, _ in self._module_yz(front=False)) + self.rim / 2

    # --- Boş hacimler --------------------------------------------------------------------------

    @cached_property
    def cradle_y_range(self) -> tuple[float, float]:
        py = self.tray.pivot[0]
        y0, y1 = self.tray.y_range_rel
        return py + y0, py + y1

    @property
    def bucket_reserve_radius(self) -> float:
        return self.params.bucket.diameter / 2 + self.params.skeleton.bucket_clearance

    @cached_property
    def bucket_axis_y(self) -> float:
        """Kova ekseni: kova hacmi tabla yatağının arkasından `bucket_clearance` uzakta başlar."""
        return (
            self.cradle_y_range[1]
            + self.params.skeleton.bucket_clearance
            + self.bucket_reserve_radius
        )

    @cached_property
    def bucket_top_z(self) -> float:
        out = ChuteLayout(self.params).outlet
        return out.center[2] - self.params.skeleton.bucket_top_below_outlet

    @property
    def bucket_bottom_z(self) -> float:
        p = self.params
        return self.bucket_top_z - p.bucket.height - p.skeleton.bucket_clearance

    @property
    def leg_y(self) -> float:
        """Arka çerçevenin masaya basan bacağının arka kenarı: kova hacminin önü."""
        return self.bucket_axis_y - self.bucket_reserve_radius

    @property
    def rear_bottom_z(self) -> float:
        """Arka çerçevenin kova üstündeki bölümünün alt kenarı."""
        return self.bucket_top_z

    @cached_property
    def floor_z(self) -> float:
        """Tabla tabanı: V-beşik dibinin z'si (tabla 0°'de); kamera mesafesi buradan ölçülür."""
        return self.tray.pivot[1] + self.tray.axis_below_cradle

    @cached_property
    def dome_y_range(self) -> tuple[float, float]:
        """Kubbenin Y aralığı: tabla yatağının önünden, arka kubbe bağlantı noktasının (vida
        başı yuvası dahil) `rim_width / 2` arkasına kadar."""
        y0, y1 = self.cradle_y_range
        lug = max(m.position[1] for _, m, _ in self.case_mounts if m.name.startswith("kubbe_"))
        return y0, max(y1, lug + self.rim / 2)

    def dome_reserve(self) -> Part:
        p = self.params
        top = self.floor_z + p.camera.lens_to_tray_range.high + p.skeleton.dome_above_lens
        y0, y1 = self.dome_y_range
        w = p.skeleton.dome_half_width
        return prism_x(_rect_poly((y0, y1, self.rear_top_z, top)), -w, w)

    def bucket_reserve(self) -> Part:
        bottom = self.bucket_bottom_z
        return cylinder(
            (0.0, self.bucket_axis_y, bottom),
            (0.0, 0.0, 1.0),
            self.bucket_reserve_radius,
            self.bucket_top_z - bottom,
        )

    def bucket_removal_reserve(self) -> Part:
        """Kovanın yana (bakım kapağına) çekilme yolu: kova hacmi X'te iki yana uzatılır."""
        r = self.bucket_reserve_radius
        rect = (
            self.bucket_axis_y - r,
            self.bucket_axis_y + r,
            self.bucket_bottom_z,
            self.bucket_top_z,
        )
        return prism_x(_rect_poly(rect), -REMOVAL_REACH, REMOVAL_REACH)

    # --- Çerçeve çizgileri ---------------------------------------------------------------------

    def outline(self, piece: str) -> list[Pt]:
        """Çerçevenin (y, z) dış çizgisi, saat yönünün tersine."""
        zb = self.base_z
        ys = self.seam_y
        if piece == FRONT:
            return [(0.0, zb), (ys, zb), (ys, self.front_top_z), (0.0, self.front_top_z)]
        return [
            (ys, zb),
            (self.leg_y, zb),
            (self.leg_y, self.rear_bottom_z),
            (self.rear_y, self.rear_bottom_z),
            (self.rear_y, self.rear_top_z),
            (ys, self.rear_top_z),
        ]

    def piece_of(self, y: float) -> str:
        return FRONT if y < self.seam_y else REAR

    @cached_property
    def servo_window(self) -> Rect:
        """Sağ arka çerçevede servo, kelepçe, servo oturağı ve IR1 alıcısının penceresi."""
        lay, p = self.tray, self.params
        py, pz = lay.pivot
        s = lay.servo
        c = p.skeleton.servo_window_clearance
        seat_y0 = py + lay.servo_center_y - lay.seat_half_y
        seat_y1 = py + lay.servo_center_y + lay.seat_half_y
        body_y0 = py - s.shaft_offset
        body_y1 = body_y0 + s.body_length
        grow = lay.seat_thickness - p.tray.plate_thickness + 0.5
        half_z = lay.seat_half_z + grow
        beam_top = pz + lay.beam_z_rel + p.ir.flange_diameter / 2
        return (
            min(seat_y0, body_y0) - c,
            max(seat_y1, body_y1) + c,
            pz - half_z - c,
            max(pz + half_z, beam_top) + c,
        )

    def ir_windows(self, side: str, piece: str) -> tuple[Rect, ...]:
        """IR modüllerinin (sol duvarda) kartının geçtiği pencereler."""
        if side != "sol":
            return ()
        return tuple(
            window_rect(self.params, s)
            for s in ir_sites(self.params)
            if self.piece_of(s.center[0]) == piece
        )

    @cached_property
    def ir_holder_fastenings(self) -> tuple[tuple[str, Fastening], ...]:
        """IR tutucularının flanş vidalarının çerçevedeki cepleri: (çerçeve adı, bağlantı)."""
        out = []
        for site in ir_sites(self.params):
            for f in holder_fastenings(self.params, site, self.outer_x):
                out.append((frame_name("sol", self.piece_of(f.position[1])), f))
        return tuple(out)

    def openings(self, side: str, piece: str) -> Openings:
        rects = (self.servo_window,) if (side == "sag" and piece == REAR) else ()
        return Openings((), (*rects, *self.ir_windows(side, piece)))

    # --- Kirişler ve ek levhası ----------------------------------------------------------------

    @cached_property
    def beams(self) -> tuple[BeamPlacement, ...]:
        """Ön-alt kiriş iade kanalının, arka kiriş oluğun altından/üstünden boşlukla geçer."""
        p, sk = self.params, self.params.skeleton
        w = sk.beam_web_width
        ret = ReturnLayout(p).frame
        ft = p.channel.floor_thickness
        need = self.base_z + sk.beam_flange_height + sk.beam_clearance
        # İade kanalının alt yüzü y ile yükselir: kirişin ön kenarı alt yüzün `need`'e eriştiği y.
        y_lo = 0.0
        y_hi = self.seam_y
        for _ in range(60):
            mid = (y_lo + y_hi) / 2
            if _line_z_at_y(ret, -ft, mid) >= need:
                y_hi = mid
            else:
                y_lo = mid
        front = BeamPlacement("on", y_hi + w / 2, self.base_z)
        # Arka kiriş oluktaki pilin üstünden geçer: oluk tabanı kirişin önünde en yüksektir.
        chute = ChuteLayout(p).frame
        y0 = self.rear_y - w
        top = _line_z_at_y(chute, max(p.chute.wall_height, _lying_height(p)), y0)
        rear = BeamPlacement("arka", self.rear_y - w / 2, top + sk.beam_clearance)
        if rear.z_bottom + sk.beam_flange_height > self.rear_top_z:
            raise ValueError("arka kiriş oluktaki pilin üstünde arka çerçeveye sığmıyor")
        return (front, rear)

    def beam_local_fastenings(self) -> tuple[Fastening, ...]:
        """Kiriş flanşlarındaki cepler (kiriş yerel koordinatı: y ortalı, z tabanda)."""
        sk = self.params.skeleton
        w, h, i = sk.beam_web_width, sk.beam_flange_height, sk.beam_screw_inset
        result = []
        for side, sign in SIDES:
            k = 0
            for y in (-w / 2 + i, w / 2 - i):
                for z in (i, h - i):
                    k += 1
                    result.append(
                        Fastening(
                            f"{side}_{k}",
                            (sign * self.inner_x, y, z),
                            (-sign, 0.0, 0.0),
                            sk.beam_flange_thickness,
                            (0.0, 0.0, 1.0),
                        )
                    )
        return tuple(result)

    def beam_fastenings(self, beam: BeamPlacement) -> tuple[Fastening, ...]:
        out = []
        for f in self.beam_local_fastenings():
            x, y, z = f.position
            out.append(
                Fastening(
                    f"kiris_{beam.name}_{f.name}",
                    (x, y + beam.y_center, z + beam.z_bottom),
                    f.axis_into,
                    f.through_length,
                    f.up,
                )
            )
        return tuple(out)

    @cached_property
    def splice_half_width(self) -> float:
        """Ek levhasının Y yarı genişliği: en çok `splice_width`/2, birleşim çizgisine en yakın
        modül vidasının başına `counterbore_clearance` kala."""
        sk, fs = self.params.skeleton, self.params.fasteners
        head = fs.m3_head_diameter / 2 + sk.counterbore_clearance
        nearest = min(abs(m.fastening.position[1] - self.seam_y) for m in self.mounts)
        half = min(sk.splice_width / 2, nearest - head)
        need = self.rim / 2 + head
        if half < need:
            raise ValueError(
                f"ek levhası için birleşim çizgisinde yer yok: {half:.1f} < {need:.1f} mm"
            )
        return half

    @property
    def splice_z_range(self) -> tuple[float, float]:
        return self.base_z, self.front_top_z

    def splice_fastenings(self, side: str, sign: float) -> tuple[Fastening, ...]:
        """Ek levhası vidalarının çerçevedeki cepleri (dış yüzde): her çerçeveye iki."""
        z0, z1 = self.splice_z_range
        e = self.rim / 2
        up = (-sign, 0.0, 0.0)
        out = []
        for piece, y in ((FRONT, self.seam_y - e), (REAR, self.seam_y + e)):
            for k, z in enumerate((z0 + e, z1 - e), start=1):
                out.append(
                    Fastening(
                        f"ek_{side}_{piece}_{k}",
                        (sign * self.outer_x, y, z),
                        (-sign, 0.0, 0.0),
                        self.ft,
                        up,
                    )
                )
        return tuple(out)

    # --- Vidalar -------------------------------------------------------------------------------

    @cached_property
    def joints(self) -> tuple[SkeletonJoint, ...]:
        """Bütün iskelet vidaları: modül bağlantıları, kiriş flanşları, ek levhaları."""
        p, sk = self.params, self.params.skeleton
        result: list[SkeletonJoint] = []
        frame_cb = self.ft - sk.min_head_seat
        for m in self.mounts:
            f = m.fastening
            x, y, _ = f.position
            side = "sol" if x < 0 else "sag"
            piece = self.piece_of(y)
            boss = self.inner_x - abs(x)
            screw, depth = choose_counterbored_screw(p, f, self.ft + boss, frame_cb)
            name = frame_name(side, piece)
            result.append(SkeletonJoint(side, piece, screw, depth, name, m.host, boss))
        for beam in self.beams:
            for f in self.beam_fastenings(beam):
                side = "sol" if f.position[0] < 0 else "sag"
                piece = self.piece_of(f.position[1])
                screw, depth = choose_counterbored_screw(p, f, self.ft, frame_cb)
                result.append(
                    SkeletonJoint(side, piece, screw, depth, frame_name(side, piece), BEAM_PART)
                )
        splice_cb = sk.splice_thickness - sk.min_head_seat
        for side, sign in SIDES:
            for f in self.splice_fastenings(side, sign):
                piece = self.piece_of(f.position[1])
                screw, depth = choose_counterbored_screw(p, f, sk.splice_thickness, splice_cb)
                result.append(
                    SkeletonJoint(side, piece, screw, depth, SPLICE_PART, frame_name(side, piece))
                )
        return tuple(result)

    # --- Kasa bağlantı noktaları --------------------------------------------------------------

    @cached_property
    def case_mounts(self) -> tuple[tuple[str, MountPoint, float], ...]:
        """Kasa arayüzü: (çerçeve parçası, bağlanma noktası, cebin malzemedeki boyu).

        Kenar cepleri kenar boyunca verilen oranlara en yakın, iskelet vidalarından ve birbirinden
        en az `rim_width` uzak noktaya konur; yan panel cepleri dış yüzün köşelerindedir.
        """
        sk = self.params.skeleton
        e, r = self.rim / 2, self.rim
        zb, zft, zrb, zrt = self.base_z, self.front_top_z, self.rear_bottom_z, self.rear_top_z
        ys, yl, yr = self.seam_y, self.leg_y, self.rear_y
        edges: tuple[tuple[str, str, Pt, Pt, Sequence[float], Vec3], ...] = (
            ("on_panel", FRONT, (0.0, zb), (0.0, zft), sk.front_edge_fractions, (0, 1, 0)),
            ("kubbe", REAR, (ys, zrt), (yr, zrt), sk.edge_fractions, (0, 0, -1)),
            ("hazne", REAR, (yl, zrb), (yr, zrb), sk.edge_fractions, (0, 0, 1)),
            ("elektronik", REAR, (yr, zrb), (yr, zrt), sk.rear_edge_fractions, (0, -1, 0)),
        )
        corners = (
            (FRONT, e, zb + e),
            (FRONT, e, zft - e),
            (REAR, yr - e, zrt - e),
            (REAR, yl - e, zb + e),
        )
        out: list[tuple[str, MountPoint, float]] = []
        for side, sign in SIDES:
            mid_x = sign * (self.inner_x + self.ft / 2)
            avoid = {
                piece: [j.yz for j in self.joints if j.side == side and j.piece == piece]
                + [
                    (f.position[1], f.position[2])
                    for host, f in self.ir_holder_fastenings
                    if host == frame_name(side, piece)
                ]
                for piece in (FRONT, REAR)
            }
            for name, piece, start, end, fractions, axis in edges:
                for k, f in enumerate(fractions, start=1):
                    depth = (axis[1] * r, axis[2] * r)
                    y, z = _edge_spot(start, end, f, depth, avoid[piece], r)
                    avoid[piece].append((y, z))
                    mp = MountPoint(f"{name}_{side}_{k}", (mid_x, y, z), axis)
                    out.append((frame_name(side, piece), mp, r))
            inward = (-sign, 0.0, 0.0)
            for k, (piece, y, z) in enumerate(corners, start=1):
                mp = MountPoint(f"yan_panel_{side}_{k}", (sign * self.outer_x, y, z), inward)
                out.append((frame_name(side, piece), mp, self.ft))
        return tuple(out)

    def case_fastenings(self) -> tuple[tuple[str, Fastening], ...]:
        out = []
        for host, m, through in self.case_mounts:
            sign = -1.0 if m.position[0] < 0 else 1.0
            out.append((host, Fastening(m.name, m.position, m.axis_into, through, (-sign, 0, 0))))
        return tuple(out)


# --- Çerçeve geometrisi --------------------------------------------------------------------------


def _edges(outline: Sequence[Pt]) -> list[tuple[Pt, Pt]]:
    return [(outline[i], outline[(i + 1) % len(outline)]) for i in range(len(outline))]


def _rim_rects(outline: Sequence[Pt], width: float) -> list[Rect]:
    """Saat yönünün tersine dikdörtgensel çizginin her kenarı boyunca içe doğru çubuk."""
    rects = []
    for (y0, z0), (y1, z1) in _edges(outline):
        if abs(z1 - z0) < 1e-9:  # yatay kenar; iç taraf: +y yönünde ise yukarı
            lo, hi = sorted((y0, y1))
            if y1 > y0:
                rects.append((lo, hi, z0, z0 + width))
            else:
                rects.append((lo, hi, z0 - width, z0))
        else:  # dikey kenar; yukarı gidiyorsa iç taraf -y
            lo, hi = sorted((z0, z1))
            if z1 > z0:
                rects.append((y0 - width, y0, lo, hi))
            else:
                rects.append((y0, y0 + width, lo, hi))
    return rects


def _bar_to_rim(
    outline: Sequence[Pt], node: Pt, half: float, rim: float, openings: Openings
) -> Rect | None:
    """Pedi en yakın kenar çubuğuna bağlayan çubuk (açıklıklardan kaçar); ped kenara değiyorsa
    `None`."""
    y, z = node
    pad = (y - half, y + half, z - half, z + half)
    rims = _rim_rects(outline, rim)
    if any(_rects_overlap(pad, r) or _touch(pad, r) for r in rims):
        return None
    candidates: list[tuple[float, Rect]] = []
    for (y0, z0), (y1, z1) in _edges(outline):
        if abs(z1 - z0) < 1e-9:
            lo, hi = sorted((y0, y1))
            if lo <= y <= hi:
                edge_z = z0
                bar = (
                    (y - half, y + half, edge_z, z)
                    if edge_z < z
                    else (y - half, y + half, z, edge_z)
                )
                candidates.append((abs(edge_z - z), bar))
        else:
            lo, hi = sorted((z0, z1))
            if lo <= z <= hi:
                edge_y = y0
                bar = (
                    (edge_y, y, z - half, z + half)
                    if edge_y < y
                    else (y, edge_y, z - half, z + half)
                )
                candidates.append((abs(edge_y - y), bar))
    for _, bar in sorted(candidates, key=lambda c: c[0]):
        if not openings.blocks(bar):
            return bar
    raise ValueError(f"({y:.1f}, {z:.1f}) bağlantı pedini kenara bağlayacak açık yol yok")


def _inside(outline: Sequence[Pt], p: Pt) -> bool:
    """Nokta çokgenin içinde ya da kenarında mı (ışın sayma; kenar dahil)."""
    eps = 1e-6
    y, z = p
    for (y0, z0), (y1, z1) in _edges(outline):
        if (
            min(y0, y1) - eps <= y <= max(y0, y1) + eps
            and min(z0, z1) - eps <= z <= max(z0, z1) + eps
        ):
            return True  # dikdörtgensel çizginin kenarında
    crossings = 0
    for (y0, z0), (y1, z1) in _edges(outline):
        if (z0 > z) != (z1 > z):
            y_cross = y0 + (z - z0) * (y1 - y0) / (z1 - z0)
            if y_cross > y:
                crossings += 1
    return crossings % 2 == 1


def _touch(a: Rect, b: Rect) -> bool:
    eps = 1e-6
    return a[0] <= b[1] + eps and b[0] <= a[1] + eps and a[2] <= b[3] + eps and b[2] <= a[3] + eps


def _frame_x_range(lay: SkeletonLayout, sign: float) -> tuple[float, float]:
    a, b = sign * lay.inner_x, sign * lay.outer_x
    return (min(a, b), max(a, b))


def frame_assembled(params: Params, side: str, piece: str) -> Part:
    """Yan çerçeve (modül koordinatı)."""
    lay = SkeletonLayout(params)
    sk = params.skeleton
    sign = dict(SIDES)[side]
    x0, x1 = _frame_x_range(lay, sign)
    outline = lay.outline(piece)
    openings = lay.openings(side, piece)
    half = lay.rim / 2
    joints = [
        j for j in lay.joints if j.side == side and j.piece == piece and j.head_part != SPLICE_PART
    ]

    rects = _rim_rects(outline, lay.rim)
    for j in joints:
        y, z = j.yz
        pad = (y - half, y + half, z - half, z + half)
        if not all(_inside(outline, c) for c in _rect_poly(pad)):
            raise ValueError(f"{j.fastening.name}: bağlantı pedi çerçeve çizgisinin dışında")
        rects.append(pad)
        bar = _bar_to_rim(outline, (y, z), half, lay.rim, openings)
        if bar is not None:
            rects.append(bar)
    name = frame_name(side, piece)
    ir_fastenings = [f for host, f in lay.ir_holder_fastenings if host == name]
    for f in ir_fastenings:
        y, z = f.position[1], f.position[2]
        pad = (y - half, y + half, z - half, z + half)
        if not all(_inside(outline, c) for c in _rect_poly(pad)):
            raise ValueError(f"{f.name}: IR tutucu pedi çerçeve çizgisinin dışında")
        rects.append(pad)
        bar = _bar_to_rim(outline, (y, z), half, lay.rim, openings)
        if bar is not None:
            rects.append(bar)
    solids = [prism_x(_rect_poly(r), x0, x1) for r in rects]
    for j in joints:
        if j.boss_length > 1e-6:
            y, z = j.yz
            # Taşıyıcı çerçevenin içine 0.5 mm girer (birleşim yüzü temiz kaynasın).
            solids.append(
                cylinder(
                    (sign * (lay.inner_x + 0.5), y, z),
                    (-sign, 0.0, 0.0),
                    sk.boss_radius,
                    j.boss_length + 0.5,
                )
            )
    first, *rest = solids
    body = as_part(first.fuse(*rest))

    cuts: list[Part] = []
    for center, radius in openings.circles:
        cuts.append(cylinder((x0 - 50.0, *center), (1.0, 0.0, 0.0), radius, (x1 - x0) + 100.0))
    for r in openings.rects:
        cuts.append(prism_x(_rect_poly(r), x0 - 50.0, x1 + 50.0))
    fs, tol = params.fasteners, params.tolerances
    hole_r = (fs.m3 + tol.hole_clearance) / 2
    cb_r = (fs.m3_head_diameter + sk.counterbore_clearance) / 2
    for j in joints:
        y, z = j.yz
        outer = sign * lay.outer_x
        length = lay.ft + j.boss_length
        cuts.append(
            cylinder(
                (outer + sign * CUT_OVERRUN, y, z),
                (-sign, 0.0, 0.0),
                hole_r,
                length + 2 * CUT_OVERRUN,
            )
        )
        if j.counterbore > 1e-6:
            cuts.append(
                cylinder(
                    (outer + sign * CUT_OVERRUN, y, z),
                    (-sign, 0.0, 0.0),
                    cb_r,
                    j.counterbore + CUT_OVERRUN,
                )
            )
    extra = params.entry_module.heat_set_depth_extra
    cuts += [joint_cut(params, f, extra) for f in ir_fastenings]
    for j in lay.joints:
        if j.host == name:
            cuts.append(joint_cut(params, j.fastening, extra))
    for host, f in lay.case_fastenings():
        if host == name:
            cuts.append(joint_cut(params, f, extra))
    return as_part(body.cut(*cuts).clean())


def frame_part(params: Params, side: str, piece: str) -> Part:
    """Yan çerçeve, baskı yönünde: dış yüz tablada, pedler ve taşıyıcılar yukarı."""
    sign = dict(SIDES)[side]
    return print_pose(frame_assembled(params, side, piece), Axis.Y, 90.0 * sign)


def beam_local(params: Params) -> Part:
    """Kiriş, yerel koordinatta (y ortalı, gövdenin altı z=0): gövde + iki flanş."""
    lay = SkeletonLayout(params)
    sk = params.skeleton
    w, xi, ft = sk.beam_web_width, lay.inner_x, sk.beam_flange_thickness
    web = prism_x(
        _rect_poly((-w / 2, w / 2, 0.0, sk.beam_web_thickness)), -(xi - ft) - 0.5, xi - ft + 0.5
    )
    flange = _rect_poly((-w / 2, w / 2, 0.0, sk.beam_flange_height))
    left = prism_x(flange, -xi, -(xi - ft))
    right = prism_x(flange, xi - ft, xi)
    body = web.fuse(left, right)
    extra = params.entry_module.heat_set_depth_extra
    cuts = [joint_cut(params, f, extra) for f in lay.beam_local_fastenings()]
    return as_part(body.cut(*cuts).clean())


def beam_assembled(params: Params, beam: BeamPlacement) -> Part:
    return beam_local(params).moved(Location((0.0, beam.y_center, beam.z_bottom)))


def beam_part(params: Params) -> Part:
    """Kiriş, baskı yönünde: gövde tablada, flanşlar yukarı."""
    return print_pose(beam_local(params))


def splice_assembled(params: Params, side: str) -> Part:
    """Ek levhası (modül koordinatı): çerçevelerin dış yüzünde, birleşim çizgisinde."""
    lay = SkeletonLayout(params)
    sk = params.skeleton
    sign = dict(SIDES)[side]
    a, b = sign * lay.outer_x, sign * (lay.outer_x + sk.splice_thickness)
    z0, z1 = lay.splice_z_range
    ys, half = lay.seam_y, lay.splice_half_width
    plate = prism_x(_rect_poly((ys - half, ys + half, z0, z1)), min(a, b), max(a, b))
    fs, tol = params.fasteners, params.tolerances
    hole_r = (fs.m3 + tol.hole_clearance) / 2
    cb_r = (fs.m3_head_diameter + sk.counterbore_clearance) / 2
    cuts = []
    for j in lay.joints:
        if j.head_part != SPLICE_PART or j.side != side:
            continue
        y, z = j.yz
        outer = sign * (lay.outer_x + sk.splice_thickness)
        cuts.append(
            cylinder(
                (outer + sign * CUT_OVERRUN, y, z),
                (-sign, 0.0, 0.0),
                hole_r,
                sk.splice_thickness + 2 * CUT_OVERRUN,
            )
        )
        if j.counterbore > 1e-6:
            cuts.append(
                cylinder(
                    (outer + sign * CUT_OVERRUN, y, z),
                    (-sign, 0.0, 0.0),
                    cb_r,
                    j.counterbore + CUT_OVERRUN,
                )
            )
    return as_part(plate.cut(*cuts).clean())


def splice_part(params: Params) -> Part:
    """Ek levhası, baskı yönünde: havşalı dış yüz yukarı."""
    return print_pose(splice_assembled(params, "sag"), Axis.Y, -90.0)


def ir_holder_part(params: Params) -> Part:
    """IR modül tutucusu, baskı yönünde (iskeletin dış yüzüne göre çizilir)."""
    return holder_part(params, SkeletonLayout(params).outer_x)


# --- Arayüzler -----------------------------------------------------------------------------------


def mount_points(params: Params) -> tuple[MountPoint, ...]:
    """Kasa arayüzü: iskeletin kubbe, hazne, elektronik tablası ve panellere bağlanma noktaları."""
    return tuple(m for _, m, _ in SkeletonLayout(params).case_mounts)


def reserved_volumes(params: Params) -> dict[str, Part]:
    """İskeletin girmediği, sonraki modüllere ayrılan hacimler."""
    lay = SkeletonLayout(params)
    return {
        "kubbe": lay.dome_reserve(),
        "kova": lay.bucket_reserve(),
        "kova_cikis_yolu": lay.bucket_removal_reserve(),
    }


__all__ = [
    "BEAM_PART",
    "FRAME_PARTS",
    "SIDES",
    "SKELETON_PARTS",
    "SPLICE_PART",
    "SkeletonLayout",
    "beam_assembled",
    "beam_part",
    "frame_assembled",
    "frame_name",
    "frame_part",
    "ir_holder_part",
    "mount_points",
    "reserved_volumes",
    "splice_assembled",
    "splice_part",
]
