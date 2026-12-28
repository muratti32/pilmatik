"""Ön panel (#28'in ön yüzü): ekran çerçevesini taşıyan, giriş ve iade ağzını açan dış yüz.

Koordinat: modül koordinatı (orijin ağız tabanının ön yüzdeki orta noktası; X genişlik, Y içeri,
Z yukarı). Panelin arka yüzü `DisplayFrame.front_y` düzlemindedir (iskeletin, giriş ağzı
plakasının ve ekran çerçevesinin ön yüzü); panel oradan dışa (-Y) `FrontPanel.thickness` uzar.

Yapı:
- `on_panel_alt`: iskeletin ön kenarındaki dört `on_panel_*` cebine bağlanır; iade ağzı çentiği
  alt kenara kadar açıktır, pil panel kalınlığında basamağa takılmadan masaya kayar.
- `on_panel_ust`: giriş ağzı ve ekran penceresi; ekran çerçevesi dört `ekran_on_panel_*` cebinden
  bu parçaya vidalanır. İskelet giriş ağzının altında bittiğinden üst parça şunlarla durur:
  - `on_panel_ek_levhasi` (2 adet, aynı parça): birleşim çizgisinde arkadan alt ve üst parçayı
    bağlar, giriş ağzı gövdesinin iki yanındadır.
  - `on_panel_kancasi` (2 adet, aynı parça): giriş ağzı plakasının yan kenarını arkadan tutar;
    ekrana basınca panel plakaya dayanır, öne çekilince kanca tutar. Giriş ağzı gövdesi
    değişmez.
- Bütün vidalar önden girer, başları havşada panel yüzüyle aynı hizadadır; somunlar arka
  parçalardadır.

Baskı yönü ve desteksiz baskı: panellerin arka yüzü tablada; kabartma yazı, havşalar ve pahlı
açıklıklar yukarı bakar, aşağı bakan yüz yoktur. Ek levhası ve kanca arka yüzü (somun yuvaları)
tablada basılır: yuva tavanı kısa köprüdür. İstisna yok.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cached_property

from build123d import (
    Align,
    Axis,
    Box,
    FontStyle,
    Location,
    Part,
    Plane,
    Solid,
    Text,
    Vector,
    Wire,
    extrude,
)

from pilmatik_cad.fasteners import (
    CUT_OVERRUN,
    Fastening,
    Screw,
    as_part,
    choose_screw,
    cylinder,
    joint_cut,
    print_pose,
)
from pilmatik_cad.params import Params
from pilmatik_cad.parts.display_frame import DISPLAY_FRAME_PART, FrameLayout
from pilmatik_cad.parts.entry_rail import HingeLayout
from pilmatik_cad.parts.return_channel import ReturnLayout
from pilmatik_cad.parts.skeleton import SkeletonLayout

LOWER_PART = "on_panel_alt"
UPPER_PART = "on_panel_ust"
SPLICE_PART = "on_panel_ek_levhasi"
CLIP_PART = "on_panel_kancasi"
SIDES: tuple[tuple[str, float], ...] = (("sol", -1.0), ("sag", 1.0))
INWARD = (0.0, 1.0, 0.0)


@dataclass(frozen=True)
class Opening:
    """Panel açıklığı: arka yüzdeki dikdörtgen ve ön yüze doğru 45° açılan pah."""

    x0: float
    x1: float
    z0: float
    z1: float
    bevel: float


@dataclass(frozen=True)
class PanelJoint:
    """Panelden geçen vida: girdiği panel parçası ve cebin bulunduğu parça."""

    panel: str
    host: str
    fastening: Fastening


@dataclass(frozen=True)
class PanelText:
    """Kabartma yazı satırı: metin, sığdırılmış font boyu, merkez yüksekliği."""

    part: str
    text: str
    size: float
    center_z: float


def _box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part:
    center = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    return as_part(Box(x1 - x0, y1 - y0, z1 - z0).moved(Location(center)))


@dataclass(frozen=True)
class PanelLayout:
    """Ön panelin bütün ölçüleri; montaj koordinatında, parametrelerden ve komşu modüllerden."""

    params: Params

    @cached_property
    def display(self) -> FrameLayout:
        return FrameLayout(self.params)

    @property
    def back_y(self) -> float:
        return self.params.display_frame.front_y

    @property
    def front_y(self) -> float:
        return self.back_y - self.params.front_panel.thickness

    @property
    def half_width(self) -> float:
        return self.params.front_panel.width / 2

    @cached_property
    def bottom_z(self) -> float:
        return SkeletonLayout(self.params).base_z + self.params.front_panel.bottom_gap

    @property
    def top_z(self) -> float:
        return self.display.top_z + self.params.front_panel.top_margin

    @property
    def seam_z(self) -> float:
        """Alt ve üst parçanın birleşimi: iki parça eşit yükseklikte."""
        return (self.bottom_z + self.top_z) / 2

    # --- Açıklıklar ------------------------------------------------------------------------------

    @property
    def display_opening(self) -> Opening:
        fp = self.params.front_panel
        x0, x1, z0, z1 = self.display.window
        m = fp.display_margin
        return Opening(x0 - m, x1 + m, z0 - m, z1 + m, fp.display_bevel)

    @property
    def entry_opening(self) -> Opening:
        """Alt kenar ağız tabanının biraz üstündedir: içeri itilen pil basamağa takılmaz."""
        fp, slot = self.params.front_panel, self.params.entry_slot
        hw = slot.width / 2 + fp.mouth_margin
        return Opening(-hw, hw, fp.entry_floor_step, slot.height + fp.mouth_margin, fp.mouth_bevel)

    @cached_property
    def return_opening(self) -> Opening:
        """İade ağzı çentiği, panelin alt kenarından dışarı açık.

        Siper seçeneğinde kanalın duvarları ve tavanı da panelden geçer.
        """
        fp, ret = self.params.front_panel, ReturnLayout(self.params)
        hw, top = ret.mouth.width / 2, ret.mouth.ceiling_z
        if ret.hood:
            rc = self.params.return_channel
            hw = ret.widths.outer_half
            top += rc.lid_thickness / math.cos(math.radians(rc.angle_deg))
        hw += fp.mouth_margin
        return Opening(-hw, hw, self.bottom_z - 20.0, top + fp.mouth_margin, fp.mouth_bevel)

    def opening_cut(self, o: Opening) -> Part:
        """Düz açıklık + ön yüze doğru 45° genişleyen pah."""
        through = _box(
            o.x0, o.x1, self.front_y - CUT_OVERRUN, self.back_y + CUT_OVERRUN, o.z0, o.z1
        )

        def rim(y: float, grow: float) -> Wire:
            xa, xb, za, zb = o.x0 - grow, o.x1 + grow, o.z0 - grow, o.z1 + grow
            corners = ((xa, za), (xb, za), (xb, zb), (xa, zb))
            return Wire.make_polygon([Vector(x, y, z) for x, z in corners], close=True)

        flare = Solid.make_loft(
            [
                rim(self.front_y + o.bevel, 0.0),
                rim(self.front_y - CUT_OVERRUN, o.bevel + CUT_OVERRUN),
            ],
            ruled=True,
        )
        return as_part(through.fuse(flare))

    # --- Vidalar ---------------------------------------------------------------------------------

    @property
    def screw_grip(self) -> float:
        """Vida başının altında kalan panel eti (baş panel yüzüyle aynı hizada)."""
        return self.params.front_panel.thickness - self.params.fasteners.m3_head_height

    def splice_fastenings(self, side: str, sign: float) -> tuple[Fastening, ...]:
        fp = self.params.front_panel
        x_mid = (fp.splice_x0 + fp.splice_x1) / 2
        out = []
        for k, (dz, dx) in enumerate(((-1.0, -1.0), (-1.0, 1.0), (1.0, -1.0), (1.0, 1.0)), start=1):
            position = (
                sign * (x_mid + dx * fp.splice_screw_x),
                self.back_y,
                self.seam_z + dz * fp.splice_screw_z,
            )
            out.append(Fastening(f"panel_ek_{side}_{k}", position, INWARD, fp.splice_thickness))
        return tuple(out)

    @property
    def clip_z(self) -> float:
        return self.params.front_panel.clip_center_z

    @property
    def clip_edge_x(self) -> float:
        """Kanca gövdesinin, giriş ağzı plakasının yan kenarına bakan yüzü."""
        return HingeLayout(self.params).outer_half + self.params.tolerances.fit_clearance

    def clip_fastening(self, side: str, sign: float) -> Fastening:
        fp = self.params.front_panel
        x = sign * (self.clip_edge_x + fp.clip_body_width / 2)
        return Fastening(
            f"panel_kanca_{side}", (x, self.back_y, self.clip_z), INWARD, fp.clip_thickness
        )

    @cached_property
    def joints(self) -> tuple[PanelJoint, ...]:
        """Panelden geçen bütün M3 vidalar."""
        out = [
            PanelJoint(LOWER_PART, host, f)
            for host, f in SkeletonLayout(self.params).case_fastenings()
            if f.name.startswith("on_panel_")
        ]
        out += [
            PanelJoint(UPPER_PART, DISPLAY_FRAME_PART, f) for f in self.display.mount_fastenings
        ]
        for side, sign in SIDES:
            for f in self.splice_fastenings(side, sign):
                panel = LOWER_PART if f.position[2] < self.seam_z else UPPER_PART
                out.append(PanelJoint(panel, SPLICE_PART, f))
            out.append(PanelJoint(UPPER_PART, CLIP_PART, self.clip_fastening(side, sign)))
        return tuple(out)

    def screw(self, joint: PanelJoint) -> Screw:
        return choose_screw(self.params, joint.fastening, self.screw_grip)

    # --- Yazılar ---------------------------------------------------------------------------------

    @cached_property
    def texts(self) -> tuple[PanelText, ...]:
        """Marka ve künye alt parçada; uyarı giriş ağzının altında, kabul edilen piller üstünde.
        Alana sığmayan satır küçültülür."""
        fp, t = self.params.front_panel, self.params.texts
        entry, screen = self.entry_opening, self.display_opening
        above = (entry.z1 + entry.bevel + screen.z0 - screen.bevel) / 2
        below = (entry.z0 - entry.bevel + self.seam_z) / 2
        inner_screw = min(abs(f.position[0]) for f in self.splice_fastenings("sag", 1.0))
        head = self.params.fasteners.m3_head_diameter / 2
        warn_half = inner_screw - head - fp.text_margin
        edge_half = self.half_width - fp.text_margin
        rows = (
            (UPPER_PART, t.accepted, fp.accepted_size, above, edge_half),
            (UPPER_PART, t.warning, fp.warning_size, below, warn_half),
        )
        out = []
        for part, text, size, z, half in rows:
            if not text:
                continue
            width = self._sketch(text, size).bounding_box().size.X
            out.append(PanelText(part, text, size * min(1.0, 2 * half / width), z))
        return (*out, *self._lower_texts())

    def _lower_texts(self) -> tuple[PanelText, ...]:
        """Alt parçanın yazı bloğu: marka, altında künye satırları; birleşim çizgisi ile iade ağzı
        arasında dikey ortalı."""
        fp, t = self.params.front_panel, self.params.texts
        if not len(t.credits) == len(fp.credit_sizes) == len(fp.credit_gaps):
            raise ValueError("Texts.credits, credit_sizes ve credit_gaps aynı sayıda olmalı")
        rows = [(t.brand, fp.brand_size, 0.0)]
        rows += zip(t.credits, fp.credit_sizes, fp.credit_gaps, strict=True)
        edge = self.half_width - fp.text_margin
        fitted = []
        for text, size, gap in rows:
            box = self._sketch(text, size).bounding_box().size
            scale = min(1.0, 2 * edge / box.X)
            fitted.append((text, size * scale, gap, box.Y * scale))
        ret = self.return_opening
        z0, z1 = ret.z1 + ret.bevel, self.seam_z
        total = sum(gap + height for *_, gap, height in fitted)
        if total > z1 - z0 - 2 * fp.text_margin:
            raise ValueError(f"alt panel yazısı {total:.1f} mm yüksek, alan {z1 - z0:.1f} mm")
        top = (z0 + z1 + total) / 2
        out = []
        for text, size, gap, height in fitted:
            top -= gap
            out.append(PanelText(LOWER_PART, text, size, top - height / 2))
            top -= height
        return tuple(out)

    def _sketch(self, text: str, size: float) -> Text:
        return Text(
            text,
            size,
            font=self.params.front_panel.text_font,
            font_style=FontStyle.BOLD,
            align=(Align.CENTER, Align.CENTER),
        )

    def relief(self, line: PanelText) -> list[Solid]:
        """Kabartma harfler: panel yüzünden `text_height` dışa, köklerinde panele biraz girer."""
        plane = Plane(
            origin=(0.0, self.front_y, 0.0), x_dir=(1.0, 0.0, 0.0), z_dir=(0.0, -1.0, 0.0)
        )
        glyphs = extrude(
            self._sketch(line.text, line.size),
            amount=self.params.front_panel.text_height + CUT_OVERRUN,
        )
        placed = Location((0.0, line.center_z, -CUT_OVERRUN)) * glyphs
        return list((plane.location * placed).solids())


# --- Geometri ------------------------------------------------------------------------------------


def front_panel_assembled(params: Params, name: str) -> Part:
    """Panelin alt ya da üst parçası (modül koordinatı)."""
    lay = PanelLayout(params)
    z0, z1 = (lay.bottom_z, lay.seam_z) if name == LOWER_PART else (lay.seam_z, lay.top_z)
    openings = (
        (lay.return_opening,) if name == LOWER_PART else (lay.entry_opening, lay.display_opening)
    )
    body = _box(-lay.half_width, lay.half_width, lay.front_y, lay.back_y, z0, z1)
    cuts = [lay.opening_cut(o) for o in openings]
    fs = params.fasteners
    head_r = (fs.m3_head_diameter + params.skeleton.counterbore_clearance) / 2
    for j in lay.joints:
        if j.panel != name:
            continue
        x, _, z = j.fastening.position
        origin = (x, lay.front_y - CUT_OVERRUN, z)
        hole_r = (fs.m3 + params.tolerances.hole_clearance) / 2
        cuts.append(
            cylinder(origin, INWARD, hole_r, params.front_panel.thickness + 2 * CUT_OVERRUN)
        )
        cuts.append(cylinder(origin, INWARD, head_r, fs.m3_head_height + CUT_OVERRUN))
    letters = [s for line in lay.texts if line.part == name for s in lay.relief(line)]
    body = as_part(body.cut(*cuts))
    return as_part(body.fuse(*letters)) if letters else body


def splice_assembled(params: Params, side: str) -> Part:
    """Ek levhası: birleşim çizgisinin arkasında, giriş ağzı gövdesinin yanında."""
    lay, fp = PanelLayout(params), params.front_panel
    sign = dict(SIDES)[side]
    x0, x1 = sorted((sign * fp.splice_x0, sign * fp.splice_x1))
    half = fp.splice_height / 2
    body = _box(
        x0, x1, lay.back_y, lay.back_y + fp.splice_thickness, lay.seam_z - half, lay.seam_z + half
    )
    extra = params.entry_module.heat_set_depth_extra
    return as_part(
        body.cut(*(joint_cut(params, f, extra) for f in lay.splice_fastenings(side, sign)))
    )


def clip_assembled(params: Params, side: str) -> Part:
    """Kanca: panele dayanan gövde + giriş ağzı plakasının arkasına giren parmak."""
    lay, fp = PanelLayout(params), params.front_panel
    sign = dict(SIDES)[side]
    y1 = lay.back_y + fp.clip_thickness
    z0, z1 = lay.clip_z - fp.clip_height / 2, lay.clip_z + fp.clip_height / 2
    edge = lay.clip_edge_x
    bx = sorted((sign * edge, sign * (edge + fp.clip_body_width)))
    # Parmak gövdeye biraz gömülür ki birleşim yüzeysel değil hacimsel olsun.
    fx = sorted((sign * (edge - fp.clip_reach), sign * (edge + 1.0)))
    finger_y = params.entry_module.plate_thickness + params.tolerances.fit_clearance
    body = _box(bx[0], bx[1], lay.back_y, y1, z0, z1)
    finger = _box(fx[0], fx[1], finger_y, y1, z0, z1)
    extra = params.entry_module.heat_set_depth_extra
    cut = joint_cut(params, lay.clip_fastening(side, sign), extra)
    return as_part(body.fuse(finger).clean().cut(cut))


def front_panel(params: Params, name: str) -> Part:
    """Panel parçası, baskı yönünde: arka yüz tablada, yazı yukarıda."""
    return print_pose(front_panel_assembled(params, name), Axis.X, -90.0)


def splice_part(params: Params) -> Part:
    return print_pose(splice_assembled(params, "sag"), Axis.X, -90.0)


def clip_part(params: Params) -> Part:
    return print_pose(clip_assembled(params, "sag"), Axis.X, -90.0)


__all__ = [
    "CLIP_PART",
    "LOWER_PART",
    "SIDES",
    "SPLICE_PART",
    "UPPER_PART",
    "PanelLayout",
    "clip_assembled",
    "clip_part",
    "front_panel",
    "front_panel_assembled",
    "splice_assembled",
    "splice_part",
]
