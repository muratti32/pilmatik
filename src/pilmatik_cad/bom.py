"""Baskı ve montaj listesi: montajdan üretilir.

Basılan parçalar montajdaki yerleşimlerinden sayılır (parça kaydındaki malzeme ve renkle);
satın alınanlar referans öğelerin `Hardware` etiketlerinden. Her basılan parçanın satırında o
parçadaki heat-set / somun cebi sayısı yazılır. Etiketsiz referans öğe hatadır: listeden bir
öğenin sessizce düşmesini engeller.
"""

from __future__ import annotations

import csv
import io
import re
from collections import Counter
from dataclasses import dataclass

from pilmatik_cad.assembly import Assembly
from pilmatik_cad.params import Finish, Material
from pilmatik_cad.parts import part_spec

PRINTED_KIND = "basilan"
PURCHASED_KIND = "satin_alinan"
CSV_COLUMNS = ("tur", "ad", "adet", "malzeme", "renk", "heat_set_somun")


@dataclass(frozen=True)
class PrintedRow:
    name: str
    count: int
    material: Material
    finish: Finish
    # Parçadaki heat-set / somun cebi sayısı (bütün yerleşimlerinin toplamı).
    inserts: int


@dataclass(frozen=True)
class PurchasedRow:
    item: str
    count: int


@dataclass(frozen=True)
class BillOfMaterials:
    assembly: str
    printed: tuple[PrintedRow, ...]
    purchased: tuple[PurchasedRow, ...]

    def to_csv(self) -> str:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(CSV_COLUMNS)
        for p in self.printed:
            writer.writerow(
                (PRINTED_KIND, p.name, p.count, p.material.value, p.finish.value, p.inserts)
            )
        for b in self.purchased:
            writer.writerow((PURCHASED_KIND, b.item, b.count, "", "", ""))
        return out.getvalue()

    def to_markdown(self) -> str:
        lines = [
            f"# Baskı ve montaj listesi: {self.assembly}",
            "",
            "## Basılan parçalar",
            "",
            "| Parça | Adet | Malzeme | Renk | Heat-set / somun |",
            "|---|---:|---|---|---:|",
        ]
        lines += [
            f"| {p.name} | {p.count} | {p.material.value} | {p.finish.value} | {p.inserts} |"
            for p in self.printed
        ]
        lines += ["", "## Satın alınanlar", "", "| Öğe | Adet |", "|---|---:|"]
        lines += [f"| {b.item} | {b.count} |" for b in self.purchased]
        return "\n".join(lines) + "\n"


def _natural_key(text: str) -> tuple[tuple[int, float, str], ...]:
    """Sayıları sayı olarak sıralar (M3×8, M3×10 sırasıyla)."""
    parts = re.split(r"(\d+(?:\.\d+)?)", text)
    return tuple((1, float(p), "") if i % 2 else (0, 0.0, p) for i, p in enumerate(parts))


def bill_of_materials(asm: Assembly) -> BillOfMaterials:
    placements = Counter(i.part for i in asm.printed())
    pockets: Counter[str] = Counter()
    purchased: Counter[str] = Counter()
    for ref in asm.references():
        if ref.hardware is None:
            raise ValueError(f"{asm.name}: {ref.name} referansının liste etiketi yok")
        if ref.hardware.item is None:
            continue
        purchased[ref.hardware.item] += 1
        if ref.hardware.host is not None and ref.name.startswith(("m3_heat_set_", "m3_somun_")):
            pockets[ref.hardware.host] += 1
    printed = []
    for name in sorted(placements):
        spec = part_spec(name)
        if placements[name] != spec.count:
            raise ValueError(
                f"{name}: montajda {placements[name]} yerleşim, parça kaydında adet {spec.count}"
            )
        printed.append(PrintedRow(name, spec.count, spec.material, spec.finish, pockets[name]))
    unknown = set(pockets) - set(placements)
    if unknown:
        raise ValueError(f"cebin bulunduğu parça montajda yok: {sorted(unknown)}")
    return BillOfMaterials(
        asm.name,
        tuple(printed),
        tuple(PurchasedRow(item, purchased[item]) for item in sorted(purchased, key=_natural_key)),
    )
