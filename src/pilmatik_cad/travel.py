"""Pilin giriş ağzından ve raydan geçiş yolları (süpürme konumları).

Yollar modül koordinatındadır (bkz. `parts.entry_rail`). Pil yan yatıktır: ekseni X, düz yüzlü
pil raya düz yüzüyle yatar. Konumlar, `geometry.sweep` ile birleştirilecek `Location` listeleridir.
"""

from __future__ import annotations

import math
from itertools import pairwise

from build123d import Location

from pilmatik_cad.params import Battery, Box3, Params
from pilmatik_cad.parts.channel import ChannelFrame
from pilmatik_cad.parts.chute import ChuteLayout
from pilmatik_cad.parts.entry_rail import Point, RailProfile
from pilmatik_cad.parts.return_channel import ReturnLayout
from pilmatik_cad.parts.tray import TrayLayout

# Ağız dışından başlayan yaklaşma yolunun uzunluğu (mm).
APPROACH_LENGTH = 40.0
# Düz yüzlü pilin yatıp devrilirken ağız kenarından ne kadar ileride durduğu (mm).
TIP_OFFSET = 2.0


def _steps(length: float, max_step: float) -> int:
    return max(1, math.ceil(length / max_step))


def _poly_length(poly: list[Point]) -> float:
    return sum(math.dist(a, b) for a, b in pairwise(poly))


def _resample(poly: list[Point], max_step: float) -> list[Point]:
    """Çok çizgili yolu en çok `max_step` aralıkla örnekler; köşeler korunur."""
    out: list[Point] = [poly[0]]
    for a, b in pairwise(poly):
        n = _steps(math.dist(a, b), max_step)
        out += [
            (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n + 1)
        ]
    return out


def _at(y: float, z: float) -> Location:
    return Location((0.0, y, z))


def rolling_poses(params: Params, radius: float, max_step: float | None = None) -> list[Location]:
    """Yan yatık silindirik pilin (ekseni X) ağızdan ve raydan yuvarlanma yolu.

    Pil ağız tabanında yaklaşır, ağız kenarında ray başlangıcının etrafında döner (merkez
    yarıçap `radius` yayında) ve her iki ray bölümüne teğet kalarak iner.
    """
    step = max_step or radius / 2
    prof = RailProfile(params)
    s0, s1, s2 = prof.surface
    n0, n1 = prof.normal(0), prof.normal(1)
    alpha = math.radians(params.rail.angle_deg)

    path: list[Point] = [(-APPROACH_LENGTH, radius), (s0[0], radius)]
    arc_steps = 4
    path += [
        (s0[0] + radius * math.sin(alpha * i / arc_steps), radius * math.cos(alpha * i / arc_steps))
        for i in range(1, arc_steps + 1)
    ]
    k = 1.0 / (1.0 + n0[0] * n1[0] + n0[1] * n1[1])
    path.append((s1[0] + radius * (n0[0] + n1[0]) * k, s1[1] + radius * (n0[1] + n1[1]) * k))
    path.append((s2[0] + radius * n1[0], s2[1] + radius * n1[1]))
    return [_at(y, z) for y, z in _resample(path, step)]


def _locate_front_contact(poly: list[Point], back_s: float, chord: float) -> Point | None:
    """Arka temas noktasından `chord` uzaklıktaki ön temas noktası (yol üzerinde); yoksa None."""
    total = _poly_length(poly)
    back = _point_at(poly, back_s)
    if math.dist(back, poly[-1]) < chord:
        return None
    lo, hi = back_s, total
    for _ in range(60):
        mid = (lo + hi) / 2
        if math.dist(back, _point_at(poly, mid)) < chord:
            lo = mid
        else:
            hi = mid
    return _point_at(poly, hi)


def _point_at(poly: list[Point], s: float) -> Point:
    for a, b in pairwise(poly):
        seg = math.dist(a, b)
        if s <= seg or b is poly[-1]:
            f = min(s / seg, 1.0)
            return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
        s -= seg
    return poly[-1]


def sliding_poses(
    params: Params, size: Box3, max_step: float = 8.0, rotation_steps: int = 4
) -> list[Location]:
    """Düz yüzlü pilin (kutu; X=boy, Y=kayma yönü, Z=kalınlık) ağızdan ve raydan kayma yolu.

    Önce ağız tabanında düz yaklaşır, ağız kenarında arka alt köşesi etrafında ray açısına
    yatar, sonra düz yüzüyle raya oturup iner. Ray bölüm geçişinde (vadi) kutu iki bölüme de
    köşeleriyle değer, ortada yüzeyin üstünden köprü kurar.
    """
    prof = RailProfile(params)
    s0 = prof.surface[0]
    poly = [s0, prof.surface[1], prof.surface[2]]
    half_t = size.z / 2

    def pose(center: Point, angle_deg: float) -> Location:
        return Location((0.0, center[0], center[1]), (1.0, 0.0, 0.0), -angle_deg)

    poses: list[Location] = []
    # Ağız tabanında düz yaklaşma; sonra arka alt köşe ağız kenarına gelir.
    entry_end = s0[0] + size.y / 2 + TIP_OFFSET
    n = _steps(entry_end + APPROACH_LENGTH, max_step)
    for i in range(n + 1):
        y = -APPROACH_LENGTH + (entry_end + APPROACH_LENGTH) * i / n
        poses.append(pose((y, half_t), 0.0))
    # Arka alt köşe ağız kenarında, ray açısına yatma.
    for i in range(1, rotation_steps + 1):
        phi = params.rail.angle_deg * i / rotation_steps
        r = math.radians(phi)
        d, nrm = (math.cos(r), -math.sin(r)), (math.sin(r), math.cos(r))
        center = (
            s0[0] + d[0] * size.y / 2 + nrm[0] * half_t,
            s0[1] + d[1] * size.y / 2 + nrm[1] * half_t,
        )
        poses.append(pose(center, phi))
    # Raya oturup iniş: arka temas noktası yüzey boyunca ilerler, ön temas noktası boy kadar önde.
    total = _poly_length(poly)
    back_s = 0.0
    while True:
        front = _locate_front_contact(poly, back_s, size.y)
        if front is None:
            break
        back = _point_at(poly, back_s)
        chord = (front[0] - back[0], front[1] - back[1])
        length = math.hypot(*chord)
        d = (chord[0] / length, chord[1] / length)
        nrm = (-d[1], d[0])
        center = (
            (back[0] + front[0]) / 2 + nrm[0] * half_t,
            (back[1] + front[1]) / 2 + nrm[1] * half_t,
        )
        poses.append(pose(center, math.degrees(math.atan2(-d[1], d[0]))))
        back_s += max_step
        if back_s > total:
            break
    return poses


def _rotated(layout: TrayLayout, local: Point, tilt_deg: float) -> Point:
    """Tabla yerelindeki (y, z) noktasının, tabla `tilt_deg` devrilmişken modül koordinatı."""
    tilt = math.radians(tilt_deg)
    y, z = local
    py, pz = layout.pivot
    return (
        py + y * math.cos(tilt) + z * math.sin(tilt),
        pz - y * math.sin(tilt) + z * math.cos(tilt),
    )


def tray_rest_pose(params: Params, battery: Battery) -> Location:
    """Pilin V-beşikte (tabla 0°) durduğu konum: silindir iki yüze, 9V iki alt kenarıyla oturur."""
    lay = TrayLayout(params)
    py, pz = lay.pivot
    if battery.box is not None:
        edge = lay.axis_below_cradle + (battery.box.y / 2) * math.tan(lay.cradle_angle_rad)
        return Location((0.0, py, pz + edge + battery.box.z / 2))
    assert battery.diameter is not None
    return Location((0.0, py, pz + lay.rest_center_rel(battery.diameter / 2)[1]))


def _interpolate(start: Location, end: Location, steps: int) -> list[Location]:
    """İki konum arasında konum ve X dönüşünü eşit adımlarla geçer (uçlar dahil)."""
    a, b = start.position, end.position
    ang_a, ang_b = start.orientation.X, end.orientation.X
    poses = []
    for i in range(steps + 1):
        f = i / steps
        pos = (a.X + (b.X - a.X) * f, a.Y + (b.Y - a.Y) * f, a.Z + (b.Z - a.Z) * f)
        poses.append(Location(pos, (1.0, 0.0, 0.0), ang_a + (ang_b - ang_a) * f))
    return poses


def tray_entry_poses(params: Params, battery: Battery, steps: int = 6) -> list[Location]:
    """Pilin ağızdan, raydan ve rayın bitişinden tablaya (V-beşik) geçiş yolu."""
    if battery.box is not None:
        box = battery.box
        poses = sliding_poses(params, Box3(box.x, box.y, box.z))
        # Düz yüzlü pil önce rayın son bölümü yönünde kayıp uçtan tamamen çıkar, sonra tablaya
        # yatarak iner.
        last = poses[-1]
        a = math.radians(params.rail.end_angle_deg)
        run = box.y
        slid = Location(
            (
                0.0,
                last.position.Y + run * math.cos(a),
                last.position.Z - run * math.sin(a),
            ),
            (1.0, 0.0, 0.0),
            last.orientation.X,
        )
        poses = [*poses, *_interpolate(last, slid, 3)[1:]]
    else:
        assert battery.diameter is not None
        poses = rolling_poses(params, battery.diameter / 2)
    return [*poses, *_interpolate(poses[-1], tray_rest_pose(params, battery), steps)[1:]]


def tray_slide_poses(
    params: Params, battery: Battery, tilt_deg: float, steps: int = 8
) -> list[Location]:
    """Tabla `tilt_deg` (±) devrilmişken pilin beşikten alçak ucuna kayıp tablayı terk etme yolu.

    Pil alçalan yüzün üstünde, yüze paralel kayar; yol, pilin tablanın ucundan tamamen
    çıkmasına kadar sürer. +45° hazneye (+Y), −45° iadeye (−Y) kayar.
    """
    lay = TrayLayout(params)
    sign = 1.0 if tilt_deg > 0 else -1.0
    a = lay.cradle_angle_rad
    face_dir = (sign * math.cos(a), math.sin(a))
    normal = (-sign * math.sin(a), math.cos(a))
    base_z = lay.axis_below_cradle
    if battery.box is not None:
        lift, start = battery.box.z / 2, battery.box.y / 2
        body = battery.box.y
    else:
        assert battery.diameter is not None
        lift = battery.diameter / 2
        start = lift * math.tan(a)
        body = battery.diameter
    end = lay.half_width / math.cos(a) + body
    poses = []
    for i in range(steps + 1):
        t = start + (end - start) * i / steps
        local = (
            face_dir[0] * t + normal[0] * lift,
            base_z + face_dir[1] * t + normal[1] * lift,
        )
        y, z = _rotated(lay, local, tilt_deg)
        angle = (sign * math.degrees(a) - tilt_deg) if battery.box is not None else 0.0
        poses.append(Location((0.0, y, z), (1.0, 0.0, 0.0), angle))
    return poses


def _body_and_lift(battery: Battery) -> tuple[float, float]:
    """Pilin kayma yönündeki boyu ve yüzeye değen yüzünden merkezine uzaklık."""
    if battery.box is not None:
        return battery.box.y, battery.box.z / 2
    assert battery.diameter is not None
    return battery.diameter, battery.diameter / 2


def channel_poses(
    frame: ChannelFrame,
    battery: Battery,
    start_u: float,
    end_u: float,
    max_step: float = 4.0,
    x_offset: float = 0.0,
    yaw_deg: float = 0.0,
) -> list[Location]:
    """Pilin kanal tabanında (yüzeye değerek) `start_u`'dan `end_u`'ya kayma konumları.

    `u`, pilin merkezinin taban boyunca konumu. Silindir pil tabana yan yatar (ekseni X), 9V düz
    yüzüyle yatar. `x_offset` pili kanalın yanına öteler, `yaw_deg` tabana dik eksen etrafında
    döndürür (kanalın içinde pil nasıl durursa dursun).
    """
    _, lift = _body_and_lift(battery)
    tilt = -frame.angle_deg if frame.toward_plus_y else frame.angle_deg
    tilt_loc = Location((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), tilt)
    yaw_loc = Location((0.0, 0.0, 0.0), frame.normal3(), yaw_deg)
    poses = []
    for i in range(_steps(abs(end_u - start_u), max_step) + 1):
        u = start_u + (end_u - start_u) * i / _steps(abs(end_u - start_u), max_step)
        y, z = frame.point(u, lift)
        poses.append(Location((x_offset, y, z)) * yaw_loc * tilt_loc)
    return poses


def _u_of(frame: ChannelFrame, pose: Location) -> float:
    """Konumun merkezinin kanal tabanı boyunca u'su."""
    d = frame.direction
    return (pose.position.Y - frame.start[0]) * d[0] + (pose.position.Z - frame.start[1]) * d[1]


def _exit_path(
    params: Params, frame: ChannelFrame, battery: Battery, tilt_deg: float, end_u: float
) -> list[Location]:
    """Tabla `tilt_deg` devrilmişken pilin tablayı terk edişi, kanal tabanında `end_u`'ya inişi."""
    slide = tray_slide_poses(params, battery, tilt_deg)
    floor = channel_poses(frame, battery, _u_of(frame, slide[-1]), end_u)
    return [*slide, *_interpolate(slide[-1], floor[0], 2)[1:], *floor]


def chute_path(params: Params, battery: Battery, tilt_deg: float | None = None) -> list[Location]:
    """Pilin tablada (`tilt_deg`, varsayılan +45°) kayıp oluğa girişi ve oluğun ucundan çıkışı
    (pil tamamen taban dışına çıkana dek)."""
    lay = ChuteLayout(params)
    body, _ = _body_and_lift(battery)
    tilt = max(params.tray.positions_deg) if tilt_deg is None else tilt_deg
    return _exit_path(params, lay.frame, battery, tilt, params.chute.length + body / 2)


def return_path(params: Params, battery: Battery, tilt_deg: float | None = None) -> list[Location]:
    """Pilin tablada (`tilt_deg`, varsayılan −45°) kayıp iade kanalına girişi ve iade ağzından
    çıkışı (pil tamamen taban dışına çıkana dek)."""
    lay = ReturnLayout(params)
    body, _ = _body_and_lift(battery)
    tilt = min(params.tray.positions_deg) if tilt_deg is None else tilt_deg
    return _exit_path(params, lay.frame, battery, tilt, lay.u_floor_end + body / 2)
