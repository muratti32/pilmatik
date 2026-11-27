"""Her basılacak parçanın baskı sınırına sığması."""

import pytest

from pilmatik_cad.geometry import fits_print_bounds
from pilmatik_cad.params import DEFAULT
from pilmatik_cad.parts import PARTS, PartSpec


def test_en_az_bir_parca_kayitli() -> None:
    assert PARTS


@pytest.mark.parametrize("spec", PARTS, ids=lambda s: s.name)
def test_her_basilacak_parca_baski_sinirina_sigar(spec: PartSpec) -> None:
    assert fits_print_bounds(spec.build(DEFAULT), DEFAULT.print_bounds)


@pytest.mark.parametrize("spec", PARTS, ids=lambda s: s.name)
def test_her_parca_baski_tablasinda_durur(spec: PartSpec) -> None:
    bb = spec.build(DEFAULT).bounding_box(optimal=True)
    assert bb.min.Z == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize("spec", PARTS, ids=lambda s: s.name)
def test_her_parca_gecerli_tek_kati(spec: PartSpec) -> None:
    part = spec.build(DEFAULT)
    assert part.is_valid
    assert len(part.solids()) == 1


def test_parca_adlari_tekil() -> None:
    names = [s.name for s in PARTS]
    assert len(names) == len(set(names))
