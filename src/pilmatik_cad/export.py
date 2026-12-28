"""Üretim: her parça için STL + STEP, her montaj için STEP, mekanizma düzeneği için baskı ve
montaj listesi (CSV + Markdown)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from build123d import export_step, export_stl

from pilmatik_cad.assembly import ASSEMBLIES, build_assembly
from pilmatik_cad.bom import bill_of_materials
from pilmatik_cad.params import Params
from pilmatik_cad.parts import PARTS

DEFAULT_OUTPUT_DIR = Path("build/cad")
# STL ağı: 0.01 mm kiriş sapması yazıcı çözünürlüğünün çok altında, dosya boyutu makul kalır.
STL_TOLERANCE = 0.01
STL_ANGULAR_TOLERANCE = 0.2
# Baskı ve montaj listesi yazılan montajlar (`liste_<ad>.csv`, `liste_<ad>.md`).
BOM_ASSEMBLIES = ("mekanizma_duzenegi", "ekran_cercevesi", "on_panel", "kasa_ic")


@dataclass(frozen=True)
class ExportResult:
    files: tuple[Path, ...]


def export_all(params: Params, output_dir: Path) -> ExportResult:
    """Kayıtlı bütün parçaları ve montajları `output_dir`'e yazar; yazılan dosyaları döner."""
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    for spec in PARTS:
        part = spec.build(params)
        part.label = spec.name
        stl, step = output_dir / f"{spec.name}.stl", output_dir / f"{spec.name}.step"
        if not export_stl(
            part, stl, tolerance=STL_TOLERANCE, angular_tolerance=STL_ANGULAR_TOLERANCE
        ):
            raise RuntimeError(f"STL yazılamadı: {stl}")
        if not export_step(part, step):
            raise RuntimeError(f"STEP yazılamadı: {step}")
        written += [stl, step]

    for name in ASSEMBLIES:
        asm = build_assembly(name, params)
        step = output_dir / f"montaj_{name}.step"
        if not export_step(asm.to_compound(), step):
            raise RuntimeError(f"STEP yazılamadı: {step}")
        written.append(step)
        if name in BOM_ASSEMBLIES:
            bom = bill_of_materials(asm)
            csv_path, md_path = output_dir / f"liste_{name}.csv", output_dir / f"liste_{name}.md"
            csv_path.write_text(bom.to_csv(), encoding="utf-8")
            md_path.write_text(bom.to_markdown(), encoding="utf-8")
            written += [csv_path, md_path]

    return ExportResult(tuple(written))
