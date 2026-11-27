"""Ekran çerçevesi (#27): Touch Display 2 5"'i yatay tutan tek parça; DSI kablosu yan kenardan
keskin katlanmadan döner.

Ekran modeli: resmi 5" STEP'i bulunamadı / doğrulanmadı (⚠), bu yüzden datasheet ölçülerinden
**kutu vekil model kullanıldı** (dış 91.46×143.4, aktif alan 62.1×110.4; kalınlık, aktif alan
ofseti, 8 M2.5 delik yeri ve konnektör yerleri ⚠ parametre: `Display`). `Display.step_path`'te
(gitignore'lu `vendor/`) dosya bulunursa vekilin yerine o STEP girer (`references.display_model`).

Koordinat: modül koordinatı (orijin ağız tabanının ön yüzdeki orta noktası; X genişlik, Y içeri,
Z yukarı). Çerçeve giriş ağzının üstünde, ön yüzde durur (`DisplayFrame.front_y`,
`gap_above_entry`); iskelete değil ön panele (#28) bağlanır, çünkü iskeletin ön çerçevesi giriş
ağzı yanaklarının altında biter ve ekranın bulunduğu yüksekliğe ulaşmaz.

Yapı (montaj yönü; ön yüz y küçük):
- Ön yüz plakası (`bezel_thickness`): ekranın ön yüzünü tutar, aktif alanı `window_margin` payla
  tam açar. Plakanın arka yüzünde 8 altıgen M2.5 somun yuvası vardır (vida deliklerinin
  önünde); vida ekranın deliğinden geçip somuna sıkışır, ekranı plakaya çeker. Somun yuvasının
  altında vida ucu için kör rahatlık deliği; ön yüz kapalıdır (görünen yüz temiz).
- Yan duvarlar: ekranı çevreler (`Tolerances.fit_clearance` payıyla), ekranın arka yüzünün
  `rim_above_rear` üstüne uzar.
- Kablo geçitleri: konnektör yanındaki duvarda DSI ve besleme kablosu için ekranın arka yüzünün
  `relief_below_rear` altına inen çentikler. DSI kablosu konnektörden ekranın yan kenarına doğru
  düz gider, duvarın dışında `dsi_bend_radius` yarıçaplı çeyrek yayla arkaya (+Y, kasanın içine)
  döner (`FrameLayout.dsi_path`); çıkış noktası `FrameLayout.dsi_exit` arayüzdür, öbür ucu Pi'dir
  (#26). 5 V / GND besleme kablosu aynı biçimde çıkar, klemens kartına (#26) gider
  (`power_exit`).
- Ön panele bağlanma: her yan duvarın dışında kulaklar; her kulakta çerçevenin ön yüzünden
  (ön panelin arka yüzü) giren M3 heat-set / somun yuvası (`mount_points`, adlar
  `ekran_on_panel_{sol,sag}_{n}`); karşı vida ön panelden gelir (#28).

Baskı yönü ve desteksiz baskı: ön yüz tablada, arka yüz yukarıda (`print_pose`). Plaka tablada
düz başlar; duvarlar, kulaklar ve bütün yuvalar (altıgen somun yuvaları, M3 cepleri, kablo
çentikleri, pencere) yukarı doğru açıktır, hiçbir yüz aşağı bakmaz. İstisna yok.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cached_property

from build123d import Axis, Box, Location, Part

from pilmatik_cad.fasteners import (
    CUT_OVERRUN,
    NUT_POCKET_EXTRA_DEPTH,
    Fastening,
    as_part,
    cylinder,
    heat_set_depth,
    hex_prism,
    joint_cut,
    print_pose,
)
from pilmatik_cad.params import Params
from pilmatik_cad.parts.dome import Arc, CableExit, CablePath, Line
from pilmatik_cad.parts.entry_rail import HingeLayout, MountPoint
from pilmatik_cad.references import (
    display_connector_box,
    display_hole_offsets,
)

Vec3 = tuple[float, float, float]
Pt = tuple[float, float]

DISPLAY_FRAME_PART = "ekran_cercevesi"
SIDES: tuple[tuple[str, float], ...] = (("sol", -1.0), ("sag", 1.0))
# Ekran modelinin montajdaki adı.
DISPLAY_ITEM = 'Raspberry Pi Touch Display 2 (5", 1280×720)'
POWER_CABLE_ITEM = "ekran besleme kablosu (5 V / GND, 2 telli, klemens kartına)"
# Kulağın duvara bu kadar gömüldüğü pay (mm).
EAR_OVERLAP = 2.0
# Şerit kablo yolu, konnektör genişliğinden bu kadar dar/geniş alınır (DSI: +1 mm oyun).
RIBBON_PLAY = 1.0


def _box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part:
    center = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    return as_part(Box(x1 - x0, y1 - y0, z1 - z0).moved(Location(center)))


@dataclass(frozen=True)
class FrameLayout:
    """Çerçevenin ve ekranın bütün ölçüleri; montaj koordinatında, parametrelerden türetilir."""

    params: Params

    # --- Gövde -------------------------------------------------------------------------------

    @property
    def pocket_half_w(self) -> float:
        return self.params.display.outer_width / 2 + self.params.tolerances.fit_clearance

    @property
    def pocket_half_h(self) -> float:
        return self.params.display.outer_height / 2 + self.params.tolerances.fit_clearance

    @property
    def outer_half_w(self) -> float:
        return self.pocket_half_w + self.params.display_frame.wall

    @property
    def outer_half_h(self) -> float:
        return self.pocket_half_h + self.params.display_frame.wall

    @property
    def front_y(self) -> float:
        """Çerçevenin ön yüzü = ön panelin arka yüzü."""
        return self.params.display_frame.front_y

    @property
    def back_y(self) -> float:
        """Ekranın ön yüzü = ön yüz plakasının arka yüzü."""
        return self.front_y + self.params.display_frame.bezel_thickness

    @property
    def rear_y(self) -> float:
        """Ekranın arka yüzü."""
        return self.back_y + self.params.display.thickness

    @property
    def rim_y(self) -> float:
        return self.rear_y + self.params.display_frame.rim_above_rear

    @cached_property
    def base_z(self) -> float:
        """Çerçevenin alt kenarı: giriş kapağı plakasının üstünde `gap_above_entry` boşluk."""
        return HingeLayout(self.params).plate_top_z + self.params.display_frame.gap_above_entry

    @property
    def center_z(self) -> float:
        """Ekranın dikey merkezi."""
        return self.base_z + self.outer_half_h

    @property
    def top_z(self) -> float:
        return self.base_z + 2 * self.outer_half_h

    @property
    def window(self) -> tuple[float, float, float, float]:
        """Pencere (x0, x1, z0, z1): aktif alan + `window_margin`."""
        d, f = self.params.display, self.params.display_frame
        hw = d.active_width / 2 + f.window_margin
        hh = d.active_height / 2 + f.window_margin
        cx, cz = d.active_offset_x, self.center_z + d.active_offset_z
        return cx - hw, cx + hw, cz - hh, cz + hh

    # --- M2.5 vidalar ------------------------------------------------------------------------

    @property
    def nut_depth(self) -> float:
        return self.params.fasteners.m2_5_nut_thickness + NUT_POCKET_EXTRA_DEPTH

    @cached_property
    def screw_length(self) -> float:
        """Ekranın arka yüzünden somunun ön yüzüne ulaşan en kısa standart M2.5 boyu."""
        need = self.params.display.thickness + self.nut_depth
        for length in sorted(self.params.fasteners.m2_5_screw_lengths):
            if length >= need - 1e-9:
                return length
        raise ValueError(
            f"{need:.1f} mm'den uzun standart M2.5 vida boyu yok (Fasteners.m2_5_screw_lengths)"
        )

    @property
    def relief_depth(self) -> float:
        """Somun yuvasının altında vida ucuna açılan kör delik derinliği."""
        return (
            self.screw_length
            - self.params.display.thickness
            - self.nut_depth
            + (self.params.display_frame.screw_relief_extra)
        )

    @cached_property
    def holes(self) -> tuple[tuple[float, float], ...]:
        """8 vida deliğinin (x, z) yeri, montaj koordinatında."""
        offsets = display_hole_offsets(self.params.display)
        if len(offsets) != self.params.display.screw_count:
            raise ValueError("Display.screw_count delik düzeniyle uyuşmuyor")
        return tuple((x, self.center_z + z) for x, z in offsets)

    @property
    def nut_across_flats(self) -> float:
        return self.params.fasteners.m2_5_nut_across_flats + self.params.tolerances.nut_clearance

    def nut_fastening(self, k: int, x: float, z: float) -> Fastening:
        """Ön yüz plakasının arka yüzündeki somun yuvası (eksen plakanın içine, -Y)."""
        return Fastening(
            f"ekran_m2_5_{k}", (x, self.back_y, z), (0.0, -1.0, 0.0), self.nut_depth, (0, 0, 1)
        )

    def validate(self) -> None:
        """Plaka somun yuvasına, rahatlık deliğine ve ete yetmiyorsa; yuvalar pencereye
        değiyorsa hata."""
        f = self.params.display_frame
        need = self.nut_depth + self.relief_depth + f.relief_skin
        if f.bezel_thickness < need - 1e-9:
            raise ValueError(
                f"DisplayFrame.bezel_thickness {f.bezel_thickness:.1f} mm; somun yuvası + vida "
                f"rahatlığı + et için en az {need:.1f} mm gerekir"
            )
        x0, x1, z0, z1 = self.window
        circum = self.nut_across_flats / 2 / math.cos(math.radians(30))
        for x, z in self.holes:
            gap = max(x0 - x, x - x1, z0 - z, z - z1)
            if gap < circum + f.relief_skin:
                raise ValueError(
                    f"M2.5 somun yuvası ({x:.1f}, {z:.1f}) pencereye {gap:.1f} mm yakın: "
                    "pencereyi daraltın ya da Display.hole_inset'i artırın"
                )

    # --- Ön panele bağlanma ------------------------------------------------------------------

    @property
    def ear_thickness(self) -> float:
        """Kulak kalınlığı (Y): heat-set cebi + et."""
        return (
            heat_set_depth(self.params, self.params.entry_module.heat_set_depth_extra)
            + self.params.display_frame.mount_skin
        )

    @cached_property
    def mount_fastenings(self) -> tuple[Fastening, ...]:
        f = self.params.display_frame
        out: list[Fastening] = []
        for side, sign in SIDES:
            x = sign * (self.outer_half_w + f.mount_ear_width / 2)
            for k, dz in enumerate(f.mount_z, start=1):
                out.append(
                    Fastening(
                        f"ekran_on_panel_{side}_{k}",
                        (x, self.front_y, self.center_z + dz),
                        (0.0, 1.0, 0.0),
                        self.ear_thickness,
                        (0.0, 0.0, 1.0),
                    )
                )
        return tuple(out)

    # --- Konnektörler ve kablolar ------------------------------------------------------------

    def connector_box(self, power: bool) -> tuple[float, float, float, float, float, float]:
        """Konnektör kutusu, montaj koordinatında (x0, x1, y0, y1, z0, z1)."""
        d = self.params.display
        args = (
            (d.power_z, d.power_connector_width, d.power_connector_depth, d.power_connector_height)
            if power
            else (d.dsi_z, d.dsi_connector_width, d.dsi_connector_depth, d.dsi_connector_height)
        )
        x0, x1, y0, y1, z0, z1 = display_connector_box(
            d, *args, d.power_edge_inset if power else d.dsi_edge_inset
        )
        shift_y = self.back_y
        return x0, x1, y0 + shift_y, y1 + shift_y, z0 + self.center_z, z1 + self.center_z

    def _path(self, power: bool) -> tuple[CablePath, float, float]:
        """Kablo yolu (x, y) düzleminde: konnektörün dış ucundan kenara düz, çeyrek yay, arkaya
        serbest uç. Döner: (yol, kablo z'si, kablo kalınlığı)."""
        d, f = self.params.display, self.params.display_frame
        x0, x1, y0, y1, z0, z1 = self.connector_box(power)
        sign = d.connector_side.sign
        radius = f.power_bend_radius if power else f.dsi_bend_radius
        stub = f.power_exit_length if power else f.dsi_exit_length
        thickness = f.power_corridor_thickness if power else f.dsi_corridor_thickness
        start = (x1 if sign > 0 else x0, (y0 + y1) / 2)
        turn_x = sign * (self.outer_half_w + f.cable_exit_gap)
        arc = Arc((turn_x, start[1] + radius), radius, -90.0, sign * 90.0)
        end = arc.at(1.0)
        path = CablePath((Line(start, (turn_x, start[1])), arc, Line(end, (end[0], end[1] + stub))))
        return path, (z0 + z1) / 2, thickness

    @cached_property
    def dsi_path(self) -> CablePath:
        return self._path(power=False)[0]

    @cached_property
    def power_path(self) -> CablePath:
        return self._path(power=True)[0]

    def _corridor(self, power: bool) -> Part:
        path, z, thickness = self._path(power)
        d = self.params.display
        width = d.power_connector_width if power else d.dsi_ribbon_width + RIBBON_PLAY
        # Yol (y, z) düzleminde çizilip X boyunca uzatılır; (a, b, c) -> (X, Y, Z) = (b, c, a)
        # dönüşümüyle (x, y) düzlemine yatırılır, genişlik Z'ye gelir.
        solid = path.corridor(thickness, width).moved(Location((0, 0, 0), (1, 1, 1), -120.0))
        return as_part(solid.moved(Location((0.0, 0.0, z))))

    def dsi_corridor(self) -> Part:
        return self._corridor(power=False)

    def power_corridor(self) -> Part:
        return self._corridor(power=True)

    def _exit(self, power: bool) -> CableExit:
        path, z, _ = self._path(power)
        f = self.params.display_frame
        stub = f.power_exit_length if power else f.dsi_exit_length
        x, y = path.end[0], path.end[1] - stub
        return CableExit((x, y, z), (0.0, 1.0, 0.0), path.length - stub)

    @cached_property
    def dsi_exit(self) -> CableExit:
        """DSI kablosunun yaydan sonra çıktığı nokta: Pi tarafı (#26) buna bağlanır."""
        return self._exit(power=False)

    @cached_property
    def power_exit(self) -> CableExit:
        """Besleme kablosunun çıkış noktası: klemens kartı (#26) buna bağlanır."""
        return self._exit(power=True)


def mount_points(params: Params) -> tuple[MountPoint, ...]:
    """Ön panel (#28) arayüzü: çerçeve ön yüzündeki adlandırılmış M3 bağlantı noktaları."""
    return tuple(
        MountPoint(f.name, f.position, f.axis_into) for f in FrameLayout(params).mount_fastenings
    )


# --- Geometri --------------------------------------------------------------------------------


def display_frame_assembled(params: Params) -> Part:
    """Çerçeve, montaj koordinatında (ön yüz y küçük tarafta, ön panele dönük)."""
    lay = FrameLayout(params)
    lay.validate()
    f, tol, fs = params.display_frame, params.tolerances, params.fasteners
    sign = params.display.connector_side.sign
    zc, ph = lay.center_z, lay.pocket_half_h

    body = _box(
        -lay.outer_half_w,
        lay.outer_half_w,
        lay.front_y,
        lay.rim_y,
        zc - lay.outer_half_h,
        zc + lay.outer_half_h,
    )
    ears = [
        _box(
            min(s * (lay.outer_half_w - EAR_OVERLAP), s * (lay.outer_half_w + f.mount_ear_width)),
            max(s * (lay.outer_half_w - EAR_OVERLAP), s * (lay.outer_half_w + f.mount_ear_width)),
            lay.front_y,
            lay.front_y + lay.ear_thickness,
            zc + dz - f.mount_ear_height / 2,
            zc + dz + f.mount_ear_height / 2,
        )
        for _, s in SIDES
        for dz in f.mount_z
    ]
    body = as_part(body.fuse(*ears))

    cuts: list[Part] = [
        # Ekran yuvası (arkadan açık).
        _box(
            -lay.pocket_half_w,
            lay.pocket_half_w,
            lay.back_y,
            lay.rim_y + CUT_OVERRUN,
            zc - ph,
            zc + ph,
        )
    ]
    x0, x1, z0, z1 = lay.window
    cuts.append(_box(x0, x1, lay.front_y - CUT_OVERRUN, lay.back_y + CUT_OVERRUN, z0, z1))

    # M2.5 somun yuvaları (plakanın arka yüzünde) ve vida ucu rahatlığı.
    relief_r = (fs.m2_5 + tol.hole_clearance) / 2
    for k, (x, z) in enumerate(lay.holes, start=1):
        nut = lay.nut_fastening(k, x, z)
        cuts.append(hex_prism(nut, -CUT_OVERRUN, lay.nut_depth + CUT_OVERRUN, lay.nut_across_flats))
        cuts.append(
            cylinder(
                (x, lay.back_y - lay.nut_depth + CUT_OVERRUN, z),
                (0.0, -1.0, 0.0),
                relief_r,
                lay.relief_depth + CUT_OVERRUN,
            )
        )

    # Kablo geçitleri: konnektör yanındaki duvarda, arka yüzün biraz altından yukarı açık.
    for power in (False, True):
        _, _, _, _, bz0, bz1 = lay.connector_box(power)
        width = bz1 - bz0
        cuts.append(
            _box(
                min(sign * (lay.pocket_half_w - 0.5), sign * (lay.outer_half_w + CUT_OVERRUN)),
                max(sign * (lay.pocket_half_w - 0.5), sign * (lay.outer_half_w + CUT_OVERRUN)),
                lay.rear_y - f.relief_below_rear,
                lay.rim_y + CUT_OVERRUN,
                (bz0 + bz1) / 2 - width / 2 - f.relief_margin,
                (bz0 + bz1) / 2 + width / 2 + f.relief_margin,
            )
        )

    # Ön panele bağlanma cepleri.
    extra = params.entry_module.heat_set_depth_extra
    cuts += [joint_cut(params, m, extra) for m in lay.mount_fastenings]

    for cut in cuts:
        body = as_part(body - cut)
    return body


def display_frame(params: Params) -> Part:
    """Çerçeve, baskı yönünde: ön yüz tablada, arka yüz yukarıda."""
    return print_pose(display_frame_assembled(params), Axis.X, 90.0)


# --- Satın alınan öğeler ---------------------------------------------------------------------


def m2_5_screw_reference(params: Params, lay: FrameLayout, x: float, z: float) -> Part:
    """Ekranın arka yüzünden deliğe girip somuna ulaşan M2.5 vida (referans): baş arka yüzde."""
    fs = params.fasteners
    shank = cylinder((x, lay.rear_y, z), (0.0, -1.0, 0.0), fs.m2_5 / 2, lay.screw_length)
    head = cylinder(
        (x, lay.rear_y, z), (0.0, 1.0, 0.0), fs.m2_5_head_diameter / 2, fs.m2_5_head_height
    )
    return as_part(shank.fuse(head))


def m2_5_nut_reference(params: Params, lay: FrameLayout, k: int, x: float, z: float) -> Part:
    """Somun yuvasının tabanına oturan M2.5 somun (halka, referans)."""
    fs = params.fasteners
    start = lay.nut_depth - fs.m2_5_nut_thickness
    nut = hex_prism(
        lay.nut_fastening(k, x, z), start, fs.m2_5_nut_thickness, fs.m2_5_nut_across_flats
    )
    hole = cylinder(
        (x, lay.back_y - start + CUT_OVERRUN, z),
        (0.0, -1.0, 0.0),
        fs.m2_5 / 2,
        fs.m2_5_nut_thickness + 2 * CUT_OVERRUN,
    )
    return as_part(nut - hole)


def m2_5_screw_label(lay: FrameLayout) -> str:
    return f"M2.5×{lay.screw_length:g} vida (DIN 912)"


M2_5_NUT_LABEL = "M2.5 somun (DIN 934)"


__all__ = [
    "DISPLAY_FRAME_PART",
    "DISPLAY_ITEM",
    "M2_5_NUT_LABEL",
    "POWER_CABLE_ITEM",
    "FrameLayout",
    "display_frame",
    "display_frame_assembled",
    "m2_5_nut_reference",
    "m2_5_screw_label",
    "m2_5_screw_reference",
    "mount_points",
]
