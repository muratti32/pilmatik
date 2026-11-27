"""Montaj: parçaları ve referans modelleri birbirine göre yerleştirir.

Geometrik testlerin seam'i montajdır: testler parametre kaynağından montajı üretir ve kuralları
onun üzerinde doğrular. Basılan parçalar `printed=True`, referans modeller (somun, Pi 5, ekran,
pil vekilleri...) `printed=False` taşır; referanslar basılmaz, yalnız montajda ve testlerde
kullanılır.

Her montaj `ASSEMBLIES`'te adıyla kayıtlıdır; üretim komutu her birini STEP olarak yazar.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from build123d import Compound, Location

from pilmatik_cad.fasteners import joint_reference, reference_name
from pilmatik_cad.geometry import AnyShape
from pilmatik_cad.params import Params
from pilmatik_cad.parts import build_assembled_part, build_part
from pilmatik_cad.parts.coupon import GROOVE_BLOCK_LENGTH, CouponLayout, m3_nut
from pilmatik_cad.parts.entry_rail import all_fastenings, hinge_pin


@dataclass(frozen=True)
class Placed:
    """Montaj koordinatlarına yerleştirilmiş bir katı."""

    name: str
    shape: AnyShape
    printed: bool


@dataclass(frozen=True)
class Assembly:
    name: str
    items: tuple[Placed, ...]

    def shape(self, name: str) -> AnyShape:
        for item in self.items:
            if item.name == name:
                return item.shape
        raise KeyError(f"{self.name} montajında yok: {name}")

    def printed(self) -> tuple[Placed, ...]:
        return tuple(i for i in self.items if i.printed)

    def references(self) -> tuple[Placed, ...]:
        return tuple(i for i in self.items if not i.printed)

    def to_compound(self) -> Compound:
        children = []
        for item in self.items:
            child = item.shape.moved(Location())
            child.label = item.name
            children.append(child)
        compound = Compound(children=children)
        compound.label = self.name
        return compound


def tolerance_coupon_assembly(params: Params) -> Assembly:
    """Kupon plakası; geçme dili seçilen paydaki yuvada, M3 somun seçilen paydaki yuvada."""
    layout = CouponLayout(params)
    tol, trials = params.tolerances, params.coupon

    groove_x, _ = layout.groove_center(tol.fit_clearance)
    # Dilin arka ucu yuva bloğunun arka yüzüyle aynı hizada; ön ucu plakanın dışına taşar.
    tongue_y = GROOVE_BLOCK_LENGTH - trials.tongue_length / 2
    tongue = build_part("tolerans_kuponu_dil", params).moved(
        Location((groove_x, tongue_y, layout.groove_floor_z))
    )

    nut_x, nut_y = layout.nut_center(tol.nut_clearance)
    nut = m3_nut(params).moved(Location((nut_x, nut_y, layout.nut_pocket_floor_z)))

    return Assembly(
        "tolerans_kuponu",
        (
            Placed("tolerans_kuponu", build_part("tolerans_kuponu", params), printed=True),
            Placed("tolerans_kuponu_dil", tongue, printed=True),
            Placed("m3_somun", nut, printed=False),
        ),
    )


def entry_rail_items(params: Params) -> tuple[Placed, ...]:
    """Giriş ağzı + ray modülünün öğeleri, modül koordinatında (giriş kapağı kapalı).

    Mekanizma düzeneği (#23) modülü kendi montajına bu öğelerle alır; modülün iskelete
    bağlanma noktaları `parts.entry_rail.mount_points` ile verilir.
    """
    printed = tuple(
        Placed(name, build_assembled_part(name, params), printed=True)
        for name in ("giris_agzi_govde", "giris_kapagi", "ray_ust", "ray_son")
    )
    references = [Placed("mentese_mili", hinge_pin(params), printed=False)]
    for f in all_fastenings(params):
        references.append(
            Placed(reference_name(params, f), joint_reference(params, f), printed=False)
        )
    return (*printed, *references)


def entry_rail_assembly(params: Params) -> Assembly:
    """Giriş ağzı + ray modülü tek başına."""
    return Assembly("giris_agzi_ray", entry_rail_items(params))


ASSEMBLIES: dict[str, Callable[[Params], Assembly]] = {
    "tolerans_kuponu": tolerance_coupon_assembly,
    "giris_agzi_ray": entry_rail_assembly,
}


def build_assembly(name: str, params: Params) -> Assembly:
    try:
        factory = ASSEMBLIES[name]
    except KeyError:
        raise KeyError(f"kayıtlı montaj yok: {name}; kayıtlı olanlar: {list(ASSEMBLIES)}") from None
    return factory(params)
