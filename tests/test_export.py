"""Üretim komutu: her parça için STL + STEP, her montaj için STEP."""

from pathlib import Path

import pytest
from build123d import import_step

from pilmatik_cad.__main__ import main
from pilmatik_cad.assembly import ASSEMBLIES
from pilmatik_cad.export import BOM_ASSEMBLIES
from pilmatik_cad.parts import PARTS


def test_uretim_her_parca_icin_stl_ve_step_montaj_icin_step_yazar(tmp_path: Path) -> None:
    assert main(["--out", str(tmp_path)]) == 0

    expected = {f"{s.name}.{ext}" for s in PARTS for ext in ("stl", "step")}
    expected |= {f"montaj_{name}.step" for name in ASSEMBLIES}
    expected |= {f"liste_{name}.{ext}" for name in BOM_ASSEMBLIES for ext in ("csv", "md")}
    assert {p.name for p in tmp_path.iterdir()} == expected
    for name in expected:
        assert (tmp_path / name).stat().st_size > 0


def test_montaj_step_dosyasi_butun_ogeleri_tasir(tmp_path: Path) -> None:
    assert main(["--out", str(tmp_path)]) == 0
    imported = import_step(tmp_path / "montaj_tolerans_kuponu.step")
    assert len(imported.solids()) == 3  # kupon + geçme dili + M3 somun


def test_uretim_yazilamayan_klasorde_hata_kodu_doner(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    blocker = tmp_path / "dosya"
    blocker.write_text("klasör değil")
    assert main(["--out", str(blocker / "cad")]) == 1
    assert "hata" in capsys.readouterr().err
