"""Parça kaydı: basılacak her parça burada adıyla kayıtlıdır.

Her parça parametre kaynağından (`Params`) üretilir ve baskı yönünde, tabanı z=0'da döner.
Üretim komutu ve "her parça baskı sınırına sığar" testi bu kaydı dolaşır; yeni parça eklemek
için modülünü yazıp `PARTS`'a bir `PartSpec` eklemek yeter.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from build123d import Part

from pilmatik_cad.params import Material, Params
from pilmatik_cad.parts.coupon import tolerance_coupon, tolerance_coupon_tongue


@dataclass(frozen=True)
class PartSpec:
    name: str
    build: Callable[[Params], Part]
    material: Material = Material.PLA
    count: int = 1


PARTS: tuple[PartSpec, ...] = (
    PartSpec("tolerans_kuponu", tolerance_coupon),
    PartSpec("tolerans_kuponu_dil", tolerance_coupon_tongue),
)


def part_spec(name: str) -> PartSpec:
    for spec in PARTS:
        if spec.name == name:
            return spec
    raise KeyError(f"kayıtlı parça yok: {name}; kayıtlı olanlar: {[s.name for s in PARTS]}")


def build_part(name: str, params: Params) -> Part:
    return part_spec(name).build(params)
