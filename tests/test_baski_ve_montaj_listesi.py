"""Baskı ve montaj listesi: montajdan üretilir (parça, adet, malzeme, heat-set / somun, vida
boyu); üretim komutu listeyi dosyaya yazar."""

from __future__ import annotations

import csv
import io
from collections import Counter
from dataclasses import replace

import pytest

from pilmatik_cad.assembly import Assembly, build_assembly
from pilmatik_cad.bom import bill_of_materials
from pilmatik_cad.params import DEFAULT, JoiningMethod, Params, ServoType
from pilmatik_cad.parts import part_spec

ASSEMBLY = "mekanizma_duzenegi"


def _params(joining: JoiningMethod, servo: ServoType) -> Params:
    return replace(DEFAULT, joining=joining, tray=replace(DEFAULT.tray, servo=servo))


@pytest.fixture(
    scope="module",
    params=[(JoiningMethod.HEAT_SET, ServoType.MG90S), (JoiningMethod.NUT_TRAP, ServoType.MG996R)],
    ids=lambda c: f"{c[0].name}-{c[1].name}",
)
def asm(request: pytest.FixtureRequest) -> Assembly:
    return build_assembly(ASSEMBLY, _params(*request.param))


def test_basilan_parcalar_montajdaki_yerlesimlerden_sayilir(asm: Assembly) -> None:
    bom = bill_of_materials(asm)
    placed = Counter(i.part for i in asm.printed())
    assert {row.name: row.count for row in bom.printed} == dict(placed)
    for row in bom.printed:
        spec = part_spec(row.name)
        assert row.count == spec.count, row.name
        assert row.material is spec.material
        assert row.finish is spec.finish


def test_heat_set_somun_ve_vidalar_montajdan_sayilir(asm: Assembly) -> None:
    bom = bill_of_materials(asm)
    bought = {row.item: row.count for row in bom.purchased}
    refs = asm.references()
    inserts = [r for r in refs if r.name.startswith("m3_heat_set_")]
    nuts = [r for r in refs if r.name.startswith("m3_somun_")]
    screws = [r for r in refs if r.name.startswith("m3_vida_")]
    assert screws
    m3 = {item: c for item, c in bought.items() if not item.startswith("M2")}
    assert sum(c for item, c in m3.items() if "heat-set" in item) == len(inserts)
    assert sum(c for item, c in m3.items() if "somun" in item) == len(nuts)
    assert sum(c for item, c in m3.items() if " vida" in item) == len(screws)
    # Her basılan parçadaki insert/somun adedi o parçaya ait ceplerden gelir.
    per_host = Counter(r.hardware.host for r in (*inserts, *nuts) if r.hardware is not None)
    assert {row.name: row.inserts for row in bom.printed if row.inserts} == dict(per_host)


def test_vida_boylari_standart_ve_listede_boyuyla_yazili(asm: Assembly) -> None:
    bom = bill_of_materials(asm)
    lengths = DEFAULT.fasteners.m3_screw_lengths
    screw_rows = [row for row in bom.purchased if " vida" in row.item and row.item.startswith("M3")]
    assert len(screw_rows) >= 3
    for row in screw_rows:
        assert row.item.startswith("M3×")
        length = float(row.item.removeprefix("M3×").split(" ")[0])
        assert length in lengths, row.item


def test_birlestirme_yontemi_listeyi_degistirir() -> None:
    heat = bill_of_materials(
        build_assembly(ASSEMBLY, _params(JoiningMethod.HEAT_SET, ServoType.MG90S))
    )
    nut = bill_of_materials(
        build_assembly(ASSEMBLY, _params(JoiningMethod.NUT_TRAP, ServoType.MG90S))
    )
    assert any("heat-set" in r.item for r in heat.purchased)
    assert not any("somun" in r.item and r.item.startswith("M3") for r in heat.purchased)
    assert any("somun" in r.item and r.item.startswith("M3") for r in nut.purchased)
    assert not any("heat-set" in r.item for r in nut.purchased)


def test_servo_ir_ve_ped_satin_alinacaklar_listesinde(asm: Assembly) -> None:
    items = {row.item: row.count for row in bill_of_materials(asm).purchased}
    assert sum(c for i, c in items.items() if "servo" in i.lower()) == 1
    # IR1 ve IR2: iki verici, iki alıcı.
    assert sum(c for i, c in items.items() if "IR" in i and "verici" in i) == 2
    assert sum(c for i, c in items.items() if "IR" in i and "alıcı" in i) == 2
    assert any("ped" in i for i in items)


def test_liste_csv_ve_markdown_olarak_yazilir(asm: Assembly) -> None:
    bom = bill_of_materials(asm)
    rows = list(csv.DictReader(io.StringIO(bom.to_csv())))
    assert {"tur", "ad", "adet", "malzeme", "renk", "heat_set_somun"} <= set(rows[0])
    printed = [r for r in rows if r["tur"] == "basilan"]
    assert {r["ad"] for r in printed} == {row.name for row in bom.printed}
    md = bom.to_markdown()
    for row in (*bom.printed, *bom.purchased):
        name = row.name if hasattr(row, "name") else row.item
        assert name in md
