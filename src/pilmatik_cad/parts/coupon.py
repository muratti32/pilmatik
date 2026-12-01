"""Tolerans kuponu: delik, geçme, heat-set ve somun yuvası paylarını Zaxe X1'de denemek için.

Kupon bir plaka ve ayrı bir geçme dilinden oluşur; ikisi birlikte basılır. Plakada:
- M2, M2.5, M3 vida geçiş delikleri, her biri `CouponTrials.hole_clearances` paylarıyla,
- M3 heat-set delikleri (`heat_set_hole_diameters`), insert boyundan derin,
- M3 somun yuvaları (`nut_clearances`), altlarında M3 geçiş deliği,
- geçme yuvaları (`fit_clearances`), plakanın ön kenarına açık; dil kenardan kayarak girer.

Her deneme plakanın üstünde kabartma etiketlidir, her satırın solunda satır adı yazar.
Bütün özellikler düşey prizma ve üstten açık cep olduğundan kupon desteksiz basılır.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from build123d import Box, Cylinder, Location, Part, RegularPolygon, Text, extrude

from pilmatik_cad.params import Params

PLATE_THICKNESS = 3.0
# Kesici katılar yüzeyleri temiz delsin diye açık uçlardan bu kadar taşar.
CUT_OVERRUN = 1.0
COLUMN_PITCH = 19.0
LEFT_MARGIN = 10.0
TEXT_SIZE = 3.0
EMBOSS_HEIGHT = 0.6
LABEL_OFFSET = 7.5  # özellik merkezinden etikete (−Y)

HEAT_SET_BOSS_DIAMETER = 9.0
HEAT_SET_BOSS_HEIGHT = 9.0
HEAT_SET_HOLE_DEPTH = 7.5

NUT_BOSS_DIAMETER = 11.0
NUT_BOSS_HEIGHT = 7.0
NUT_POCKET_EXTRA_DEPTH = 0.4

GROOVE_BLOCK_WIDTH = 11.0
GROOVE_BLOCK_LENGTH = 20.0

GROOVE_ROW_Y = GROOVE_BLOCK_LENGTH / 2
NUT_ROW_Y = 40.0
HEAT_SET_ROW_Y = 60.0
M3_ROW_Y = 78.0
M2_5_ROW_Y = 92.0
M2_ROW_Y = 106.0
PLATE_DEPTH = M2_ROW_Y + 8.0


@dataclass(frozen=True)
class CouponLayout:
    """Kupon plakasındaki denemelerin konumu (parça koordinatları, plaka köşesi orijinde)."""

    params: Params

    @property
    def plate_width(self) -> float:
        trials = self.params.coupon
        columns = max(
            len(trials.hole_clearances),
            len(trials.fit_clearances),
            len(trials.heat_set_hole_diameters),
            len(trials.nut_clearances),
        )
        return LEFT_MARGIN + columns * COLUMN_PITCH

    @staticmethod
    def column_x(index: int) -> float:
        return LEFT_MARGIN + (index + 0.5) * COLUMN_PITCH

    @property
    def groove_floor_z(self) -> float:
        return PLATE_THICKNESS

    @property
    def groove_block_height(self) -> float:
        return PLATE_THICKNESS + self.params.coupon.groove_depth

    @property
    def nut_pocket_depth(self) -> float:
        return self.params.fasteners.m3_nut_thickness + NUT_POCKET_EXTRA_DEPTH

    @property
    def nut_pocket_floor_z(self) -> float:
        return NUT_BOSS_HEIGHT - self.nut_pocket_depth

    def groove_center(self, clearance: float) -> tuple[float, float]:
        index = _trial_index(self.params.coupon.fit_clearances, clearance, "geçme payı")
        return self.column_x(index), GROOVE_ROW_Y

    def nut_center(self, clearance: float) -> tuple[float, float]:
        index = _trial_index(self.params.coupon.nut_clearances, clearance, "somun payı")
        return self.column_x(index), NUT_ROW_Y


def _trial_index(trials: tuple[float, ...], value: float, what: str) -> int:
    for index, trial in enumerate(trials):
        if math.isclose(trial, value, abs_tol=1e-9):
            return index
    raise ValueError(f"seçilen {what} {value} kuponda denenmedi; denenenler: {trials}")


def _label(text: str, x: float, y: float, rotation: float = 0.0) -> Part:
    glyphs = extrude(Text(text, TEXT_SIZE, rotation=rotation), amount=EMBOSS_HEIGHT).solids()
    # Bazı harflerin parçaları üst üste biner (Ç'nin çengeli); önce kendi içinde birleştirilir,
    # yoksa plakayla birleşimi geçersiz katı üretir.
    first, *rest = glyphs
    merged = first.fuse(*rest) if rest else first
    return Location((x, y, PLATE_THICKNESS)) * Part(merged.wrapped)


def _hex_prism(across_flats: float, height: float) -> Part:
    return extrude(RegularPolygon(across_flats / 2, 6, major_radius=False), amount=height)


def _at(x: float, y: float, z: float = 0.0) -> Location:
    return Location((x, y, z))


def _clearance_text(clearance: float) -> str:
    return f"+{clearance:.1f}"


def m3_nut(params: Params) -> Part:
    """M3 somun vekil modeli (referans, basılmaz); tabanı z=0'da."""
    f = params.fasteners
    return _hex_prism(f.m3_nut_across_flats, f.m3_nut_thickness)


def tolerance_coupon(params: Params) -> Part:
    """Kupon plakası, baskı yönünde (taban z=0)."""
    layout = CouponLayout(params)
    trials, fasteners, tol = params.coupon, params.fasteners, params.tolerances
    width = layout.plate_width

    plate = _at(width / 2, PLATE_DEPTH / 2, PLATE_THICKNESS / 2) * Box(
        width, PLATE_DEPTH, PLATE_THICKNESS
    )
    bosses: list[Part] = []
    cuts: list[Part] = []
    labels: list[Part] = []

    def row_label(text: str, y: float) -> None:
        labels.append(_label(text, LEFT_MARGIN / 2, y, rotation=90))

    # Vida geçiş delikleri.
    for row_y, nominal, name in (
        (M3_ROW_Y, fasteners.m3, "M3"),
        (M2_5_ROW_Y, fasteners.m2_5, "M2.5"),
        (M2_ROW_Y, fasteners.m2, "M2"),
    ):
        row_label(name, row_y)
        for i, clearance in enumerate(trials.hole_clearances):
            x = layout.column_x(i)
            cuts.append(
                _at(x, row_y, PLATE_THICKNESS / 2)
                * Cylinder((nominal + clearance) / 2, PLATE_THICKNESS + 2 * CUT_OVERRUN)
            )
            labels.append(_label(_clearance_text(clearance), x, row_y - LABEL_OFFSET + 2))

    # M3 heat-set delikleri.
    row_label("HS", HEAT_SET_ROW_Y)
    for i, diameter in enumerate(trials.heat_set_hole_diameters):
        x = layout.column_x(i)
        bosses.append(
            _at(x, HEAT_SET_ROW_Y, HEAT_SET_BOSS_HEIGHT / 2)
            * Cylinder(HEAT_SET_BOSS_DIAMETER / 2, HEAT_SET_BOSS_HEIGHT)
        )
        cuts.append(
            _at(x, HEAT_SET_ROW_Y, HEAT_SET_BOSS_HEIGHT - HEAT_SET_HOLE_DEPTH / 2 + CUT_OVERRUN / 2)
            * Cylinder(diameter / 2, HEAT_SET_HOLE_DEPTH + CUT_OVERRUN)
        )
        labels.append(_label(f"{diameter:.1f}", x, HEAT_SET_ROW_Y - LABEL_OFFSET))

    # M3 somun yuvaları.
    row_label("SOMUN", NUT_ROW_Y)
    for clearance in trials.nut_clearances:
        x, y = layout.nut_center(clearance)
        bosses.append(
            _at(x, y, NUT_BOSS_HEIGHT / 2) * Cylinder(NUT_BOSS_DIAMETER / 2, NUT_BOSS_HEIGHT)
        )
        cuts.append(
            _at(x, y, layout.nut_pocket_floor_z)
            * _hex_prism(
                fasteners.m3_nut_across_flats + clearance, layout.nut_pocket_depth + CUT_OVERRUN
            )
        )
        cuts.append(
            _at(x, y, NUT_BOSS_HEIGHT / 2)
            * Cylinder((fasteners.m3 + tol.hole_clearance) / 2, NUT_BOSS_HEIGHT + 2 * CUT_OVERRUN)
        )
        labels.append(_label(_clearance_text(clearance), x, y - LABEL_OFFSET - 1.5))

    # Geçme yuvaları: ön kenara (y=0) açık, Y boyunca uzanır.
    row_label("GEÇME", GROOVE_ROW_Y)
    block_h = layout.groove_block_height
    for clearance in trials.fit_clearances:
        x, y = layout.groove_center(clearance)
        bosses.append(
            _at(x, y, block_h / 2) * Box(GROOVE_BLOCK_WIDTH, GROOVE_BLOCK_LENGTH, block_h)
        )
        cuts.append(
            _at(x, y, layout.groove_floor_z + (trials.groove_depth + CUT_OVERRUN) / 2)
            * Box(
                trials.tongue_width + clearance,
                GROOVE_BLOCK_LENGTH + 2 * CUT_OVERRUN,
                trials.groove_depth + CUT_OVERRUN,
            )
        )
        # Etiket bloğun arkasında: dil önden girdiği için etikete hiç değmez.
        labels.append(_label(_clearance_text(clearance), x, GROOVE_BLOCK_LENGTH + 3.0))

    # Booleanlar toplu yapılır; tek tek birleştirmek parça karmaşıklaştıkça çok yavaşlar.
    body = plate.fuse(*bosses).cut(*cuts).fuse(*labels).clean()
    return Part(body.wrapped)


def tolerance_coupon_tongue(params: Params) -> Part:
    """Geçme dili: yuvalara kenardan sürülen nominal kesitli çubuk, baskı yönünde."""
    t = params.coupon
    return _at(0, 0, t.tongue_height / 2) * Box(t.tongue_width, t.tongue_length, t.tongue_height)
