"""Laptop-only training script for the `yolo26n-cls` classifier (issue #14).

Reads the data-collection layout written by `adapters/kare_arsivi.py` (see README):
`<kok>/<sinif>/<nesne_id>/<atim_adi>/kare-N.jpg`. Splits train/val by object id (all frames
of an object go to one side), builds an Ultralytics classify dataset tree, trains,
exports NCNN and prints per-class and per-object validation accuracy.

Ultralytics/torch are an optional extra (`uv sync --extra egitim`) and imported lazily in
`egit()`; everything above it is pure and unit-tested.
"""

from __future__ import annotations

import argparse
import importlib
import random
import shutil
import sys
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

SINIFLAR = ("pil", "pil_degil", "bos")
MODEL = "yolo26n-cls.pt"


@dataclass(frozen=True, order=True)
class Kare:
    sinif: str
    nesne_id: str
    yol: Path


def tara(kok: Path) -> list[Kare]:
    """Every `kare-*.jpg` under `<kok>/<sinif>/<nesne_id>/<atim_adi>/`, sorted."""
    if not kok.is_dir():
        raise FileNotFoundError(f"veri dizini yok: {kok}")
    kareler: list[Kare] = []
    for sinif_dizin in sorted(p for p in kok.iterdir() if p.is_dir()):
        if sinif_dizin.name not in SINIFLAR:
            raise ValueError(f"bilinmeyen sınıf klasörü: {sinif_dizin.name} ({SINIFLAR})")
        for nesne_dizin in sorted(p for p in sinif_dizin.iterdir() if p.is_dir()):
            for yol in sorted(nesne_dizin.glob("*/kare-*.jpg")):
                kareler.append(Kare(sinif_dizin.name, nesne_dizin.name, yol))
    return sorted(kareler)


def ayir(kareler: Sequence[Kare], val_orani: float, tohum: int) -> tuple[list[Kare], list[Kare]]:
    """Split by object id per class: an object's frames never land on both sides."""
    nesneler: dict[str, list[str]] = defaultdict(list)
    for sinif, nesne in sorted({(k.sinif, k.nesne_id) for k in kareler}):
        nesneler[sinif].append(nesne)
    val_nesneler: set[tuple[str, str]] = set()
    rng = random.Random(tohum)
    for sinif, ids in sorted(nesneler.items()):
        if len(ids) < 2:
            raise ValueError(f"sınıf {sinif!r} için en az 2 nesne gerekli, {len(ids)} var")
        sayi = min(len(ids) - 1, max(1, round(len(ids) * val_orani)))
        val_nesneler.update((sinif, n) for n in rng.sample(ids, sayi))
    egitim = [k for k in kareler if (k.sinif, k.nesne_id) not in val_nesneler]
    dogrulama = [k for k in kareler if (k.sinif, k.nesne_id) in val_nesneler]
    return egitim, dogrulama


def siniflandirma_agaci_kur(egitim: Sequence[Kare], dogrulama: Sequence[Kare], cikti: Path) -> None:
    """Copy frames into `<cikti>/{train,val}/<sinif>/` (Ultralytics classify layout)."""
    if cikti.exists() and any(cikti.iterdir()):
        raise FileExistsError(f"çıktı dizini dolu: {cikti}")
    for bolum, kareler in (("train", egitim), ("val", dogrulama)):
        for sinif in SINIFLAR:
            (cikti / bolum / sinif).mkdir(parents=True, exist_ok=True)
        for kare in kareler:
            ad = f"{kare.nesne_id}__{kare.yol.parent.name}__{kare.yol.name}"
            shutil.copyfile(kare.yol, cikti / bolum / kare.sinif / ad)


@dataclass(frozen=True)
class Rapor:
    sinif_dogrulugu: Mapping[str, float]
    nesne_dogrulugu: Mapping[tuple[str, str], float]
    genel_dogruluk: float

    def metin(self) -> str:
        satirlar = [f"Genel val doğruluğu: {self.genel_dogruluk * 100:.1f}%", "Sınıf bazında:"]
        satirlar += [f"  {s}: {d * 100:.1f}%" for s, d in sorted(self.sinif_dogrulugu.items())]
        satirlar.append("Nesne bazında:")
        satirlar += [
            f"  {s}/{n}: {d * 100:.1f}%" for (s, n), d in sorted(self.nesne_dogrulugu.items())
        ]
        return "\n".join(satirlar)


def dogruluk_raporu(dogrulama: Sequence[Kare], tahmin: Mapping[Path, str]) -> Rapor:
    """Per-class and per-object accuracy; `tahmin` maps each val frame path to a class."""
    sinif_say: dict[str, list[bool]] = defaultdict(list)
    nesne_say: dict[tuple[str, str], list[bool]] = defaultdict(list)
    for kare in dogrulama:
        dogru = tahmin[kare.yol] == kare.sinif
        sinif_say[kare.sinif].append(dogru)
        nesne_say[(kare.sinif, kare.nesne_id)].append(dogru)
    toplam = sum(len(v) for v in sinif_say.values())
    isabet = sum(sum(v) for v in sinif_say.values())
    return Rapor(
        sinif_dogrulugu={s: sum(v) / len(v) for s, v in sinif_say.items()},
        nesne_dogrulugu={n: sum(v) / len(v) for n, v in nesne_say.items()},
        genel_dogruluk=isabet / toplam if toplam else 0.0,
    )


def egit(veri: Path, cikti: Path, val_orani: float, tohum: int, epoch: int, imgsz: int) -> Rapor:
    """Build the dataset tree, train, export NCNN, evaluate. Not unit-tested (needs GPU/data)."""
    try:
        ultralytics = importlib.import_module("ultralytics")
    except ModuleNotFoundError as hata:
        raise SystemExit("ultralytics yok: `uv sync --extra egitim` çalıştır") from hata
    egitim, dogrulama = ayir(tara(veri), val_orani, tohum)
    agac = cikti / "veri"
    siniflandirma_agaci_kur(egitim, dogrulama, agac)
    model = ultralytics.YOLO(MODEL)
    model.train(data=str(agac), epochs=epoch, imgsz=imgsz, project=str(cikti), name="egitim")
    en_iyi = cikti / "egitim" / "weights" / "best.pt"
    egitilmis = ultralytics.YOLO(str(en_iyi))
    egitilmis.export(format="ncnn", imgsz=imgsz)
    tahmin: dict[Path, str] = {}
    for kare in dogrulama:
        sonuc = egitilmis.predict(str(kare.yol), imgsz=imgsz, verbose=False)[0]
        tahmin[kare.yol] = str(sonuc.names[int(sonuc.probs.top1)])
    return dogruluk_raporu(dogrulama, tahmin)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="yolo26n-cls eğitimi + NCNN dışa aktarma")
    ap.add_argument("veri", type=Path, help="veri toplama kök dizini")
    ap.add_argument("--cikti", type=Path, default=Path("egitim-cikti"))
    ap.add_argument("--val-orani", type=float, default=0.2)
    ap.add_argument("--tohum", type=int, default=0)
    ap.add_argument("--epoch", type=int, default=50)
    ap.add_argument("--imgsz", type=int, default=224)
    a = ap.parse_args(argv)
    rapor = egit(a.veri, a.cikti, a.val_orani, a.tohum, a.epoch, a.imgsz)
    print(rapor.metin())
    print(f"NCNN modeli: {a.cikti / 'egitim' / 'weights'}/best_ncnn_model")
    return 0


if __name__ == "__main__":
    sys.exit(main())
