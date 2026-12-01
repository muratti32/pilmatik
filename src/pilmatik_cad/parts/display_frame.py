"""Ekran çerçevesi (#27): Waveshare 5inch HDMI LCD'yi (800×480, rezistif dokunmatik) yatay
tutan tek parça.

Ekran modeli: ölçüler Waveshare'in 3D modelinden (`Display`). `Display.step_path`'te
(gitignore'lu `vendor/`) STEP bulunursa montaja o girer, yoksa aynı ölçülerden kutu vekil
(`references.display_model`).

Koordinat: modül koordinatı (orijin ağız tabanının ön yüzdeki orta noktası; X genişlik, Y içeri,
Z yukarı). Çerçeve giriş ağzının üstünde, ön yüzde durur (`DisplayFrame.front_y`,
`gap_above_entry`); iskelete değil ön panele (#28) bağlanır, çünkü iskeletin ön çerçevesi giriş
ağzı yanaklarının altında biter ve ekranın bulunduğu yüksekliğe ulaşmaz.

Yapı (montaj yönü; ön yüz y küçük):
- Ön yüz plakası (`bezel_thickness`): aktif alanı `window_margin` payla açar; pencere görüş
  alanını (V.A) da tam açık bırakır. Plaka ekranın ön yüzüne `touch_relief` kadar uzak durur:
  rezistif filme bastırmaz.
- Köşe blokları: kartın cam dışında kalan üst/alt şeritlerine, dört deliğin altına oturur ve
  kartı plakadan `touch_relief + front_stack` geride tutar. Her bloğun üstünde (kartın ön yüzüne
  bakan) altıgen M2.5 somun yuvası, altında vida ucu için kör delik. Vida kartın arkasından
  deliğe girip somuna sıkışır.
- Yan duvarlar: kartı çevreler (`Tolerances.fit_clearance` payıyla), kartın arka yüzünün
  `rim_above_rear` üstüne uzar. Üst duvarda HDMI fişi, sağ duvarda micro USB / arka ışık
  anahtarı çentiği (anahtar montajdan sonra da çevrilebilir).
- Kablolar: HDMI soketinin ağzı üst kenara bakar; 90° açılı fişin başı soketten yukarı çıkıp
  kabloyu arkaya (+Y) verir (`FrameLayout.hdmi_exit`, öbür ucu Pi'nin micro HDMI'sı, #26).
  26 pin başlığa takılan 8 telli jumper demeti başlıktan düz arkaya gider
  (`FrameLayout.touch_exit`, klemens kartına, #26).
- Ön panele bağlanma: her yan duvarın dışında kulaklar; her kulakta çerçevenin ön yüzünden
  (ön panelin arka yüzü) giren M3 heat-set / somun yuvası (`mount_points`, adlar
  `ekran_on_panel_{sol,sag}_{n}`); karşı vida ön panelden gelir (#28).

Baskı yönü ve desteksiz baskı: ön yüz tablada, arka yüz yukarıda (`print_pose`). Plaka tablada
düz başlar; duvarlar, köşe blokları, kulaklar ve bütün yuvalar (altıgen somun yuvaları, M3
cepleri, duvar çentikleri, pencere) yukarı doğru açıktır, hiçbir yüz aşağı bakmaz. İstisna yok.
"""

from __future__ import annotations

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
from pilmatik_cad.parts.dome import CableExit
from pilmatik_cad.parts.entry_rail import HingeLayout, MountPoint
from pilmatik_cad.references import display_hole_offsets

Vec3 = tuple[float, float, float]

DISPLAY_FRAME_PART = "ekran_cercevesi"
SIDES: tuple[tuple[str, float], ...] = (("sol", -1.0), ("sag", 1.0))
# Montajdaki satın alınan öğelerin adları.
DISPLAY_ITEM = "Waveshare 5inch HDMI LCD (800×480, rezistif dokunmatik)"
HDMI_CABLE_ITEM = "micro HDMI → HDMI kablo (HDMI ucu 90° açılı, kablo arkaya)"
TOUCH_CABLE_ITEM = "dişi-erkek jumper kablo, 8 tel (ekran 26 pin başlık → klemens kartı)"
# Kulağın duvara bu kadar gömüldüğü pay (mm).
EAR_OVERLAP = 2.0


def _box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part:
    center = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    return as_part(Box(x1 - x0, y1 - y0, z1 - z0).moved(Location(center)))


def _span(a: float, b: float) -> tuple[float, float]:
    return min(a, b), max(a, b)


@dataclass(frozen=True)
class FrameLayout:
    """Çerçevenin ve ekranın bütün ölçüleri; montaj koordinatında, parametrelerden türetilir."""

    params: Params

    # --- Gövde -------------------------------------------------------------------------------

    @property
    def pocket_half_w(self) -> float:
        return self.params.display.board_width / 2 + self.params.tolerances.fit_clearance

    @property
    def pocket_half_h(self) -> float:
        return self.params.display.board_height / 2 + self.params.tolerances.fit_clearance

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
        """Ön yüz plakasının arka yüzü."""
        return self.front_y + self.params.display_frame.bezel_thickness

    @property
    def screen_front_y(self) -> float:
        """Ekranın ön yüzü: plakadan `touch_relief` geride."""
        return self.back_y + self.params.display_frame.touch_relief

    @property
    def board_front_y(self) -> float:
        """Kartın ön yüzü = köşe bloklarının üstü."""
        return self.screen_front_y + self.params.display.front_stack

    @property
    def rear_y(self) -> float:
        """Kartın arka yüzü."""
        return self.screen_front_y + self.params.display.thickness

    @property
    def rim_y(self) -> float:
        return self.rear_y + self.params.display_frame.rim_above_rear

    @cached_property
    def base_z(self) -> float:
        """Çerçevenin alt kenarı: giriş kapağı plakasının üstünde `gap_above_entry` boşluk."""
        return HingeLayout(self.params).plate_top_z + self.params.display_frame.gap_above_entry

    @property
    def center_z(self) -> float:
        """Ekranın (camın ve kartın) dikey merkezi."""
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

    @property
    def glass_clear_half_h(self) -> float:
        """Köşe bloklarının iç kenarı: camın üst/alt kenarı + `fit_clearance`."""
        return self.params.display.glass_height / 2 + self.params.tolerances.fit_clearance

    def corner_blocks(self) -> list[Part]:
        """Kartı taşıyan dört köşe bloğu: plakadan kartın ön yüzüne, duvarlara gömülü."""
        d, f = self.params.display, self.params.display_frame
        hole_x = d.hole_spacing_x / 2
        blocks = []
        for sx in (-1.0, 1.0):
            x0, x1 = _span(
                sx * (hole_x - f.block_inner_half_width), sx * (self.pocket_half_w + f.wall / 2)
            )
            for sz in (-1.0, 1.0):
                z0, z1 = _span(
                    self.center_z + sz * self.glass_clear_half_h,
                    self.center_z + sz * (self.pocket_half_h + f.wall / 2),
                )
                blocks.append(_box(x0, x1, self.back_y - CUT_OVERRUN, self.board_front_y, z0, z1))
        return blocks

    # --- M2.5 vidalar ------------------------------------------------------------------------

    @property
    def nut_depth(self) -> float:
        return self.params.fasteners.m2_5_nut_thickness + NUT_POCKET_EXTRA_DEPTH

    @cached_property
    def screw_length(self) -> float:
        """Kartın arka yüzünden somunun ön yüzüne ulaşan en kısa standart M2.5 boyu."""
        need = self.params.display.board_thickness + self.nut_depth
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
            - self.params.display.board_thickness
            - self.nut_depth
            + self.params.display_frame.screw_relief_extra
        )

    @cached_property
    def holes(self) -> tuple[tuple[float, float], ...]:
        """Vida deliklerinin (x, z) yeri, montaj koordinatında."""
        offsets = display_hole_offsets(self.params.display)
        if len(offsets) != self.params.display.screw_count:
            raise ValueError("Display.screw_count delik düzeniyle uyuşmuyor")
        return tuple((x, self.center_z + z) for x, z in offsets)

    @property
    def nut_across_flats(self) -> float:
        return self.params.fasteners.m2_5_nut_across_flats + self.params.tolerances.nut_clearance

    def nut_fastening(self, k: int, x: float, z: float) -> Fastening:
        """Köşe bloğunun üstündeki somun yuvası (eksen bloğun içine, -Y); düz kenarlar camın
        kenarına bakar."""
        return Fastening(
            f"ekran_m2_5_{k}",
            (x, self.board_front_y, z),
            (0.0, -1.0, 0.0),
            self.nut_depth,
            (0, 0, 1),
        )

    def validate(self) -> None:
        """Pencere görüş alanını örtüyorsa, köşe bloğu somun yuvasına ve vida rahatlığına
        yetmiyorsa ya da somun yuvası cam yuvasına çok yakınsa hata."""
        d, f = self.params.display, self.params.display_frame
        x0, x1, z0, z1 = self.window
        if x1 - x0 < d.view_width - 1e-9 or z1 - z0 < d.view_height - 1e-9:
            raise ValueError(
                f"Pencere {x1 - x0:.1f}×{z1 - z0:.1f} mm, görüş alanı {d.view_width}×"
                f"{d.view_height} mm: çerçeve rezistif filme basar; window_margin'i artırın"
            )
        height = f.bezel_thickness + f.touch_relief + d.front_stack
        need = self.nut_depth + self.relief_depth + f.relief_skin
        if height < need - 1e-9:
            raise ValueError(
                f"Köşe bloğu + plaka {height:.1f} mm; somun yuvası + vida rahatlığı + et için en "
                f"az {need:.1f} mm gerekir"
            )
        half_flats = self.nut_across_flats / 2
        for x, z in self.holes:
            gap = abs(z - self.center_z) - half_flats - self.glass_clear_half_h
            if gap < f.relief_skin - 1e-9:
                raise ValueError(
                    f"M2.5 somun yuvası ({x:.1f}, {z:.1f}) cam yuvasına {gap:.2f} mm yakın; "
                    f"en az {f.relief_skin} mm et gerekir"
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

    # --- Kablolar ----------------------------------------------------------------------------

    @property
    def hdmi_mouth_z(self) -> float:
        """HDMI soketinin ağzı (üst kenara bakan yüzü)."""
        return self.center_z + self.params.display.hdmi_z1

    @property
    def hdmi_plug_box(self) -> tuple[float, float, float, float, float, float]:
        """90° açılı HDMI fiş başının zarfı (x0, x1, y0, y1, z0, z1)."""
        d, f = self.params.display, self.params.display_frame
        hw = f.hdmi_plug_width / 2
        return (
            d.hdmi_center_x - hw,
            d.hdmi_center_x + hw,
            self.rear_y,
            self.rear_y + f.hdmi_plug_depth,
            self.hdmi_mouth_z,
            self.hdmi_mouth_z + f.hdmi_plug_rise,
        )

    @cached_property
    def hdmi_exit(self) -> CableExit:
        """HDMI kablosunun fiş başından arkaya çıktığı nokta: Pi tarafı (#26) buna bağlanır."""
        x0, x1, _, y1, z0, z1 = self.hdmi_plug_box
        return CableExit(((x0 + x1) / 2, y1, (z0 + z1) / 2), (0.0, 1.0, 0.0), 0.0)

    def hdmi_cable(self) -> Part:
        """Fiş başı ve başın arkasından düz giden kablo ucu."""
        f = self.params.display_frame
        head = _box(*self.hdmi_plug_box)
        stub = cylinder(
            self.hdmi_exit.position, (0.0, 1.0, 0.0), f.hdmi_cable_diameter / 2, f.hdmi_exit_length
        )
        return as_part(head.fuse(stub))

    @property
    def touch_bundle_box(self) -> tuple[float, float, float, float, float, float]:
        """26 pin başlıktaki jumper demetinin zarfı (konnektör gövdeleri + serbest uç)."""
        d, f = self.params.display, self.params.display_frame
        m = f.touch_bundle_margin
        y0 = self.rear_y + d.header_height
        return (
            d.header_x0 - m,
            d.header_x1 + m,
            y0,
            y0 + f.touch_housing_length + f.touch_exit_length,
            self.center_z + d.header_z0 - m,
            self.center_z + d.header_z1 + m,
        )

    @cached_property
    def touch_exit(self) -> CableExit:
        """Jumper demetinin konnektör gövdelerinden çıktığı nokta: klemens kartı (#26)."""
        x0, x1, y0, _, z0, z1 = self.touch_bundle_box
        y = y0 + self.params.display_frame.touch_housing_length
        return CableExit(((x0 + x1) / 2, y, (z0 + z1) / 2), (0.0, 1.0, 0.0), 0.0)

    def touch_bundle(self) -> Part:
        return _box(*self.touch_bundle_box)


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
    d, f, tol, fs = params.display, params.display_frame, params.tolerances, params.fasteners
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
            *_span(
                s * (lay.outer_half_w - EAR_OVERLAP), s * (lay.outer_half_w + f.mount_ear_width)
            ),
            lay.front_y,
            lay.front_y + lay.ear_thickness,
            zc + dz - f.mount_ear_height / 2,
            zc + dz + f.mount_ear_height / 2,
        )
        for _, s in SIDES
        for dz in f.mount_z
    ]
    body = as_part(body.fuse(*ears))

    # Ekran yuvası (arkadan açık) ve pencere; sonra köşe blokları.
    x0, x1, z0, z1 = lay.window
    for cut in (
        _box(
            -lay.pocket_half_w,
            lay.pocket_half_w,
            lay.back_y,
            lay.rim_y + CUT_OVERRUN,
            zc - ph,
            zc + ph,
        ),
        _box(x0, x1, lay.front_y - CUT_OVERRUN, lay.back_y + CUT_OVERRUN, z0, z1),
    ):
        body = as_part(body - cut)
    body = as_part(body.fuse(*lay.corner_blocks()))

    # M2.5 somun yuvaları (köşe bloklarının üstünde) ve vida ucu rahatlığı.
    cuts: list[Part] = []
    relief_r = (fs.m2_5 + tol.hole_clearance) / 2
    for k, (x, z) in enumerate(lay.holes, start=1):
        nut = lay.nut_fastening(k, x, z)
        cuts.append(hex_prism(nut, -CUT_OVERRUN, lay.nut_depth + CUT_OVERRUN, lay.nut_across_flats))
        cuts.append(
            cylinder(
                (x, lay.board_front_y - lay.nut_depth + CUT_OVERRUN, z),
                (0.0, -1.0, 0.0),
                relief_r,
                lay.relief_depth + CUT_OVERRUN,
            )
        )

    # Duvar çentikleri: üstte HDMI fişi, sağda micro USB / arka ışık anahtarı. Kartın arka
    # yüzünün biraz altından yukarı (arkaya) açık.
    y_lo, y_hi = lay.rear_y - f.relief_below_rear, lay.rim_y + CUT_OVERRUN
    px0, px1, _, _, _, _ = lay.hdmi_plug_box
    cuts.append(
        _box(
            px0 - f.relief_margin,
            px1 + f.relief_margin,
            y_lo,
            y_hi,
            zc + ph - 0.5,
            zc + lay.outer_half_h + CUT_OVERRUN,
        )
    )
    cuts.append(
        _box(
            lay.pocket_half_w - 0.5,
            lay.outer_half_w + CUT_OVERRUN,
            y_lo,
            y_hi,
            zc + d.side_z0 - f.relief_margin,
            zc + d.side_z1 + f.relief_margin,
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
    """Kartın arka yüzünden deliğe girip somuna ulaşan M2.5 vida (referans): baş arka yüzde."""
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
        (x, lay.board_front_y - start + CUT_OVERRUN, z),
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
    "HDMI_CABLE_ITEM",
    "M2_5_NUT_LABEL",
    "TOUCH_CABLE_ITEM",
    "FrameLayout",
    "display_frame",
    "display_frame_assembled",
    "m2_5_nut_reference",
    "m2_5_screw_label",
    "m2_5_screw_reference",
    "mount_points",
]
