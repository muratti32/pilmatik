"""The data collection folder layout; the training script reads exactly this (see README)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from pilmatik.core.models import VeriHedefi

KARE_SAYISI = 5


class KareArsivi:
    """Writes the 5 frames of one throw to `<kok>/<sinif>/<nesne_id>/<atim_adi>/kare-N.jpg`."""

    def __init__(self, kok: Path) -> None:
        self._kok = kok

    def yaz(self, hedef: VeriHedefi, kareler: Sequence[bytes]) -> Path:
        if len(kareler) != KARE_SAYISI:
            raise ValueError(f"{KARE_SAYISI} kare gerekli, {len(kareler)} verildi")
        klasor = self._kok / hedef.sinif.value / hedef.nesne_id / hedef.atim_adi
        klasor.mkdir(parents=True)  # FileExistsError: a throw is never overwritten
        for sira, kare in enumerate(kareler, start=1):
            (klasor / f"kare-{sira}.jpg").write_bytes(kare)
        return klasor
